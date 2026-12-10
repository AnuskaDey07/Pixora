"""AI-generated image detection using Smogy/SMOGY-Ai-images-detector."""
from __future__ import annotations

import time
from typing import Any

import torch
from PIL import Image
from transformers import AutoModelForImageClassification, ViTImageProcessor

from app.ml.base import MLResult

# Cache the model globally so it loads once per worker
_processor = None
_model = None
_MODEL_ID = "Smogy/SMOGY-Ai-images-detector"

def _load():
    global _processor, _model
    if _processor is not None and _model is not None:
        return _processor, _model

    _processor = ViTImageProcessor.from_pretrained(_MODEL_ID)
    _model = AutoModelForImageClassification.from_pretrained(_MODEL_ID)
    return _processor, _model

def detect_ai(image: Image.Image, params: dict[str, Any]) -> MLResult:
    """Detect if an image is AI-generated using the Smogy model.
    
    params: {} (no parameters required)
    
    meta:
        model: str
        elapsed_ms: int
        ai_probability: float
        result_text: str (The output Ayush requested)
    """
    start = time.time()
    try:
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
        
        # Smogy model labels: 0 = artificial (AI), 1 = human (real)
        # We want the probability of it being AI (index 0)
        ai_prob = float(probs[0][0].item())
        
        # 4. Generate the exact text Ayush requested
        if ai_prob >= 0.5:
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