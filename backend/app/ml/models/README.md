# Model weights (dehaze)

The MB-TaylorFormer dehaze weights are **tracked in git** (about 63 MB in total), so a
plain `git pull` is all you need. No manual download.

Files: `<dataset>-MB-TaylorFormer-<B|L>.pth`

    OTS-...-B             outdoor (recommended)
    ohaze-...-B           O-HAZE
    densehaze-...-B       dense haze
    ITS-...-L             indoor (L only)

The UI "Scene" and "size" must match a file in this folder, otherwise Dehaze returns
"weights not installed". No restart needed. B is faster on CPU than L.

## Rules

- `.gitignore` ignores weights everywhere else in the repo (`*.pt`, `*.pth`, `*.onnx`,
  `*.safetensors`), but `.pt` and `.pth` files inside this folder are un-ignored. Only
  put the dehaze weights here.
- Every changed weight file is stored in git history forever. Replace them rarely, and
  keep each file well under GitHub's 100 MB limit.
- All other models (YOLO, rembg, CLIP, Hugging Face) download automatically on first
  use into the `ml_cache` Docker volume and are not stored here.
- Original weights: https://github.com/FVL2020/ICCV-2023-MB-TaylorFormer (Google Drive link).
