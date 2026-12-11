"""Hur tjänstelagrets data och fel visas för handläggaren: etiketter, format och felrutor."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import ValidationError

from services import (
    AccessDeniedError,
    ApprovalError,
    BlockedError,
    ConflictError,
    InvalidInputError,
    MissingReasonError,
    NotFoundError,
    ProductRuleCatalog,
    ServiceError,
)

# --- etiketter ---------------------------------------------------------------------------------

#: Premieförloppet (policy_states, P1-PENSION-001 §4)
POLICY_STATES = {
    "premium_paying": "Premiebetalande",
    "paid_up": "Fribrev",
}
#: Uttagsdelens pensionsförlopp (payout_part_states)
PAYOUT_STATES = {
    "not_started": "Ej startad",
    "in_payout": "Utbetalning pågår",
    "paused": "Utbetalning pausad",
    "ended": "Avslutad",
}
END_REASONS = {"final_settlement": "slutavräknad", "death": "dödsfall"}
PERSON_STATUS = {
    "active": "Aktiv",
    "terminated": "Anställningen avslutad",
    "retired": "Pensionerad",
    "deceased": "Avliden",
}
TRANSACTION_TYPES = {"premium": "Premie", "adjustment": "Justering", "fee": "Avgift"}
TRANSACTION_STATUS = {"pending": "Ej fakturerad", "invoiced": "Fakturerad", "paid": "Betald", "cancelled": "Makulerad"}
BENEFIT_TYPES = {"retirement_dc": "Ålderspension", "tgl": "TGL", "family_protection": "Familjeskydd"}
SALARY_SOURCES = {"employer": "Arbetsgivaren", "manual": "Handläggare"}
EVENT_OUTCOMES = {"executed": "Utförd", "proposed": "Föreslagen", "rejected": "Avslagen", "denied": "Nekad"}
APPROVAL_STATUS = {"pending": "Väntar", "approved": "Godkänd", "rejected": "Avslagen"}
ACTOR_TYPES = {"human": "Handläggare", "agent": "Agent", "system": "Skript"}
OPERATION_KINDS = {"read": "Läsning", "compute": "Beräkning", "write": "Ändring", "external": "Extern"}
OPERATION_LABELS = {
    "receive_premium_payment": "Registrera premiebetalning",
    "schedule_product_parameter_change": "Schemalägg en ändring av produktparametern",
    "schedule_customer_tax_rate": "Schemalägg skattebelastningen",
    "propose_valuation_basis": "Registrera ett grundförslag",
    "run_valuation": "Kör en värdering",
    "register_salary_report": "Registrera löneunderlag",
    "set_policy_paid_up": "Avanmäl och sätt försäkringen i fribrev",
    "enroll_insured_person": "Anslut ny försäkrad",
}
CASE_TYPES = {"salary_report": "Löneunderlag", "salary_file_deviation": "Avvikelse i lönefil",
              "payment_overdue": "Förfallen faktura", "payment_unmatched": "Oallokerad inbetalning",
              "payout_reconstruction": "Rekonstruktion av uttag", "payout_request": "Begäran om uttag",
              "payout_review": "Pensionsfråga", "company_capital": "Bolagskapital",
              "payout_hindrance": "Utbetalningshinder", "tax_status": "Skattestatus", "death_report": "Dödsfall",
              "death_recovery": "Återkrav efter dödsfall", "inheritance_pool": "Arvsvinstpool",
              "capital_buffer": "Kapitalbuffert", "flow_exception": "Undantag i standardflödet"}
CASE_STATUS = {
    "open": "Öppet", "in_progress": "Pågår", "waiting_approval": "Väntar på godkännande",
    "waiting_info": "Väntar på komplettering", "closed": "Stängt",
}
CASE_OUTCOMES = {
    "approved": "Godkänt", "rejected": "Avslaget", "supplement_requested": "Komplettering begärd",
    "manual_review": "Manuell prövning", "no_action": "Ingen åtgärd",
}
#: Paket B steg 4–7 på handläggarsidan Pensioner och utbetalningar (steg 8, B-056)
PAYOUT_REQUEST_KINDS = {"start": "Start, uppskov eller ändrad start", "pause": "Paus", "extend": "Förlängning",
                        "split": "Delning"}
PAYOUT_FORMS = {"lifelong": "Livsvarig", "fixed_term": "Tidsbegränsad"}
TAX_KINDS = {"side_income": "Sidoinkomst", "main_income": "Huvudinkomst (skattetabell)",
             "individual_decision": "Individuellt beslut", "sink": "SINK"}
TAX_METHODS = {"percent": "procentsats", "fixed": "fast belopp", "below_100": "inget avdrag under 100 kr",
               "below_1000": "inget avdrag, under 1 000 kr på året"}
PAYOUT_FILE_STATUS = {"prepared": "Förberedd – väntar på godkännande", "approved": "Godkänd och lämnad till banken",
                      "superseded": "Ersatt"}
PAYOUT_OUTCOMES = {"executed": "Utförd", "rejected": "Avvisad", "returned": "Återkommen", "unknown": "Okänt utfall"}
CLAIM_PAYMENT_STATES = {"unfunded": "Ej finansierad", "funded": "Finansierad", "bank_prepared": "I bankfil",
                        "sent": "Skickad", "paid": "Betald", "rejected": "Avvisad", "returned": "Återkommen",
                        "unknown": "Okänt utfall", "withdrawn": "Återtagen"}
DEATH_REPORT_STATUS = {"suspected": "Misstänkt", "verified": "Verifierat", "withdrawn": "Tillbakadraget"}
DEATH_SOURCES = {"population_register": "Folkbokföringen", "relative": "Anhörig", "employer": "Arbetsgivaren",
                 "case_handler": "Handläggare", "other": "Annan källa"}
DEATH_VERIFICATION = {"population_register": "Folkbokföringen", "death_certificate": "Dödsfallsintyg",
                      "other_document": "Annan handling"}
ESTATE_ROLES = {"estate_member": "Dödsbodelägare med fullmakt", "estate_administrator": "Boutredningsman",
                "representative": "Ombud"}
ESTATE_DOCUMENTS = {"death_certificate_with_family": "Dödsfallsintyg med släktutredning",
                    "estate_inventory": "Bouppteckning", "power_of_attorney": "Fullmakt"}
SALARY_FILE_STATUS = {"received": "Väntar på granskning", "approved": "Godkänd", "rejected": "Avslagen"}
INVOICE_TYPES = {"debit": "Debet", "credit": "Kredit"}
INVOICE_LINE_TYPES = {"ordinary": "Ordinarie", "rebill": "Ny debet", "additional": "Tillägg", "credit": "Kredit"}
UNMATCHED_REASONS = {"overpayment": "Överskott", "unknown_reference": "Okänd referens", "wrong_payer": "Fel betalare"}
SALARY_FILE_REASONS = {
    "duplicate_in_file": "Dubblett i filen", "unknown_person": "Okänd person", "other_employer": "Annan arbetsgivare",
    "negative_salary": "Negativ lön", "invalid_version_relation": "Fel versionsangivelse", "start_gap": "Startluckan",
    "after_file_period": "Efter filens period", "outside_employment": "Utanför anställningen",
    "already_reported": "Redan rapporterad", "correction_without_base": "Rättelse utan rapport",
    "stale_correction": "Inaktuell rättelse", "correction_unchanged": "Oförändrad rättelse",
    "premium_exists": "Premie finns redan", "missing_report": "Saknad rad", "premium_blocked": "Premie stoppad",
    "file_rejected": "Avslagen fil",
    # Standardflödets stopp (B-064 SF8)
    "file_review": "Filen behöver granskas", "invoice_skipped": "Premie ej fakturerad", "sample": "Stickprov",
}
RUN_STATUS = {
    "completed": "Klar", "waiting_approval": "Väntar på godkännande", "needs_compliance": "Behöver compliance",
    "needs_human": "Handläggaren tar över", "blocked": "Stoppad av harness", "failed": "Misslyckades",
    "limit_reached": "Tak nått", "reconciliation_required": "Kräver avstämning",
}

LABELS = {
    "policy_state": POLICY_STATES,
    "payout_state": PAYOUT_STATES,
    "end_reason": END_REASONS,
    "person_status": PERSON_STATUS,
    "transaction_type": TRANSACTION_TYPES,
    "transaction_status": TRANSACTION_STATUS,
    "benefit_type": BENEFIT_TYPES,
    "salary_source": SALARY_SOURCES,
    "event_outcome": EVENT_OUTCOMES,
    "approval_status": APPROVAL_STATUS,
    "actor_type": ACTOR_TYPES,
    "operation_kind": OPERATION_KINDS,
    "operation": OPERATION_LABELS,
    "case_type": CASE_TYPES,
    "case_status": CASE_STATUS,
    "case_outcome": CASE_OUTCOMES,
    "run_status": RUN_STATUS,
    "salary_file_status": SALARY_FILE_STATUS,
    "invoice_type": INVOICE_TYPES,
    "invoice_line_type": INVOICE_LINE_TYPES,
    "unmatched_reason": UNMATCHED_REASONS,
    "salary_file_reason": SALARY_FILE_REASONS,
    "payout_request_kind": PAYOUT_REQUEST_KINDS,
    "payout_form": PAYOUT_FORMS,
    "tax_kind": TAX_KINDS,
    "tax_method": TAX_METHODS,
    "payout_file_status": PAYOUT_FILE_STATUS,
    "payout_outcome": PAYOUT_OUTCOMES,
    "claim_payment_state": CLAIM_PAYMENT_STATES,
    "death_report_status": DEATH_REPORT_STATUS,
    "death_source": DEATH_SOURCES,
    "death_verification": DEATH_VERIFICATION,
    "estate_role": ESTATE_ROLES,
    "estate_document": ESTATE_DOCUMENTS,
}


def label(value: Any, kind: str) -> str:
    if value is None:
        return "–"
    return LABELS[kind].get(str(value), str(value))


# --- format ------------------------------------------------------------------------------------

_NBSP = " "


def sek(value: Any, decimals: int = 2) -> str:
    """12 345,50 kr – svensk tusengruppering, decimalkomma."""
    if value is None or value == "":
        return "–"
    amount = Decimal(str(value))
    text = f"{amount:,.{decimals}f}".replace(",", _NBSP).replace(".", ",")
    return text.replace("-", "−") + f"{_NBSP}kr"


def number(value: Any) -> str:
    if value is None:
        return "–"
    return f"{Decimal(str(value)):,}".replace(",", _NBSP).replace(".", ",")


def iso_date(value: Any) -> str:
    if value is None or value == "":
        return "–"
    if isinstance(value, datetime):
        return local_time(value)
    if isinstance(value, date):
        return value.isoformat()
    text = str(value)
    if "T" in text:  # tidsstämpel i ISO-format från händelseloggen och kön
        try:
            return local_time(datetime.fromisoformat(text))
        except ValueError:
            return text[:16].replace("T", " ")
    return text


def local_time(value: datetime) -> str:
    """Tjänstelagret sparar UTC (SQLite tappar tidszonen) – visas i datorns lokala tid."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone().strftime("%Y-%m-%d %H:%M")


def month(value: Any) -> str:
    if value is None or value == "":
        return "–"
    if isinstance(value, date):
        return f"{value:%Y-%m}"
    return str(value)[:7]


def personal_id(value: str | None) -> str:
    """ÅÅÅÅMMDD-NNNN för läsbarhet."""
    if not value or len(value) != 12:
        return value or "–"
    return f"{value[:8]}-{value[8:]}"


# --- formulärvärden ----------------------------------------------------------------------------


def clean_decimal(raw: str | None) -> str | None:
    """'45 000,50' → '45000.50'. Tom sträng → None (fältet saknas)."""
    if raw is None:
        return None
    text = re.sub(r"[\s  ]", "", raw).replace(",", ".").replace("−", "-")
    if not text:
        return None
    try:
        Decimal(text)
    except InvalidOperation:
        return text  # indatamodellen ger ett begripligt fel
    return text


def clean_month(raw: str | None) -> str | None:
    """'2026-10' (input type=month) → '2026-10-01'."""
    if not raw:
        return None
    text = raw.strip()
    return f"{text}-01" if re.fullmatch(r"\d{4}-\d{2}", text) else text


def clean_text(raw: str | None) -> str | None:
    text = (raw or "").strip()
    return text or None


# --- fel ---------------------------------------------------------------------------------------

_RULE_REF = re.compile(r"PR-ITP1-\d{3}")

FIELD_NAMES = {
    "__all__": "Uppgifterna",
    "personal_id_number": "Personnummer",
    "employer_org_number": "Arbetsgivarens organisationsnummer",
    "period_month": "Månad",
    "pensionable_salary_sek": "Pensionsmedförande lön",
    "kind": "Typ av rapport",
    "corrects_version": "Version som rättas",
    "source": "Ursprung",
    "source_reference": "Avsändarens referens",
    "received_date": "Mottagen",
    "policy_number": "Försäkringsnummer",
    "employment_end_date": "Anställningens sista dag",
    "transaction_id": "Premierad",
    "corrected_salary_sek": "Rättad lön",
    "basis_reference": "Underlag",
    "reason": "Motivering",
    "note": "Skäl",
    "first_name": "Förnamn",
    "last_name": "Efternamn",
    "employment_start_date": "Anställd från",
    "itp1_start_date": "ITP1 från",
    "employment_category": "Ställning",
    "affiliation_reference": "Anmälan",
    "monthly_salary_sek": "Aktuell månadslön",
    "employment_rate": "Tjänstgöringsgrad",
    "email": "E-post",
    "phone": "Telefon",
    "org_number": "Organisationsnummer",
    "name": "Namn",
    "affiliation_date": "Ansluten till ITP",
    "industry_code": "SNI-kod",
    "address_street": "Gatuadress",
    "address_postal_code": "Postnummer",
    "address_city": "Ort",
    "contact_name": "Kontaktperson",
    "contact_email": "Kontaktens e-post",
    "contact_phone": "Kontaktens telefon",
    "case_type": "Ärendetyp",
    "case_number": "Ärende",
    "details": "Inrapporterade uppgifter",
    "due_date": "Tidsfrist",
    "assigned_to": "Handläggare",
    "status": "Status",
    "outcome": "Utfall",
    "closing_note": "Motivering till utfallet",
    "file": "Fil",
    "file_reference": "Filreferens",
    "checksum": "Kontrollsumma",
    "rows": "Rader",
    "events": "Inbetalningar",
    "source_system": "Källsystem",
    "expected_digest": "Granskningssumma",
    "decision_note": "Skäl för avslaget",
    "invoice_number": "Faktura",
    "event_id": "Bankhändelse",
    "amount_sek": "Belopp",
    "payer_verification": "Hur betalaren verifierats",
    "request_key": "Fördelningens nyckel",
}


@dataclass
class ErrorView:
    """En felruta: vad som hände, varför, vilka regler – och att ingenting ändrades."""

    kind: str  # blocked, conflict, invalid, notfound, denied, approval, error
    title: str
    message: str
    status_code: int
    rules: list[dict[str, str | None]] = field(default_factory=list)
    field_errors: dict[str, str] = field(default_factory=dict)
    nothing_changed: bool = False


def describe_error(exc: Exception, rules: ProductRuleCatalog | None = None, *, write: bool = False) -> ErrorView:
    """write: felet kom från en ändring. Tjänstelagret rullar då tillbaka hela anropet –
    rutan säger uttryckligen att ingenting ändrades."""
    if isinstance(exc, BlockedError):
        view = ErrorView("blocked", "Stoppat – kräver manuell prövning", str(exc), 422)
    elif isinstance(exc, ConflictError):
        view = ErrorView("conflict", "Krock med aktuellt läge", str(exc), 409)
    elif isinstance(exc, MissingReasonError):
        view = ErrorView("invalid", "Motivering saknas", "Ändringar kräver en motivering.", 422,
                         field_errors={"reason": "Ange varför ändringen görs"})
    elif isinstance(exc, InvalidInputError):
        field_errors = _field_errors(exc.__cause__) if isinstance(exc.__cause__, ValidationError) else {}
        message = "Kontrollera fälten nedan." if field_errors else str(exc)
        view = ErrorView("invalid", "Ogiltiga uppgifter", message, 422, field_errors=field_errors)
    elif isinstance(exc, NotFoundError):
        view = ErrorView("notfound", "Hittades inte", str(exc), 404)
    elif isinstance(exc, AccessDeniedError):
        view = ErrorView("denied", "Ej behörig", str(exc), 403)
    elif isinstance(exc, ApprovalError):
        view = ErrorView("approval", "Godkännandet gick inte att genomföra", str(exc), 409)
    elif isinstance(exc, ServiceError):
        view = ErrorView("error", "Tjänstelagret avbröt anropet", str(exc), 500)
    else:
        view = ErrorView("error", "Oväntat fel", f"{type(exc).__name__}: {exc}", 500)
    view.rules = rule_refs(view.message, rules)
    view.nothing_changed = write and isinstance(exc, ServiceError)
    return view


def rule_refs(text: str, rules: ProductRuleCatalog | None) -> list[dict[str, str | None]]:
    """Produktregler som nämns i ett felmeddelande, med rubrik och status."""
    refs = []
    for rule_id in dict.fromkeys(_RULE_REF.findall(text or "")):
        refs.append({
            "id": rule_id,
            "title": rules.title(rule_id) if rules else None,
            "status": rules.label(rule_id) if rules else None,
        })
    return refs


def _field_errors(exc: ValidationError) -> dict[str, str]:
    errors: dict[str, str] = {}
    for error in exc.errors():
        loc = [str(part) for part in error.get("loc", ()) if not isinstance(part, int)]
        name = loc[0] if loc else "__all__"
        message = error.get("msg", "Ogiltigt värde")
        message = message.removeprefix("Value error, ")
        errors.setdefault(name, _translate(message, error.get("type", "")))
    return errors


def _translate(message: str, error_type: str) -> str:
    """Pydantics vanligaste meddelanden på svenska; övriga (redan svenska från modellerna) som de är."""
    translations = {
        "missing": "Obligatoriskt fält",
        "string_pattern_mismatch": "Fel format",
        "date_from_datetime_parsing": "Ange ett datum (ÅÅÅÅ-MM-DD)",
        "date_parsing": "Ange ett datum (ÅÅÅÅ-MM-DD)",
        "date_type": "Ange ett datum (ÅÅÅÅ-MM-DD)",
        "decimal_parsing": "Ange ett belopp, t.ex. 45000 eller 45 000,50",
        "decimal_type": "Ange ett belopp, t.ex. 45000 eller 45 000,50",
        "decimal_max_places": "Högst två decimaler",
        "decimal_max_digits": "För stort belopp",
        "greater_than_equal": "Får inte vara negativt",
        "literal_error": "Ogiltigt val",
        "int_parsing": "Ange ett heltal",
        "uuid_parsing": "Ogiltigt id",
        "less_than_equal": "För stort värde",
        "string_too_short": "För kort",
        "string_too_long": "För långt",
    }
    return translations.get(error_type, message)
