"""Plan bounded searches and decide when additional evidence is useful."""

from evidence import packet, terms
from models import BOOL, DEFAULT, TEXT, invoke, obj

DEPTHS = {"quick": (1, 1, 5, 180), "standard": (2, 3, 3, 360), "deep": (3, 3, 4, 600)}


def limits(state):
    return DEPTHS[state.get("depth", "standard")]


def planner(state):
    question = state["question"]
    if limits(state)[1] == 1:
        return {"plan": [question[:300]]}
    old = state.get("searched", [])
    payload = dict(
        prior_queries=old, missing=state.get("feedback", "")[:400], research_question=question
    )
    data = invoke(
        state.get("model", DEFAULT),
        "You are a search librarian. Fill tasks with three concise search strings about research_question. Include subject keywords in each. Avoid queries already tried.",
        payload,
        obj(tasks={"type": "array", "items": TEXT, "minItems": 3, "maxItems": 3}),
    )
    tasks = data.get("tasks", [])
    if not isinstance(tasks, list):
        tasks = []
    anchors = terms(question) - set(
        "could about under when where which give compare using into describe explain many have what why also more previous topic".split()
    )

    # Keep one literal search and reject unrelated model output, including prompt echoes.
    def relevant(task):
        if not isinstance(task, str) or len(task) > 240:
            return False
        return len(terms(task) & anchors) >= min(2, len(anchors)) and bool(anchors)

    tasks = [t for t in tasks if relevant(t)]
    fallback = [
        " original data",
        " independent review",
        " contrary findings",
        " systematic review",
        " limitations",
        " official statistics",
        " case study",
        " methodology",
        " background",
    ]

    seen = {q.casefold() for q in old}
    plan = []
    for raw in [question] + tasks + [question[:240] + suffix for suffix in fallback]:
        if not isinstance(raw, str):
            continue
        task = " ".join(raw.split())[:300]
        if task and task.casefold() not in seen:
            plan.append(task)
            seen.add(task.casefold())
        if len(plan) == limits(state)[1]:
            break
    return {"plan": plan}


def evaluator(state):
    if not state["sources"]:
        return dict(sufficient=False, feedback="No sources collected. Try other search terms.")
    data = invoke(
        state.get("model", DEFAULT),
        "Assess whether these passages directly answer the question. Identify gaps and conflicting results. A search snippet alone is weak evidence.",
        dict(question=state["question"], sources=packet(state["sources"])),
        obj(sufficient=BOOL, feedback=TEXT),
    )
    enough = data.get("sufficient") is True and any(
        s.get("origin") in ("Page excerpt", "PDF excerpt") for s in state["sources"][:10]
    )
    return dict(
        sufficient=enough, feedback=str(data.get("feedback", "Unable to assess coverage."))[:400]
    )


def route_research(state):
    if state["iterations"] >= limits(state)[0] or (
        state["sufficient"] and (state.get("depth") != "deep" or state["iterations"] >= 2)
    ):
        return "report_generator"
    return "replanner"
