# ResearchAI v1.0 evaluation

## Claim support

The [fixed cases](../benchmarks/review.py) pair each of eight synthetic quotations with a faithful statement and a deliberately altered statement. Both models used the same ordering, schema and temperature. Each model saw both claims together. A rejection includes a missing or invalid decision, so an unavailable decision is conservative but still costs recall.

| Model | Supported claims accepted | Altered claims rejected | Correct decisions | Median per pair |
| --- | ---: | ---: | ---: | ---: |
| [Qwen3 4B](../benchmarks/qwen3.json) | 5/8 | 8/8 | 13/16 | 2.97 s |
| [Llama 3.2 3B](../benchmarks/llama3.2.json) | 5/8 | 6/8 | 11/16 | 1.78 s |

Qwen rejected all altered claims in this run. It also rejected valid statements about waiting time, correlation and weekend closing hours. Llama accepted the wrong closing time and a claim that generalized a benchmark result to every workload. The default favors fewer false acceptances on this small sample. The paired examples are related and developer-authored. A model reviewing its own writing may repeat its original mistake.

## Live web search

One Quick run per question with Qwen3 4B. The [first attempts](../benchmarks/live.json) record the source URLs and proposed answers that survived review. “Hosts” counts distinct hostnames in the selected results, including uncited pages. Exact quotation matching is enforced by construction and does not measure factual accuracy.

| Topic | Time | Hosts | Matching quotes / accepted findings | Manual assessment |
| --- | ---: | ---: | ---: | --- |
| Python enumerate | 59.83 s | 3 | 3/3 | Answer described iteration and the optional starting count. |
| SQLite writes | 65.36 s | 3 | 1/1 | Partial. The report repeated the single-writer constraint without explaining why. |
| Solar and lunar eclipses | 5.90 s | 0 | No findings | No search results. The app declined to answer. |

A [separate eclipse rerun](../benchmarks/retry.json) after adding a keyword fallback returned four matching findings from a list of four hosts in 68.47 seconds. The normal provider retry succeeded before the new keyword fallback was needed. Search availability varies. The recorded browser walkthrough also uses the eclipse question and compresses the wait.

## Additional Standard-mode check

A wind-energy question exposed generated searches that repeated planner instructions. The planner now preserves the original question and rejects off-topic alternatives using keyword overlap. In the follow-up run, two rounds collected nine sources in about 210 seconds while sharing the local model with another run. No finding passed review. In this case the dashboard can now offer short, directly retrieved excerpts for manual review. These do not count as accepted claims.

## Reproduction

Run in the project root after following the README and installing each model with Ollama. Use a new file for every run. Model revisions, machine load, provider results and page content may change outcomes.

```bash
ollama pull qwen3:4b
ollama pull llama3.2:3b
python -m benchmarks.review qwen3:4b /tmp/research-qwen.json
python -m benchmarks.review llama3.2:3b /tmp/research-llama.json
python -m benchmarks.live /tmp/research-live.json
```

The live command sends public questions to search providers. It exercises the graph directly. Web request deadlines apply to dashboard jobs. No personal history database is required for these benchmarks.
