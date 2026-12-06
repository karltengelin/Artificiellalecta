"""Kör kapitalteamets morgonbevakning en gång i en lokal Demo-arbetsyta."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from pydantic import ValidationError

from capital.report_case import atlas_access, workspace_path
from capital.watch import CapitalWatch, WatchInput
from capital.workspace import CapitalWorkspace
from services.errors import ServiceError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo-db", type=Path, required=True, help="Sökväg till Demo-databasen som kapitalarkivet hör till")
    parser.add_argument("--operator", required=True, help="Operatörens id i Demo")
    parser.add_argument("--input", type=Path, required=True, help="Lokal syntetisk bevakningsfil")
    parser.add_argument("--snapshot", required=True, help="Namnet på bevakningsfilens låsta källbild")
    parser.add_argument("--run-id", required=True, help="UUID för körningen. Återanvänd vid omförsök.")
    args = parser.parse_args()
    try:
        feed = json.loads(args.input.read_bytes())
        inputs = WatchInput.model_validate({"plan": feed["plan"], **feed["snapshots"][args.snapshot]})
        watch = CapitalWatch(CapitalWorkspace(workspace_path(args.demo_db)))
        receipt = watch.run(atlas_access(args.operator, "operator"), args.run_id, inputs)
    except (KeyError, OSError, ServiceError, ValidationError, json.JSONDecodeError) as exc:
        parser.exit(2, f"Morgonbevakningen kunde inte köras. {exc}\n")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
