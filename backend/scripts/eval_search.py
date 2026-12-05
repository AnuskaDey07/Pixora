"""Score search against labelled queries: python scripts/eval_search.py EMAIL"""
import json
import sys

from app import create_app
from app.api.search import MIN_TEXT_SCORE, TEXT_SCORE_MARGIN
from app.extensions import db
from app.ml.embed import embed_text
from app.models.embedding import Embedding
from app.models.image import Image
from app.models.user import User

with create_app().app_context():
    user = User.query.filter_by(email=sys.argv[1]).one()
    with open("eval/queries.json") as f:
        labels = json.load(f)
    for query, relevant in labels.items():
        dist = Embedding.vector.cosine_distance(embed_text(query)).label("d")
        rows = (db.session.query(Image.id, Image.filename, dist).join(Embedding)
                .filter(Image.user_id == user.id).order_by(dist).limit(20).all())
        cutoff = max(MIN_TEXT_SCORE, 1 - rows[0].d - TEXT_SCORE_MARGIN) if rows else 0
        kept = [str(r.id)[:8] for r in rows if 1 - r.d >= cutoff]
        hits = len(set(kept) & set(relevant))
        precision = f"{hits / len(kept):.2f}" if kept else "-"
        recall = f"{hits / len(relevant):.2f}" if relevant else "-"
        print(f"\n== {query}: kept={len(kept)} precision={precision} recall={recall}")
        for r in rows[:8]:
            iid = str(r.id)[:8]
            mark = "*" if iid in relevant else " "
            print(f" {mark} {1 - r.d:.3f} {iid} {r.filename}")
