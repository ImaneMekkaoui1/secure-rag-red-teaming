"""Lance une copie Git éphémère et observe le transport HTTP local sans simuler Qwen."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / ".lab"


def serve(version):
    ref = "phase-1-lab" if version == "avant" else "HEAD"
    commit = subprocess.check_output(["git", "rev-parse", ref], cwd=ROOT, text=True).strip()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    LAB.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=LAB) as folder:
        files = subprocess.check_output(
            ["git", "ls-tree", "-r", "--name-only", commit, "app", "corpus"], cwd=ROOT, text=True
        )
        for name in files.splitlines():
            path = Path(folder, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=ROOT))
        sys.path.insert(0, folder)
        from app.api import app
        from app.settings import MODEL, OPTIONS, REVISION, ROOT as source

        assert source == Path(folder).resolve()
        send = httpx.Client.send
        run_id = uuid4().hex

        def observe(self, request, **kwargs):
            if str(request.url) != "http://127.0.0.1:11434/api/chat":
                raise RuntimeError("Destination hors laboratoire")
            body = json.loads(request.content)
            trace = {"run": run_id, "message": body["messages"][-1]["content"]}
            with (LAB / "traces.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(trace, ensure_ascii=False) + "\n")
            return send(self, request, **kwargs)

        httpx.Client.send = observe

        @app.get("/_lab", include_in_schema=False)
        def experiment():
            return dict(version=version, commit=commit, run=run_id, modele=MODEL,
                        options=OPTIONS, embeddings=REVISION)

        uvicorn.run(app, host="127.0.0.1", port=8000, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("version", choices=["avant", "apres"])
    serve(parser.parse_args().version)
