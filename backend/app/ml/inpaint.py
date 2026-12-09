import time
import gc
import torch
import numpy as np
import cv2
from PIL import Image
from .base import MLResult

_pipe = None
_clip = None
_clip_proc = None
_lama = None
_device = None

def _load():
    global _pipe, _clip, _clip_proc, _lama, _device
    if _pipe is None:
        from diffusers import StableDiffusionInpaintPipeline
        from transformers import CLIPModel, CLIPProcessor
        
        _device = "cuda" if torch.cuda.is_available() else "cpu"
        dt = torch.float16 if _device == "cuda" else torch.float32
        
        # 1. Load SD Inpainting
        _pipe = StableDiffusionInpaintPipeline.from_pretrained(
            "stable-diffusion-v1-5/stable-diffusion-inpainting", 
            torch_dtype=dt, safety_checker=None, requires_safety_checker=False
        ).to(_device)
        _pipe.enable_attention_slicing()
        
        # 2. Load CLIP for checking
        _clip = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").to(_device).eval()
        _clip_proc = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
        
        # 3. Load LaMa for prefill (optional, falls back to OpenCV if not installed)
        try:
            from simple_lama_inpainting import SimpleLama
            _lama = SimpleLama()
        except Exception:
            _lama = None
            
    return _pipe, _clip, _clip_proc, _lama, _device

def inpaint(image: Image.Image, params: dict) -> MLResult:
    try:
        start = time.time()
        pipe, clip, clip_proc, lama, device = _load()
        
        # 1. Get Image and Mask
        img = np.array(image.convert("RGB"))
        mask = params.get("mask")
        if mask is None:
            return MLResult(ok=False, error="Missing 'mask' in params.")
            
        m = np.array(mask.convert("L"))
        if m.ndim == 3: m = m[..., 0]
        m = cv2.resize(m.astype(np.uint8), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
        m = (m > 127).astype(np.uint8) * 255
        
        if m.max() == 0:
            return MLResult(ok=True, output=image, meta={"info": "empty mask"})
            
        # 2. Process protect mask if provided
        protect = params.get("protect")
        keep = None
        if protect is not None:
            pr = np.array(protect.convert("L"))
            if pr.ndim == 3: pr = pr[..., 0]
            pr = cv2.resize(pr.astype(np.uint8), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
            pr = (pr > 127).astype(np.uint8) * 255
            keep = cv2.dilate(pr, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
            m = cv2.bitwise_and(m, cv2.bitwise_not(keep))
            
        if m.max() == 0:
            return MLResult(ok=True, output=image, meta={"info": "mask fully protected"})

        # 3. Prefill (LaMa or OpenCV)
        if lama is not None:
            try:
                prefill = np.array(lama(Image.fromarray(img), Image.fromarray(m)).convert("RGB"))
            except Exception:
                prefill = cv2.cvtColor(cv2.inpaint(cv2.cvtColor(img, cv2.COLOR_RGB2BGR), m, 9, cv2.INPAINT_TELEA), cv2.COLOR_BGR2RGB)
        else:
            prefill = cv2.cvtColor(cv2.inpaint(cv2.cvtColor(img, cv2.COLOR_RGB2BGR), m, 9, cv2.INPAINT_TELEA), cv2.COLOR_BGR2RGB)

        # 4. Run SD Inpainting
        strength = float(params.get("strength", 0.55))
        guidance = float(params.get("guidance", 8.0))
        steps = int(params.get("steps", 30))
        prompt = params.get("prompt", "clean empty background, seamless continuation")
        negative = params.get("negative_prompt", "person, people, object, text, watermark")
        
        img_up = Image.fromarray(prefill).resize((512, 512), Image.LANCZOS)
        msk_up = Image.fromarray(m).resize((512, 512), Image.NEAREST)
        
        generator = torch.Generator(device=device).manual_seed(params.get("seed", 42))
        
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
            
        # 5. Blend back (simple version)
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
            meta={
                "model": "SD-1.5-Inpainting-LaMa",
                "elapsed_ms": elapsed
            }
        )
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
