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

### inpaint(image, params)  # Erase or replace

Params:
- mask (str, required): base64 PNG, data URI allowed. White = change.
- prompt (str, optional): what to put there. Empty = erase.
- seed (int, default -1 = random)

Returns: MLResult.output = PIL.Image, same size as input. Only the masked area (with a soft edge) changes.

Model: FLUX.2 klein, picked by `INPAINT_MODEL`: `4b` (default, Apache 2.0) or `9b`
(non-commercial licence, local testing only; needs `HF_TOKEN`).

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

### sketch_to_image(image, params)

Sketch guided (job type `controlnet`), using FLUX.2 klein 4B.

Params:
- prompt (str, required)
- seed (int, default -1 = random)

Returns: MLResult.output = RGB PIL.Image, same aspect ratio as the sketch, longest side about 1536 px (1024 if the GPU runs out of memory). Needs a GPU.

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
