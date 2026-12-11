"""Prompt-guided regional blurring using CLIPSeg."""
from __future__ import annotations

import time
from typing import Any
import numpy as np
import cv2

from PIL import Image
from app.ml.base import MLResult

# Cache the model globally so it loads once per worker
_processor = None
_model = None
_MODEL_ID = "CIDAS/clipseg-rd64-refined"

def _load():
    global _processor, _model
    if _processor is not None and _model is not None:
        return _processor, _model

    import torch
    from transformers import CLIPSegProcessor, CLIPSegForImageSegmentation

    _processor = CLIPSegProcessor.from_pretrained(_MODEL_ID)
    _model = CLIPSegForImageSegmentation.from_pretrained(_MODEL_ID)
    return _processor, _model

def prompt_blur(image: Image.Image, params: dict[str, Any]) -> MLResult:
    """Blur a region based on a text prompt."""
    start = time.time()
    try:
        prompt = params.get("prompt")
        if not prompt:
            return MLResult(ok=False, error="Missing 'prompt' parameter")

        threshold = float(params.get("threshold", 0.5))
        processor, model = _load()

        # 1. Prepare image
        src = image.convert("RGB")
        img_cv2 = cv2.cvtColor(np.array(src), cv2.COLOR_RGB2BGR)

        # 2. Run CLIPSeg
        import torch
        inputs = processor(text=[prompt], images=[src], padding=True, return_tensors="pt")
        with torch.no_grad():
            outputs = model(**inputs)

        # 3. Generate Mask
        preds = outputs.logits.squeeze()
        mask = torch.sigmoid(preds).cpu().numpy()
        mask = cv2.resize(mask, (src.width, src.height))
        binary_mask = (mask > threshold).astype(np.uint8) * 255

        # Check if anything was actually found to blur
        if cv2.countNonZero(binary_mask) == 0:
            return MLResult(
                ok=True,
                output=src, # Return original image if nothing found
                meta={"model": _MODEL_ID, "elapsed_ms": int((time.time() - start) * 1000), "found": False}
            )

        # 4. Apply Blur
        blurred_img = cv2.GaussianBlur(img_cv2, (99, 99), 30)
        mask_3d = cv2.cvtColor(binary_mask, cv2.COLOR_GRAY2BGR) / 255.0
        final_img_cv2 = (blurred_img * mask_3d + img_cv2 * (1 - mask_3d)).astype(np.uint8)
        
        final_img_rgb = cv2.cvtColor(final_img_cv2, cv2.COLOR_BGR2RGB)
        final_pil = Image.fromarray(final_img_rgb)

        # Return the actual image in 'output' to match Ayush's architecture
        return MLResult(
            ok=True,
            output=final_pil,
            meta={
                "model": _MODEL_ID,
                "elapsed_ms": int((time.time() - start) * 1000),
                "prompt": prompt,
                "found": True
            },
        )
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))