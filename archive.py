"""Private local report history and portable, text-only exports."""

import json
import sqlite3
from contextlib import closing
from io import BytesIO
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape


def query(path, sql, args):
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS reports(
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, question TEXT NOT NULL,
            created TEXT DEFAULT CURRENT_TIMESTAMP, payload TEXT NOT NULL)""")
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(sql, args)]


def save(path, owner, item):
    query(
        path,
        "INSERT INTO reports(id,owner,question,payload) VALUES(?,?,?,?)",
        (item["id"], owner, item["question"], json.dumps(item)),
    )


def history(path, owner):
    return query(
        path, "SELECT id,question,created FROM reports WHERE owner=? ORDER BY rowid DESC", (owner,)
    )


def get(path, owner, item):
    rows = query(path, "SELECT payload FROM reports WHERE owner=? AND id=?", (owner, item))
    return json.loads(rows[0]["payload"]) if rows else None


def remove(path, owner, item):
    query(path, "DELETE FROM reports WHERE owner=? AND id=?", (owner, item))


def references(item):
    for i, source in enumerate(item["sources"], 1):
        info = [source.get("origin", "Search snippet"), source.get("published", "")]
        if source.get("page"):
            info.append("page " + str(source["page"]))
        yield f"[{i}] {source['title']} · " + " · ".join(filter(None, info)), source["url"]


def markdown(item):
    import re

    def safe(text):
        return re.sub(r"([\\`*_{}<>\[\]()#+.!|~-])", r"\\\1", " ".join(text.split()))

    lines = ["# " + safe(item["question"]), safe(item["model"] + " · " + item["depth"])]
    for line in item["report"].splitlines():
        if line:
            lines.append(line if line.startswith("## ") else safe(line))
    lines.append("## Source references")
    for title, url in references(item):
        target = quote(url, safe=":/?&=.%+#@-~")
        lines.extend([safe(title), f"<{target}>"])
    return "\n\n".join(lines) + "\n"


def pdf(item):
    import reportlab
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate

    fonts = Path(reportlab.__file__).parent / "fonts"
    for name, file in (("RA", "Vera.ttf"), ("RA-bold", "VeraBd.ttf")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(fonts / file)))
    out = BytesIO()
    doc = SimpleDocTemplate(
        out,
        title="ResearchAI • Research report",
        leftMargin=48,
        rightMargin=48,
        topMargin=55,
        bottomMargin=50,
    )
    flow = []

    def add(text, size=10, bold=False, color="#23324c"):
        style = ParagraphStyle(
            "body",
            fontName="RA-bold" if bold else "RA",
            fontSize=size,
            leading=size * 1.52,
            textColor=color,
            spaceAfter=9,
            keepWithNext=bold,
        )
        flow.append(Paragraph(escape(text), style))

    add(
        "RESEARCHAI    /    " + item["depth"].upper() + "    /    " + item["model"],
        9,
        True,
        "#3757ae",
    )
    add(item["question"], 19, True)
    for line in item["report"].splitlines():
        if line.startswith("## "):
            add(line[3:], 13, True, "#3757ae")
        elif line:
            add(line)
    add("Source references", 14, True, "#3757ae")
    for title, url in references(item):
        add(title, 9)
        add(url, 8, False, "#3757ae")

    def footer(canvas, document):
        canvas.setFont("RA", 8)
        canvas.drawString(
            48, 28, "ResearchAI    /    Check interpretations against the original sources."
        )
        canvas.drawRightString(540, 28, str(document.page))

    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()
