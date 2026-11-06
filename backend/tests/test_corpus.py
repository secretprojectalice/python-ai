from pathlib import Path

import pytest

from app.content import ContentError, load_corpus, load_course
from tests.conftest import FIXTURE_CONTENT


def test_course_loads_the_corpus() -> None:
    course = load_course(FIXTURE_CONTENT)
    assert course.corpus_dir == FIXTURE_CONTENT / "corpus"
    assert [d.id for d in course.corpus] == ["agent-loop", "tool-design"]
    assert course.corpus[0].title == "The agent loop"
    assert course.corpus[0].tags == ["agents", "loop"]
    assert course.corpus[0].markdown.startswith("An agent calls the model")


def test_corpus_is_optional(tmp_path: Path) -> None:
    course = load_course(tmp_path)
    assert course.corpus_dir is None
    assert course.corpus == []


def _article(title: str = "T", body: str = "Text.") -> str:
    return f"---\ntitle: {title}\n---\n{body}\n"


@pytest.mark.parametrize(
    ("name", "text", "error"),
    [
        ("Bad_Name.md", _article(), "lowercase-with-dashes"),
        ("no-title.md", "---\ntags: [x]\n---\nText.\n", "title"),
        ("empty.md", _article(body=""), "empty article"),
        ("no-frontmatter.md", "Just text.\n", "missing frontmatter"),
    ],
)
def test_invalid_articles_are_rejected(tmp_path: Path, name: str, text: str, error: str) -> None:
    (tmp_path / name).write_text(text)
    with pytest.raises(ContentError, match=error):
        load_corpus(tmp_path)


def test_empty_corpus_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ContentError, match="no articles"):
        load_corpus(tmp_path)
