from collections.abc import Callable

import anthropic
import pytest
from chat import Chat
from conftest import Replay

ReplayFactory = Callable[..., Replay]
SYSTEM = "You are a research assistant."
Q1, Q2, Q3 = "What's the simplest agent memory?", "Its main limitation?", "What was my topic?"
A1 = "The simplest memory is the conversation history itself: everything is resent on each call."
A2 = "It grows with every turn, so it gets expensive and eventually exceeds the context window."


def user(text: str) -> dict[str, str]:
    return {"role": "user", "content": text}


def assistant(text: str) -> dict[str, str]:
    return {"role": "assistant", "content": text}


def make_chat(r: Replay, **kwargs: object) -> Chat:
    return Chat(r.client, model="claude-haiku-5-5", system=SYSTEM, **kwargs)  # type: ignore[arg-type]


def test_first_message(replay: ReplayFactory) -> None:
    r = replay("reply1")
    assert make_chat(r, max_tokens=300).send(Q1) == A1
    sent = r.requests[0]
    assert sent["model"] == "claude-haiku-5-5"
    assert sent["max_tokens"] == 300
    assert sent["system"] == SYSTEM, "pass the system prompt with system=, not as a message"
    assert sent["messages"] == [user(Q1)]


def test_every_call_sends_the_whole_history(replay: ReplayFactory) -> None:
    r = replay("reply1", "reply2", "reply3")
    chat = make_chat(r)
    chat.send(Q1)
    chat.send(Q2)
    chat.send(Q3)
    assert r.requests[1]["messages"] == [user(Q1), assistant(A1), user(Q2)]
    assert r.requests[2]["messages"] == [user(Q1), assistant(A1), user(Q2), assistant(A2), user(Q3)]
    assert all(req["system"] == SYSTEM for req in r.requests)


def test_history_is_kept_on_the_chat(replay: ReplayFactory) -> None:
    r = replay("reply1", "reply2")
    chat = make_chat(r)
    chat.send(Q1)
    chat.send(Q2)
    assert chat.messages == [user(Q1), assistant(A1), user(Q2), assistant(A2)]


def test_usage_adds_up(replay: ReplayFactory) -> None:
    r = replay("reply1", "reply2", "reply3")
    chat = make_chat(r)
    for q in (Q1, Q2, Q3):
        chat.send(q)
    assert chat.input_tokens == 52 + 85 + 117
    assert chat.output_tokens == 19 + 18 + 11


def test_max_exchanges_trims_what_is_sent(replay: ReplayFactory) -> None:
    r = replay("reply1", "reply2", "reply3")
    chat = make_chat(r, max_exchanges=1)
    for q in (Q1, Q2, Q3):
        chat.send(q)
    assert r.requests[2]["messages"] == [user(Q2), assistant(A2), user(Q3)], (
        "send only the last exchange (user + assistant) before the new message"
    )
    assert len(chat.messages) == 6, "self.messages keeps the full history"


def test_max_exchanges_larger_than_the_history_sends_all_of_it(replay: ReplayFactory) -> None:
    r = replay("reply1", "reply2", "reply3")
    chat = make_chat(r, max_exchanges=3)
    for q in (Q1, Q2, Q3):
        chat.send(q)
    assert r.requests[2]["messages"] == [user(Q1), assistant(A1), user(Q2), assistant(A2), user(Q3)]


def test_max_exchanges_zero_sends_only_the_new_message(replay: ReplayFactory) -> None:
    r = replay("reply1", "reply2")
    chat = make_chat(r, max_exchanges=0)
    chat.send(Q1)
    chat.send(Q2)
    assert r.requests[1]["messages"] == [user(Q2)]


def test_failed_call_leaves_the_history_unchanged(replay: ReplayFactory) -> None:
    r = replay("reply1", "overloaded", "reply2")
    chat = make_chat(r)
    chat.send(Q1)
    with pytest.raises(anthropic.APIStatusError):
        chat.send(Q2)
    assert chat.messages == [user(Q1), assistant(A1)], "no unanswered user message after a failure"
    assert chat.send(Q2) == A2
    assert r.requests[2]["messages"] == [user(Q1), assistant(A1), user(Q2)]
