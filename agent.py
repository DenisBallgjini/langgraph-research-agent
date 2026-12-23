"""ResearchAI LangGraph entry point. The web app and CLI share this workflow."""

import re
from time import perf_counter
from typing import TypedDict
from urllib.parse import urldefrag, urlsplit

from langchain_ollama import ChatOllama
from langgraph.graph import END, START, StateGraph

from evidence import enrich
from planning import evaluator, limits, planner, route_research
from reporting import audit, draft
from tools import web_search


class AgentState(TypedDict, total=False):
    question: str
    plan: list[str]
    sources: list[dict]
    iterations: int
    sufficient: bool
    feedback: str
    report: str
    model: str
    depth: str
    searched: list[str]
    findings: list
    removed: int
    conflict: bool
    control: object


def check(state):
    if state.get("control"):
        state["control"].check()


def researcher(state):
    sources = list(state["sources"])
    seen = {s["url"] for s in sources}
    for task in state["plan"][: limits(state)[1]]:
        check(state)
        for result in web_search(task, max_results=limits(state)[2]):
            try:
                url = urldefrag(result["url"]).url
                parsed = urlsplit(url)
                if (
                    parsed.scheme not in ("http", "https")
                    or not parsed.hostname
                    or parsed.username is not None
                ):
                    continue
            except (TypeError, KeyError, ValueError, AttributeError):
                continue
            if url not in seen:
                seen.add(url)
                sources.append(dict(result, url=url))
    check(state)
    if state.get("question") and sources:
        sources = enrich(state["question"], sources)
    return dict(
        sources=sources,
        iterations=state["iterations"] + 1,
        searched=state.get("searched", []) + state["plan"],
    )


def validate_citations(report: str, source_count: int):
    citations = re.findall(r"\[(\d+)\]", report)

    invalid = sorted(
        {int(citation) for citation in citations if not 1 <= int(citation) <= source_count}
    )

    return invalid


def report_generator(state):
    return draft(state, ChatOllama)


def guarded(fn):
    def run(state: AgentState):
        check(state)
        return fn(state)

    return run


builder = StateGraph(AgentState)
for name, fn in [
    ("planner", planner),
    ("researcher", researcher),
    ("evaluator", evaluator),
    ("replanner", planner),
    ("report_generator", report_generator),
    ("review", audit),
]:
    builder.add_node(name, guarded(fn))
builder.add_edge(START, "planner")
builder.add_edge("planner", "researcher")
builder.add_edge("researcher", "evaluator")
builder.add_conditional_edges("evaluator", route_research, ["report_generator", "replanner"])
builder.add_edge("replanner", "researcher")
builder.add_edge("report_generator", "review")
builder.add_edge("review", END)
graph = builder.compile()

# Start the application
if __name__ == "__main__":
    question = input("Enter your research question: ")

    start = perf_counter()

    result = graph.invoke(
        {
            "question": question,
            "plan": [],
            "sources": [],
            "iterations": 0,
            "sufficient": False,
            "feedback": "",
            "report": "",
        }
    )

    print(result["report"])
    for i, source in enumerate(result["sources"][:10], 1):
        print(f"[{i}]", source["url"])
    elapsed = perf_counter() - start

    print("\n--- PERFORMANCE METRICS ---")
    print(f"Execution time: {elapsed:.2f} seconds")
    print(f"Research rounds: {result['iterations']}")
    print(f"Sources collected: {len(result['sources'])}")
    print(f"Report length: {len(result['report'].split())} words")
