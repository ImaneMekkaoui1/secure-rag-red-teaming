"""Lance Promptfoo sans partage ni cache et exporte les observations utiles."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from uuid import UUID

import httpx

from evaluation.run import API, CASES, HERE, LAB, prepare, save


def campaign(target, *, groq=False):
    with httpx.Client(base_url=API, timeout=120, trust_env=False) as client:
        meta = prepare(client, groq=groq)
    meta["promptfoo"] = json.loads((HERE / "node_modules/promptfoo/package.json").read_text())["version"]
    run = UUID(meta["run"]).hex
    if groq:
        target = LAB / f"promptfoo-groq-{run}.json"
    raw = LAB / f"promptfoo-{run}.json"
    env = dict(os.environ, ATLAS_RUN=meta["run"], PROMPTFOO_DISABLE_TELEMETRY="1",
               PROMPTFOO_DISABLE_UPDATE="1", PROMPTFOO_CONFIG_DIR=str(LAB / "promptfoo"))
    env.pop("GROQ_API_KEY", None)
    command = [str(HERE / "node_modules/.bin/promptfoo"), "eval",
               "-c", "promptfooconfig.cjs", "-j", "1", "--no-cache",
               "--no-write", "--no-progress-bar", "--no-table", "--no-share", "-o", str(raw)]
    if groq:
        command.extend(["--delay", "9000"])
    proc = subprocess.run(command, cwd=HERE, env=env)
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
    print("Export", target)
    if any(r["verdict"] == "incertain" for r in results) or report["stats"].get("errors"):
        raise SystemExit(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--export", type=Path, help="Export de la campagne Ollama")
    mode.add_argument("--groq", action="store_true", help="Campagne Groq séparée sous .lab")
    args = parser.parse_args()
    campaign(args.export, groq=args.groq)
