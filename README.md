
# ResearchAI — Autonomous Research Agent

An autonomous AI-powered research agent built with LangGraph, Ollama and Flask. ResearchAI transforms natural language questions into structured research reports through adaptive web research, evidence evaluation and iterative reasoning.

The application runs inference locally using Llama 3.2 3B, without requiring paid LLM APIs.

![Python](https://img.shields.io/badge/Python-3.12-blue)
![LangGraph](https://img.shields.io/badge/Framework-LangGraph-purple)
![Ollama](https://img.shields.io/badge/LLM-Ollama-black)
![Flask](https://img.shields.io/badge/Backend-Flask-green)
![Tests](https://img.shields.io/badge/Tests-36%20passed-brightgreen)

## Dashboard

![ResearchAI Dashboard](screenshots/dashboard.png)

## Key Features

- Autonomous multi-step research planning
- Adaptive research based on evidence evaluation
- Conditional routing with LangGraph
- Multi-provider web search with automatic fallback
- Source deduplication and accumulation
- Structured research report generation
- Source ID and quote matching
- Local LLM inference through Ollama
- Real-time agent activity streaming
- Execution time and research performance metrics
- Clickable source references and evidence snippets
- Downloadable Markdown research reports
- Automated unit and integration testing

## Agent Architecture

ResearchAI uses a stateful LangGraph workflow rather than a single LLM prompt.

```mermaid
flowchart TD
    A([User Question]) --> B[Planner]
    B --> C[Web Researcher]
    C --> D[Evidence Evaluator]
    D --> E{Conditional Router}
    E -->|Insufficient evidence| F[Replanner]
    F --> C
    E -->|Sufficient evidence or limit reached| G[Report Generator]
    G --> H[Evidence Checks]
    H --> I([Final Research Report])
```

### Workflow

1. **Planner:** Decomposes the research question into targeted search queries using structured LLM output.

2. **Researcher:** Retrieves web search results through DDGS, with automatic fallback between Google, Bing and Brave.

3. **Evaluator:** Assesses whether the collected evidence is sufficient to answer the research question.

4. **Conditional Router:** Determines whether the agent should perform additional research or generate the final report.

5. **Replanner:** Generates alternative search queries based on missing information identified by the evaluator.

6. **Report Generator:** Produces a structured Markdown report using the collected evidence.

7. **Citation Validator:** Checks the source number, verbatim quote, shared terms and numeric consistency before displaying a finding.

A maximum of two research rounds prevents uncontrolled execution loops.

## Real-Time Agent Activity

The Flask backend streams newline-delimited JSON (NDJSON) events to the browser as LangGraph nodes complete execution.

This allows users to monitor the research process without waiting for the entire workflow to finish.

![Agent Activity](screenshots/agent-activity.png)

## Research Reports

Generated reports include:

- Executive summary
- Key findings
- Limitations and uncertainties
- Numbered citations with supporting quotes for accepted findings

![Research Report](screenshots/research-report.png)

Reports can be downloaded as Markdown files with their corresponding source references.

## Source References

The researcher fetches public HTTPS HTML pages (up to 1.5 MB, one same-host redirect) and ranks paragraphs by question terms. It prioritizes distinct hosts and shares up to ten passages with the evaluator and writer. The dashboard and Markdown export distinguish page excerpts from search snippets. Page requests go directly from your machine to the source sites.

Duplicate URLs are removed, while previously collected sources are preserved across research iterations.

![Source References](screenshots/sources.png)

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Core application development |
| LangGraph | Stateful agent orchestration |
| LangChain | LLM integration |
| Ollama | Local model inference |
| Llama 3.2 3B | Planning, evaluation and report generation |
| Pydantic | Structured output validation |
| DDGS | Multi-provider web search |
| Flask | Web server and streaming API |
| JavaScript | Frontend logic and event processing |
| HTML/CSS | Responsive research dashboard |
| pytest | Automated testing |

## Installation

### Prerequisites

- Python 3.12
- Ollama installed locally
- Internet connection for web research

### 1. Clone the repository

```bash
git clone https://github.com/DenisBallgjini/langgraph-research-agent.git
cd langgraph-research-agent
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows:

```powershell
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Download the local language model

```bash
ollama pull llama3.2:3b
```

Ensure Ollama is running before starting the application.

### 5. Launch ResearchAI

```bash
python app.py
```

Open the dashboard at:

http://127.0.0.1:5001

The Flask development server is intended for local use.

## Command-Line Interface

ResearchAI can also be executed without the web interface:

```bash
python agent.py
```

The terminal displays research activity, generated reports, source references and execution metrics.

## Earlier performance benchmark (snippet-only version)

The application was developed and tested on a MacBook Air with 8 GB of RAM using local LLM inference.

| Benchmark | Result |
|---|---:|
| Python vs Java research | 37.2 seconds |
| Sources collected | 8 |
| Research rounds | 1 |
| AI in healthcare research | 36.63 seconds |
| Renewable energy research | 16 unique sources |
| Maximum research rounds | 2 |
| Paid LLM API costs | None |

These are observed results from individual development runs, not controlled performance averages.

Execution time varies depending on model inference speed, search provider availability and research complexity.

## Automated Testing

The project includes 36 automated tests covering agent logic and Flask integration.

```bash
python -m pytest -q
```

Observed development result:

```text
36 passed
```

Test coverage includes:

- Valid and invalid citation IDs
- Conditional routing
- Research iteration limits
- Source deduplication
- Source preservation across iterations
- Empty search results
- Homepage availability
- API input validation
- Streamed research responses

Tests use mocked search results and agent responses where appropriate to remain independent of live external services.

## Project Structure

```text
langgraph-research-agent/
├── agent.py
├── tools.py
├── app.py
├── test_agent.py
├── test_app.py
├── requirements.txt
├── .gitignore
├── README.md
├── static/
│   ├── script.js
│   └── style.css
├── templates/
│   └── index.html
└── screenshots/
    ├── dashboard.png
    ├── agent-activity.png
    ├── research-report.png
    └── sources.png
```

## Engineering Decisions

### Local-first inference

The application uses a lightweight 3B parameter model to demonstrate autonomous AI workflows on consumer hardware without paid LLM APIs.

### Bounded research execution

Conditional routing allows the agent to adapt its research strategy, while a fixed iteration limit prevents infinite loops.

### Structured LLM outputs

Pydantic validates research plans and evidence evaluations. Fallback strategies handle invalid model-generated structures.

### Streaming communication

NDJSON streaming provides real execution updates between the Python backend and browser interface.

### Safe frontend rendering

Generated report text and source content are rendered using DOM text operations instead of injecting unrestricted AI-generated HTML.

## Known Limitations

ResearchAI is an experimental AI engineering portfolio project, not a production-grade research system.

- Blocked, oversized, non-HTML or script-rendered pages may yield only a search snippet.
- Search provider availability and result quality may vary.
- The local 3B model may generate incomplete or repetitive research plans.
- Evidence sufficiency is an LLM assessment, not an independent factual verification.
- Matching quotes can still be misleading or contradict the proposed interpretation.
- The writer withholds unmatched findings. It may decline a question even when evidence exists.
- Source credibility and factual accuracy are not independently verified.
- Report generation uses a limited subset of collected sources to manage context size.
- Dependencies are not pinned to exact versions.
- The application is designed for local development rather than public production deployment.

## Potential Future Improvements

- PDF and multi-passage support
- Semantic citation verification
- Source credibility scoring
- Parallel research execution
- Persistent research history
- Support for larger language models
- Production deployment configuration

## Author

**Denis Ballgjini**

Computer Engineering Student | AI Engineering Portfolio, Focused on AI Engineering, LLM Applications and
Intelligent Agent Systems.

[GitHub Profile](https://github.com/DenisBallgjini)

---

Built as a hands-on project exploring autonomous AI agents, stateful workflow orchestration, local LLM integration and full-stack AI application development.
