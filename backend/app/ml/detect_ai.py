"""AI-generated image detection using the minachist model."""
from __future__ import annotations

import time
from typing import Any

from PIL import Image

from app.ml.base import MLResult

# NOTE: torch / transformers are imported inside the functions below, NOT here.
# This module is imported by app.tasks.detect, which the light worker, the beat
# scheduler and the API also load. Those images have no torch installed, so a
# top-level import crashes them at startup.

# Cache the model globally so it loads once per worker
_processor = None
_model = None
_MODEL_ID = "Minachist/ai-illust-detector-siglip2-so400m-patch16-384"
_THRESHOLD = 0.3

def _load():
    global _processor, _model
    if _processor is not None and _model is not None:
        return _processor, _model

    from transformers import AutoModelForImageClassification, ViTImageProcessor

    _processor = ViTImageProcessor.from_pretrained(_MODEL_ID)
    _model = AutoModelForImageClassification.from_pretrained(_MODEL_ID)
    return _processor, _model

def detect_ai(image: Image.Image, params: dict[str, Any]) -> MLResult:
    """Detect if an image is AI-generated using the minachist model."""
    start = time.time()
    try:
        import torch

        processor, model = _load()
        
        # 1. Prepare image
        src = image.convert("RGB")
        
        # 2. Run inference
        inputs = processor(images=src, return_tensors="pt")
        with torch.no_grad():
            outputs = model(**inputs)
            
        # 3. Get probabilities
        logits = outputs.logits
        probs = torch.nn.functional.softmax(logits, dim=-1)
        
        # 4. Apply the 0.3 threshold logic (Index 1 is 'AI')
        ai_prob = float(probs[0][1].item())
        
        if ai_prob >= _THRESHOLD:
            result_text = "The image is likely AI generated"
        else:
            result_text = "The image is likely a real photo"
            
            
        return MLResult(
            ok=True,
            output={
                "result_text": result_text,
                "ai_probability": ai_prob, # Fixed: using the correct variable name
            },
            meta={
                "model": "Smogy/SMOGY-Ai-images-detector",
                "elapsed_ms": int((time.time() - start) * 1000), # Fixed: using 'start' instead of 't0'
                "ai_probability": ai_prob, # Fixed: using the correct variable name
                "result_text": result_text,
            },
        )
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))