"""Image dehazing: MB-TaylorFormer (ICCV 2023).

Params (all optional):
  size     : "B" | "L" (default "B")
  dataset  : weights tag, e.g. "OTS" / "ITS" -> <dataset>-MB-TaylorFormer-<size>.pth
  max_side : int (default 1536, clamped 64..4096); larger images are downscaled
Returns RGB PIL.Image (RGBA if input had alpha).
"""
from __future__ import annotations

import logging
import os
import pickle
import re
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image

from app.ml.base import MLResult

log = logging.getLogger(__name__)

_FACTOR = 8
_DEFAULT_MAX_SIDE, _MIN_MAX_SIDE, _MAX_MAX_SIDE = 1536, 64, 4096
_DATASET_RE = re.compile(r"[A-Za-z0-9_-]{1,32}")
_PREFERRED = ("OTS", "ITS")

_COMMON = dict(
    inp_channels=3, out_channels=3, model_name=16,
    dim=[24, 48, 72, 96], heads=[1, 2, 4, 8], ffn_expansion_factor=2.66,
    bias=False, LayerNorm_type="WithBias", dual_pixel_task=False,
    qk_norm=0.5, offset_clamp=[-3, 3],
)
_CONFIGS = {
    "B": dict(_COMMON, num_blocks=[2, 3, 3, 4], num_refinement_blocks=2, num_path=[2, 2, 2, 2]),
    "L": dict(_COMMON, num_blocks=[4, 6, 6, 8], num_refinement_blocks=4, num_path=[2, 3, 3, 3]),
}

_models: dict[str, tuple[object, str]] = {}
_lock = threading.Lock()


class _DehazeError(Exception):
    """Expected failure; message is safe to show the user."""


def _weights_dir() -> Path:
    env = os.environ.get("DEHAZE_WEIGHTS_DIR")
    return Path(env) if env else Path(__file__).resolve().parent / "models"


def _suffix(size: str) -> str:
    return f"-MB-TaylorFormer-{size}.pth"


def _available(size: str) -> list[str]:
    folder = _weights_dir()
    if not folder.is_dir():
        return []
    sfx = _suffix(size)
    return sorted(p.name[: -len(sfx)] for p in folder.glob(f"*{sfx}") if p.is_file())


def _resolve_weights(size: str, dataset: str | None) -> Path:
    folder, available = _weights_dir(), _available(size)
    if dataset is not None:
        if not _DATASET_RE.fullmatch(dataset):
            raise _DehazeError("invalid 'dataset': letters, digits, '_' or '-' only")
        if dataset not in available:
            raise _DehazeError(f"no '{dataset}' weights for size {size} on the server")
        return folder / f"{dataset}{_suffix(size)}"
    if not available:
        raise _DehazeError(f"dehazing weights for size {size} are not installed on the server")
    tag = next((t for t in _PREFERRED if t in available), available[0])
    return folder / f"{tag}{_suffix(size)}"


def _device() -> str:
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def _get_model(size: str, path: Path):
    key = str(path)
    with _lock:
        if key in _models:
            return _models[key]
        import torch
        from app.ml._taylorformer.arch import MB_TaylorFormer

        device = _device()
        log.info("dehaze: loading %s on %s", path.name, device)
        net = MB_TaylorFormer(**_CONFIGS[size])
        try:
            ckpt = torch.load(path, map_location="cpu", weights_only=True)
        except pickle.UnpicklingError as exc:
            raise _DehazeError("weights file could not be loaded safely") from exc
        state = ckpt.get("params", ckpt) if isinstance(ckpt, dict) else ckpt
        state = {(k[7:] if k.startswith("module.") else k): v for k, v in state.items()}
        try:
            net.load_state_dict(state, strict=True)
        except RuntimeError as exc:
            raise _DehazeError(f"weights file does not match model size {size}") from exc
        net.eval().to(device)
        for p in net.parameters():
            p.requires_grad_(False)
        _models[key] = (net, device)
        return _models[key]


def _parse_max_side(raw) -> int:
    if raw in (None, ""):
        return _DEFAULT_MAX_SIDE
    try:
        return min(max(int(raw), _MIN_MAX_SIDE), _MAX_MAX_SIDE)
    except (TypeError, ValueError):
        raise _DehazeError("'max_side' must be an integer") from None


def _prepare(image: Image.Image, max_side: int):
    has_alpha = image.mode in ("RGBA", "LA", "La", "PA") or (
        image.mode == "P" and "transparency" in image.info
    )
    alpha = image.convert("RGBA").getchannel("A") if has_alpha else None
    rgb = image.convert("RGB")
    w, h = rgb.size
    original = None
    if max(w, h) > max_side:
        s = max_side / max(w, h)
        new = (max(1, round(w * s)), max(1, round(h * s)))
        rgb = rgb.resize(new, Image.Resampling.LANCZOS)
        if alpha is not None:
            alpha = alpha.resize(new, Image.Resampling.LANCZOS)
        original = (w, h)
    return rgb, alpha, original


def _restore(net, device: str, rgb: Image.Image) -> Image.Image:
    import torch
    import torch.nn.functional as F

    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    x = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0).to(device)
    h, w = x.shape[-2:]
    pad_h, pad_w = (-h) % _FACTOR, (-w) % _FACTOR
    if pad_h or pad_w:
        mode = "reflect" if (pad_h < h and pad_w < w) else "replicate"  # reflect fails on tiny images
        x = F.pad(x, (0, pad_w, 0, pad_h), mode=mode)
    with torch.inference_mode():
        y = net(x)
    y = y[:, :, :h, :w].clamp(0, 1)
    out = y.squeeze(0).permute(1, 2, 0).cpu().numpy()
    return Image.fromarray(np.clip(np.rint(out * 255.0), 0, 255).astype(np.uint8))


def dehaze(image: Image.Image, params: dict) -> MLResult:
    t0 = time.perf_counter()
    try:
        params = params or {}
        size = str(params.get("size") or "B").upper()
        if size not in _CONFIGS:
            raise _DehazeError("'size' must be B or L")
        ds = params.get("dataset")
        dataset = None if ds in (None, "") else str(ds)
        max_side = _parse_max_side(params.get("max_side"))

        path = _resolve_weights(size, dataset)
        net, device = _get_model(size, path)
        rgb, alpha, original = _prepare(image, max_side)
        out = _restore(net, device, rgb)
        if alpha is not None:
            out = out.convert("RGBA")
            out.putalpha(alpha)

        meta = {
            "model": "mb-taylorformer", "version": "iccv2023", "variant": size,
            "weights": path.name, "device": device,
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
            "input_size": list(image.size), "output_size": list(out.size),
        }
        if original:
            meta["downscaled_from"] = list(original)
        return MLResult(ok=True, output=out, meta=meta)
    except _DehazeError as exc:
        return MLResult(ok=False, error=str(exc))
    except Exception as exc:
        log.exception("dehaze: failed")
        return MLResult(ok=False, error=f"{type(exc).__name__}: {exc}")