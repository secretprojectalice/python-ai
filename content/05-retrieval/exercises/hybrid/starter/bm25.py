"""BM25: the standard keyword scoring of search engines.

Given. You don't need to edit this file.

Compared with lesson 5.1's keyword_search, BM25 weighs each query word by how rare it is in the
collection (a word in every chunk tells you nothing), stops rewarding a word after a few
repeats, and doesn't favour long texts just because they contain more words.
"""

import math
import re

from corpus import STOP_WORDS

K1 = 1.2  # how quickly repeats of a word stop adding to the score
B = 0.75  # how much long texts are penalized (0 = not at all, 1 = fully)


def tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"\w+", text.lower()) if w not in STOP_WORDS]


def bm25_search(texts: dict[str, str], query: str, k: int) -> list[str]:
    """The ids of the k texts with the highest BM25 score for the query; ties go to the id.

    >>> bm25_search({"a": "cache the prompt", "b": "a tool", "c": "a tool for the cache"},
    ...             "tool cache", 2)
    ['c', 'b']

    "c" has both words; "b" beats "a" because it is shorter.
    """
    docs = {id_: tokens(text) for id_, text in texts.items()}
    if not docs:
        return []
    average = sum(len(words) for words in docs.values()) / len(docs)
    df: dict[str, int] = {}  # in how many texts each word appears
    for words in docs.values():
        for word in set(words):
            df[word] = df.get(word, 0) + 1
    scores: dict[str, float] = {}
    for id_, words in docs.items():
        score = 0.0
        for word in set(tokens(query)):
            count = words.count(word)
            if count:
                idf = math.log(1 + (len(docs) - df[word] + 0.5) / (df[word] + 0.5))
                score += idf * count * (K1 + 1) / (count + K1 * (1 - B + B * len(words) / average))
        if score:
            scores[id_] = score
    return sorted(scores, key=lambda id_: (-scores[id_], id_))[:k]
