"""Kvartalsbokslutet på en basvärdering ur journalen (A8 steg c, B-059 med tillägg 2026-12-01, P6-A8-001 A8-7–A8-8).

Ordningen (A8-8, grindarna som domänens egna operationer enligt tillägget i B-059):

1. **Värdering:** `run_valuation` med `source="ledger"` per kvartalsslut ger en basvärdering som utkast, med
   datautdragets kvalitetskontroller.
2. **Känsligheter:** `prepare_valuation_close` återskapar körningen ur det sparade utdraget och grunderna
   (`services.valuation.restore_run`) och räknar kontraktets känsligheter (A1 §8) per kohort med småcellsskydd
   (`skills.calculation.valuation_sensitivity`). Avkastningschocken på C är ej beräknad tills tillgångssidan finns.
   Samma steg tar fram **avsättningsunderlaget**: ett verifikationsförslag utan konton för FTA
   (livförsäkringsavsättning), villkorad återbäring och underskott, med period, belopp och källkörningens
   kontrollsumma. Finns ingen låst bas före datumet (den första basen) är beloppen ingående balanser; annars visas
   IB och förändringen bredvid.
3. **Agentens kommentar:** aktuarieagenten läser underlaget (`get_valuation_close`) och skriver en rapport i
   arbetsbänken. Rapporten är ett utkast och binds först i G2.
4. **G1:** aktuarien låser basen med `lock_valuation` (oförändrad).
5. **G2:** `approve_valuation_close` (människa) godkänner underlaget när basen är låst. Underlaget räknas om och
   måste ge samma kontrollsumma. En bifogad rapport måste vara oförändrad och bygga på just detta underlag.

Inget bokförs: underlaget saknar konton och huvudbok, och rapportunderlaget till compliance väntar på M6 (A8-9).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from analytics.portfolio_snapshot import MIN_CELL, cohort_of, suppress_counts
from models import ActuarialAnalysis, ValuationClosing, ValuationRun
from services import valuation_bases as vb
from services.errors import ServiceError
from services.valuation import (
    ValuationError,
    is_quarter_end,
    policy_inputs,
    restore_run,
)
from skills.calculation import fta_valuation as fv
from skills.calculation import valuation_sensitivity as vs

TABLE = ValuationClosing.__tablename__
METHOD = "valuation_close.v1"
DESIGN = "P6-A8-001 A8-7–A8-8, B-059 med tillägg 2026-12-01"
CENT = Decimal("0.01")
PROVISIONS = (
    ("fta", "Livförsäkringsavsättning (FTA, garanterat åtagande)", "fta_sek"),
    ("surplus", "Villkorad återbäring (VÅ)", "surplus_sek"),
    ("deficit", "Underskott till följd av garanti (U)", "deficit_sek"),
)
QUANTITIES = {
    "delta_fta_sek": "ΔFTA: FTA med känsligheten minus basens FTA",
    "delta_surplus_sek": "ΔVÅ: villkorad återbäring med känsligheten minus basens",
    "delta_deficit_sek": "ΔU: underskott med känsligheten minus basens",
    "amount_sek": "Avsättningsunderlagets belopp per värderingsdagen (UB; ingående balans för den första basen)",
    "opening_sek": "IB: samma storhet i den låsta basen före datumet",
    "change_sek": "Förändringen UB − IB",
}
LIMITATIONS = (
    "Avsättningsunderlaget är ett verifikationsförslag utan konton; inget bokförs här (A8-8).",
    "Rapportunderlaget till compliance och FI väntar på M6 (A8-9).",
    "Ingen förändringsanalys för en bas utan låst IB (A8-7).",
    "Avkastningschocken på C är ej beräknad tills tillgångssidan finns (projekt 5).",
    "Konsolideringsnivån är ej beräknad tills det finns en tillgångssida (kontraktet A1 §8).",
)


class CloseError(ServiceError):
    """Bokslutet kan inte förberedas eller godkännas: fel körning, tabellen saknas, underlaget har ändrats."""


def closings_present(session: Session) -> bool:
    """Är migrationen för `valuation_closings` körd?"""
    return inspect(session.connection()).has_table(TABLE)


def _require(session: Session) -> None:
    if not closings_present(session):
        raise CloseError("Bokslutets tabell är inte införd i vald databas – migrate_actuarial_checks.py först")


@dataclass(frozen=True)
class Computation:
    run_id: uuid.UUID
    valuation_date: date
    content: dict
    checksum: str
    source_checksum: str
    checks_passed: bool


def _ore(x: Decimal) -> str:
    return str(x.quantize(CENT))


def _opening(session: Session, run: ValuationRun) -> ValuationRun | None:
    """IB: den låsta basvärderingen närmast före datumet (samma regel som förändringsanalysen, K5)."""
    return session.scalar(select(ValuationRun).where(
        ValuationRun.status == "locked", ValuationRun.purpose == "base",
        ValuationRun.valuation_date < run.valuation_date).order_by(ValuationRun.valuation_date.desc()).limit(1))


def _sensitivities(run: ValuationRun, extract, model, values) -> tuple[list[dict], list[tuple[str, bool, str]]]:
    counts: dict[str, int] = {}
    for v in values:
        counts[cohort_of(v.birth_year)] = counts.get(cohort_of(v.birth_year), 0) + 1
    hidden = suppress_counts(counts)
    show_total = run.policies == 0 or run.policies >= MIN_CELL
    out, checks = [], []
    for shock, result in vs.sensitivities(model, run.valuation_date, policy_inputs(extract), values, cohort_of):
        row = {"key": shock.key, "label": shock.label}
        if result is None:
            out.append({**row, "status": "not_calculated", "reason": shock.not_calculated, "totals": None,
                        "cohorts": []})
            continue
        total, cells = result
        sums = [sum((getattr(c, k) for c in cells.values()), Decimal(0)) for k in ("fta", "surplus", "deficit")]
        checks.append((shock.label, sums == [total.fta, total.surplus, total.deficit]
                       and total.policies == run.policies, f"{len(cells)} kohorter"))
        cohorts = []
        for cohort, d in cells.items():
            reason = hidden.get(cohort)
            cohorts.append({"cohort": cohort, **({"policies": None, "hidden_reason": reason} if reason else {
                "policies": d.policies, "delta_fta_sek": _ore(d.fta), "delta_surplus_sek": _ore(d.surplus),
                "delta_deficit_sek": _ore(d.deficit), "hidden_reason": None})})
        out.append({**row, "status": "calculated", "reason": None,
                    "totals": {"delta_fta_sek": _ore(total.fta), "delta_surplus_sek": _ore(total.surplus),
                               "delta_deficit_sek": _ore(total.deficit)} if show_total else None,
                    "cohorts": cohorts})
    return out, checks


def _provisions(run: ValuationRun, opening: ValuationRun | None) -> dict:
    show = run.policies == 0 or run.policies >= MIN_CELL
    entries = []
    for item, label, column in PROVISIONS:
        amount = getattr(run, column)
        entry = {"item": item, "label": label, "amount_sek": _ore(amount) if show else None}
        if opening is not None:
            before = getattr(opening, column)
            entry |= {"opening_sek": _ore(before) if show else None,
                      "change_sek": _ore(amount - before) if show else None}
        entries.append(entry)
    return {
        "period_end": run.valuation_date.isoformat(),
        "kind": "opening_balance" if opening is None else "closing_balance",
        "kind_label": ("Ingående balanser: den första basen (ingen låst IB)" if opening is None
                       else f"Utgående balanser med IB ur den låsta basen per {opening.valuation_date}"),
        "source_run": {"id": str(run.id), "result_checksum": run.result_checksum},
        "opening_run": None if opening is None else {"id": str(opening.id),
                                                     "valuation_date": opening.valuation_date.isoformat(),
                                                     "result_checksum": opening.result_checksum},
        "entries": entries,
        "note": "Verifikationsförslag utan konton; kontoplan och huvudbok saknas, inget bokförs här (A8-8).",
    }


def compute(session: Session, run: ValuationRun) -> Computation:
    """Känsligheterna och avsättningsunderlaget för en basvärdering ur journalen. Sparar ingenting."""
    if run.purpose != "base" or not is_quarter_end(run.valuation_date):
        raise CloseError("Bokslutet görs på en basvärdering per kvartalsslut – inte på ett scenario")
    if run.source != "ledger":
        raise CloseError("Bokslutet görs på en basvärdering ur journalen (source=ledger, A8-7)")
    if run.status == "superseded":
        raise CloseError("Körningen är ersatt av en senare låst bas – välj den gällande")
    if not run.checks_passed:
        raise CloseError("Körningens kontroller är inte godkända – bokslutet kan inte förberedas")
    try:
        extract, model, values = restore_run(session, run)
    except ValuationError as exc:
        raise CloseError(str(exc)) from exc
    opening = _opening(session, run)
    sensitivities, shock_checks = _sensitivities(run, extract, model, values)
    sources = {
        "run_id": str(run.id), "valuation_date": run.valuation_date.isoformat(), "version": run.version,
        "result_checksum": run.result_checksum, "extract_checksum": run.extract_checksum,
        "basis_code": run.basis_code, "basis_checksum": run.basis_checksum, "curve_code": run.curve_code,
        "curve_checksum": run.curve_checksum, "tax_reduction": str(run.tax_reduction.normalize()),
        "code_version": run.code_version,
        "opening_run": None if opening is None else {"id": str(opening.id), "result_checksum": opening.result_checksum},
    }
    total = fv.Totals(policies=run.policies, capital=run.capital_sek, fta=run.fta_sek, surplus=run.surplus_sek,
                      deficit=run.deficit_sek)
    checks = [
        {"name": "basvärdering ur journalen", "passed": True,
         "detail": f"{run.basis_code} och {run.curve_code} per {run.valuation_date}, version {run.version}"},
        {"name": "körningen återskapad", "passed": True,
         "detail": "Utdraget, grunderna och resultatets kontrollsumma stämmer"},
        {"name": "K10 summakontroll", "passed": total.balances, "detail": "VÅ − U = ΣC − FTA"},
        *({"name": f"känslighet: {name}", "passed": ok, "detail": detail} for name, ok, detail in shock_checks),
    ]
    show = run.policies == 0 or run.policies >= MIN_CELL
    content = {
        "method": METHOD, "design": DESIGN, "valuation_date": run.valuation_date.isoformat(), "sources": sources,
        "base": {"policies": run.policies if show else None,
                 **{k: (_ore(getattr(run, c)) if show else None) for k, c in (
                     ("capital_sek", "capital_sek"), ("fta_sek", "fta_sek"), ("surplus_sek", "surplus_sek"),
                     ("deficit_sek", "deficit_sek"))}},
        "sensitivities": sensitivities,
        "provisions": _provisions(run, opening),
        "checks": checks, "checks_passed": all(c["passed"] for c in checks),
        "limitations": list(LIMITATIONS), "quantities": QUANTITIES, "min_cell_size": MIN_CELL,
    }
    return Computation(run_id=run.id, valuation_date=run.valuation_date, content=content,
                       checksum=vb.checksum(content), source_checksum=vb.checksum(sources),
                       checks_passed=content["checks_passed"])


def _run(session: Session, run_id: uuid.UUID) -> ValuationRun:
    run = session.get(ValuationRun, run_id)
    if run is None:
        raise CloseError(f"Värderingskörningen {run_id} finns inte")
    return run


def save(session: Session, computation: Computation, actor: str) -> tuple[ValuationClosing, bool]:
    """Sparar underlaget som utkast; samma innehåll ger ingen ny rad."""
    _require(session)
    if session.bind.dialect.name == "postgresql":
        session.execute(select(func.pg_advisory_xact_lock(6046, computation.valuation_date.toordinal())))
    existing = session.scalar(select(ValuationClosing).where(ValuationClosing.checksum == computation.checksum))
    if existing is not None:
        return existing, False
    version = (session.scalar(select(func.max(ValuationClosing.version)).where(
        ValuationClosing.valuation_date == computation.valuation_date)) or 0) + 1
    closing = ValuationClosing(
        run_id=computation.run_id, valuation_date=computation.valuation_date, version=version, status="draft",
        source_checksum=computation.source_checksum, checksum=computation.checksum, content=computation.content,
        created_by=actor)
    session.add(closing)
    session.flush()
    return closing, True


def prepare(session: Session, run_id: uuid.UUID, actor: str) -> tuple[ValuationClosing, bool]:
    _require(session)
    return save(session, compute(session, _run(session, run_id)), actor)


def get(session: Session, closing_id: uuid.UUID, *, lock: bool = False) -> ValuationClosing:
    _require(session)
    query = select(ValuationClosing).where(ValuationClosing.id == closing_id)
    closing = session.scalar(query.with_for_update() if lock else query)
    if closing is None:
        raise CloseError(f"Bokslutsunderlaget {closing_id} finns inte")
    return closing


def latest(session: Session, *, valuation_date: date | None = None,
           run_id: uuid.UUID | None = None) -> ValuationClosing | None:
    """Senaste underlaget för ett datum, en körning eller överallt: högsta datum och version."""
    _require(session)
    query = select(ValuationClosing)
    if valuation_date is not None:
        query = query.where(ValuationClosing.valuation_date == valuation_date)
    if run_id is not None:
        query = query.where(ValuationClosing.run_id == run_id)
    return session.scalar(query.order_by(ValuationClosing.valuation_date.desc(),
                                         ValuationClosing.version.desc()).limit(1))


def _report(session: Session, closing: ValuationClosing, report_id: str) -> ActuarialAnalysis:
    """Aktuarieagentens rapport: oförändrad och byggd på just detta underlag (en läsning av det)."""
    report = session.get(ActuarialAnalysis, report_id)
    if report is None or report.kind != "report":
        raise CloseError(f"Rapporten {report_id} finns inte i arbetsbänken")
    if vb.checksum(report.content) != report.checksum:
        raise CloseError("Rapportens innehåll har ändrats sedan den skrevs")
    for ref in report.content.get("sources", []):
        source = session.get(ActuarialAnalysis, ref.get("id"))
        if source is None or source.checksum != ref.get("checksum") or vb.checksum(source.content) != source.checksum:
            continue
        read = source.content.get("payload", source.content)  # läsningen sparas som operationens utdata
        if read.get("closing_id") == str(closing.id) and read.get("review_checksum") == closing.checksum:
            return report
    raise CloseError("Rapporten bygger inte på detta bokslutsunderlag – agenten ska läsa det med "
                     "get_valuation_close och skriva rapporten på den läsningen")


def approve(session: Session, closing_id: uuid.UUID, reviewed_checksum: str, actor: str, note: str,
            report_id: str | None = None) -> ValuationClosing:
    """Grinden G2: godkänner underlaget när basen är låst (G1), efter att det räknats om och är detsamma."""
    closing = get(session, closing_id)
    if session.bind.dialect.name == "postgresql":
        session.execute(select(func.pg_advisory_xact_lock(6047, closing.valuation_date.toordinal())))
        session.expire_all()
    closing = get(session, closing_id, lock=True)
    if closing.status != "draft":
        raise CloseError(f"Underlaget är {closing.status} – bara ett utkast kan godkännas; förbered det igen")
    if reviewed_checksum != closing.checksum or vb.checksum(closing.content) != closing.checksum:
        raise CloseError("Godkännandet gäller ett annat underlag än det sparade – läs underlaget igen")
    if not closing.content["checks_passed"]:
        failed = ", ".join(c["name"] for c in closing.content["checks"] if not c["passed"])
        raise CloseError(f"Kontrollerna är inte godkända ({failed}) – underlaget kan inte godkännas")
    run = _run(session, closing.run_id)
    if run.status != "locked":
        raise CloseError("Basvärderingen är inte låst – aktuarien låser den först (G1, lock_valuation)")
    if compute(session, run).checksum != closing.checksum:
        raise CloseError("Underlaget har ändrats sedan det förbereddes (bas, IB, grunder eller metod) – förbered "
                         "det igen och godkänn det nya")
    report = _report(session, closing, report_id) if report_id is not None else None
    previous = session.scalar(select(ValuationClosing).where(
        ValuationClosing.valuation_date == closing.valuation_date,
        ValuationClosing.status == "approved").with_for_update())
    if previous is not None:
        previous.status = "superseded"
        session.flush()
        closing.supersedes_id = previous.id
    closing.status, closing.approved_by, closing.approved_at = "approved", actor, datetime.now(UTC)
    closing.approval_note = note
    if report is not None:
        closing.agent_report_id, closing.agent_report_checksum = report.id, report.checksum
    session.flush()
    return closing


__all__ = ["DESIGN", "LIMITATIONS", "METHOD", "QUANTITIES", "TABLE", "CloseError", "Computation", "approve",
           "closings_present", "compute", "get", "latest", "prepare", "save"]
