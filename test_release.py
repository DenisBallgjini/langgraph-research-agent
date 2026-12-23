"""Offline v1.0 contracts. No search providers, local model or private history needed."""

import io
import json
from types import SimpleNamespace

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

import agent
import app as web
import documents
import evidence
import jobs
import planning
import reporting
import review
import tools
from models import DEFAULT


@pytest.fixture
def browser():
    return web.app.test_client()


def stream(monkeypatch, conflict=False):
    monkeypatch.setattr(
        planning,
        "invoke",
        lambda *a, **kw: {"tasks": ["A", "B", "C"], "sufficient": True, "feedback": "ok"},
    )
    monkeypatch.setattr(
        agent,
        "web_search",
        lambda *a, **kw: [
            dict(url="https://example.org/a#q", title="Bikes & transit", snippet="Short summary.")
        ],
    )
    quote = "Riders completed the course in 14 minutes during the trial."
    monkeypatch.setattr(
        evidence,
        "read_page",
        lambda *a: (
            b"<p>Riders completed the course in 14 minutes during the trial. A second sentence.</p>"
        ),
    )
    finding = dict(claim="Riders took 14 minutes.", quote=quote, source=1)
    response = SimpleNamespace(content=json.dumps({"findings": [finding]}))
    monkeypatch.setattr(
        agent, "ChatOllama", lambda **kw: SimpleNamespace(invoke=lambda *a: response)
    )
    monkeypatch.setattr(
        review, "invoke", lambda *a, **kw: {"decisions": {"0": True}, "conflict": ""}
    )


def request(c, **extra):
    r = c.post("/research", json={"question": "How fast were riders?", **extra})
    return [json.loads(line) for line in r.data.splitlines()]


@pytest.mark.parametrize("depth,rounds", [("quick", 1), ("standard", 1), ("deep", 2)])
def test_graph_round_trip(browser, monkeypatch, depth, rounds):
    stream(monkeypatch)
    events = request(browser, depth=depth)
    item = events[-1]
    assert item["type"] == "result" and item["iterations"] == rounds
    assert item["sufficient"] and item["findings"][0][1] == 1
    assert item["sources"][0]["url"] == "https://example.org/a"
    assert item["sources"][0]["origin"] == "Page excerpt"
    assert len(browser.get("/history").json["reports"]) == 1
    path = "/history/" + item["id"]
    assert browser.get(path).json == {k: v for k, v in item.items() if k != "type"}
    md = browser.get(path + "?format=md")
    assert b"Riders" in md.data and b"Source references" in md.data
    pdf = browser.get(path + "?format=pdf")
    assert pdf.mimetype == "application/pdf"
    assert "Riders" in PdfReader(io.BytesIO(pdf.data)).pages[0].extract_text()
    other = web.app.test_client()
    assert other.get(path).status_code == 404
    assert other.delete(path).status_code == 404
    assert (
        other.post("/research", json={"question": "next", "parent": item["id"]}).status_code == 404
    )
    follow = request(browser, parent=item["id"], question="Which trial?")[-1]
    assert follow["context"] == item["question"]
    assert browser.delete(path).status_code == 204
    assert browser.get(path).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        [1],
        {"question": "a", "depth": []},
        {"question": "a", "model": "unknown"},
        {"question": "a", "parent": 1},
    ],
)
def test_bad_request(browser, payload):
    assert browser.post("/research", json=payload).status_code == 400


def test_local_only(browser):
    assert browser.get("/", headers={"Host": "example.org"}).status_code == 400
    assert (
        browser.post(
            "/research", json={"question": "test"}, headers={"Origin": "https://example.org"}
        ).status_code
        == 403
    )


def test_cancel_owner_and_exclusion():
    c = jobs.start("a", "1", 2)
    try:
        assert not jobs.cancel("b", "1")
        assert not jobs.start("a", "2", 2)
        assert not jobs.cancel("a", "wrong")
        assert jobs.cancel("a", "1")
        with pytest.raises(jobs.Stopped):
            c.check()
    finally:
        jobs.finish("a", c)


def test_timeout():
    with pytest.raises(jobs.Stopped):
        jobs.Control(-1).check()


def test_stop_excludes_history(browser, monkeypatch):
    def events(state, **kw):
        state["control"].event.set()
        yield {"planner": {}}

    monkeypatch.setattr(agent.graph, "stream", events)
    assert "cancelled" in request(browser)[-1]["message"]
    assert not browser.get("/history").json["reports"]


def test_error_cleanup(browser, monkeypatch):
    def fail(*a, **kw):
        raise RuntimeError("private detail")

    monkeypatch.setattr(agent.graph, "stream", fail)
    event = request(browser)[-1]
    assert event["type"] == "error" and "private detail" not in event["message"]
    assert not jobs.active


def test_pdf_page_provenance():
    out = io.BytesIO()
    canvas = Canvas(out)
    canvas.drawString(
        40, 600, "Page one gives a general overview of a research design and its implementation."
    )
    canvas.showPage()
    canvas.drawString(
        40, 600, "Bicycle riders completed the spring course in just 14 minutes during this trial."
    )
    canvas.save()
    result = evidence.inspect_body(out.getvalue(), "Bicycle riders spring")
    assert result["page"] == 2 and result["origin"] == "PDF excerpt"
    assert "14 minutes" in result["snippet"]


def test_malformed_pdf():
    assert not evidence.inspect_body(b"%PDF-1.6 fake", "riders")


@pytest.mark.parametrize(
    "value,expected",
    [("2023-02-29", ""), ("20240229", "2024-02-29"), ("2020-05-01T00:00", "2020-05-01")],
)
def test_date(value, expected):
    assert documents.date_label(value) == expected


def test_markup():
    doc = b'<meta property="article:published_time" content="2025-01-03T11:00"><p>Clear solar skies were recorded in the mountain region for three days.</p>'
    assert evidence.inspect_body(doc, "solar")["published"] == "2025-01-03"
    assert (
        evidence.provenance({"url": "https://science.nasa.gov/a"})["affiliation"]
        == "Government domain"
    )
    assert (
        evidence.provenance({"url": "https://nasa.gov.example.org"})["affiliation"]
        == "Other domain"
    )


def test_conflicting(monkeypatch):
    monkeypatch.setattr(reporting, "verify", lambda *a: ([True, True], "Different results"))
    r = reporting.audit(
        dict(
            question="Counts?",
            sources=[{}, {}],
            findings=[("Two", 1, "Quote"), ("Three", 2, "Quote")],
            sufficient=True,
        )
    )
    assert r["conflict"] and not r["sufficient"] and "disagreement" in r["report"]


def test_review_fails_closed(monkeypatch):
    monkeypatch.setattr(review, "invoke", lambda *a, **kw: {"decisions": {"0": "true"}})
    assert review.verify(DEFAULT, "test", [("a", "b")])[0] == [False]


def test_search_retry(monkeypatch):
    calls = []

    def search(query, *args):
        calls.append(query)
        return [] if len(calls) == 1 else ["ok"]

    monkeypatch.setattr(tools, "_search", search)
    assert tools.web_search("How does the system work?") == ["ok"]
    assert calls[-1] == "system work"


def test_no_sources(browser, monkeypatch):
    monkeypatch.setattr(agent, "web_search", lambda *a, **kw: [])
    r = request(browser, depth="quick")[-1]
    assert not r["findings"] and not r["sufficient"]


def test_planner_recovery(monkeypatch):
    monkeypatch.setattr(planning, "invoke", lambda *a, **kw: {"tasks": [None, "", ""]})
    r = planning.planner(dict(question="New research", searched=["New research"]))
    assert len(r["plan"]) == 3 and "New research" not in r["plan"]


def test_planner_rejects_instruction_echo(monkeypatch):
    monkeypatch.setattr(
        planning,
        "invoke",
        lambda *a, **kw: {
            "tasks": [
                "Produce three distinct queries",
                "wind turbine power output",
                "No prior queries",
            ]
        },
    )
    question = "How much power can a wind turbine generate?"
    plan = planning.planner(dict(question=question))["plan"]
    assert plan[0] == question and "wind turbine power output" in plan
    assert all("wind" in task for task in plan)


def test_snippet_only_coverage(monkeypatch):
    monkeypatch.setattr(reporting, "verify", lambda *a: ([True], ""))
    result = reporting.audit(
        dict(
            question="What happened?",
            sources=[{"origin": "Search snippet"}],
            findings=[("Claim", 1, "Quote")],
            sufficient=True,
        )
    )
    assert result["findings"] and not result["sufficient"]


def test_empty_verifier_response(monkeypatch):
    monkeypatch.setattr(review, "invoke", lambda *a, **kw: {})
    flags, _ = review.verify(DEFAULT, "question", [("one", "quote"), ("two", "quote")])
    assert flags == [False, False]


def test_followup_deleted_parent(browser):
    response = browser.post("/research", json=dict(question="Next?", parent="unknown"))
    assert response.status_code == 404


def test_deep_budget():
    assert planning.route_research(dict(depth="deep", iterations=1, sufficient=True)) == "replanner"
    assert (
        planning.route_research(dict(depth="deep", iterations=3, sufficient=False))
        == "report_generator"
    )


def test_history_reopened_after_new_client(browser, monkeypatch):
    stream(monkeypatch)
    item = request(browser, depth="quick")[-1]
    other = web.app.test_client()
    cookie = web.app.config["SESSION_COOKIE_NAME"]
    other.set_cookie(cookie, browser.get_cookie(cookie).value)
    assert other.get("/history").json["reports"][0]["id"] == item["id"]


def test_manual_review_preserves_abstention():
    source = dict(
        host="example.org",
        origin="Page excerpt",
        snippet="Wind energy drives the turbine rotor in this experiment.",
    )
    result = reporting.render(
        dict(question="wind energy", sources=[source, source], sufficient=True), [], 1
    )
    assert not result["findings"] and not result["sufficient"]
    assert "manual review" in result["report"] and result["report"].count("turbine rotor") == 1


def test_preview_only_is_not_a_page_excerpt():
    row = dict(
        origin="Search snippet", snippet="Wind energy drives the turbine rotor in this experiment."
    )
    assert reporting.reading_list(dict(question="wind energy", sources=[row])) == []
