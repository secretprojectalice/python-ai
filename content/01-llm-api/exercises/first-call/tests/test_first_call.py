from collections.abc import Callable

import pytest
from conftest import Replay
from first_call import Answer, ask, cost_usd

ReplayFactory = Callable[..., Replay]


def test_sends_one_user_message(replay: ReplayFactory) -> None:
    r = replay("agent")
    ask(r.client, "What is an AI agent?", model="claude-haiku-5-5", max_tokens=200)
    assert len(r.requests) == 1, "one question, one call"
    sent = r.requests[0]
    assert sent["model"] == "claude-haiku-5-5"
    assert sent["max_tokens"] == 200
    assert sent["messages"] == [{"role": "user", "content": "What is an AI agent?"}]


def test_max_tokens_defaults_to_500(replay: ReplayFactory) -> None:
    r = replay("agent")
    ask(r.client, "What is an AI agent?", model="claude-haiku-5-5")
    assert r.requests[0]["max_tokens"] == 500


def test_answer_has_text_stop_reason_and_usage(replay: ReplayFactory) -> None:
    r = replay("agent")
    answer = ask(r.client, "What is an AI agent?", model="claude-haiku-5-5")
    assert answer.text.startswith("An AI agent is a program")
    assert answer.stop_reason == "end_turn"
    assert answer.model == "claude-haiku-5-5"
    assert (answer.input_tokens, answer.output_tokens) == (19, 42)


def test_joins_text_blocks_and_skips_others(replay: ReplayFactory) -> None:
    r = replay("thinking_first")
    answer = ask(r.client, "Define an agent.", model="claude-sonnet-5-5")
    assert answer.text == "An agent is a model running in a loop with tools.", (
        "join every text block; the first block here is a thinking block"
    )
    assert answer.model == "claude-sonnet-5-5"


def test_reports_a_cut_off_answer(replay: ReplayFactory) -> None:
    r = replay("cut_off")
    answer = ask(r.client, "Name the planets.", model="claude-haiku-5-5", max_tokens=60)
    assert answer.stop_reason == "max_tokens"
    assert answer.text.endswith("Earth: the only")


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("claude-haiku-5-5", 0.0007),  # 2,000 x $0.10 + 1,000 x $0.50, per million
        ("claude-sonnet-5-5", 0.014),
        ("claude-opus-5-5", 0.028),
    ],
)
def test_cost(model: str, expected: float) -> None:
    answer = Answer(text="", stop_reason="end_turn", model=model, input_tokens=2000, output_tokens=1000)
    assert cost_usd(answer) == pytest.approx(expected)


def test_cost_of_an_unknown_model_is_an_error() -> None:
    answer = Answer(text="", stop_reason="end_turn", model="gpt-x", input_tokens=1, output_tokens=1)
    with pytest.raises(ValueError, match="gpt-x"):
        cost_usd(answer)
