"""
Object detection using Qwen2.5-VL (4-bit) + Grounding DINO + NMS.
Params:
  confidence_threshold (float, default 0.3): Box threshold for DINO.
  text_threshold (float, default 0.3): Text threshold for DINO.
"""
import time
import gc
import logging
import torch
from PIL import Image
from torchvision.ops import nms
from app.ml.base import MLResult

log = logging.getLogger(__name__)
_vlm_model = None
_vlm_processor = None
_dino_model = None
_dino_processor = None
_device = None

def _load_models():
    global _vlm_model, _vlm_processor, _dino_model, _dino_processor, _device
    if _vlm_model is None:
        from transformers import AutoProcessor, AutoModelForVision2Seq, AutoModelForZeroShotObjectDetection
        
        _device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if _device == "cuda" else torch.float32
        
        log.info("Loading Qwen2.5-VL...")
        vlm_id = "Qwen/Qwen2.5-VL-2B-Instruct"
        _vlm_processor = AutoProcessor.from_pretrained(vlm_id)
        
        if _device == "cuda":
            from transformers import BitsAndBytesConfig
            bnb_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=dtype
            )
            _vlm_model = AutoModelForVision2Seq.from_pretrained(
                vlm_id, quantization_config=bnb_config, device_map="auto", torch_dtype=dtype
            )
        else:
            _vlm_model = AutoModelForVision2Seq.from_pretrained(
                vlm_id, torch_dtype=dtype
            ).to(_device)
        
        log.info("Loading Grounding DINO...")
        dino_id = "IDEA-Research/grounding-dino-tiny"
        _dino_processor = AutoProcessor.from_pretrained(dino_id)
        _dino_model = AutoModelForZeroShotObjectDetection.from_pretrained(
            dino_id, torch_dtype=dtype
        ).to(_device)
        
        log.info("Models loaded successfully.")
        
    return _vlm_model, _vlm_processor, _dino_model, _dino_processor, _device

def detect_objects(image: Image.Image, params: dict) -> MLResult:
    start = time.time()
    try:
        vlm_model, vlm_processor, dino_model, dino_processor, device = _load_models()
        
        # Type conversion and validation
        try:
            box_threshold = float(params.get("confidence_threshold", 0.3))
            text_threshold = float(params.get("text_threshold", 0.3))
        except (ValueError, TypeError) as e:
            return MLResult(ok=False, error=f"Invalid parameter type: {e}")
        
        image = image.convert("RGB")
        image.thumbnail((1024, 1024)) 
        
        # STEP 1: Qwen2.5-VL lists the objects
        messages = [
            {"role": "user", "content": [
                {"type": "image"},
                {"type": "text", "text": "List the main objects in this image, separated by commas. Only output the list, no other text."}
            ]}
        ]
        
        text = vlm_processor.apply_chat_template(messages, add_generation_prompt=True)
        inputs = vlm_processor(text=[text], images=[image], padding=True, return_tensors="pt").to(device)
        
        with torch.inference_mode():
            generated_ids = vlm_model.generate(**inputs, max_new_tokens=50)
            generated_text = vlm_processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
            
        objects_str = generated_text.split("assistant\n")[-1].strip()
        
        del inputs, generated_ids
        gc.collect()
        torch.cuda.empty_cache()
        
        # STEP 2: Grounding DINO localizes them
        text_prompt = objects_str.lower()
        if not text_prompt.endswith("."):
            text_prompt += "."
            
        dino_inputs = dino_processor(images=image, text=text_prompt, return_tensors="pt").to(device)
        with torch.inference_mode():
            outputs = dino_model(**dino_inputs)
            
        results = dino_processor.post_process_grounded_object_detection(
            outputs,
            dino_inputs.input_ids,
            box_threshold=box_threshold,
            text_threshold=text_threshold,
            target_sizes=[image.size[::-1]]
        )[0]
        
        # STEP 3: NMS (Remove Duplicate Boxes)
        boxes = results["boxes"]
        scores = results["scores"]
        labels = results["labels"]
        
        detections = []
        if len(boxes) > 0:
            keep_indices = nms(boxes, scores, iou_threshold=0.5)
            
            for idx in keep_indices:
                detections.append({
                    "label": labels[idx],
                    "confidence": round(float(scores[idx]), 2),
                    "bbox": [round(float(coord), 2) for coord in boxes[idx].tolist()]
                })
                
        elapsed = int((time.time() - start) * 1000)
        
        return MLResult(
            ok=True,
            output={"detections": detections}, 
            meta={
                "model": "Qwen2.5-VL + Grounding DINO + NMS",
                "version": "1.0",
                "raw_vlm_output": objects_str,
                "elapsed_ms": elapsed
            }
        )
    except Exception as exc:
        log.exception("detect_objects failed")
        return MLResult(ok=False, error=str(exc))
