import time
from PIL import Image
from .base import MLResult

_model = None

def _load():
    global _model
    if _model is None:
        import torch
        from diffusers import StableDiffusionPipeline
        _model = StableDiffusionPipeline.from_pretrained(
            "runwayml/stable-diffusion-v1-5",
            torch_dtype=torch.float16,
            safety_checker=None,
        ).to("cuda")
    return _model

def generate(image: Image.Image | None, params: dict) -> MLResult:
    try:
        start = time.time()
        pipe = _load()
        prompt = params.get("prompt", "")
        out = pipe(
            prompt=prompt,
            num_inference_steps=params.get("steps", 20),
            guidance_scale=params.get("guidance", 7.5),
        ).images[0]
        elapsed = int((time.time() - start) * 1000)
        return MLResult(ok=True, output=out, meta={"model": "SD-1.5", "prompt": prompt, "elapsed_ms": elapsed})
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
