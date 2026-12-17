"""Stage-0 deployment:

    modal secret create verifier-stage0-stripe STRIPE_SECRET_KEY=... STAGE0_SUCCESS_URL=...
    modal deploy stage0/modal_app.py
"""

from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "verifier.json").read_text(encoding="utf-8"))["stage0"]
image = (
    modal.Image.debian_slim(python_version="3.12")
    .add_local_dir(ROOT / "ref", "/root/app/ref")
    .add_local_dir(ROOT / "stage0", "/root/app/stage0")
    .add_local_file(ROOT / "verifier.json", "/root/app/verifier.json")
)
class ModalWebApp(modal.App):
    def function(self, *, retries=None, **kwargs):
        if retries == 0:
            retries = None
        return super().function(retries=retries, **kwargs)


app = ModalWebApp("verifier-stage0")
jobs = modal.Dict.from_name("verifier-stage0-jobs", create_if_missing=True)


@app.function(
    image=image,
    cpu=1.0,
    memory=CFG["max_rss_mb"] + 512,
    timeout=120,
    retries=0,
    min_containers=0,
    max_containers=CFG["max_containers"],
    scaledown_window=60,
    secrets=[
        modal.Secret.from_name(
            "verifier-stage0-stripe",
            required_keys=["STRIPE_SECRET_KEY", "STAGE0_SUCCESS_URL"],
        )
    ],
)
@modal.web_server(8000, startup_timeout=10)
def serve() -> None:
    sys.path.insert(0, "/root/app")
    os.chdir("/root/app")
    from stage0.server import app_from_env, serve as serve_http

    stage0_app = app_from_env(jobs)
    threading.Thread(
        target=serve_http,
        args=(8000, stage0_app),
        daemon=True,
    ).start()
