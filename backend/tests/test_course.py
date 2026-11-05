from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.content import ContentError, QuizOptionDef, QuizQuestionDef, load_course
from app.routers.course import shuffled_options
from tests.conftest import FIXTURE_CONTENT


def test_modules_ordered_with_lessons(client: TestClient) -> None:
    modules = client.get("/api/modules").json()
    assert [m["id"] for m in modules] == ["m0", "m1"]
    assert [x["id"] for x in modules[0]["lessons"]] == ["m0-first", "m0-second"]
    assert modules[0]["optional"] is True
    assert all(m["status"] == "not_started" for m in modules)


def test_lesson_detail_and_navigation(client: TestClient) -> None:
    lesson = client.get("/api/lessons/m0-second").json()
    assert lesson["markdown"] == "Second body."
    assert lesson["quizId"] is None
    # navigation crosses module boundaries
    assert (lesson["prevLessonId"], lesson["nextLessonId"]) == ("m0-first", "m1-loop")

    first = client.get("/api/lessons/m0-first").json()
    assert (first["quizId"], first["exerciseIds"]) == ("m0-first", ["m0-hello"])


def test_unknown_lesson_404(client: TestClient) -> None:
    assert client.get("/api/lessons/nope").status_code == 404


def test_complete_lesson_rolls_up_status(client: TestClient) -> None:
    assert client.post("/api/lessons/m0-first/complete").status_code == 204
    assert client.post("/api/lessons/m0-first/complete").status_code == 204  # idempotent
    m0 = client.get("/api/modules").json()[0]
    assert m0["status"] == "in_progress"

    client.post("/api/lessons/m0-second/complete")
    assert client.get("/api/modules").json()[0]["status"] == "completed"


def test_quiz_hides_answers(client: TestClient) -> None:
    quiz = client.get("/api/quizzes/m0-first").json()
    assert len(quiz["questions"]) == 2
    assert "correct" not in quiz["questions"][0]
    assert "explanation" not in quiz["questions"][0]


def test_quiz_feedback_and_lesson_in_progress(client: TestClient) -> None:
    wrong = client.post(
        "/api/quizzes/m0-first/answers", json={"questionId": "q1", "selected": ["a"]}
    )
    assert wrong.json() == {
        "correct": False,
        "explanation": "Basic arithmetic.",
        "correctOptionIds": ["b"],
    }
    multi = client.post(
        "/api/quizzes/m0-first/answers", json={"questionId": "q2", "selected": ["b", "a"]}
    )
    assert multi.json()["correct"] is True
    assert client.get("/api/lessons/m0-first").json()["status"] == "in_progress"


@pytest.mark.parametrize(
    "payload",
    [
        {"questionId": "q1", "selected": ["z"]},  # unknown option
        {"questionId": "q1", "selected": ["a", "b"]},  # several options on single choice
    ],
)
def test_quiz_rejects_invalid_answers(client: TestClient, payload: dict[str, object]) -> None:
    assert client.post("/api/quizzes/m0-first/answers", json=payload).status_code == 422


def test_unknown_question_404(client: TestClient) -> None:
    response = client.post(
        "/api/quizzes/m0-first/answers", json={"questionId": "x", "selected": ["a"]}
    )
    assert response.status_code == 404


def test_loader_rejects_bad_quiz(tmp_path: Path) -> None:
    module = tmp_path / "00-bad"
    (module / "lessons").mkdir(parents=True)
    (module / "quizzes").mkdir()
    (module / "module.md").write_text("---\nid: b\norder: 0\ntitle: B\nsummary: s\n---\n")
    (module / "lessons" / "01-l.md").write_text("---\nid: b-l\ntitle: L\nminutes: 5\n---\nx")
    (module / "quizzes" / "01-l.yaml").write_text(
        "questions:\n  - {id: q, type: single, prompt: p, explanation: e,"
        " options: [{id: a, text: A}], correct: [z]}\n"
    )
    with pytest.raises(ContentError, match="correct"):
        load_course(tmp_path)


def test_real_content_dir_loads() -> None:
    """The repo's content/ must always be valid."""
    load_course(FIXTURE_CONTENT.parents[3] / "content")


def _questions(client: TestClient) -> dict[str, dict[str, object]]:
    return {q["id"]: q for q in client.get("/api/quizzes/m0-first").json()["questions"]}


def test_quiz_restores_previous_answers(client: TestClient) -> None:
    assert all(q["lastAnswer"] is None for q in _questions(client).values())

    answer = "/api/quizzes/m0-first/answers"
    client.post(answer, json={"questionId": "q1", "selected": ["a"]})  # wrong
    client.post(answer, json={"questionId": "q1", "selected": ["b"]})  # correct
    client.post(answer, json={"questionId": "q1", "selected": ["a"]})  # wrong again (API only)
    client.post(answer, json={"questionId": "q2", "selected": ["a"]})  # wrong

    questions = _questions(client)
    assert questions["q1"]["lastAnswer"] == {
        "correct": True,  # a correct answer is final
        "explanation": "Basic arithmetic.",
        "correctOptionIds": ["b"],
        "selected": ["b"],
    }
    assert questions["q2"]["lastAnswer"]["correct"] is False  # type: ignore[index]
    assert questions["q2"]["lastAnswer"]["selected"] == ["a"]  # type: ignore[index]


def test_debug_reset_clears_quiz_answers(client: TestClient) -> None:
    client.post("/api/quizzes/m0-first/answers", json={"questionId": "q1", "selected": ["b"]})
    client.post("/api/debug/reset-progress", json={"scope": "lesson", "id": "m0-first"})
    assert _questions(client)["q1"]["lastAnswer"] is None


def _question(question_id: str) -> QuizQuestionDef:
    return QuizQuestionDef(
        id=question_id,
        type="single",
        prompt="?",
        options=[QuizOptionDef(id=x, text=x.upper()) for x in "abcd"],
        correct=["a"],
        explanation="",
    )


def test_options_are_shuffled_per_question_and_stable() -> None:
    questions = [_question(f"q{i}") for i in range(40)]
    orders = [[o.id for o in shuffled_options(1, "quiz", q)] for q in questions]
    assert all(sorted(order) == list("abcd") for order in orders)
    first = [order[0] for order in orders]
    assert set(first) == set("abcd"), "the correct option 'a' must not always come first"
    again = [[o.id for o in shuffled_options(1, "quiz", q)] for q in questions]
    assert again == orders, "the same learner sees the same order on every visit"


def test_quiz_serves_all_options_in_a_stable_order(client: TestClient) -> None:
    first = client.get("/api/quizzes/m0-first").json()
    second = client.get("/api/quizzes/m0-first").json()
    assert first == second
    for question in first["questions"]:
        assert {o["id"] for o in question["options"]} >= {"a", "b"}
