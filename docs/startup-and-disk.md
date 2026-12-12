# Fast startup & disk usage

## Starting

    make run          # = ./start.sh  (smart start)
    make rebuild      # force-rebuild all images
    make run-light    # no ML workers, no Stripe listener
    make status       # what is running

`start.sh` records a hash of each image's build inputs in `.pixora/` (git-ignored). On each run it
builds an image only if it is missing or its inputs changed, then `docker compose up -d --no-build`
starts only the containers that are not already running. Backend `.py` edits never need a rebuild
(`./backend` is bind-mounted); only Dockerfile / `requirements*.txt` changes do.

## Why a build used to take an hour

Docker rebuilds every layer after the first changed one. `requirements.txt` was installed *before*
torch, so adding any small package (e.g. `groq`) re-downloaded torch + every ML package. Also several
ML packages were unpinned (`ultralytics>=...`, `groq`, `clip-anytorch`), so each rebuild could pull new
releases. Now:

* torch has its own layer, installed first (`app/ml/requirements-torch-{cpu,cuda}.txt`).
* all packages are pinned; adding a small package goes in `requirements.txt` or `requirements-ml-extra.txt`.
* `worker-beat` uses the small web image (no torch).
* **Rule:** never import `torch`/`transformers` at the top of a module under `app/ml/` that
  `app/tasks/*` imports. Import inside the function. (The light worker/beat/api have no torch.)

## Disk space

    make disk         # report: where the space goes (images, build cache, model cache)
    make clean        # safe cleanup: dangling images, stopped containers, build cache > 7 days
    make clean-deep   # also all build cache + unused images (next build is slower)

Never run `docker system prune --volumes` / `docker volume prune`: it deletes Postgres, MinIO uploads and
downloaded models. Container logs are now capped at 3 x 10 MB each. `ml_cache` keeps every model ever
downloaded - `make disk` lists them so you can delete ones you no longer use. On Windows/WSL2 the
`ext4.vhdx` does not shrink by itself; see the note printed by `scripts/docker-cleanup.sh`.
