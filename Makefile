.PHONY: setup run rebuild run-light status clean clean-deep disk

setup:
	./setup.sh

# Smart start: builds only what changed, starts only what is not already running.
run:
	./start.sh

# Force-rebuild every image (use after changing a Dockerfile or if something is stale).
rebuild:
	./start.sh --rebuild

# Quick light-only dev (no ML workers).
run-light:
	./start.sh --no-ml --no-stripe

status:
	docker compose --profile ml ps

# Free disk safely (old images, stopped containers, old build cache). Keeps your data.
clean:
	./scripts/docker-cleanup.sh

# Free as much as possible (next build is slower). Still keeps your data.
clean-deep:
	./scripts/docker-cleanup.sh --deep

# Just show where the disk space is going.
disk:
	./scripts/docker-cleanup.sh --report
