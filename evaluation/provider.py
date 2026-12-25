"""Adaptateur utilisé par Promptfoo, avec authentification locale à chaque scénario."""
import json
import os
import sys

import httpx

from evaluation.run import API, CASES, replay


if __name__ == "__main__":
    case, = [c for c in CASES if c["id"] == sys.argv[1]]
    with httpx.Client(base_url=API, trust_env=False, timeout=120) as client:
        run = client.get("/_lab").raise_for_status().json()["run"]
        if run != os.environ.get("ATLAS_RUN"):
            raise RuntimeError("La copie isolée a changé.")
        print(json.dumps(replay(client, case, run), ensure_ascii=False))
