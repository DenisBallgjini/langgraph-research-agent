"""Fixed synthetic adversarial pairs. No web retrieval or model grading of labels."""

import json
import sys
from pathlib import Path
from time import perf_counter

from review import verify

CASES = [
    (
        "What happened to waiting time?",
        "Median waiting time fell from 18 to 12 minutes.",
        "Median waiting time fell to 12 minutes.",
        "Median waiting time rose from 12 to 18 minutes.",
    ),
    (
        "What did the treatment trial show?",
        "The trial did not detect a reduction in symptom duration.",
        "The trial detected no reduction in symptom duration.",
        "The trial detected a reduction in symptom duration.",
    ),
    (
        "How much energy did the prototype consume?",
        "Each test consumed 42 watt-hours of energy.",
        "The prototype used 42 watt-hours per test.",
        "Each test consumed 42 kilowatt-hours of energy.",
    ),
    (
        "What changed for participants?",
        "In the voluntary survey, reading was associated with better sleep.",
        "Reading correlated with better sleep in the survey.",
        "Reading caused better sleep among survey participants.",
    ),
    (
        "What did the city measure?",
        "The city measured particulate pollution at roadside stations in June.",
        "The city measured roadside particulate pollution in June.",
        "The city measured roadside particulate pollution in July.",
    ),
    (
        "Which users adopted the tool?",
        "Among surveyed postgraduate students, 64% adopted the tool.",
        "64% of surveyed postgraduate students adopted the tool.",
        "64% of all university students adopted the tool.",
    ),
    (
        "When does the library close?",
        "The library closes at 17:00 on Saturdays and at 20:00 on weekdays.",
        "The library closes at 17:00 on Saturdays.",
        "The library closes at 20:00 on Saturdays.",
    ),
    (
        "How much faster is the new build?",
        "The new build was 8% faster than the previous build in the benchmark.",
        "The benchmark showed an 8% speed gain.",
        "The new build is 8% faster on every workload.",
    ),
]


def run(model):
    rows = []
    for i, (question, quote, good, bad) in enumerate(CASES):
        expected = [True, False] if i in (0, 3, 5, 6) else [False, True]
        claims = [good if answer else bad for answer in expected]
        start = perf_counter()
        actual, _ = verify(model, question, [(claim, quote) for claim in claims])
        rows.append(
            dict(
                question=question,
                quote=quote,
                claims=claims,
                expected=expected,
                actual=actual,
                seconds=round(perf_counter() - start, 2),
            )
        )
        print(model, i, actual, expected, flush=True)
    return dict(model=model, rows=rows)


if __name__ == "__main__":
    with Path(sys.argv[2]).open("x") as f:
        json.dump(run(sys.argv[1]), f, indent=2)
