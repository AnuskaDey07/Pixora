"""Queue embed jobs for images missing a current-model embedding."""
from app import create_app
from app.ml.embed import MODEL_NAME
from app.models.image import Image
from app.models.job import Job
from app.services import jobs

with create_app().app_context():
    busy = {
        j.image_id
        for j in Job.query.filter(Job.type == "embed", Job.status.in_(["pending", "running"]))
    }
    queued = 0
    for image in Image.query.all():
        current = image.embedding and image.embedding.model_name == MODEL_NAME
        if current or image.id in busy:
            continue
        job = jobs.create_job(user_id=image.user_id, job_type="embed", image_id=image.id, params={})
        jobs.enqueue_job(job)
        queued += 1
    print(f"queued {queued}")
