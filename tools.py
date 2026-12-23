import re
from time import perf_counter

from ddgs import DDGS


def web_search(query: str, max_results: int = 3):
    results = _search(query, max_results, ["google", "bing", "brave"])
    if results:
        return results
    # Some engines return no matches for a long question. Try a short keyword query once.
    stop = set(
        "what why with from which where when there their does have that they these those would into about between".split()
    )
    keywords = list(
        dict.fromkeys(
            w
            for w in re.findall(r"[\w+-]{3,}", query)
            if w.lower() not in stop and w.lower() not in {"the", "and", "for", "how", "are"}
        )
    )
    compact = " ".join(keywords[:8])
    if compact and compact != query:
        return _search(compact, max_results, ["duckduckgo", "bing"])
    return []


def _search(query, max_results, backends):
    print("[Search] Looking up sources", flush=True)

    for backend in backends:
        start = perf_counter()

        try:
            print(f"[Search] Trying {backend}...", flush=True)

            results = DDGS(timeout=5).text(
                query,
                max_results=max_results,
                backend=backend,
            )

            if not results:
                continue

            elapsed = perf_counter() - start

            print(f"[Search] Found {len(results)} results")
            print(f"[Search] Completed in {elapsed:.2f} seconds")

            rows = [
                {
                    "title": result["title"],
                    "url": result["href"],
                    "snippet": result["body"],
                }
                for result in results
                if isinstance(result, dict)
                and all(
                    isinstance(result.get(k), str) and result[k].strip()
                    for k in ("title", "href", "body")
                )
            ]
            if rows:
                return rows

        except Exception as error:
            print(f"[Search] {backend} unavailable ({type(error).__name__})")

    print("[Search] All providers failed.")

    return []


if __name__ == "__main__":
    results = web_search("Python programming advantages")

    for i, result in enumerate(results, 1):
        print(f"\n--- RESULT {i} ---")
        print(result["title"])
        print(result["url"])
        print(result["snippet"])
