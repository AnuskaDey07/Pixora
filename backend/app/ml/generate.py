import time
import gc
import torch
from PIL import Image
from .base import MLResult

_pipe = None

def _load():
    global _pipe
    if _pipe is None:
        from diffusers import StableDiffusionXLPipeline, UNet2DConditionModel, EulerDiscreteScheduler
        from huggingface_hub import hf_hub_download
        from safetensors.torch import load_file

        # 1. Hardware check
        if not torch.cuda.is_available():
            raise RuntimeError("SDXL-Lightning requires a GPU (CUDA) to run efficiently. No GPU found.")
        
        BASE = "stabilityai/stable-diffusion-xl-base-1.0"
        REPO = "ByteDance/SDXL-Lightning"
        CKPT = "sdxl_lightning_4step_unet.safetensors"
        dtype = torch.float16

        # 2. Load custom UNet weights
        unet = UNet2DConditionModel.from_config(BASE, subfolder="unet").to("cpu", dtype)
        unet.load_state_dict(load_file(hf_hub_download(REPO, CKPT), device="cpu"))

        # 3. Load the pipeline
        _pipe = StableDiffusionXLPipeline.from_pretrained(
            BASE, unet=unet, torch_dtype=dtype, variant="fp16"
        )
        
        # 4. Set the Lightning Scheduler
        _pipe.scheduler = EulerDiscreteScheduler.from_config(
            _pipe.scheduler.config, timestep_spacing="trailing"
        )

        # 5. Move to GPU and optimize
        _pipe.to("cuda")
        _pipe.set_progress_bar_config(disable=True)
        
        del unet
        gc.collect()
        torch.cuda.empty_cache()
        
    return _pipe

def generate(image: Image.Image | None, params: dict) -> MLResult:
    try:
        start = time.time()
        pipe = _load()
        
        prompt = params.get("prompt", "").strip()
        if not prompt:
            return MLResult(ok=False, error="prompt cannot be empty")
            
        # Defaults based on the notebook
        width = int(params.get("width", 1024))
        height = int(params.get("height", 1024))
        
        # Lightning is strictly a 4-step model with guidance 0.0
        steps = int(params.get("steps", 4))
        guidance = 0.0 
        
        seed = params.get("seed", -1)
        if seed < 0:
            import secrets
            seed = secrets.randbelow(2**31 - 1)
            
        generator = torch.Generator(device="cuda").manual_seed(int(seed))
        
        # Run inference
        with torch.inference_mode():
            out = pipe(
                prompt=prompt,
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
                "model": "SDXL-Lightning-4step", 
                "seed": seed,
                "elapsed_ms": elapsed
            }
        )
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
