"""Reciprocal rank fusion.

Given: lesson 5.3's reference solution. You don't need to edit this file.
"""


def fuse(rankings: list[list[str]], k: int = 60) -> list[str]:
    """All ids, highest 1 / (k + rank) total first (rank 1 = first); ties in order of id.

    >>> fuse([["a", "b"], ["b", "c"]])
    ['b', 'a', 'c']
    """
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, id_ in enumerate(ranking, start=1):
            scores[id_] = scores.get(id_, 0.0) + 1 / (k + rank)
    return sorted(scores, key=lambda id_: (-scores[id_], id_))
