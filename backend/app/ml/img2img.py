import time
import gc
import torch
from PIL import Image, ImageOps
from .base import MLResult

_pipe = None
_quantized = None

def _load():
    global _pipe, _quantized
    if _pipe is None:
        from diffusers import Flux2KleinPipeline
        
        if not torch.cuda.is_available():
            raise RuntimeError("FLUX.2-klein requires a GPU (CUDA). No GPU found.")
            
        dtype = torch.bfloat16 if torch.cuda.get_device_capability(0)[0] >= 8 else torch.float16
        
        # Determine if we need 4-bit compression (standard T4 needs it)
        vram = torch.cuda.get_device_properties(0).total_memory / 1e9
        _quantized = vram < 22
        
        kwargs = dict(torch_dtype=dtype)
        
        if _quantized:
            from diffusers.quantizers import PipelineQuantizationConfig
            kwargs["quantization_config"] = PipelineQuantizationConfig(
                quant_backend="bitsandbytes_4bit",
                quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4", "bnb_4bit_compute_dtype": dtype},
                components_to_quantize=["transformer", "text_encoder"]
            )
            
        REPO = "black-forest-labs/FLUX.2-klein-4B"
        
        try:
            _pipe = Flux2KleinPipeline.from_pretrained(REPO, device_map="cuda", **kwargs)
        except Exception:
            gc.collect()
            torch.cuda.empty_cache()
            _pipe = Flux2KleinPipeline.from_pretrained(REPO, **kwargs)
            _pipe.enable_model_cpu_offload()
            
        try:
            _pipe.vae.enable_tiling()
        except Exception:
            pass
            
    return _pipe

def img2img(image: Image.Image, params: dict) -> MLResult:
    try:
        start = time.time()
        pipe = _load()
        
        # 1. Prepare image (resize to max side 512 for T4, or 1024 for high VRAM)
        image = ImageOps.exif_transpose(image).convert("RGB")
        w, h = image.size
        max_side = 1024 if not _quantized else 512
        s = min(1.0, max_side / max(w, h))
        image = image.resize((max(256, round(w * s / 16) * 16), max(256, round(h * s / 16) * 16)), Image.LANCZOS)
        
        # 2. Get params
        prompt = params.get("prompt", "").strip()
        # Append the "keep everything else exactly the same" hint from the notebook
        prompt = prompt + " Keep everything else exactly the same, including faces, identity, pose and lighting."
        
        seed = params.get("seed", -1)
        if seed < 0:
            import secrets
            seed = secrets.randbelow(2**31 - 1)
            
        # 3. Run inference
        with torch.inference_mode():
            out = pipe(
                image=image,
                prompt=prompt,
                num_inference_steps=params.get("steps", 4), # FLUX klein is a 4-step model
                guidance_scale=1.0, # distilled model: keep at 1.0
                generator=torch.Generator(device="cpu").manual_seed(seed)
            ).images[0]
            
        elapsed = int((time.time() - start) * 1000)
        
        return MLResult(
            ok=True,
            output=out,
            meta={
                "model": "FLUX.2-klein-4B",
                "seed": seed,
                "elapsed_ms": elapsed
            }
        )
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
