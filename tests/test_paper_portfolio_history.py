"""Låst underlag, kunskapstidpunkt och historisk återspelning i demo."""

import csv
import json
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from services.errors import InvalidInputError
from services.paper_portfolio import propose_rebalance
from simulation import paper_portfolio_history as history
from simulation.paper_portfolio_month import (
    DECISION_DAY,
    demo_prices,
    opening_portfolio,
)

LOCKED_FILE = Path(__file__).resolve().parents[1] / "data/examples/paper_nav_2025_10.json"


def price_input(tmp_path, edit_rows):
    data = json.loads(LOCKED_FILE.read_text(encoding="utf-8"))["data"]
    rows = data["quotes"]
    edit_rows(rows)
    csv_path = tmp_path / "prices.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(history.CSV_FIELDS)
        writer.writerows(rows)
    return csv_path, data["workbook_sha256"]


def test_historical_approval_and_replay():
    preview = history.run_historical_month(LOCKED_FILE)
    assert preview["status"] == "waiting_approval"
    assert preview["scope"] == "diagnostic" and preview["placement_mandate"] is False
    assert "trade_receipts" not in preview
    assert {quote["observed_at"][:10] for quote in preview["decision_prices"].values()} == {"2025-10-10"}
    approval = preview["proposal"]["checksum"]
    result = history.run_historical_month(LOCKED_FILE, approval, "kontrolloperator")
    assert history.run_historical_month(LOCKED_FILE, approval, "kontrolloperator") == result
    assert result["status"] == "completed"
    assert result["closing_nav_sek"] == Decimal("101531.35")
    assert result["net_month_return"] == Decimal("0.0153135")
    assert result["reference_month_return"].quantize(Decimal("0.00000001")) == Decimal("0.01581407")
    assert len(result["daily"]) == 23
    assert len(result["trade_receipts"]) == 3
    for receipt in result["trade_receipts"]:
        assert receipt["approval_basis"] == {
            "group_hash": approval,
            "guideline_hash": preview["policy_sha256"],
            "market_data_sha256": preview["market_data_sha256"],
        }
        assert receipt["trade_date"] == date(2025, 10, 16)
        assert receipt["settlement_date"] == "2025-10-21"
        assert receipt["execution_price"]["available_at"] == receipt["recorded_at"]
        assert receipt["approved_at"].isoformat() < receipt["execution_price"]["observed_at"] < receipt["recorded_at"]
        assert receipt["decision_price"] == preview["decision_prices"][receipt["instrument"]]
    daily = {row["as_of"].date(): row for row in result["daily"]}
    assert daily[date(2025, 10, 20)]["receivable_sek"] == Decimal("580.31")
    assert daily[date(2025, 10, 20)]["payable_sek"] == Decimal("6504.24")
    assert daily[date(2025, 10, 21)]["receivable_sek"] == daily[date(2025, 10, 21)]["payable_sek"] == 0


def test_import_canonicalizes_row_order(tmp_path):
    csv_path, workbook_hash = price_input(tmp_path, list.reverse)
    output = tmp_path / "locked.json"
    assert history.freeze_prices(csv_path, output, workbook_hash) == history.load_locked_prices(LOCKED_FILE).checksum
    assert output.read_text(encoding="utf-8") == LOCKED_FILE.read_text(encoding="utf-8")
    with pytest.raises(InvalidInputError, match="Prisimporten kunde inte slutföras"):
        history.freeze_prices(csv_path, output, workbook_hash)
    assert output.read_text(encoding="utf-8") == LOCKED_FILE.read_text(encoding="utf-8")


@pytest.mark.parametrize(("edit_rows", "message"), [
    (lambda rows: rows.pop(), "Obligatorisk kurs saknas"),
    (lambda rows: rows[0].__setitem__(2, "EUR"), "Fel valuta"),
    (lambda rows: rows.append(rows[0][:3] + ["123.45"]), "Motsägande kurser"),
    (lambda rows: rows.append(rows[0]), "Dubbel kursrad"),
])
def test_invalid_import_stops_before_freeze(tmp_path, edit_rows, message):
    csv_path, workbook_hash = price_input(tmp_path, edit_rows)
    locked_path = tmp_path / "locked.json"
    with pytest.raises(InvalidInputError, match=message):
        history.freeze_prices(csv_path, locked_path, workbook_hash)
    assert not locked_path.exists()


def test_tampered_lock_is_rejected(tmp_path):
    data = json.loads(LOCKED_FILE.read_text(encoding="utf-8"))
    data["data"]["quotes"][0][3] = "99.99"
    locked_path = tmp_path / "locked.json"
    locked_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(InvalidInputError, match="kontrollsumma stämmer inte"):
        history.run_historical_month(locked_path)


def test_future_price_changes_lock_but_not_proposal_terms(tmp_path):
    initial = history.run_historical_month(LOCKED_FILE)

    def edit_future_price(rows):
        assert rows[-1][1] == "2025-10-31"
        rows[-1][3] = "400.01"

    csv_path, workbook_hash = price_input(tmp_path, edit_future_price)
    locked_path = tmp_path / "locked.json"
    history.freeze_prices(csv_path, locked_path, workbook_hash)
    changed = history.run_historical_month(locked_path)
    assert initial["decision_prices"] == changed["decision_prices"]
    assert initial["proposal"]["before"] == changed["proposal"]["before"]
    assert initial["proposal"]["orders"] == changed["proposal"]["orders"]
    with pytest.raises(InvalidInputError, match="exakta förslaget"):
        history.run_historical_month(locked_path, initial["proposal"]["checksum"], "kontrolloperator")


def test_policy_version_is_bound_to_approval(tmp_path, monkeypatch):
    approval = history.run_historical_month(LOCKED_FILE)["proposal"]["checksum"]
    guideline = tmp_path / "SD-KAP-001.md"
    original = history.GUIDELINE_PATH.read_text(encoding="utf-8")
    guideline.write_text(original + "\nÄndrad text\n", encoding="utf-8")
    monkeypatch.setattr(history, "GUIDELINE_PATH", guideline)
    with pytest.raises(InvalidInputError, match="exakta förslaget"):
        history.run_historical_month(LOCKED_FILE, approval, "kontrolloperator")
    guideline.write_text(original.replace("**Version:** 0.1", "**Version:** 0.2"), encoding="utf-8")
    with pytest.raises(InvalidInputError, match="kräver beslutsutkastet SD-KAP-001 v0.1"):
        history.run_historical_month(LOCKED_FILE)


def test_proposal_rejects_observed_but_unavailable_price():
    prices = demo_prices(DECISION_DAY)
    quote = prices["TEST-RANTA"]
    decision = quote.observed_at + timedelta(hours=1)
    prices[quote.instrument] = replace(quote, available_at=decision + timedelta(minutes=1))
    with pytest.raises(InvalidInputError, match="Giltig stängningskurs saknas"):
        propose_rebalance(opening_portfolio(), prices, decision)
