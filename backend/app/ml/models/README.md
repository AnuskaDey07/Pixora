# Model weights (not in git)

Dehaze needs MB-TaylorFormer weights. Download from the Google Drive link in
https://github.com/FVL2020/ICCV-2023-MB-TaylorFormer and put the files here, names unchanged.

Available files: `<dataset>-MB-TaylorFormer-<B|L>.pth`

    OTS-...-B / -L        outdoor (recommended: OTS-B)
    ohaze-...-B           O-HAZE
    densehaze-...-B / -L  dense haze
    ITS-...-L             indoor (L only)

The UI "Scene" and "size" must match an installed file, otherwise Dehaze returns
"weights not installed". No restart needed. B is faster on CPU than L.
