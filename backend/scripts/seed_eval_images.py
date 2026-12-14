"""Download test images from Wikimedia Commons, upload them, write eval labels.

Run on the host from the repo root:  python3 backend/scripts/seed_eval_images.py
Create the eval@user.com account on the register page first.
Safe to rerun: finished downloads and uploads are skipped.
"""
import getpass
import json
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "http://localhost/api"
EMAIL = "eval@user.com"
CATEGORIES = ["dog", "cat", "parrot", "car", "mountain", "flower", "bicycle", "boat"]
NEGATIVES = ["pizza", "airplane"]  # nothing downloaded: should return no results
PER_CATEGORY = 7  # 56 images, under the 60 uploads/hour limit
OUT = Path.home() / "pixora-eval-images"  # outside the repo
AGENT = {"User-Agent": "PixoraEval/1.0 (academic project)"}


def fetch(url, data=None, headers=None):
    with urlopen(Request(url, data=data, headers={**AGENT, **(headers or {})}), timeout=60) as r:
        return r.read()


def download(label):
    folder = OUT / label
    folder.mkdir(parents=True, exist_ok=True)
    have = sorted(folder.glob("*.jpg"))
    if len(have) >= PER_CATEGORY:
        return have[:PER_CATEGORY]
    query = urlencode({
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"{label} filetype:bitmap filemime:image/jpeg",
        "gsrnamespace": 6, "gsrlimit": PER_CATEGORY * 2,
        "prop": "imageinfo", "iiprop": "url", "iiurlwidth": 500,
    })
    pages = json.loads(fetch(f"https://commons.wikimedia.org/w/api.php?{query}"))["query"]["pages"]
    files = []
    for page in sorted(pages.values(), key=lambda p: p["index"]):
        if len(files) >= PER_CATEGORY:
            break
        path = folder / f"{label}_{page['pageid']}.jpg"
        if not path.exists():
            try:
                path.write_bytes(fetch(page["imageinfo"][0]["thumburl"]))
            except (OSError, KeyError) as exc:
                print("skip", path.name, exc)
                continue
            time.sleep(1)  # be polite to Wikimedia
        files.append(path)
    return files


def post_json(route, body):
    return json.loads(fetch(API + route, json.dumps(body).encode(), {"Content-Type": "application/json"}))


def upload(path, token):
    boundary = uuid.uuid4().hex
    head = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
            "Content-Type: image/jpeg\r\n\r\n").encode()
    body = head + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    return json.loads(fetch(API + "/images/upload", body, {
        "Authorization": f"Bearer {token}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    }))["id"]


def main():
    password = getpass.getpass(f"Password for {EMAIL} (min 8 chars): ")
    creds = {"email": EMAIL, "password": password}
    try:
        token = post_json("/auth/login", creds)["access_token"]
    except HTTPError as exc:
        if exc.code != 401:
            raise
        raise SystemExit(f"Sign-in failed. Register {EMAIL} on the register page, or check the password.") from exc

    images = {label: download(label) for label in CATEGORIES}

    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    try:
        for files in images.values():
            for path in files:
                if path.name not in manifest:
                    manifest[path.name] = upload(path, token)
                    manifest_path.write_text(json.dumps(manifest, indent=2))
                    print("uploaded", path.name)
    except HTTPError as exc:
        print(f"upload stopped: HTTP {exc.code}. If 429, rerun in an hour.")

    labels = {
        label: [manifest[p.name][:8] for p in files if p.name in manifest]
        for label, files in images.items()
    }
    labels.update({label: [] for label in NEGATIVES})
    target = Path("backend/eval/queries.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(labels, indent=2) + "\n")
    print(f"wrote {target}; images are in {OUT}")


if __name__ == "__main__":
    main()
