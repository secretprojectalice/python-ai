# Content authoring

File formats are in [README.md](README.md); the lesson plan per module is in [docs/product-brief.md](../docs/product-brief.md). The learner is a Python developer learning to build agents: every minute should go to agent knowledge.

## Workflow for a lesson (one lesson per commit)
1. **Check for overlap** before planning: grep earlier modules' lessons, quizzes and exercises for the topic. Build on what's taught; never re-teach it. (Lesson 2.3 was first planned as a copy of exercise 0.3.)
2. Propose a short plan (theory points, exercise, quiz), wait for the owner's OK.
3. Verify every API claim against current docs or the sandbox image, not memory.
4. Write the lesson, quiz (5 questions) and exercise.
5. Run the content check (must end with all exercises OK, real exit code), and an offline Run of `main.py` with a scripted fake model.
6. Update the brief's lesson row if the plan changed, and the status in the root `CLAUDE.md`.
7. Restart the backend (see the root `CLAUDE.md`) and check the API serves the lesson. The owner does the exercise; commit only after "approved".

## Exercises
- **Learners write agent code only.** List each function the learner writes and ask "is this the lesson's topic?" Plain-Python chores (pagination, text splitting, parsing helpers) are given code with a docstring example.
- **Exact specs:** define every output format, counted unit and error message exactly, with an example. ASCII only. Name where every input comes from (an environment variable the platform sets, a parameter, a file), never a bare name the learner must guess. Say literally what each case means ("no `.md` files", not "no files"), and cover the edge cases in the text and in tests. When a task needs standard-library calls a learner may not know (`pathlib`, `urllib.parse`), add a short table of them with example results.
- Starter convention (owner's choice): each stub has a `# TODO:` describing the task, then `raise NotImplementedError`. Exception: "rewrite" exercises (e.g. m2-tool-design) start from working but badly designed code, with `# TODO:` comments saying what to change. Another exception: code that runs at import time (e.g. a decorator body) returns a placeholder with a comment explaining why, because raising there stops pytest from collecting the tests.
- `solution/` holds only the files that differ from `starter/` (they're copied on top).
- Exercises that search set `uses_search: true`; Check never gets Tavily, so tests fake it with `httpx.MockTransport`.

## Hidden tests
- **Readable failures:** compare exact text with `check_text(actual, expected)` from `tests/textcheck.py` (copy it from `02-tool-use/exercises/search-read/tests/`). It prints both texts with line numbers, marks the first differing line, and shows the column with a caret.
- **Short, realistic data:** never filler like `"C" * 400`; shrink size constants with `monkeypatch.setattr(module, "PAGE_SIZE", 60)`.
- One behaviour per test, named as a sentence; add a message to bare `assert`s that says what to fix.
- The sandbox's `anthropic` 2.4.0 is built on `httpx2`: a fake client needs `anthropic.Anthropic(http_client=httpx2.Client(transport=httpx2.MockTransport(...)))`; an `httpx.Client` is rejected. Tavily code uses plain `httpx`.
- Corpus-based tests assert on stable facts (ids, titles), not exact wording.
- No pytest async plugin: async tests use `asyncio.run`.

## Quizzes
- Options are shuffled server-side per learner and question (`shuffled_options`, stable across visits), so authoring order doesn't matter. Never write options that refer to their position ("all of the above").
- **The correct option must not stand out by length** (in Modules 0–3 it was the longest in 82 of 103 questions, a pattern learners pick up). Make the distractors as specific and plausible as the answer, and vary where the correct option falls by length: across a quiz it should be the longest in about 1 question in 5, the shortest in about 1 in 5, and in between otherwise. Check the lengths before committing a quiz.
