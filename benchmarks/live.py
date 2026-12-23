"""Uncached live research. Results depend on search rankings and availability."""

import json
import sys
import time
from pathlib import Path

from agent import graph
from models import DEFAULT

QUESTIONS = [
    "What does Python enumerate return, and how does its start argument work?",
    "Why does SQLite allow only one simultaneous write transaction?",
    "How do solar and lunar eclipses differ in the positions of Earth and the Moon?",
]


def run(question):
    start = time.monotonic()
    r = graph.invoke(
        dict(
            question=question,
            depth="quick",
            model=DEFAULT,
            iterations=0,
            sources=[],
            sufficient=False,
        )
    )
    findings = r.get("findings", [])
    used = r["sources"][:10]
    return dict(
        question=question,
        seconds=round(time.monotonic() - start, 2),
        model=DEFAULT,
        sources=[{k: s.get(k) for k in ("url", "origin", "published", "page")} for s in used],
        domains=len(set(s["host"] for s in used)),
        findings=len(findings),
        exact_matches=sum(q in used[i - 1]["snippet"] for c, i, q in findings),
        claims=[dict(claim=c, source=i) for c, i, q in findings],
        removed=r.get("removed", 0),
    )


if __name__ == "__main__":
    with Path(sys.argv[1]).open("x") as f:
        rows = []
        for q in QUESTIONS:
            row = run(q)
            print(row, flush=True)
            rows.append(row)
            f.seek(0)
            json.dump(rows, f, indent=2)
            f.truncate()
            f.flush()
