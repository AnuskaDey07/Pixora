import time
import torch
from PIL import Image
from .base import MLResult

_pipe = None
_device = None
_profile = None

def _load():
    global _pipe, _device, _profile
    if _pipe is None:
        # 1. Detect GPU/CPU
        _device = "cuda" if torch.cuda.is_available() else "cpu"
        _profile = "gpu" if _device == "cuda" else "cpu"
        
        # 2. Define Models based on hardware
        CPU_MODEL = "stabilityai/sd-turbo"
        GPU_MODEL = "SG161222/RealVisXL_V5.0"
        
        MODEL_ID = GPU_MODEL if _profile == "gpu" else CPU_MODEL
        dtype = torch.float16 if _device == "cuda" else torch.float32
        
        from diffusers import StableDiffusionPipeline, StableDiffusionXLPipeline
        
        # 3. Load the correct pipeline
        if _profile == "cpu":
            _pipe = StableDiffusionPipeline.from_pretrained(
                MODEL_ID, torch_dtype=dtype, use_safetensors=True, low_cpu_mem_usage=True
            )
            _pipe.enable_attention_slicing()
        else:
            _pipe = StableDiffusionXLPipeline.from_pretrained(
                MODEL_ID, torch_dtype=dtype, variant="fp16", use_safetensors=True, 
                low_cpu_mem_usage=True, add_watermarker=False
            )
            _pipe.enable_attention_slicing()
            
        _pipe.set_progress_bar_config(disable=True)
        _pipe = _pipe.to(_device)
        
    return _pipe, _device, _profile

def generate(image: Image.Image | None, params: dict) -> MLResult:
    try:
        start = time.time()
        pipe, device, profile = _load()
        
        prompt = params.get("prompt", "").strip()
        if not prompt:
            return MLResult(ok=False, error="prompt cannot be empty")
            
        # Default parameters based on hardware profile
        if profile == "cpu":
            width, height = 512, 512
            steps = int(params.get("steps", 2))
            guidance = float(params.get("guidance", 0.0))
        else:
            width, height = 1024, 1024
            steps = int(params.get("steps", 25))
            guidance = float(params.get("guidance", 5.0))
            
        seed = params.get("seed", -1)
        if seed < 0:
            import secrets
            seed = secrets.randbelow(2**31 - 1)
            
        generator = torch.Generator(device=device).manual_seed(int(seed))
        
        # Run inference
        with torch.inference_mode():
            out = pipe(
                prompt=prompt,
                negative_prompt=params.get("negative_prompt", "") or None,
                width=width, height=height,
                num_inference_steps=steps,
                guidance_scale=guidance,
                generator=generator
            ).images[0]
            
        elapsed = int((time.time() - start) * 1000)
        
        return MLResult(
            ok=True, 
            output=out, 
            meta={
                "model": "RealVisXL" if profile == "gpu" else "SD-Turbo", 
                "profile": profile,
                "seed": seed,
                "elapsed_ms": elapsed
            }
        )
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
