"""Reciprocal rank fusion for merging ranked hit lists from several searches."""
from typing import Dict, List, TypedDict


class Hit(TypedDict):
    text: str
    source: str


def rrf(lists: List[List[Hit]], k: int = 60, top_n: int = 8) -> List[Hit]:
    """Fuse ranked lists by summed 1/(k + rank); hits with the same normalized text merge."""
    scores: Dict[str, float] = {}
    first: Dict[str, Hit] = {}
    for hits in lists:
        for rank, hit in enumerate(hits, start=1):
            key = " ".join(hit["text"].lower().split())
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
            first.setdefault(key, hit)
    return [first[key] for key in sorted(scores, key=scores.__getitem__, reverse=True)[:top_n]]
