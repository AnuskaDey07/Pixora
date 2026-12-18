"""
Image-to-Image generation using FLUX.2-klein-4B (4-bit).
Params:
  prompt (str): The text prompt.
  guidance (float, default 1.0): Guidance scale.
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
from app.ml.colour import match_colour, to_srgb, wants_new_colours

log = logging.getLogger(__name__)
_pipe = None
_quantized = None

def _load():
    global _pipe, _quantized
    if _pipe is None:
        from app.ml._gpu import free_others
        free_others(__name__)  # only one big model in VRAM at a time
        from diffusers import Flux2KleinPipeline
        
        if not torch.cuda.is_available():
            raise RuntimeError("FLUX.2-klein requires a GPU (CUDA). No GPU found.")
            
        dtype = torch.bfloat16 if torch.cuda.get_device_capability(0)[0] >= 8 else torch.float16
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
        log.info(f"Loading FLUX.2-klein (Quantized: {_quantized})...")
        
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
            
        log.info("FLUX.2-klein loaded successfully.")
            
    return _pipe

def img2img(image: Image.Image, params: dict) -> MLResult:
    start = time.time()
    try:
        # 1. Validate prompt
        prompt = str(params.get("prompt", "")).strip()
        if not prompt:
            return MLResult(ok=False, error="prompt cannot be empty")

        pipe = _load()
        
        # 2. Type conversions
        try:
            guidance = float(params.get("guidance", 1.0))
            steps = int(params.get("steps", 4))
            seed = int(params.get("seed", -1))
        except (ValueError, TypeError) as e:
            return MLResult(ok=False, error=f"Invalid parameter type: {e}")
        
        # 3. Prepare image
        image = to_srgb(image).convert("RGB")
        original = image
        w, h = image.size
        # 1024 px input measured at about 5.8 GB peak VRAM on a 12 GB card, so no smaller cap is needed
        max_side = 1024
        s = min(1.0, max_side / max(w, h))
        image = image.resize((max(256, round(w * s / 16) * 16), max(256, round(h * s / 16) * 16)), Image.LANCZOS)
        
        asked = prompt
        refs = []
        for extra in (params.get("reference_images") or [])[:2]:
            extra = to_srgb(extra).convert("RGB")
            extra.thumbnail((max_side, max_side), Image.LANCZOS)
            refs.append(extra)
        if not refs:
            prompt = prompt + " Keep everything else exactly the same, including faces, identity, pose and lighting."
        
        if seed < 0:
            seed = secrets.randbelow(2**31 - 1)
            
        # 4. Run inference
        with torch.inference_mode():
            out = pipe(
                image=[image, *refs] if refs else image,
                width=image.width,
                height=image.height,
                prompt=prompt,
                num_inference_steps=steps,
                guidance_scale=guidance,
                generator=torch.Generator(device="cpu").manual_seed(seed)
            ).images[0]
            
        # Every pass nudges brightness and saturation. Anchor them to the input unless the
        # request is itself about colour, light or style.
        if not refs and not wants_new_colours(asked):
            out = match_colour(out, original)
        if s >= 1.0 and out.size != (w, h):
            out = out.resize((w, h), Image.LANCZOS)

        elapsed = int((time.time() - start) * 1000)
        
        return MLResult(
            ok=True,
            output=out,
            meta={
                "model": "FLUX.2-klein-4B",
                "version": "1.0",
                "seed": seed,
                "elapsed_ms": elapsed
            }
        )
    except Exception as exc:
        log.exception("img2img failed")
        return MLResult(ok=False, error=str(exc))
