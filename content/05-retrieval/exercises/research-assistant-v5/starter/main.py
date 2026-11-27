"""Run me: v4's keyword search next to your search_corpus, then three questions answered from
the library with citations."""

import os
from pathlib import Path

from anthropic import Anthropic
from assistant import AgentError, BudgetExceededError, ResearchAssistant
from chunks import chunk_document
from corpus import keyword_search, load_corpus
from embed import local_embedder
from hooks import make_approve_writes, redact_secrets
from index import VectorIndex
from library import search_corpus_tool
from trim import make_trim_result

QUESTIONS = [
    "When should an agent ask a human before acting?",  # a paraphrase
    "What does the find_customer example teach about tool design?",  # an exact name
    "What is the capital of Australia?",  # not in the library
]

model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
client = Anthropic()
docs = load_corpus(Path(os.environ.get("CORPUS_DIR", "/corpus")))
chunks = [chunk for doc in docs for chunk in chunk_document(doc)]
print(f"Embedding {len(chunks)} chunks...")
index = VectorIndex(local_embedder())
index.add(chunks)
search_corpus = search_corpus_tool(index)

# --- 1. What each version gives the model ---------------------------------------------------
doc_texts = {doc.id: f"{doc.title}\n{doc.text}" for doc in docs}
print("\nTop 3 for the same questions: v4 (keyword, whole documents) vs v5 (hybrid, passages)")
print("v4 points to a document to read; v5 to the passage itself, which the answer can cite.")
for question in QUESTIONS:
    v4 = keyword_search(doc_texts, question, 3)
    results = search_corpus.fn(query=question)
    v5 = [block["source"] for block in results] if isinstance(results, list) else []
    print(f"\nQ: {question}")
    print(f"  v4: {', '.join(v4) or '(nothing)'}")
    print(f"  v5: {', '.join(v5) or '(nothing)'}")


# --- 2. The assistant answers from the library ----------------------------------------------
def approve(question: str) -> bool:
    """No human in the sandbox: approve memory writes, refuse anything from tool results."""
    return "from a tool result" not in question


tools = [search_corpus]
assistant = ResearchAssistant(
    client,
    model=model,
    tools=tools,
    budget_usd=0.10,
    before=[make_approve_writes({t.name: t for t in tools})],
    after=[redact_secrets, make_trim_result(1500)],
    approve=approve,
    memory_root=Path("memory"),
)
for question in QUESTIONS:
    print(f"\nYou: {question}")
    try:
        reply = assistant.ask(question)
    except (AgentError, BudgetExceededError) as e:
        print(f"!! {type(e).__name__}: {e}")
        continue
    print(f"Assistant: {reply.text}")
    for source in reply.sources:
        print(f"  {source[:100]}..." if len(source) > 100 else f"  {source}")
    if not hasattr(reply, "grounded"):
        print("  (v4's [id] check: it can't see the API's citations. Do step 2.)")
    elif not reply.grounded:
        print("  grounded: NO (no citations: an honest 'not covered', or the model's own words)")
    else:
        print("  grounded: yes")
print(f"\nSession: ${assistant.cost_usd:.4f}")
