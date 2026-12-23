"""Separate model pass for relevance, entailment and conflicting evidence."""

from models import BOOL, TEXT, invoke, obj


def verify(model, question, pairs):
    if not pairs:
        return [], ""
    decisions = obj(**{str(i): BOOL for i in range(len(pairs))})
    result = invoke(
        model,
        "Audit each proposed claim independently. Set its decision to true ONLY if the cited quote directly supports every part and the claim answers the question. "
        "Reject changed populations, units, dates, comparisons, negations, and causal overreach. Do not rely on outside knowledge. "
        "If two supported sources disagree about the same quantity or conclusion, describe the disagreement in conflict. Otherwise conflict must be empty.",
        {
            "question": question,
            "items": [{"id": i, "claim": c, "quote": q} for i, (c, q) in enumerate(pairs)],
        },
        obj(decisions=decisions, conflict=TEXT),
        300,
    )
    flags = result.get("decisions")
    if not isinstance(flags, dict):
        return [False] * len(pairs), ""
    conflict = result.get("conflict")
    return [flags.get(str(i)) is True for i in range(len(pairs))], conflict[:300] if isinstance(
        conflict, str
    ) else ""
