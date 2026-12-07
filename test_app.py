import json
from app import app


def test_homepage():
    with app.test_client() as client:
        response = client.get("/")

        assert response.status_code == 200
        assert b"ResearchAI" in response.data


def test_empty_question():
    with app.test_client() as client:
        response = client.post(
            "/research",
            json={"question": ""}
        )

        assert response.status_code == 400


def test_missing_question():
    with app.test_client() as client:
        response = client.post(
            "/research",
            json={}
        )

        assert response.status_code == 400


def test_invalid_question_type():
    with app.test_client() as client:
        response = client.post(
            "/research",
            json={"question": 123}
        )

        assert response.status_code == 400


def test_question_too_long():
    with app.test_client() as client:
        response = client.post(
            "/research",
            json={"question": "a" * 1001}
        )

        assert response.status_code == 400


def test_research_stream(monkeypatch):
    def mock_stream(*args, **kwargs):
        yield {
            "planner": {
                "plan": ["Example research query"]
            }
        }

        yield {
            "researcher": {
                "sources": [
                    {
                        "title": "Example source",
                        "url": "https://example.com",
                        "snippet": "Example evidence",
                    }
                ],
                "iterations": 1,
            }
        }

        yield {
            "evaluator": {
                "sufficient": True,
                "feedback": "",
            }
        }

        yield {
            "report_generator": {
                "report": "Example research report [1]"
            }
        }

    monkeypatch.setattr("app.graph.stream", mock_stream)

    with app.test_client() as client:
        response = client.post(
            "/research",
            json={"question": "Example question"}
        )

        assert response.status_code == 200

        events = [
            json.loads(line)
            for line in response.data.decode().splitlines()
        ]

        result = events[-1]

        assert result["type"] == "result"
        assert result["iterations"] == 1
        assert result["sufficient"] is True
        assert len(result["sources"]) == 1
        assert result["report"] == "Example research report [1]"