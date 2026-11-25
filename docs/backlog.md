# Improvement backlog

Things to improve later, not tied to the current step. Newest first. Remove an item once it's done.

- **Research Assistant: the class is too cluttered.** By v4, `ResearchAssistant` mixes the loop, the budget and cost, caching, clearing, compaction, rollback, citations, hooks and the memory queue, and `ask` holds most of it. **Decided:** the restructuring happens in Module 6, as part of moving to LangGraph, and the project step says so explicitly (the parts become nodes and small components; the learner moves their own code into the given structure). See the Module 6 row in the brief.
- **Naming in `memory.py`: `memory_tools` vs `MEMORY_TOOLS`.** The function that builds the four tools and the set of their names differ only by case. Rename, for example `make_memory_tools(...)` and `MEMORY_TOOL_NAMES`, in lessons 4.1 and 4.3 (starter, solution, tests, task text, lesson), then run the content check.
- **Exercises: show the bug in a Run, then the fix.** Start from code that runs but has the lesson's flaw; `main.py` triggers it deterministically (an injected failure, a forced threshold) and prints `BUG: ...`, and after the learner's fix the same Run prints `OK: ...`. First used in lesson 4.3. Candidates:
  - 3.2 (cached-agent): the timestamp in the system prompt. Run prints cache reads per call: `BUG: nothing read from the cache` before, growing reads after.
  - 3.3 (clear-results): clearing a copy instead of the loop's list. Run shows a cache miss on every call after the threshold.
  - 3.5 (Research Assistant v3): the v2 budget next to `call_cost` for a cached session (`BUG: counted $0.0001, spent $0.0005`), and a failed question after a clear that leaves placeholders behind.
  - 4.1 (memory-files): a model-chosen `../` path. Run shows the file written outside the memory folder before `safe_path` exists.
  - 1.5 (Research Assistant v1): a failed question without rollback leaves a `tool_use` with no result, and the next question gets a 400.
- **Quizzes: the correct option is usually the longest.** In Modules 0–3 the correct option was the longest in 82 of 103 single-answer questions (all 25 in Module 3 before lesson 3.5), which teaches learners to pick the longest. Rewrite the earlier quizzes (lessons 0.0–3.4) so lengths don't give the answer away: shorter correct options, specific and plausible distractors. New quizzes follow the rule in `content/CLAUDE.md`. Optionally, have the content check warn when the correct option is the longest in most of a quiz's questions.
