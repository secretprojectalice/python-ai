"""A small library of papers about agents. Given: you don't need to edit this file.

`added` is when the paper was added to this library, `_row` and `_source` are internal fields.
"""

PAPERS: list[dict[str, str | int]] = [
    {
        "_row": 0,
        "_source": "import-2026-01",
        "id": "rag-2020",
        "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
        "authors": "Lewis et al.",
        "year": 2020,
        "added": "2026-01-12",
        "summary": "Combines a language model with a retriever over a document index. For each "
        "question, relevant passages are retrieved and the model generates an answer conditioned "
        "on them, which improves factual accuracy on open-domain question answering and lets the "
        "knowledge be updated by changing the index instead of retraining the model.",
    },
    {
        "_row": 1,
        "_source": "import-2026-01",
        "id": "cot-2022",
        "title": "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models",
        "authors": "Wei et al.",
        "year": 2022,
        "added": "2026-01-12",
        "summary": "Shows that including worked, step-by-step reasoning in few-shot examples makes "
        "large models write out intermediate steps and solve arithmetic and logic problems "
        "they otherwise get wrong.",
    },
    {
        "_row": 2,
        "_source": "import-2026-01",
        "id": "react-2022",
        "title": "ReAct: Synergizing Reasoning and Acting in Language Models",
        "authors": "Yao et al.",
        "year": 2022,
        "added": "2026-01-12",
        "summary": "Interleaves reasoning traces with actions such as search and lookup calls. The "
        "model thinks about what it needs, acts with a tool, observes the result and thinks "
        "again. This loop reduces made-up facts compared with reasoning alone and makes the "
        "agent's behaviour easier to inspect, and it is the pattern behind most of today's "
        "tool-using agents.",
    },
    {
        "_row": 3,
        "_source": "import-2026-03",
        "id": "toolformer-2023",
        "title": "Toolformer: Language Models Can Teach Themselves to Use Tools",
        "authors": "Schick et al.",
        "year": 2023,
        "added": "2026-03-02",
        "summary": "Trains a model to decide by itself when to call simple tools such as a "
        "calculator, a search engine or a calendar, using examples the model labels itself.",
    },
    {
        "_row": 4,
        "_source": "import-2026-03",
        "id": "reflexion-2023",
        "title": "Reflexion: Language Agents with Verbal Reinforcement Learning",
        "authors": "Shinn et al.",
        "year": 2023,
        "added": "2026-03-02",
        "summary": "After a failed attempt, the agent writes a short reflection on what went wrong "
        "and keeps it in memory for the next attempt, improving results on coding and "
        "decision-making tasks without changing the model's weights.",
    },
    {
        "_row": 5,
        "_source": "import-2026-05",
        "id": "generative-agents-2023",
        "title": "Generative Agents: Interactive Simulacra of Human Behavior",
        "authors": "Park et al.",
        "year": 2023,
        "added": "2026-05-20",
        "summary": "Simulated characters in a small town remember their experiences, reflect on "
        "them and plan their days. A memory stream with retrieval by recency, importance and "
        "relevance lets the agents behave consistently over long periods, and the paper's "
        "ablations show that memory, reflection and planning each contribute to believable "
        "behaviour.",
    },
    {
        "_row": 6,
        "_source": "import-2026-05",
        "id": "tree-of-thoughts-2023",
        "title": "Tree of Thoughts: Deliberate Problem Solving with Large Language Models",
        "authors": "Yao et al.",
        "year": 2023,
        "added": "2026-05-20",
        "summary": "Lets the model explore several reasoning paths as a tree, evaluate partial "
        "solutions and backtrack, which helps on planning and search problems.",
    },
    {
        "_row": 7,
        "_source": "import-2026-08",
        "id": "voyager-2023",
        "title": "Voyager: An Open-Ended Embodied Agent with Large Language Models",
        "authors": "Wang et al.",
        "year": 2023,
        "added": "2026-08-04",
        "summary": "An agent in a game world that writes code for new skills, stores the skills "
        "that work in a library and reuses them, so it keeps learning without retraining.",
    },
    {
        "_row": 8,
        "_source": "import-2026-08",
        "id": "memgpt-2023",
        "title": "MemGPT: Towards LLMs as Operating Systems",
        "authors": "Packer et al.",
        "year": 2023,
        "added": "2026-08-04",
        "summary": "Treats the context window like main memory and external storage like disk: "
        "the model moves information between them with function calls, so it can work with "
        "conversations and documents far longer than its context window.",
    },
]
