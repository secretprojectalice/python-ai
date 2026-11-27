---
id: m6
order: 6
title: Planning and reflection (LangGraph)
summary: Build agents as graphs with LangGraph. Workflows vs agents, chaining with gates, routing and parallel steps, pausing for a human to approve a plan, and a critic that sends work back. Ends with version 6 of your Research Assistant, rebuilt from scratch as a graph that plans, asks for approval, researches with citations and checks its own answer.
---
Modules 1 to 5 built every part of an agent by hand: the loop, tools, context, memory and retrieval. Now that you know how they work, this module hands the plumbing to a framework. LangGraph runs your steps as a graph: you decide the nodes and how control moves between them, and it gives you state, branching, parallel steps and pausing for free. Inside each node you still call the Anthropic SDK directly.
