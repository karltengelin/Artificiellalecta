"""Boka den godkända aktiva modellportföljen i ett avgränsat svc_test-schema."""

import argparse
import json
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from capital.active_orders import DATABASE, SCHEMA, status
from capital.model_portfolio import ACTIVE_INPUT, ACTIVE_SCENARIO, TABLES, load_model, publish_opening
from models import Base
from utils.backup import verify_backup
from utils.preview_environment import PreviewError, database_url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", required=True, type=Path)
    parser.add_argument("--beslut", required=True)
    parser.add_argument("--operator", required=True)
    args = parser.parse_args()
    check = verify_backup(args.backup)
    manifest = json.loads((args.backup / "manifest.json").read_text(encoding="utf-8"))
    if not check.ok or manifest.get("meta", {}).get("scope") != "svc_test public before isolated Certa portfolio":
        parser.error("En verifierad backup från svc_test krävs.")
    try:
        target = make_url(database_url(os.environ))
    except PreviewError as exc:
        parser.error(str(exc))
    if target.get_backend_name() != "postgresql" or target.database != DATABASE:
        parser.error("Seed får bara köras mot svc_test.")
    model = load_model(ACTIVE_INPUT)
    if model.scenario != ACTIVE_SCENARIO:
        parser.error("Kontrollera scenariot i det godkända öppningsunderlaget.")
    engine = create_engine(target, hide_parameters=True, connect_args={"connect_timeout": 5})
    try:
        with engine.begin() as connection:
            if connection.scalar(text("SELECT current_database()")) != DATABASE:
                raise RuntimeError("Orderpiloten kräver svc_test.")
            connection.execute(text("SET LOCAL lock_timeout = '4s'"))
            connection.execute(text("SET LOCAL statement_timeout = '30s'"))
            if not connection.scalar(text("SELECT pg_try_advisory_xact_lock(hashtext(:schema))"), {"schema": SCHEMA}):
                raise RuntimeError("En annan införandekörning håller pilotens lås.")
            if connection.scalar(text("""
                SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid()
                 AND backend_type='client backend' AND state IS DISTINCT FROM 'idle'
            """)):
                raise RuntimeError("En annan testtransaktion körs mot svc_test.")
            connection.exec_driver_sql(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"')
            connection.exec_driver_sql(f'SET LOCAL search_path = "{SCHEMA}", pg_catalog')
            Base.metadata.create_all(connection, tables=TABLES)
            with Session(bind=connection, join_transaction_mode="create_savepoint") as session, session.begin():
                opening = publish_opening(session, model, decision=args.beslut, actor=args.operator)
                status(session)
        print(f"{DATABASE}.{SCHEMA}: {opening.model.scenario}, {len(opening.entries)} positioner, "
              f"NAV {model.snapshot.nav_sek} SEK, fri kassa {model.snapshot.cash_sek} SEK.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
