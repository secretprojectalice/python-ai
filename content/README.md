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
