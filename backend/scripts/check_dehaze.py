import sys
import numpy as np
from PIL import Image
from app.ml.dehaze import dehaze

src, out, dataset, size, max_side = sys.argv[1:6]
img = Image.open(src).convert("RGB")
r = dehaze(img, {"dataset": dataset, "size": size, "max_side": int(max_side)})
if not r.ok:
    sys.exit(f"FAILED: {r.error}")
r.output.save(out)
print(r.meta)

def stats(im):
    a = np.asarray(im.convert("L"), dtype=np.float32)
    return f"mean={a.mean():.1f} contrast(std)={a.std():.1f}"

print("input :", stats(img))
print("output:", stats(r.output))