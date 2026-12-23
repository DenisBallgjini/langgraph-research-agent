# ResearchAI v1.0

Ask a question, follow the search and inspect the passage behind each finding. ResearchAI uses LangGraph to coordinate web research and Ollama to plan, write and review reports on your computer.

[Watch the 26-second demo](docs/demo.mp4) · [Evaluation results](docs/evaluation.md) · [Release notes](docs/RELEASE.md)

![ResearchAI question editor and research depth controls](screenshots/dashboard.png)

## Run locally

Use Python 3.12 and [Ollama](https://ollama.com/download). Start the Ollama desktop app before launching the server. Internet access is required for web search.

```bash
git clone https://github.com/DenisBallgjini/langgraph-research-agent.git
cd langgraph-research-agent
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
ollama pull qwen3:4b
python app.py
```

Open [the dashboard](http://127.0.0.1:5001). If another app uses that port, run `RESEARCH_PORT=5031 python app.py` and open [port 5031](http://127.0.0.1:5031). The command-line alternative is `python agent.py`.

Qwen3 4B is the default. To use Llama instead, install it with `ollama pull llama3.2:3b` and select it in the dashboard or run `RESEARCH_MODEL=llama3.2:3b python app.py`. The selector lists configured models, including ones you may need to download.

## Try a research session

1. Select **Quick** and ask “How do solar and lunar eclipses differ in the positions of Earth and the Moon?”
2. Select a numbered reference beneath a finding. Compare its quotation with the passage and open the original page. Check whether the excerpt actually supports the interpretation.
3. Download a PDF or Markdown report. Choose **Ask a follow-up** to search again using the previous question as context. Generated answers never become evidence for the next search.
4. Use the sidebar to search saved reports. Deleting a report removes its local history entry. Follow-ups keep their copy of the previous question.

![Report with cited passages and expandable references](screenshots/research-report.png)

| Depth | Search rounds | Queries per round | Results per query | Web job budget |
| --- | ---: | ---: | ---: | ---: |
| Quick | 1 | 1 | 5 | 3 minutes |
| Standard | 1–2 | up to 3 | 3 | 6 minutes |
| Deep | 2–3 | up to 3 | 4 | 10 minutes |

Quick searches the question directly. Standard can refine its plan when coverage is weak. Deep requests a second perspective even if the first round appears sufficient. Time limits and cancellation are cooperative. A search, page fetch or inference already in progress can finish before the stop takes effect. Cancelled jobs are excluded from history.

## How a report is built

```mermaid
flowchart TD
    Q[Question and optional previous topic] --> P[Plan queries]
    P --> S[Search and deduplicate]
    S --> E[Extract HTML or PDF passages]
    E --> A[Evaluate coverage]
    A -->|More evidence needed and budget left| R[Revise queries]
    R --> S
    A -->|Ready or round limit reached| W[Draft claims with quotes]
    W --> V[Check IDs, quotations and numbers]
    V --> J[Model review for claim support and disagreement]
    J --> H[Report and local history]
    H --> X[PDF and Markdown exports]
```

- **Search.** DDGS tries multiple providers. A shortened query can recover empty searches. The planner retains the original topic and checks new queries for overlapping subject terms.
- **Evidence.** Public HTTPS retrieval accepts HTML or PDF up to 1.5 MB and follows one same-host redirect. HTML ranking uses question terms and definition labels. A separate process reads up to 20 PDF pages. Scanned documents require OCR and are unsupported. If extraction fails, the reference is labeled as a search snippet.
- **Source assessment.** The app displays host, domain category, available publication metadata and evidence type. It favors different hosts and uses up to ten passages. Domain labels are heuristics. Neither two hosts nor a government or academic suffix prove independent confirmation.
- **Review.** Each finding needs a valid reference, a matching quotation, shared terms and matching numbers. A second call to the same local model evaluates support and flags possible disagreement. Unsupported findings are withheld. Limited coverage or a matching quote can still accompany an incomplete answer.

![Source details and links](screenshots/sources.png)

## Evaluation

In a fixed test with eight supported claims and eight deliberately altered claims, Qwen3 4B classified 13/16 correctly and Llama 3.2 3B classified 11/16 correctly. Each rejected three valid claims. This measures a single review step on short synthetic examples. It does not measure overall research accuracy.

Three live first attempts produced one useful answer, one partial answer and one empty search. The empty search worked on retry. [See the underlying data and reproduction commands](docs/evaluation.md).

## Testing

The 67-test offline suite uses mocked search and inference, generated PDFs, temporary history databases and the real LangGraph workflow. The JavaScript check requires Node.js.

```bash
python -m pip check
python -m pytest -q
node --check static/script.js
```

The test workflow is designed for pushes and pull requests. Live web and model evaluations run separately.

## Privacy and limitations

Run one Flask process on localhost for one trusted user. Inference defaults to local Ollama. Queries, including follow-up context, go to external search providers and page requests reach third-party sites. Keep private information out of research questions.

The app stores unencrypted reports and a signing key in the ignored `instance/` directory. Set `RESEARCH_HOME` to choose another folder. A signed browser cookie selects the history and expires after 90 days of inactivity. Clearing the cookie, changing host or losing the key can disconnect saved reports without deleting them. There is no account system or multi-user hosting support.

Search availability and local model speed vary. A model can miss conflicts, reject valid evidence or accept a misleading interpretation. Verify important claims using the original publication. Markdown preserves Unicode better than the bundled PDF font for some scripts.

## Project guide

| File | Responsibility |
| --- | --- |
| `agent.py`, `planning.py` | Graph, query planning, coverage and routing |
| `tools.py`, `evidence.py`, `documents.py` | Search, page extraction and evidence checks |
| `models.py`, `reporting.py`, `review.py` | Local inference, writing and claim review |
| `app.py`, `jobs.py`, `archive.py` | Streaming, cancellation, SQLite history and downloads |
| `templates/`, `static/` | Responsive dashboard |
| `benchmarks/` | Live and fixed evaluations with recorded results |

## Author

**[Denis Ballgjini](https://github.com/DenisBallgjini)** · Computer Engineering Student
