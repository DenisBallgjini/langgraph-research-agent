from ddgs import DDGS
from time import perf_counter


def web_search(query: str, max_results: int = 3):
    print(f"\n[Search] Searching for: {query}", flush=True)

    backends = ["google", "bing", "brave"]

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

            return [
                {
                    "title": result["title"],
                    "url": result["href"],
                    "snippet": result["body"],
                }
                for result in results
            ]

        except Exception as error:
            print(f"[Search] {backend} failed: {error}")

    print("[Search] All providers failed.")

    return []


if __name__ == "__main__":
    results = web_search("Python programming advantages")

    for i, result in enumerate(results, 1):
        print(f"\n--- RESULT {i} ---")
        print(result["title"])
        print(result["url"])
        print(result["snippet"])