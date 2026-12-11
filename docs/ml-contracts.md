# Pixora — ML contracts

Every function the web layer calls lives under backend/app/ml/ and obeys base.py.
This file documents each function's params and meta dict.

## Signature convention

    def <name>(image: Image.Image, params: dict) -> MLResult: ...

- Input image: RGB PIL image, already loaded by the Celery task.
- Input params: JSON-serializable dict; keys documented below.
- Output MLResult: always returned; never raise.

## Common meta keys

- model — string, model identifier used
- elapsed_ms — int, wall-clock inference time
- version — string, model version

---

## Feature contracts

### remove_background(image, params)

Params:
- replace_with (str, optional) — "transparent" (default) or hex color

Returns: MLResult.output = RGBA PIL.Image with alpha channel.
Meta: model, elapsed_ms.

---

### dehaze(image, params)  # MB-TaylorFormer

Params:
- size (str, default "B") — "B" or "L" model variant
- dataset (str, optional) — weights tag; default prefers OTS, then ITS
- max_side (int, default 1536, 64..4096) — larger inputs are downscaled first

Returns: MLResult.output = RGB PIL.Image (same size as the processed input).
Meta: model, version, variant, weights, device, elapsed_ms, input_size, output_size, downscaled_from.
Weights are not in git: place `<dataset>-MB-TaylorFormer-<size>.pth` in `backend/app/ml/models/`
(see the README there). Missing weights return `ok=False` with "weights ... not installed".

---

## `inpaint(image: PIL.Image, params: dict) -> MLResult`
*   **Params:**
    *   `mask` (base64 PNG string or PIL.Image): The mask to repaint (required).
    *   `prompt` (str): Text prompt for the fill.
    *   `guidance` (float, default 7.5): Guidance scale.
    *   `steps` (int, default 30): Inference steps.
    *   `seed` (int, default 42): Random seed.
    *   `protect` (optional, base64 PNG string or PIL.Image): Areas to never touch.
*   **Returns:** `MLResult` with `output` as a PIL.Image.

---

### generate(image, params)  # text-to-image, image ignored

Params:
- prompt (str, required)
- negative_prompt (str, optional)
- width, height (int, defaults 512)
- steps, guidance, seed

Returns: MLResult.output = RGB PIL.Image.

---

### img2img(image, params)

Params:
- prompt (str, required)
- strength (float, 0.0-1.0, default 0.75)
- steps, guidance, seed

Returns: MLResult.output = RGB PIL.Image.

---

### controlnet_scribble(image, params)

Params:
- prompt (str, required)
- control_strength (float, default 1.0)

Returns: MLResult.output = RGB PIL.Image.

---

### detect_nsfw(image, params)

Params:
- threshold (float, default 0.7): Score above which image is considered NSFW.

Returns: MLResult.output = dict: { "nsfw_score": float, "categories": dict }
Meta:
- model: str
- elapsed_ms: int
- is_vulgar: bool
- blurred_image: PIL.Image (only present if is_vulgar is True)

---

### detect_objects(image, params)

Params:
- confidence_threshold (float, default 0.25)

Returns: MLResult.output = dict: { "objects": [ { "label": "person", "confidence": 0.92, "bbox": [x1, y1, x2, y2] } ] }

---

### embed(image, params)  # CLIP

Params: none required.

Returns: MLResult.output = dict: { "vector": [0.0123, -0.0456, ...], "dim": 512 }
Vector is L2-normalized, length 512.

---

Skeleton — populated as each model is delivered. ML owner fills this in.
