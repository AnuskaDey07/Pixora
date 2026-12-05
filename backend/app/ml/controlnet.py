import time
import numpy as np
from PIL import Image
from .base import MLResult

_pipe = None
_processor = None

def _load():
    global _pipe, _processor
    if _pipe is None:
        import torch
        from diffusers import StableDiffusionControlNetPipeline, ControlNetModel
        from controlnet_aux import OpenposeDetector
        
        # 1. Load the OpenPose ControlNet model
        controlnet = ControlNetModel.from_pretrained(
            "lllyasviel/control_v11p_sd15_openpose", 
            torch_dtype=torch.float16
        )
        
        # 2. Load the SD-1.5 pipeline
        _pipe = StableDiffusionControlNetPipeline.from_pretrained(
            "runwayml/stable-diffusion-v1-5", 
            controlnet=controlnet,
            torch_dtype=torch.float16, 
            safety_checker=None
        ).to("cuda")
        
        # 3. Load the OpenPose preprocessor (detects body, hands, face)
        _processor = OpenposeDetector.from_pretrained("lllyasviel/Annotators")
    return _pipe, _processor

def controlnet_scribble(image: Image.Image, params: dict) -> MLResult:
    try:
        start = time.time()
        pipe, processor = _load()
        
        # Ensure RGB
        image = image.convert("RGB")
        
        # 1. Generate the OpenPose skeleton
        # The notebook uses include_body, include_hand, include_face
        try:
            pose_img = processor(image, include_body=True, include_hand=True, include_face=True, image_resolution=512)
        except TypeError:
            # Fallback for older controlnet-aux versions
            pose_img = processor(image, hand_and_face=True, image_resolution=512)
            
        pose_img = pose_img.resize((512, 512))
        
        # 2. Run the pipeline
        out = pipe(
            prompt=params.get("prompt", ""),
            image=pose_img,
            num_inference_steps=params.get("steps", 20),
            guidance_scale=params.get("guidance", 7.5),
        ).images[0]
        
        elapsed = int((time.time() - start) * 1000)
        
        return MLResult(
            ok=True, 
            output=out, 
            meta={
                "model": "SD-1.5-OpenPose", 
                "prompt": params.get("prompt"), 
                "elapsed_ms": elapsed
            }
        )
    except Exception as exc:
        return MLResult(ok=False, error=str(exc))
