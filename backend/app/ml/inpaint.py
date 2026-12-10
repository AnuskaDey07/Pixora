"""
Inpainting / object removal using SD 1.5 + LaMa prefill.
Params:
  mask (str | PIL.Image): Base64 PNG string or PIL Image (required).
  prompt (str): Text prompt for the fill.
  guidance (float, default 7.5): Guidance scale.
  steps (int, default 30): Inference steps.
  seed (int, default 42): Random seed.
  protect (str | PIL.Image, optional): Base64 PNG string or PIL Image (areas to keep).
"""
import time
import gc
import logging
import base64
import io
import torch
import numpy as np
import cv2
from PIL import Image
from app.ml.base import MLResult

log = logging.getLogger(__name__)
_pipe = None
_lama = None
_device = None

def _load():
    global _pipe, _lama, _device
    if _pipe is None:
        from diffusers import StableDiffusionInpaintPipeline
        
        _device = "cuda" if torch.cuda.is_available() else "cpu"
        dt = torch.float16 if _device == "cuda" else torch.float32
        
        _pipe = StableDiffusionInpaintPipeline.from_pretrained(
            "stable-diffusion-v1-5/stable-diffusion-inpainting", 
            torch_dtype=dt, safety_checker=None, requires_safety_checker=False
        ).to(_device)
        _pipe.enable_attention_slicing()
        
        try:
            from simple_lama_inpainting import SimpleLama
            _lama = SimpleLama()
        except Exception:
            log.warning("LaMa not available, falling back to OpenCV.")
            _lama = None
            
    return _pipe, _lama, _device

def _parse_image_obj(val, name):
    """Helper to convert base64 string to PIL Image."""
    if val is None:
        return None
    if isinstance(val, Image.Image):
        return val
    if isinstance(val, str):
        try:
            if "," in val: val = val.split(",")[1] # handle data URI
            return Image.open(io.BytesIO(base64.b64decode(val))).convert("L")
        except Exception as e:
            raise ValueError(f"Could not decode {name} from base64: {e}")
    raise ValueError(f"{name} must be a PIL Image or a base64 string")

def inpaint(image: Image.Image, params: dict) -> MLResult:
    start = time.time()
    try:
        pipe, lama, device = _load()
        
        # 1. Parse inputs
        img = np.array(image.convert("RGB"))
        try:
            mask = _parse_image_obj(params.get("mask"), "mask")
            if mask is None:
                return MLResult(ok=False, error="Missing 'mask' in params.")
            protect = _parse_image_obj(params.get("protect"), "protect")
        except ValueError as e:
            return MLResult(ok=False, error=str(e))
            
        # 2. Process masks
        m = cv2.resize(np.array(mask), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
        m = (m > 127).astype(np.uint8) * 255
        if m.max() == 0:
            return MLResult(ok=True, output=image, meta={"info": "empty mask"})
            
        keep = None
        if protect is not None:
            pr = cv2.resize(np.array(protect), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
            pr = (pr > 127).astype(np.uint8) * 255
            keep = cv2.dilate(pr, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
            m = cv2.bitwise_and(m, cv2.bitwise_not(keep))
            
        if m.max() == 0:
            return MLResult(ok=True, output=image, meta={"info": "mask fully protected"})

        # 3. Prefill
        if lama is not None:
            try:
                prefill = np.array(lama(Image.fromarray(img), Image.fromarray(m)).convert("RGB"))
            except Exception:
                prefill = cv2.cvtColor(cv2.inpaint(cv2.cvtColor(img, cv2.COLOR_RGB2BGR), m, 9, cv2.INPAINT_TELEA), cv2.COLOR_BGR2RGB)
        else:
            prefill = cv2.cvtColor(cv2.inpaint(cv2.cvtColor(img, cv2.COLOR_RGB2BGR), m, 9, cv2.INPAINT_TELEA), cv2.COLOR_BGR2RGB)

        # 4. Parse params
        try:
            guidance = float(params.get("guidance", 7.5))
            steps = int(params.get("steps", 30))
            seed = int(params.get("seed", 42))
            strength = float(params.get("strength", 0.55))
        except (ValueError, TypeError) as e:
            return MLResult(ok=False, error=f"Invalid parameter type: {e}")

        prompt = str(params.get("prompt", "clean empty background, seamless continuation"))
        negative = str(params.get("negative_prompt", "person, people, object, text, watermark"))
        
        # 5. Run SD Inpainting
        img_up = Image.fromarray(prefill).resize((512, 512), Image.LANCZOS)
        msk_up = Image.fromarray(m).resize((512, 512), Image.NEAREST)
        generator = torch.Generator(device=device).manual_seed(seed)
        
        with torch.inference_mode():
            res = pipe(
                prompt=prompt,
                negative_prompt=negative,
                image=img_up,
                mask_image=msk_up,
                strength=strength,
                guidance_scale=guidance,
                num_inference_steps=steps,
                generator=generator
            ).images[0]
            
        # 6. Blend back
        res_full = np.array(res.resize((img.shape[1], img.shape[0]), Image.LANCZOS))
        a = (m / 255.0)[..., None]
        if keep is not None:
            a = a * (keep == 0)[..., None]
            
        final = (res_full * a + img * (1 - a)).astype(np.uint8)
        out = Image.fromarray(final)
        
        elapsed = int((time.time() - start) * 1000)
        return MLResult(
            ok=True,
            output=out,
            meta={"model": "SD-1.5-LaMa", "version": "1.0", "seed": seed, "elapsed_ms": elapsed}
        )
    except Exception as exc:
        log.exception("inpaint failed")
        return MLResult(ok=False, error=str(exc))
