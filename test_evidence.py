import json
from types import SimpleNamespace
import pytest
import agent
import evidence as ev

QUOTE = "The median latency decreased by 12% in this trial."
VALID = dict(claim="Median latency decreased by 12%", source=1, quote=QUOTE)
SOURCE = dict(title="Measurements", url="https://example.org", snippet=QUOTE)


@pytest.mark.parametrize(
    "change",
    [
        dict(source=True),
        dict(source=0),
        dict(source=2),
        dict(quote="This passage was completely fabricated."),
        dict(claim="Median latency decreased by 98%"),
        dict(claim="Latency decreased [9]"),
        dict(claim="Apples and oranges"),
        dict(quote="latency"),
    ],
)
def test_bad_finding(change):
    assert not ev.supported([{**VALID, **change}], ev.packet([SOURCE]))


def test_citation_order_and_duplicates():
    packet = ev.packet([dict(SOURCE, snippet="Other evidence"), SOURCE])
    assert ev.supported([VALID, dict(VALID, source=2), dict(VALID, source=2)], packet) == [
        (VALID["claim"], 2, QUOTE)
    ]


def test_extraction():
    body = b"""<nav><p>compile compile Python function return</p></nav>
    <main><p>A Python function may return a value or perform some other task.</p>
    <dl><dt>compile()</dt><dd><p>Convert the provided source into an executable code object for later use.</p></dd></dl></main>"""
    assert ev.extract(body, "What does the Python compile function return?").startswith("compile()")


@pytest.mark.parametrize(
    "url", ["http://example.org", "https://user@example.org", "https://example.org:8080"]
)
def test_disallowed_url(url):
    assert ev.read_page(url) == b""


def test_local_address(monkeypatch):
    monkeypatch.setattr(
        ev.socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, 0, ("127.0.0.1", 443))]
    )
    with pytest.raises(ValueError):
        ev.public_ip("example.org")


def test_fallback_and_reuse(monkeypatch):
    def offline(url):
        raise TimeoutError()

    monkeypatch.setattr(ev, "read_page", offline)
    row = ev.enrich("latency", [SOURCE])[0]
    assert row["origin"] == "Search snippet" and row["snippet"] == QUOTE
    monkeypatch.setattr(ev, "read_page", lambda url: pytest.fail("refetched"))
    assert ev.enrich("latency", [row]) == [row]


def test_redirect(monkeypatch):
    from email.message import Message

    headers = Message()
    headers["Content-Type"] = "text/html"
    blocks = iter([b"body", b""])
    calls = []

    class Connection:
        def request(self, method, path, **kwargs):
            calls.append(path)

        def getresponse(self):
            if len(calls) == 1:
                return SimpleNamespace(status=301, getheader=lambda name: "/next")
            return SimpleNamespace(
                status=200, headers=headers, length=4, read1=lambda n: next(blocks)
            )

        def close(self):
            pass

    monkeypatch.setattr(ev, "public_ip", lambda host: "1.1.1.1")
    monkeypatch.setattr(ev.http.client, "HTTPSConnection", lambda *a, **kw: Connection())
    assert ev.read_page(SOURCE["url"]) == b"body"
    assert calls == ["/", "/next"]


@pytest.mark.parametrize("rows", [[VALID], [dict(VALID, source=9)], []])
def test_writer(monkeypatch, rows):
    response = SimpleNamespace(content=json.dumps(dict(findings=rows)))
    monkeypatch.setattr(
        agent, "ChatOllama", lambda **kw: SimpleNamespace(invoke=lambda messages: response)
    )
    result = agent.report_generator(dict(sources=[SOURCE], question="latency?", sufficient=True))
    assert result["sufficient"] == (rows == [VALID])
    if result["sufficient"]:
        assert QUOTE in result["report"] and "[1]" in result["report"]
    else:
        assert "Insufficient evidence" in result["report"]
