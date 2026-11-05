import json
from collections.abc import Callable

import pytest
from conftest import Replay
from extract import INSTRUCTIONS, SCHEMA, ExtractionError, Paper, extract_paper

ReplayFactory = Callable[..., Replay]
TEXT = "In 'ReAct' (2022), Shunyu Yao and colleagues interleave reasoning and acting."
FIXED_FORMAT = {"format": {"type": "json_schema", "schema": SCHEMA}}


def extract(r: Replay, **kwargs: object) -> Paper:
    return extract_paper(r.client, TEXT, model="claude-haiku-5-5", **kwargs)  # type: ignore[arg-type]


def test_sends_the_schema_and_the_text(replay: ReplayFactory) -> None:
    r = replay("react")
    extract(r)
    sent = r.requests[0]
    assert sent["output_config"] == FIXED_FORMAT, "use output_config with a json_schema format"
    assert sent["max_tokens"] == 1000
    assert sent["messages"] == [{"role": "user", "content": f"{INSTRUCTIONS}\n\n{TEXT}"}]


def test_returns_a_validated_paper(replay: ReplayFactory) -> None:
    paper = extract(replay("react"))
    assert isinstance(paper, Paper)
    assert paper.title.startswith("ReAct")
    assert paper.authors == ["Shunyu Yao"]
    assert paper.year == 2022


def test_skips_a_thinking_block_before_the_json(replay: ReplayFactory) -> None:
    paper = extract(replay("react_after_thinking"))  # content[0] is a thinking block here
    assert paper.year == 2022


def test_invalid_value_is_sent_back_and_retried(replay: ReplayFactory) -> None:
    r = replay("react_bad_year", "react")
    paper = extract(r)
    assert paper.year == 2022
    assert len(r.requests) == 2
    first_user, bad_answer, feedback = r.requests[1]["messages"]
    assert first_user == {"role": "user", "content": f"{INSTRUCTIONS}\n\n{TEXT}"}
    assert bad_answer["role"] == "assistant"
    assert json.loads(bad_answer["content"])["year"] == 2093, "send the model's own JSON back"
    assert feedback["role"] == "user"
    assert "year" in feedback["content"] and "2026" in feedback["content"], (
        "include the validation error, so the model knows what to fix"
    )
    assert r.requests[1]["output_config"] == FIXED_FORMAT


def test_gives_up_after_one_retry(replay: ReplayFactory) -> None:
    r = replay("react_bad_year", "react_still_bad")
    with pytest.raises(ExtractionError):
        extract(r)
    assert len(r.requests) == 2, "retry once, not more"


@pytest.mark.parametrize("fixture", ["cut_off", "refusal"])
def test_unusable_stop_reasons_raise_without_retrying(replay: ReplayFactory, fixture: str) -> None:
    r = replay(fixture)
    with pytest.raises(ExtractionError, match="max_tokens" if fixture == "cut_off" else "refusal"):
        extract(r)
    assert len(r.requests) == 1
