"""Object detection — YOLO11x (COCO).
Params:
  confidence_threshold (float, default 0.3)
  iou (float, default 0.5)
  image_size (int, default 1024)
  zoom_mode (str, default "auto")
  max_det (int, default 100)
Returns {"objects": [{"label": str, "confidence": float, "bbox": [x1,y1,x2,y2]}]}
"""
from __future__ import annotations

import logging
import threading
import time
import numpy as np
from PIL import Image
from app.ml.base import MLResult

log = logging.getLogger(__name__)

_COCO_WEIGHTS = "yolo11x.pt"
_PAD_LEVELS = (0.5, 1.0)

_coco_model = None
_lock = threading.Lock()

def _device():
    try:
        import torch
        return 0 if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"

def _get_coco():
    global _coco_model
    if _coco_model is None:
        from ultralytics import YOLO
        log.info("detect_objects: loading %s", _COCO_WEIGHTS)
        _coco_model = YOLO(_COCO_WEIGHTS)
    return _coco_model

def _run(model, arr, source: str, **kw) -> list[dict]:
    result = model.predict(source=arr, verbose=False, device=_device(), **kw)[0]
    out = []
    for box in result.boxes:
        cid = int(box.cls[0].item())
        x1, y1, x2, y2 = box.xyxy[0].tolist()
        out.append({
            "label": result.names[cid],
            "confidence": float(box.conf[0].item()),
            "bbox": [x1, y1, x2, y2],
            "source": source,
        })
    return out

def _run_padded(model, arr, source: str, frac: float, **kw) -> list[dict]:
    h, w = arr.shape[:2]
    ph, pw = int(h * frac), int(w * frac)
    padded = np.full((h + 2 * ph, w + 2 * pw, 3), 114, dtype=np.uint8)
    padded[ph:ph + h, pw:pw + w] = arr

    out = []
    for d in _run(model, padded, source, **kw):
        x1, y1, x2, y2 = d["bbox"]
        x1, x2 = min(max(x1 - pw, 0), w), min(max(x2 - pw, 0), w)
        y1, y2 = min(max(y1 - ph, 0), h), min(max(y2 - ph, 0), h)
        if x2 - x1 < 2 or y2 - y1 < 2:
            continue
        d["bbox"] = [x1, y1, x2, y2]
        out.append(d)
    return out

def _looks_zoomed(dets: list[dict], w: int, h: int) -> bool:
    if not dets:
        return True
    m = 0.015
    for d in dets:
        x1, y1, x2, y2 = d["bbox"]
        if x1 <= w * m or y1 <= h * m or x2 >= w * (1 - m) or y2 >= h * (1 - m):
            return True
    return False

def _area(b) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])

def _iou(a, b) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = _area(a) + _area(b) - inter
    return inter / union if union > 0 else 0.0

def _containment(inner, outer) -> float:
    ix1, iy1 = max(inner[0], outer[0]), max(inner[1], outer[1])
    ix2, iy2 = min(inner[2], outer[2]), min(inner[3], outer[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area = _area(inner)
    return inter / area if area > 0 else 0.0

def _merge(dets: list[dict], iou_thr: float) -> list[dict]:
    def rank(d):
        return d["confidence"] + (0.15 if d["source"] == "coco" else 0.0)

    kept: list[dict] = []
    for d in sorted(dets, key=rank, reverse=True):
        dup = False
        for k in kept:
            same_label = d["label"] == k["label"]
            if _iou(d["bbox"], k["bbox"]) > (iou_thr if same_label else 0.7):
                dup = True
                break
            if same_label and _containment(d["bbox"], k["bbox"]) > 0.9:
                dup = True
                break
        if not dup:
            kept.append(d)
    return kept

def _drop_fragments(dets: list[dict]) -> list[dict]:
    keep = []
    for d in dets:
        frag = False
        for o in dets:
            if o is d or o["label"] != d["label"]:
                continue
            if (
                _containment(d["bbox"], o["bbox"]) > 0.85
                and o["confidence"] >= 0.8 * d["confidence"]
                and _area(o["bbox"]) > _area(d["bbox"]) * 1.2
            ):
                frag = True
                break
        if not frag:
            keep.append(d)
    return keep

def detect_objects(image: Image.Image, params: dict) -> MLResult:
    start = time.time()
    try:
        if image.mode != "RGB":
            image = image.convert("RGB")

        # Type conversion and validation
        try:
            conf = float(params.get("confidence_threshold", 0.3))
            iou = float(params.get("iou", 0.5))
            imgsz = int(params.get("image_size", 1024))
            max_det = int(params.get("max_det", 100))
            zoom_mode = str(params.get("zoom_mode", "auto")).lower()
        except (ValueError, TypeError) as e:
            return MLResult(ok=False, error=f"Invalid parameter type: {e}")

        arr = np.array(image)
        h, w = arr.shape[:2]
        common = dict(iou=iou, imgsz=imgsz, max_det=max_det)

        def detect_all(frac: float) -> list[dict]:
            if frac == 0:
                return _run(_get_coco(), arr, "coco", conf=conf, agnostic_nms=False, **common)
            else:
                return _run_padded(_get_coco(), arr, "coco", frac, conf=conf, agnostic_nms=False, **common)

        dets: list[dict] = []
        with _lock:
            dets += detect_all(0.0)
            if zoom_mode == "always" or (zoom_mode == "auto" and _looks_zoomed(dets, w, h)):
                if zoom_mode != "off":
                    for frac in _PAD_LEVELS:
                        dets += detect_all(frac)

        # Filter and merge
        dets = [d for d in dets if d["confidence"] >= conf]
        merged = _drop_fragments(_merge(dets, iou))
        merged.sort(key=lambda d: d["confidence"], reverse=True)
        merged = merged[:max_det]

        objects = [
            {
                "label": d["label"],
                "confidence": round(d["confidence"], 4),
                "bbox": [round(v, 2) for v in d["bbox"]],
            }
            for d in merged
        ]

        elapsed_ms = int((time.time() - start) * 1000)
        return MLResult(
            ok=True,
            output={"objects": objects},
            meta={
                "model": "YOLO11x",
                "version": "1.0",
                "elapsed_ms": elapsed_ms,
                "count": len(objects),
            },
        )
    except Exception as exc:
        log.exception("detect_objects failed")
        return MLResult(ok=False, error=f"{type(exc).__name__}: {exc}")
