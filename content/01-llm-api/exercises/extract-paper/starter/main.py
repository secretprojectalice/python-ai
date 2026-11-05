"""Run me: extract structured records from two paper descriptions, with real calls."""

import os

from anthropic import Anthropic

from extract import ExtractionError, extract_paper

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")

TEXTS = [
    "In 'ReAct: Synergizing Reasoning and Acting in Language Models' (2022), Shunyu Yao and "
    "colleagues at Princeton and Google show how interleaving reasoning traces with actions "
    "such as search lets a model plan, look things up and correct itself.",
    "Lewis et al. introduced retrieval-augmented generation in 2020: a generator conditioned on "
    "passages fetched from a Wikipedia index, beating pure parametric models on open-domain QA.",
]

for text in TEXTS:
    print(f"Text: {text[:70]}...")
    try:
        paper = extract_paper(client, text, model=model)
        print(f"  title:   {paper.title}")
        print(f"  authors: {', '.join(paper.authors)}")
        print(f"  year:    {paper.year}")
        print(f"  topics:  {', '.join(paper.topics)}\n")
    except ExtractionError as e:
        print(f"  ExtractionError: {e}\n")
