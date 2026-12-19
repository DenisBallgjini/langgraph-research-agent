"""Bounded public HTTPS reading, passage ranking and citation checks."""

import ssl
import certifi
import http.client
import ipaddress
import re
import socket
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit, urlunsplit

from lxml import etree, html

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
            headers={"User-Agent": "ResearchAI/1.0", "Accept": "text/html"},
        )
        response = conn.getresponse()
        if redirects and response.status in (301, 302, 303, 307, 308):
            target = urljoin(url, response.getheader("Location") or "")
            if target != url and urlsplit(target).hostname == parsed.hostname:
                conn.close()
                return read_page(target, redirects - 1)
            return b""
        if response.status != 200 or response.headers.get_content_type() != "text/html":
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
    if not body:
        return ""
    root = html.fromstring(body, parser=html.HTMLParser(no_network=True))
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
    return max(
        candidates,
        key=lambda part: (
            part in definitions,
            sum(1 / frequency[t] for t in sorted(candidates[part])),
        ),
        default="",
    )


def enrich(question, sources):
    def read(source):
        if "origin" in source:
            return source
        try:
            passage = extract(read_page(source["url"]), question)
        except (OSError, ValueError, http.client.HTTPException, etree.LxmlError, OverflowError):
            passage = ""
        return dict(
            source,
            origin="Page excerpt" if passage else "Search snippet",
            snippet=passage or clean(source["snippet"])[:400],
        )

    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(read, sources))
    keywords = terms(question)

    def score(row):
        return (len(keywords & terms(row["snippet"])), row["origin"] == "Page excerpt")

    # Prefer different publishers before filling remaining slots from the same site.
    first, rest, domains = [], [], set()
    for row in sorted(rows, key=score, reverse=True):
        try:
            host = urlsplit(row["url"]).hostname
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
