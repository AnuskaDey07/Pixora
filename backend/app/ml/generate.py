"""
Text-to-Image generation using SDXL-Lightning (4-step).
Params:
  prompt (str): The text prompt.
  negative_prompt (str, optional): Things to avoid in the image.
  width (int, default 512): Image width (must be multiple of 8, max 1024).
  height (int, default 512): Image height (must be multiple of 8, max 1024).
  guidance (float, default 0.0): Guidance scale (Lightning uses 0.0).
  steps (int, default 4): Inference steps.
  seed (int, default -1): Random seed (-1 for random).
"""
import time
import gc
import logging
import secrets
import torch
from PIL import Image
from app.ml.base import MLResult

log = logging.getLogger(__name__)
_pipe = None

def _load():
    global _pipe
    if _pipe is None:
        from diffusers import StableDiffusionXLPipeline, UNet2DConditionModel, EulerDiscreteScheduler
        from huggingface_hub import hf_hub_download
        from safetensors.torch import load_file

        if not torch.cuda.is_available():
            raise RuntimeError("SDXL-Lightning requires a GPU (CUDA). No GPU found.")
        
        log.info("Loading SDXL-Lightning model...")
        BASE = "stabilityai/stable-diffusion-xl-base-1.0"
        REPO = "ByteDance/SDXL-Lightning"
        CKPT = "sdxl_lightning_4step_unet.safetensors"
        dtype = torch.float16

        unet = UNet2DConditionModel.from_config(BASE, subfolder="unet").to("cpu", dtype)
        unet.load_state_dict(load_file(hf_hub_download(REPO, CKPT), device="cpu"))

        _pipe = StableDiffusionXLPipeline.from_pretrained(
            BASE, unet=unet, torch_dtype=dtype, variant="fp16"
        )
        _pipe.scheduler = EulerDiscreteScheduler.from_config(
            _pipe.scheduler.config, timestep_spacing="trailing"
        )
        _pipe.to("cuda")
        _pipe.set_progress_bar_config(disable=True)
        
        del unet
        gc.collect()
        torch.cuda.empty_cache()
        log.info("SDXL-Lightning loaded successfully.")
        
    return _pipe

def generate(image: Image.Image | None, params: dict) -> MLResult:
    start = time.time()
    try:
        pipe = _load()
        
        # 1. Validate and convert types
        prompt = str(params.get("prompt", "")).strip()
        if not prompt:
            return MLResult(ok=False, error="prompt cannot be empty")
            
        try:
            width = int(params.get("width", 512))
            height = int(params.get("height", 512))
            steps = int(params.get("steps", 4))
            seed = int(params.get("seed", -1))
            guidance = float(params.get("guidance", 0.0))
        except (ValueError, TypeError) as e:
            return MLResult(ok=False, error=f"Invalid parameter type: {e}")
            
        # Enforce bounds
        width = max(256, min(width, 1024))
        height = max(256, min(height, 1024))
        if width % 8 != 0 or height % 8 != 0:
            return MLResult(ok=False, error="width and height must be multiples of 8")
            
        negative_prompt = params.get("negative_prompt", "")
        
        if seed < 0:
            seed = secrets.randbelow(2**31 - 1)
            
        generator = torch.Generator(device="cuda").manual_seed(seed)
        
        # 2. Run inference
        with torch.inference_mode():
            out = pipe(
                prompt=prompt,
                negative_prompt=negative_prompt or None,
                width=width,
                height=height,
                num_inference_steps=steps,
                guidance_scale=guidance,
                generator=generator
            ).images[0]
            
        elapsed = int((time.time() - start) * 1000)
        
        return MLResult(
            ok=True, 
            output=out, 
            meta={
                "model": "SDXL-Lightning", 
                "version": "1.0",
                "seed": seed,
                "elapsed_ms": elapsed
            }
        )
    except Exception as exc:
        log.exception("generate failed")
        return MLResult(ok=False, error=str(exc))
