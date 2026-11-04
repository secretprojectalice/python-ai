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
```

Content check: tests must pass against `solution/` and fail against `starter/`.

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
