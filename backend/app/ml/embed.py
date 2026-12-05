"""CLIP ViT-B/16 embeddings (512-dim) for images and text."""
from __future__ import annotations

import threading
import time

from PIL import Image

from app.ml.base import MLResult

MODEL_ID = "ViT-B/16"
MODEL_NAME = "clip-vit-base-patch16"
DIM = 512
TEMPLATES = ("{}", "a photo of {}", "a close-up photo of {}", "an image of {}")

_model = None
_preprocess = None
_lock = threading.Lock()


def _load():
    global _model, _preprocess
    with _lock:
        if _model is None:
            import clip

            model, _preprocess = clip.load(MODEL_ID, device="cpu")
            model.eval()
            _model = model
    return _model, _preprocess


def _to_list(features) -> list[float]:
    features = features / features.norm(dim=-1, keepdim=True)
    return features[0].float().tolist()


def embed_text(text: str) -> list[float]:
    """Embed a search query. Raises on failure."""
    import clip
    import torch

    model, _ = _load()
    prompts = [t.format(text.strip()) for t in TEMPLATES]
    tokens = clip.tokenize(prompts, truncate=True)
    with torch.no_grad():
        features = model.encode_text(tokens)
        features = features / features.norm(dim=-1, keepdim=True)
        return _to_list(features.mean(dim=0, keepdim=True))


def embed(image: Image.Image, params: dict) -> MLResult:
    """params: {"mode": "text", "text": str} embeds text; otherwise the image."""
    try:
        start = time.perf_counter()
        if params.get("mode") == "text":
            vector = embed_text(params["text"])
        else:
            import torch

            model, preprocess = _load()
            pixels = preprocess(image.convert("RGB")).unsqueeze(0)
            with torch.no_grad():
                vector = _to_list(model.encode_image(pixels))
        return MLResult(
            ok=True,
            output={"vector": vector, "dim": DIM},
            meta={"model": MODEL_NAME, "elapsed_ms": int((time.perf_counter() - start) * 1000)},
        )
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
