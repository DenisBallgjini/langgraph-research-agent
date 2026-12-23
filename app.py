"""Local ResearchAI dashboard. One Flask process, local storage, no public hosting."""

import json
import os
import secrets
import uuid
from datetime import timedelta
from pathlib import Path
from time import perf_counter

from flask import (
    Flask,
    Response,
    abort,
    render_template,
    request,
    session,
    stream_with_context,
)

import archive
import jobs
from agent import graph
from models import DEFAULT, MODELS
from planning import DEPTHS

app = Flask(__name__)
root = Path(os.environ.get("RESEARCH_HOME", app.instance_path))
root.mkdir(mode=0o700, parents=True, exist_ok=True)
key = root / "session.key"
if not key.exists():
    try:
        with key.open("x") as f:
            f.write(secrets.token_hex(32))
        key.chmod(0o600)
    except FileExistsError:
        pass
app.config.update(
    SECRET_KEY=key.read_text().strip(),
    DATABASE=root / "reports.sqlite3",
    MAX_CONTENT_LENGTH=16384,
    SESSION_COOKIE_NAME="researchai",
    SESSION_COOKIE_SAMESITE="Strict",
    TRUSTED_HOSTS=["127.0.0.1", "localhost", "[::1]"],
    PERMANENT_SESSION_LIFETIME=timedelta(days=90),
)


@app.before_request
def identify():
    if request.method in ("POST", "DELETE") and request.headers.get("Origin") not in (
        None,
        request.host_url.rstrip("/"),
    ):
        abort(403)
    if "owner" not in session:
        session["owner"] = secrets.token_hex(24)
        session.permanent = True


@app.after_request
def secure(response):
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        }
    )
    return response


def scope():
    return app.config["DATABASE"], session["owner"]


@app.get("/")
def index():
    return render_template("index.html", models=MODELS, default=DEFAULT)


@app.get("/history")
def history():
    return {"reports": archive.history(*scope())}


@app.route("/history/<item>", methods=["GET", "DELETE"])
def report(item):
    data = archive.get(*scope(), item)
    if data is None:
        abort(404)
    if request.method == "DELETE":
        archive.remove(*scope(), item)
        return "", 204
    fmt = request.args.get("format")
    if fmt in ("pdf", "md"):
        content = archive.pdf(data) if fmt == "pdf" else archive.markdown(data)
        return Response(
            content,
            mimetype="application/pdf" if fmt == "pdf" else "text/markdown",
            headers={"Content-Disposition": f'attachment; filename="ResearchAI-{item[:8]}.{fmt}"'},
        )
    return data


@app.post("/cancel/<key>")
def cancel(key):
    return {"cancelled": jobs.cancel(session["owner"], key)}


def event(kind, **values):
    return json.dumps(dict(type=kind, **values)) + "\n"


@app.post("/research")
def research():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return {"error": "Expected a question."}, 400
    question = data.get("question")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 1000:
        return {"error": "Enter a question of 1–1,000 characters."}, 400
    question = question.strip()
    depth = data.get("depth", "standard")
    model = data.get("model", DEFAULT)
    if not isinstance(depth, str) or depth not in DEPTHS or model not in MODELS:
        return {"error": "Unknown research depth or model."}, 400
    context = ""
    parent = data.get("parent")
    if parent is not None:
        if not isinstance(parent, str):
            abort(400)
        previous = archive.get(*scope(), parent)
        if not previous:
            abort(404)
        context = previous["question"][:450]
    prompt = question if not context else f"{question} (Previous topic: {context})"
    db, owner = scope()
    key = uuid.uuid4().hex
    start = perf_counter()

    def generate():
        control = jobs.start(owner, key, DEPTHS[depth][3])
        if control is None:
            yield event(
                "error", message="Research is already running. Wait for the active job to finish."
            )
            return
        state = dict(
            question=prompt,
            depth=depth,
            model=model,
            iterations=0,
            plan=[],
            sources=[],
            sufficient=False,
            feedback="",
            report="",
            control=control,
        )
        try:
            yield event("activity", id=key, message="Research started", elapsed=0)
            for update in graph.stream(state, stream_mode="updates"):
                control.check()
                for node, result in update.items():
                    state.update(result or {})
                    messages = {
                        "planner": "Search plan prepared",
                        "researcher": f"Round {state['iterations']} · {len(state['sources'])} unique sources",
                        "evaluator": "Evidence reviewed",
                        "replanner": "Refining the search",
                        "report_generator": "Checked quotations and numbers",
                        "review": "Reviewed claim support",
                    }
                    if node in messages:
                        yield event(
                            "activity",
                            id=key,
                            message=messages[node],
                            elapsed=round(perf_counter() - start, 1),
                        )
            control.check()
            item = dict(
                id=key,
                question=question,
                context=context,
                parent=parent,
                depth=depth,
                model=model,
                report=state["report"],
                sources=state["sources"][:10],
                iterations=state["iterations"],
                sufficient=state["sufficient"],
                feedback=state["feedback"],
                elapsed=round(perf_counter() - start, 2),
                conflict=state.get("conflict", False),
                findings=state.get("findings", []),
                removed=state.get("removed", 0),
            )
            archive.save(db, owner, item)
            yield event("result", **item)
        except jobs.Stopped as exc:
            yield event("error", message=str(exc))
        except Exception:
            app.logger.exception("Research failed")
            yield event(
                "error",
                message="Research could not finish. Check Ollama, the installed model and network connection.",
            )
        finally:
            jobs.finish(owner, control)

    return Response(
        stream_with_context(generate()),
        mimetype="application/x-ndjson",
        headers={"X-Accel-Buffering": "no"},
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", debug=False, port=int(os.getenv("RESEARCH_PORT", "5001")))
