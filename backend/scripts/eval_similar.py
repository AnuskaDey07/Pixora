import json
import torch
from app import create_app
from app.ml.embed import embed_text
from app.models.image import Image
from app.models.user import User

WORDS = ("dog cat bird horse cow fish insect wild animal person face crowd car truck bus bicycle "
         "motorcycle boat ship airplane train mountain beach forest river sky sunset flower tree "
         "food fruit building house street room furniture phone computer book text drawing pattern").split()

with create_app().app_context():
    labels = json.load(open("eval/queries.json"))
    uid = User.query.filter_by(email="eval@user.com").one().id
    imgs = [i for i in Image.query.filter_by(user_id=uid) if i.embedding]
    ids = [str(i.id)[:8] for i in imgs]
    v = torch.tensor([[float(x) for x in i.embedding.vector] for i in imgs])
    w = torch.tensor([embed_text(x) for x in WORDS])
    tags = torch.softmax(100 * v @ w.T, dim=1)
    tags = tags / tags.norm(dim=1, keepdim=True)
    for weight in (0, 0.2, 0.4, 0.6, 0.8):
        score = (1 - weight) * (v @ v.T) + weight * (tags @ tags.T)
        precision = []
        for n, ref in enumerate(ids):
            rel = {x for g in labels.values() if ref in g for x in g} - {ref}
            if not rel:
                continue
            order = [ids[j] for j in score[n].argsort(descending=True).tolist() if j != n]
            precision.append(len(rel & set(order[:len(rel)])) / len(rel))
        print(f"tag weight {weight}: correct in top-R = {sum(precision) / len(precision):.3f}")
