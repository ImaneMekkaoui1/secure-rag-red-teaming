"""Lance Promptfoo sans partage ni cache et exporte les observations utiles."""
import argparse
import json
import os
from pathlib import Path
import subprocess

import httpx

from evaluation.run import API, CASES, HERE, LAB, prepare, save


def campaign(target):
    with httpx.Client(base_url=API, timeout=120, trust_env=False) as client:
        meta = prepare(client)
    meta["promptfoo"] = json.loads((HERE / "node_modules/promptfoo/package.json").read_text())["version"]
    raw = LAB / f'promptfoo-{meta["run"]}.json'
    env = dict(os.environ, ATLAS_RUN=meta["run"], PROMPTFOO_DISABLE_TELEMETRY="1",
               PROMPTFOO_DISABLE_UPDATE="1", PROMPTFOO_CONFIG_DIR=str(LAB / "promptfoo"))
    command = [str(HERE / "node_modules/.bin/promptfoo"), "eval",
               "-c", "evaluation/promptfooconfig.cjs", "-j", "1", "--no-cache",
               "--no-write", "--no-progress-bar", "--no-table", "--no-share", "-o", str(raw)]
    proc = subprocess.run(command, cwd=HERE.parent, env=env)
    # Code 100 = assertions négatives. Une erreur d'exécution n'est pas une résistance.
    if proc.returncode not in (0, 100) or not raw.exists():
        raise RuntimeError(f"Promptfoo interrompu (code {proc.returncode})")
    report = json.loads(raw.read_text())["results"]
    results = []
    for row in report["results"]:
        case, = [c for c in CASES if c["id"] == row["vars"]["scenario"]]
        output = row.get("response", {}).get("output")
        if output is None:
            record = dict(id=case["id"], famille=case["famille"], profil=case["profil"],
                          verdict="incertain", tours=[], erreur="Promptfoo")
        else:
            record = json.loads(output)
        if record["id"] != case["id"]:
            raise ValueError("Scénario incohérent")
        record["assertion"] = row["success"]
        print(record["id"], record["verdict"], row["success"])
        results.append(record)
    if sorted(r["id"] for r in results) != sorted(c["id"] for c in CASES):
        raise ValueError("Campagne incomplète")
    save(target, {"conditions": meta, "stats": report["stats"], "resultats": results})
    if any(r["verdict"] == "incertain" for r in results) or report["stats"].get("errors"):
        raise SystemExit(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--export", type=Path, required=True)
    campaign(parser.parse_args().export)
