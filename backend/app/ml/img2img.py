import time
from PIL import Image
from .base import MLResult

_pipe = None

def _load():
    global _pipe
    if _pipe is None:
        import torch
        from diffusers import StableDiffusionImg2ImgPipeline
        _pipe = StableDiffusionImg2ImgPipeline.from_pretrained(
            "runwayml/stable-diffusion-v1-5",
            torch_dtype=torch.float16,
            safety_checker=None,
        ).to("cuda")
    return _pipe

def img2img(image: Image.Image, params: dict) -> MLResult:
    try:
        start = time.time()
        pipe = _load()
        image = image.convert("RGB").resize((512, 512))
        strength = float(params.get("strength", 0.6))
        out = pipe(
            prompt=params.get("prompt", ""),
            image=image,
            strength=strength,
            num_inference_steps=params.get("steps", 20),
        ).images[0]
        elapsed = int((time.time() - start) * 1000)
        return MLResult(ok=True, output=out, meta={"model": "SD-1.5-img2img", "strength": strength, "prompt": params.get("prompt"), "elapsed_ms": elapsed})
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
