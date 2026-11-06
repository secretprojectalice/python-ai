---
title: Handling tool errors
tags: [tools, errors, reliability]
---
Tools fail all the time: a network call times out, an id does not exist, the model passes an input in the wrong format. How an agent reports those failures decides whether it recovers or spirals.

## Report errors to the model

Do not let an exception escape the agent loop and end the whole run. Catch it, and send the model a tool result marked as an error that describes what happened. The model can then retry with corrected input, try a different tool, or tell the user it could not complete the step.

## Write errors for the reader

An error message is an instruction to the model. "Error" or a raw stack trace gives it nothing to work with. A good message says what was wrong and what would work instead:

- "No document with id 'paper-17'. Use search_documents to find valid ids."
- "Page 9 does not exist; this document has 4 pages."
- "Unknown city 'Kiev'. Did you mean 'Kyiv'?"

## Separate kinds of failure

Some failures are worth retrying inside the tool itself, before the model ever sees them: a timeout or a temporary server error. Others are the model's mistake and should go back to it: invalid input, a missing record. Others again should stop the run: a revoked API key, a budget that has been spent. Deciding which is which is part of designing the tool.

## Watch for loops

A model that keeps receiving the same error may keep making the same call. Counting repeated failures and stopping, or adding a hint after the second identical error, keeps a small problem from burning the whole budget.
