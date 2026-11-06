# Content format

```
content/
  <NN-module-slug>/
    module.md                  # frontmatter: id, title, order, summary
    lessons/
      <NN-lesson-slug>.md      # frontmatter: id, title, minutes; Markdown body
    quizzes/
      <lesson-slug>.yaml       # questions: single | multi | predict_output
    exercises/
      <exercise-slug>/
        exercise.md            # task, hints[], frontmatter: id, lesson, type, timeout_s
        starter/               # files the learner starts with
        solution/              # reference; hidden until pass / N fails / give up
        tests/                 # hidden pytest tests
        fixtures/              # recorded LLM responses for deterministic tests
  corpus/
    <doc-id>.md                # shared articles; frontmatter: title, tags[]; mounted read-only at /corpus
```

Content check: tests must pass against `solution/` and fail against `starter/`. Run it with `cd backend && uv run python -m app.content_check`.

## Corpus
Short original articles on agent topics, used by search (Module 2) and retrieval (Module 5) exercises. The file name is the document id (`lowercase-with-dashes`). Every Run and Check mounts the folder read-only at `/corpus` and sets `CORPUS_DIR=/corpus`. Hidden tests that rely on it should assert on stable facts (ids, titles), not on exact wording, so articles can be edited.

## Conventions
- Modules sorted by `order`; lessons by filename prefix (`01-`, `02-`, ...).
- A quiz belongs to the lesson with the same filename stem (`lessons/01-x.md` ↔ `quizzes/01-x.yaml`); quiz id = lesson id.
- Lesson ids are unique across the whole course (e.g. `m1-agent-loop`).
- Content is validated at backend startup; broken content fails fast with the file path.

## Quiz file example
```yaml
questions:
  - id: q1
    type: single            # single | multi | predict_output
    prompt: |
      What does this print?
      ```python
      print(type(await_me))
      ```
    options:
      - { id: a, text: "<class 'coroutine'>" }
      - { id: b, text: "<class 'function'>" }
    correct: [a]            # multi may list several
    explanation: Calling an async function returns a coroutine object.
```

## Exercise frontmatter
```yaml
id: m1-proj-2              # unique across the course
lesson: m1-loop            # lesson it belongs to
title: Add tools
kind: project_step         # exercise (default) | project_step (running Research Assistant)
previous: m0-proj-1        # project_step only: step this one builds on
entrypoint: agent.py       # file Run executes (default main.py)
timeout_s: 120
uses_search: true          # optional: Run warns when the learner has no Tavily key
hints:                     # unlocked one by one
  - First hint
  - Second hint
```
- **Solution unlock:** after a passed check, after 3 failed checks, or by giving up (recorded).
- **Project step workspace:** your own files from `previous` if you passed it, otherwise its `solution/` (checkpoint). This step's `starter/` is copied on top.
