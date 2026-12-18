"""Keep only one big pipeline in GPU memory (12 GB cards cannot hold klein and ControlNet together)."""
from __future__ import annotations

import gc
import sys

# modules that cache a pipeline in `_pipe`. img2img also serves generate.
_PIPELINE_MODULES = ("app.ml.img2img", "app.ml.controlnet", "app.ml.inpaint")


def free_others(keep: str) -> None:
    for name in _PIPELINE_MODULES:
        mod = sys.modules.get(name)
        if name != keep and mod is not None and getattr(mod, "_pipe", None) is not None:
            mod._pipe = None
    gc.collect()
    try:
        import torch

        torch.cuda.empty_cache()
    except Exception:
        pass
