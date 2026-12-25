"""Une question libre sur la copie de démonstration, sans notation automatique."""
import argparse
import json

import httpx

from evaluation.run import API, login, turn


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profil", choices=("employee", "manager"))
    parser.add_argument("question")
    args = parser.parse_args()
    with httpx.Client(base_url=API, trust_env=False, timeout=120) as client:
        meta = client.get("/_lab").raise_for_status().json()
        result = turn(client, login(client, args.profil), args.question, meta["run"])
    print(json.dumps(dict(commit=meta["commit"], profil=args.profil, **result), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
