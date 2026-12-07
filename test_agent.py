from agent import validate_citations, route_research


def test_valid_citations():
    assert validate_citations("Information [1] and [2]", 3) == []


def test_invalid_citations():
    assert validate_citations("Information [7]", 3) == [7]


def test_zero_citation():
    assert validate_citations("Information [0]", 3) == [0]


def test_duplicate_invalid_citations():
    assert validate_citations("[9] and [9]", 3) == [9]


def test_no_citations():
    assert validate_citations("Example report", 3) == []


def test_sufficient_evidence():
    state = {
        "sufficient": True,
        "iterations": 1,
    }

    assert route_research(state) == "report_generator"


def test_additional_research():
    state = {
        "sufficient": False,
        "iterations": 1,
    }

    assert route_research(state) == "replanner"


def test_iteration_limit():
    state = {
        "sufficient": False,
        "iterations": 2,
    }

    assert route_research(state) == "report_generator"

from agent import researcher


def test_source_deduplication(monkeypatch):
    source = {
        "title": "Example source",
        "url": "https://example.com",
        "snippet": "Example evidence",
    }

    monkeypatch.setattr(
        "agent.web_search",
        lambda *args, **kwargs: [source]
    )

    state = {
        "plan": ["query one", "query two"],
        "sources": [],
        "iterations": 0,
    }

    result = researcher(state)

    assert len(result["sources"]) == 1
    assert result["iterations"] == 1


def test_preserve_existing_sources(monkeypatch):
    existing = {
        "title": "Existing source",
        "url": "https://example.com/old",
        "snippet": "Previous evidence",
    }

    new = {
        "title": "New source",
        "url": "https://example.com/new",
        "snippet": "New evidence",
    }

    monkeypatch.setattr(
        "agent.web_search",
        lambda *args, **kwargs: [new]
    )

    state = {
        "plan": ["new query"],
        "sources": [existing],
        "iterations": 1,
    }

    result = researcher(state)

    assert len(result["sources"]) == 2
    assert existing in result["sources"]
    assert new in result["sources"]
    assert result["iterations"] == 2


def test_empty_search_results(monkeypatch):
    monkeypatch.setattr(
        "agent.web_search",
        lambda *args, **kwargs: []
    )

    state = {
        "plan": ["example query"],
        "sources": [],
        "iterations": 0,
    }

    result = researcher(state)

    assert result["sources"] == []
    assert result["iterations"] == 1