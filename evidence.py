"""Bounded public HTTPS reading, passage ranking and citation checks."""

import http.client
import ipaddress
import re
import socket
import ssl
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit, urlunsplit

import certifi
from lxml import etree, html

from documents import date_label, pdf_pages

LIMIT = 1_500_000
STOP = set("the what which how why does that with from into and are for this their between".split())


def clean(value):
    return " ".join(value.split())


def terms(text):
    return set(re.findall(r"\w{3,}", text.casefold())) - STOP


def public_ip(host):
    for record in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM):
        address = ipaddress.ip_address(record[4][0])
        if address.is_global and not address.is_multicast and not address.is_reserved:
            return str(address)
    raise ValueError("No public address")


def read_page(url, redirects=1):
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.port not in (443, None)
        or "%" in parsed.hostname
    ):
        return b""
    # Pin the checked IP for the socket. TLS still verifies the original hostname.
    host = parsed.hostname.encode("idna").decode()
    address = public_ip(host)
    context = ssl.create_default_context()
    context.load_verify_locations(certifi.where())
    conn = http.client.HTTPSConnection(host, timeout=3, context=context)
    conn._create_connection = lambda _, timeout, source_address: socket.create_connection(
        (address, 443), timeout, source_address
    )
    try:
        conn.request(
            "GET",
            urlunsplit(("", "", parsed.path or "/", parsed.query, "")),
            headers={"User-Agent": "ResearchAI/1.0", "Accept": "text/html, application/pdf"},
        )
        response = conn.getresponse()
        if redirects and response.status in (301, 302, 303, 307, 308):
            target = urljoin(url, response.getheader("Location") or "")
            if target != url and urlsplit(target).hostname == parsed.hostname:
                conn.close()
                return read_page(target, redirects - 1)
            return b""
        if response.status != 200 or response.headers.get_content_type() not in (
            "text/html",
            "application/pdf",
        ):
            return b""
        if response.length is not None and response.length > LIMIT:
            return b""
        deadline = time.monotonic() + 4
        data = bytearray()
        while len(data) <= LIMIT and time.monotonic() < deadline:
            block = response.read1(65536)
            if not block:
                return bytes(data)
            data.extend(block)
        return b""
    finally:
        conn.close()


def extract(body, question):
    return inspect_body(body, question).get("snippet", "")


def inspect_body(body, question):
    if not body:
        return {}
    if body.startswith(b"%PDF-"):
        options = []
        for page, text in pdf_pages(body).get("pages", []):
            for start in range(0, len(text), 500):
                part = text[start : start + 600]
                score = len(terms(part) & terms(question))
                if score and len(part) >= 50:
                    options.append((score, page, part))
        if not options:
            return {}
        _, page, part = max(options, key=lambda item: item[0])
        return dict(snippet=part, origin="PDF excerpt", page=page, published="")

    root = html.fromstring(body, parser=html.HTMLParser(no_network=True))
    dates = root.xpath(
        '//meta[@property="article:published_time" or @name="citation_publication_date" or @itemprop="datePublished"]/@content | //time[@itemprop="datePublished"]/@datetime'
    )
    published = next((date_label(d) for d in dates if date_label(d)), "")
    for node in root.xpath("//nav|//footer|//header|//aside|//script|//style|//form|//noscript"):
        node.drop_tree()
    keywords = terms(question)
    blocks = root.xpath("//article//p | //main//p") or root.xpath("//p")
    candidates = {}
    definitions = set()
    for block in blocks:
        text = clean(block.text_content())
        heading = ""
        parent = block.getparent()
        if parent is not None and parent.tag == "dd":
            label = parent.getprevious()
            if label is not None and label.tag == "dt":
                heading = clean(label.text_content())[:90]
                text = heading + " " + text
        if len(text) < 60:
            continue
        for start in range(0, len(text), 500):
            part = text[start : start + 600]
            score = terms(part) & keywords
            if score and len(part) >= 60:
                candidates[part] = score
                if start == 0 and terms(heading) & keywords:
                    definitions.add(part)
    frequency = Counter(word for matched in candidates.values() for word in matched)
    passage = max(
        candidates,
        key=lambda part: (
            part in definitions,
            sum(1 / frequency[t] for t in sorted(candidates[part])),
        ),
        default="",
    )

    return dict(snippet=passage, origin="Page excerpt", published=published) if passage else {}


def provenance(row):
    host = (urlsplit(row["url"]).hostname or "").lower().removeprefix("www.")
    affiliation = (
        "Government domain"
        if host.endswith((".gov", ".gov.uk", ".gov.au"))
        else ("Academic domain" if host.endswith((".edu", ".ac.uk", ".edu.au")) else "Other domain")
    )
    return dict(host=host, affiliation=affiliation)


def enrich(question, sources):
    def read(source):
        if "origin" in source:
            return source
        try:
            details = inspect_body(read_page(source["url"]), question)
        except (
            OSError,
            ValueError,
            http.client.HTTPException,
            etree.LxmlError,
            OverflowError,
            LookupError,
        ):
            details = {}
        if not details:
            details = dict(
                origin="Search snippet", snippet=clean(source["snippet"])[:400], published=""
            )
        return dict(source, **details)

    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(read, sources))
    keywords = terms(question)

    def score(row):
        return (
            len(keywords & terms(row["snippet"])),
            row["origin"] != "Search snippet",
            bool(row.get("published")),
        )

    # Prefer different publishers before filling remaining slots from the same site.
    first, rest, domains = [], [], set()
    for row in sorted(rows, key=score, reverse=True):
        try:
            row = {**row, **provenance(row)}
            host = row["host"]
        except ValueError:
            continue
        (rest if host in domains else first).append(row)
        domains.add(host)
    return first + rest


def packet(sources):
    return [
        {
            "id": i,
            "title": clean(s["title"])[:120],
            "origin": s.get("origin", "Search snippet"),
            "passage": clean(s["snippet"])[:600],
            "published": s.get("published", ""),
            "publisher": s.get("host", ""),
            "page": s.get("page"),
        }
        for i, s in enumerate(sources[:10], 1)
    ]


def supported(rows, evidence):
    """Only attach a reference after matching a quotation in the cited passage."""
    findings = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        idx, claim, quote = (row.get(k) for k in ("source", "claim", "quote"))
        if type(idx) != int or not 1 <= idx <= len(evidence):
            continue
        if not isinstance(claim, str) or not isinstance(quote, str):
            continue
        claim, quote = clean(claim), clean(quote)
        if not claim or len(claim) > 450 or not 24 <= len(quote) <= 240 or claim.casefold() in seen:
            continue
        if quote not in evidence[idx - 1]["passage"] or re.search(r"\[\d+\]", claim + quote):
            continue

        def numbers(text):
            return set(re.findall(r"[-+]?\d+(?:[.,]\d+)*%?", text))

        if not numbers(claim) <= numbers(quote) or not terms(claim) & terms(quote):
            continue
        seen.add(claim.casefold())
        findings.append((claim, idx, quote))
    return findings
