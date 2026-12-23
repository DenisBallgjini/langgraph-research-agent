"""Parse text-based research papers in a short-lived process."""

import io
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path


def date_label(raw):
    match = re.search(r"(?<!\d)(\d{4})-?(\d{2})-?(\d{2})", str(raw)[:64])
    if match:
        try:
            return date(*map(int, match.groups())).isoformat()
        except ValueError:
            pass
    return ""


def pdf_pages(body):
    try:
        job = subprocess.run(
            [sys.executable, str(Path(__file__).resolve())],
            input=body,
            capture_output=True,
            timeout=7,
            check=True,
        )
        return json.loads(job.stdout)
    except (subprocess.SubprocessError, ValueError, OSError):
        return {}


def parse(body):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(body), strict=False)
    if reader.is_encrypted:
        return {}
    pages = []
    for i in range(min(20, len(reader.pages))):
        text = " ".join((reader.pages[i].extract_text() or "").split())
        if text:
            pages.append((i + 1, text[:12000]))
    return {"pages": pages}


if __name__ == "__main__":
    if sys.platform in ("darwin", "linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
        if sys.platform == "linux":
            resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
    print(json.dumps(parse(sys.stdin.buffer.read())))
