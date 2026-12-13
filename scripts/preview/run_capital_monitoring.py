"""Kör kapitalets dagliga bevakning mot den isolerade förhandsmiljön."""

import argparse
import os
import sys
import time as clock
from datetime import UTC, datetime, time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from capital import active_orders, monitoring
from capital.gateway import STOCKHOLM
from services.errors import ServiceError
from utils.preview_environment import TEST_URL, PreviewError, main_checkout, seal_environment


def run(url, moment):
    with active_orders.pilot_session(url, write=True) as session:
        state = active_orders.status(session)
        report = monitoring.daily_scan(session, state, moment)
    covered = sum(item["status"] == "checked" for item in report["coverage"])
    print(f"{report['date']} · {covered}/{len(report['coverage'])} källor · {len(report['portfolio'])} portföljträffar"
          f" · {len(report['candidates'])} bolagsförslag", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="Skapa bevakningsjournalen i pilotens testschema.")
    parser.add_argument("--daily-at", type=time.fromisoformat, metavar="HH:MM", help="Kör dagligen vid svensk lokal tid.")
    args = parser.parse_args()
    if args.daily_at is not None and args.daily_at.tzinfo is not None:
        parser.error("Ange svensk lokal tid utan tidszon.")
    load_dotenv(main_checkout(ROOT) / ".env")
    try:
        seal_environment(os.environ)
        url = os.environ[TEST_URL]
        if args.prepare:
            with active_orders.pilot_session(url, write=True) as session:
                active_orders.status(session)
                monitoring.install(session)
        if args.daily_at is None:
            run(url, datetime.now(UTC))
            return 0
        last_day = None
        while True:
            moment = datetime.now(UTC)
            local = moment.astimezone(STOCKHOLM)
            if local.time() >= args.daily_at and local.date() != last_day:
                run(url, moment)
                last_day = local.date()
            clock.sleep(30)
    except (PreviewError, ServiceError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
