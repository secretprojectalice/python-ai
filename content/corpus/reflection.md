---
title: Reflection and self-critique
tags: [reflection, quality, agents]
---
Reflection is a pattern in which an agent reviews its own output before returning it. A first call produces an answer; a second call critiques it against the task; a third revises it based on the critique. The cycle can repeat until the critique finds nothing important to fix.

## Why it helps

Models are often better at spotting problems in a finished text than at avoiding them while writing. A critique step catches missing requirements, unsupported claims, logical gaps and formatting errors.

## Make the critique concrete

"Is this good?" invites a vague yes. Give the critic explicit criteria: Does every claim have a citation? Does the answer address all three parts of the question? Is the code covered by tests? A checklist turns reflection into something closer to an evaluation.

## Use outside evidence where possible

Self-critique is limited by what the model already believes. Critiques grounded in external signals are more reliable: running the tests, checking that cited documents exist, validating output against a schema, or comparing figures with a source.

## Know when to stop

Each round costs another call or two. Cap the number of rounds, and stop early when the critique reports no significant issues. Endless polishing rarely improves an answer after the second or third round.
