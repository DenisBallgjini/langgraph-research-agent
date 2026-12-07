import json
from time import perf_counter

from flask import (
    Flask,
    render_template,
    request,
    Response,
    stream_with_context,
    jsonify,
)

from agent import graph

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/research", methods=["POST"])
def research():
    data = request.get_json(silent=True) or {}
    question = data.get("question", "")

    if not isinstance(question, str) or not question.strip():
        return jsonify({"error": "Please enter a research question."}), 400

    question = question.strip()

    if len(question) > 1000:
        return jsonify({"error": "Research question is too long."}), 400

    def generate():
        start = perf_counter()

        state = {
            "question": question,
            "plan": [],
            "sources": [],
            "iterations": 0,
            "sufficient": False,
            "feedback": "",
            "report": "",
        }

        def event(data):
            return json.dumps(data) + "\n"

        try:
            yield event({
                "type": "activity",
                "message": "Research investigation started.",
            })

            for update in graph.stream(
                state,
                stream_mode="updates"
            ):
                for node, result in update.items():
                    if result:
                        state.update(result)

                    messages = {
                        "planner": "Research plan generated.",
                        "researcher": (
                            f"Research round {state['iterations']} "
                            f"completed. {len(state['sources'])} "
                            "unique sources collected."
                        ),
                        "evaluator": (
                            "Evidence evaluated: "
                            + (
                                "sufficient"
                                if state["sufficient"]
                                else "additional evidence needed"
                            )
                        ),
                        "replanner": "Alternative research queries generated.",
                        "report_generator": "Final research report generated.",
                    }

                    if node in messages:
                        yield event({
                            "type": "activity",
                            "message": messages[node],
                            "elapsed": round(
                                perf_counter() - start, 2
                            ),
                        })

            yield event({
                "type": "result",
                "question": question,
                "report": state["report"],
                "sources": state["sources"],
                "iterations": state["iterations"],
                "sufficient": state["sufficient"],
                "feedback": state["feedback"],
                "elapsed": round(perf_counter() - start, 2),
            })

        except Exception:
            app.logger.exception("Research failed")

            yield event({
                "type": "error",
                "message": (
                    "Research failed. Check that Ollama "
                    "is running and try again."
                ),
            })

    return Response(
        stream_with_context(generate()),
        mimetype="application/x-ndjson",
        headers={"Cache-Control": "no-cache"},
    )


if __name__ == "__main__":
    app.run(debug=True, port=5001)