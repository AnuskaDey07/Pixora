"""Image-to-image ranking: visual similarity blended with CLIP word tags."""
from __future__ import annotations

import numpy as np

TAG_WORDS = (
    "dog cat bird horse cow fish insect wild animal person face crowd car truck bus bicycle "
    "motorcycle boat ship airplane train mountain beach forest river sky sunset flower tree "
    "food fruit building house street room furniture phone computer book text drawing pattern"
).split()
TAG_WEIGHT = 0.6


def _tags(vectors: np.ndarray, words: np.ndarray) -> np.ndarray:
    logits = 100 * vectors @ words.T
    logits -= logits.max(axis=1, keepdims=True)
    probs = np.exp(logits)
    probs /= probs.sum(axis=1, keepdims=True)
    return probs / np.linalg.norm(probs, axis=1, keepdims=True)


def rank_similar(reference, candidates, words) -> list[float]:
    """Blended score for each candidate. All inputs are L2-normalised vectors."""
    if len(candidates) == 0:
        return []
    ref = np.asarray([reference], dtype=np.float64)
    cand = np.asarray(candidates, dtype=np.float64)
    word = np.asarray(words, dtype=np.float64)
    visual = cand @ ref[0]
    tagged = _tags(cand, word) @ _tags(ref, word)[0]
    return ((1 - TAG_WEIGHT) * visual + TAG_WEIGHT * tagged).tolist()
