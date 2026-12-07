"""Källuttag från paket A/B och ett underlag för befintligt AVK-förslag."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from capital.month import CashFlow, Funding, MonthError, ZERO, verify_month
from models import BankEvent, LedgerBatch, PaymentAllocation, PayoutReceipt
from services import capital_ledger as ledger
from services import death_reports, payout_orders, pension_claims, valuation_bases
from services.ledger_premiums import premium_intake
from services.valuation_extract import month_end
from utils.checksums import canonical_hash


@dataclass(frozen=True)
class Transfer:
    origin: str
    reference: str
    settlement: date
    amount_sek: Decimal


def opening_funding(session: Session, month: date, transfer: Transfer, suspense_sek: Decimal, suspense_ref: str):
    day = month - timedelta(days=1)
    batch = ledger.effective_batch(session, day) or ledger.opening_batch(session)
    if batch is None or batch.period_end != day or transfer.origin != batch.checksum or transfer.settlement != day:
        raise MonthError("Startöverföringen måste avse den avstämda journalen vid ingående periodgräns.")
    if batch.kind == ledger.OPENING_KIND:
        ledger.verify_opening(session, batch)
    else:
        from services.month_close import verify_month as verify_close

        verify_close(session, batch)
    insurance = sum((track.balance for track in ledger.tracks(session, day)), ZERO)
    return (
        Funding("insurance", batch.checksum, insurance, transfer.amount_sek, transfer.reference),
        Funding("company", f"{batch.checksum}/company", pension_claims.account_balance(session, pension_claims.COMPANY, day)),
        Funding("suspense", suspense_ref, suspense_sek),
        Funding("inheritance_pool", f"{batch.checksum}/inheritance_pool",
                pension_claims.account_balance(session, death_reports.POOL, day)),
        Funding("liability", f"{batch.checksum}/payment_liability",
                pension_claims.account_balance(session, pension_claims.LIABILITY, day)),
    )


def premium_flows(session: Session, month: date, transfers: tuple[Transfer, ...]) -> tuple[tuple[CashFlow, ...], dict]:
    intake = premium_intake(session, month, withhold=set())
    confirmed = {str(row.payment_allocation_id): row for row in intake.additions}
    out = []
    for transfer in transfers:
        addition = confirmed.get(transfer.origin)
        if addition is None or addition.premium_sek != transfer.amount_sek:
            raise MonthError("Premieöverföringen saknar en beloppsmatchad, avstämd allokering från Paket A.")
        event = session.get(BankEvent, addition.bank_event_id)
        if transfer.settlement < event.received_date:
            raise MonthError("Premieöverföringen ligger före mottagen banklikvid.")
        out.append(CashFlow("premium", transfer.origin, transfer.reference, transfer.settlement, transfer.amount_sek))
    pending = set(confirmed) - {row.origin for row in transfers}
    suspense = session.execute(
        select(PaymentAllocation.id, BankEvent.content_checksum, PaymentAllocation.amount_sek)
        .join(BankEvent, BankEvent.id == PaymentAllocation.bank_event_id)
        .where(PaymentAllocation.kind == "suspense", BankEvent.received_date >= month,
               BankEvent.received_date <= month_end(month))
        .order_by(PaymentAllocation.id)
    ).all()
    return tuple(out), {
        "intake_checksum": intake.checksum, "eligible_sek": intake.summary["premium_sek"],
        "withheld_sek": intake.summary["withheld_sek"],
        "pending_sek": sum((confirmed[key].premium_sek for key in pending), ZERO),
        "suspense_sek": intake.summary["suspense_sek"], "suspense_checksum": canonical_hash([tuple(row) for row in suspense]),
        "after_month_end_sek": intake.summary["after_month_end_sek"],
    }


def payout_flows(session: Session, month: date, tax_payments: tuple[Transfer, ...]) -> tuple[tuple[CashFlow, ...], dict]:
    if not payout_orders.orders_present(session):
        raise MonthError("Paket B:s betalningskvitton saknas i källbilden.")
    flows, withholding = [], {}
    receipts = session.execute(
        select(PayoutReceipt, LedgerBatch).outerjoin(LedgerBatch, LedgerBatch.id == PayoutReceipt.settlement_batch_id)
        .where(PayoutReceipt.bank_date >= month, PayoutReceipt.bank_date <= month_end(month))
        .order_by(PayoutReceipt.bank_date, PayoutReceipt.source_system, PayoutReceipt.receipt_id)
    ).all()
    receipt_basis = []
    for receipt, batch in receipts:
        receipt_basis.append(receipt.content_checksum)
        if receipt.outcome in {"unknown", "returned"}:
            raise MonthError("Oklart eller återkommet pensionskvitto kräver manuell avstämning före överlämning.")
        if receipt.outcome != "executed":
            continue
        if batch is None or batch.kind != payout_orders.SETTLEMENT_KIND or canonical_hash(batch.content) != batch.checksum:
            raise MonthError("Utförd pension saknar avstämd verifikation från Paket B.")
        rows = [r for r in batch.content["receipts"] if r["receipt_id"] == receipt.receipt_id]
        if len(rows) != 1 or rows[0]["outcome"] != "executed" or rows[0]["bank_date"] != receipt.bank_date.isoformat():
            raise MonthError("Pensionskvittot stämmer inte mot Paket B:s verifikation.")
        row = rows[0]
        gross, tax, net = (Decimal(row[key]) for key in ("gross_sek", "tax_sek", "net_sek"))
        if gross != tax + net or min(tax, net) < ZERO:
            raise MonthError("Brutto, innehållen skatt och netto stämmer inte i pensionskvittot.")
        origin = f"{receipt.source_system}:{receipt.receipt_id}"
        if net:
            flows.append(CashFlow("pension", origin, batch.checksum + "/" + receipt.receipt_id, receipt.bank_date, -net))
        withholding[origin] = tax, receipt.bank_date
    remitted = set()
    for payment in tax_payments:
        tax, bank_day = withholding.get(payment.origin, (ZERO, None))
        if not tax or payment.amount_sek != tax or payment.settlement < bank_day or payment.origin in remitted:
            raise MonthError("Skattebetalningen ska kvittera innehållen skatt en gång, efter pensionslikviden.")
        remitted.add(payment.origin)
        flows.append(CashFlow("tax", payment.origin, payment.reference, payment.settlement, -tax))
    return tuple(flows), {
        "receipt_snapshot": canonical_hash(receipt_basis),
        "withholding_sek": sum((value[0] for value in withholding.values()), ZERO),
        "outstanding_withholding_sek": sum((value[0] for key, value in withholding.items() if key not in remitted), ZERO),
    }


def avk_proposal(record: dict, reviewed_checksum: str, *, prior_assumptions: dict, prior_code: str, code: str) -> dict:
    """Förbereder argument till propose_valuation_basis efter aktuariens kontrollsummegranskning."""
    body = verify_month(record)
    if not isinstance(body["funding"], list):
        raise MonthError("Ett fristående portföljprov kan inte ligga till grund för ett AVK-förslag.")
    if reviewed_checksum != record["checksum"]:
        raise MonthError("Aktuariens granskning avser en annan version av månadsunderlaget.")
    month = date.fromisoformat(body["period"])
    old = valuation_bases.normalize("return_series", prior_assumptions)
    if date.fromisoformat(old["months"][-1]["month"]) != month_end(month - timedelta(days=1)).replace(day=1):
        raise MonthError("Den tidigare AVK-serien slutar inte månaden före leveransen.")
    assumptions = valuation_bases.normalize("return_series", {
        **old, "synthetic": True,
        "description": "Låst avkastning från Paket D:s isolerade paper trading-prov.",
        "months": [*old["months"], {"month": month.isoformat(), "rate": str(body["twr"])}],
    })
    return {
        "code": code, "supersedes_code": prior_code, "title": f"Portföljavkastning i demo {month:%Y-%m}",
        "source_refs": f"Paket D steg 6 / {record['checksum']}", "assumptions": assumptions,
    }
