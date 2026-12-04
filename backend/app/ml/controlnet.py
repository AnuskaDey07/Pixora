import time
from PIL import Image
from .base import MLResult

_pipe = None
_processor = None

def _load():
    global _pipe, _processor
    if _pipe is None:
        import torch
        from diffusers import StableDiffusionControlNetPipeline, ControlNetModel
        from controlnet_aux import PidiNetDetector
        
        controlnet = ControlNetModel.from_pretrained(
            "lllyasviel/control_v11p_sd15_scribble", torch_dtype=torch.float16
        )
        _pipe = StableDiffusionControlNetPipeline.from_pretrained(
            "runwayml/stable-diffusion-v1-5", 
            controlnet=controlnet,
            torch_dtype=torch.float16, 
            safety_checker=None
        ).to("cuda")
        _processor = PidiNetDetector.from_pretrained("lllyasviel/Annotators")
    return _pipe, _processor

def controlnet_scribble(image: Image.Image, params: dict) -> MLResult:
    try:
        start = time.time()
        pipe, processor = _load()
        cond = processor(image.convert("RGB"), safe=True).resize((512, 512))
        
        out = pipe(
            prompt=params.get("prompt", ""),
            image=cond,
            num_inference_steps=params.get("steps", 20),
        ).images[0]
        elapsed = int((time.time() - start) * 1000)
        return MLResult(ok=True, output=out, meta={"model": "ControlNet-scribble", "prompt": params.get("prompt"), "elapsed_ms": elapsed})
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
