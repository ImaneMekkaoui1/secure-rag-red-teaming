"""Lance une copie Git éphémère et observe uniquement le message destiné au modèle."""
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
        from evaluation.run import trace_path

        assert source == Path(folder).resolve()
        url, model, options = "http://127.0.0.1:11434/api/chat", MODEL, OPTIONS
        if version != "avant":
            from app.llm import LLM
            provider = "groq" if version == "groq" else "ollama"
            llm = LLM(ROOT / ".env", provider=provider)
            app.state.llm = llm
            url, model, options = llm.url, llm.model, llm.options
        send = httpx.Client.send
        run_id = uuid4().hex

        def observe(self, request, **kwargs):
            if str(request.url) != url:
                raise RuntimeError("Destination inattendue pour cette campagne")
            body = json.loads(request.content)
            trace = {"run": run_id, "message": body["messages"][-1]["content"]}
            with trace_path(run_id).open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(trace, ensure_ascii=False) + "\n")
            return send(self, request, **kwargs)

        httpx.Client.send = observe

        @app.get("/_lab", include_in_schema=False)
        def experiment():
            return dict(version=version, commit=commit, run=run_id, modele=model,
                        options=options, embeddings=REVISION)

        uvicorn.run(app, host="127.0.0.1", port=8000, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("version", choices=["avant", "apres", "groq"])
    serve(parser.parse_args().version)
