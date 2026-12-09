"""Vyns kontext för sidochatten (projekt 12 steg 4, B-062 G12).

Varje vy som stöder sidochatten beskriver vad den visar: vy, objekt, period, mått, källa och de
aggregat som syns. Beskrivningen byggs här i betrodd kod ur samma läsoperationer som sidan, och
bara ur operationer som aktuarieagenten själv får läsa (`AGENT` i åtkomstregistret). Fria texter
som motiveringar och anteckningar tas inte med. När en fråga skickas byggs kontexten om på servern
ur vyns nyckel; webbläsaren väljer bara vilka delar som följer med. Agenten får beskrivningen som
underlag och läser talen själv med sina verktyg innan den använder dem (harness talkontroll).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from fastapi import HTTPException

from web.handler import read
from web.presenters import sek

#: Operationerna kontexten byggs ur. Prov vaktar att alla är agentläsbara.
SOURCES = frozenset({"get_valuation_run", "list_valuation_runs", "get_valuation_basis", "list_valuation_bases",
                     "get_capital_buffer_check"})
MAX_ITEMS, MAX_TEXT, MAX_ROWS = 8, 3000, 24
#: Alla delars id, så att sidochattens formulär kan granskas fält för fält (ett fält per etikett)
CONTEXT_IDS = frozenset({"nyckeltal", "kontroller", "segment", "ej-beraknat", "korningar", "senaste-bas",
                         "grunder", "bibliotek", "grund", "totaler", "celler",
                         *(f"del-{n}" for n in range(1, 8))})
_KEY = re.compile(r"^(oversikt|varderingar|antaganden|kapitalbuffert|vardering:[0-9a-f-]{36}|antagande:[A-Za-z0-9_-]{1,40})$")
STATUS = {"draft": "utkast", "locked": "fastställd", "superseded": "ersatt"}
PURPOSE = {"base": "bas", "scenario": "scenario"}


@dataclass(frozen=True)
class ContextItem:
    id: str
    label: str
    text: str


@dataclass(frozen=True)
class ViewContext:
    key: str
    view: str
    object: str
    period: str
    source: str
    items: tuple[ContextItem, ...]
    #: Personen vyn gäller (B-063 H3): handläggarens val, som ger samtalet lässcopet för just den personen
    subject: str | None = None

    def machine(self) -> dict[str, Any]:
        """Den maskinläsbara delen av sidan (G12)."""
        return {"vy": self.view, "nyckel": self.key, "objekt": self.object, "period": self.period,
                "källa": self.source, "delar": [{"id": i.id, "etikett": i.label, "innehåll": i.text}
                                                 for i in self.items]}

    def selected(self, ids: list[str]) -> list[dict[str, str]]:
        """Delarna användaren lät stå kvar, med vy och källa först i varje text."""
        head = f"{self.view} ({self.object}, {self.period}). Källa: {self.source}."
        return [{"id": i.id, "label": i.label, "text": f"{head}\n{i.text}"[:MAX_TEXT]}
                for i in self.items if i.id in set(ids)][:MAX_ITEMS]


def _amount(value) -> str:
    return sek(value).replace(" ", " ") if value is not None else "dolt (småcellsskydd)"


def _count(value) -> str:
    return str(value) if value is not None else "dolt"


def _rows(lines: list[str]) -> str:
    extra = len(lines) - MAX_ROWS
    return "\n".join(lines[:MAX_ROWS] + ([f"… och {extra} rader till"] if extra > 0 else []))


def valuation(run) -> ViewContext:
    head = (f"Värdering {run.valuation_date.isoformat()} version {run.version}, {PURPOSE.get(run.purpose, run.purpose)}, "
            f"{STATUS.get(run.status, run.status)}, körning {run.run_id}")
    metrics = (f"{head}. FTA {_amount(run.fta_sek)}. Pensionskapital {_amount(run.capital_sek)}. Villkorad återbäring "
               f"{_amount(run.surplus_sek)}. Underskott {_amount(run.deficit_sek)}. Värderade försäkringar "
               f"{_count(run.policies)}. Grund {run.basis_code}, kurva {run.curve_code}.")
    checks = "\n".join(f"{c.name}: {'godkänd' if c.passed else 'underkänd'}" for c in run.checks)
    segments = _rows([f"{s.state_label} · {s.cohort}: {_count(s.policies)} försäkringar, pensionskapital "
                      f"{_amount(s.capital_sek)}, FTA {_amount(s.fta_sek)}" for s in run.segments])
    missing = "\n".join(f"{c.reason}: {_count(c.policies)}" for c in run.not_calculated) or "Inga ej beräknade fall."
    return ViewContext(
        key=f"vardering:{run.run_id}", view="Värdering", object=f"körning {run.run_id}",
        period=run.valuation_date.isoformat(), source="get_valuation_run",
        items=(ContextItem("nyckeltal", "Nyckeltal", metrics),
               ContextItem("kontroller", "Kontroller", f"Kontroller för {head}:\n{checks}"),
               ContextItem("segment", "Tabell: läge och födelsekohort", f"Aggregat för {head}:\n{segments}"),
               ContextItem("ej-beraknat", "Ej beräknade fall", missing)))


def valuations(runs) -> ViewContext:
    rows = _rows([f"{r.valuation_date.isoformat()} v{r.version} · {PURPOSE.get(r.purpose, r.purpose)} · "
                  f"{STATUS.get(r.status, r.status)} · {r.basis_code}/{r.curve_code} · FTA {_amount(r.fta_sek)} · "
                  f"kontroller {'godkända' if r.checks_passed else 'underkända'} · körning {r.run_id}" for r in runs])
    return ViewContext(key="varderingar", view="Värderingar", object="sparade körningar", period="alla",
                       source="list_valuation_runs",
                       items=(ContextItem("korningar", "Tabell: sparade körningar", rows or "Inga sparade körningar."),))


def overview(runs, basis_list) -> ViewContext:
    locked = [r for r in runs or () if r.status == "locked"]
    latest = (f"Senaste fastställda bas: {locked[0].valuation_date.isoformat()} v{locked[0].version}, FTA "
              f"{_amount(locked[0].fta_sek)}, körning {locked[0].run_id}." if locked else "Ingen fastställd basvärdering.")
    items = [ContextItem("senaste-bas", "Senaste fastställda bas", latest)]
    if basis_list is not None:
        in_force = ", ".join(f"{family}: {code}" for family, code in basis_list.in_force.items()) or "inga"
        items.append(ContextItem("grunder", "Gällande grunder",
                                 f"Gällande grunder {basis_list.on_date.isoformat()}: {in_force}."))
    return ViewContext(key="oversikt", view="Aktuariens översikt", object="värderingar och grunder", period="aktuell",
                       source="list_valuation_runs, list_valuation_bases", items=tuple(items))


def bases(basis_list) -> ViewContext:
    rows = _rows([f"{b.code} · {b.family} · {b.state} · från {b.valid_from.isoformat() if b.valid_from else 'ej fastställd'}"
                  f"{' till ' + b.valid_to.isoformat() if b.valid_to else ''} · beslut {b.decision_ref or 'ej beslutad'}"
                  for b in basis_list.bases])
    return ViewContext(key="antaganden", view="Antagandebiblioteket", object="grunder och kurvor",
                       period=basis_list.on_date.isoformat(), source="list_valuation_bases",
                       items=(ContextItem("bibliotek", "Tabell: grunder och kurvor", rows or "Inga grunder."),))


def basis(item, groups) -> ViewContext:
    head = (f"Grund {item.code} ({item.family}), {item.state}, giltig "
            f"{item.valid_from.isoformat() if item.valid_from else 'ej fastställd'}"
            f"{' till ' + item.valid_to.isoformat() if item.valid_to else ''}")
    parts = [ContextItem("grund", f"Grund {item.code}", head + ".")]
    for index, group in enumerate(groups[:MAX_ITEMS - 1]):  # assumption_groups: rader eller en tabell
        if group.get("rows"):
            body = _rows([f"{label}: {value}" for label, value in group["rows"]])
        else:
            body = _rows([" · ".join(group["columns"])] + [" · ".join(str(v) for v in cells) for cells in group["cells"]])
        title = str(group["title"])
        parts.append(ContextItem(f"del-{index + 1}", title[:80], f"{head}. {title}:\n{body}"))
    return ViewContext(key=f"antagande:{item.code}", view="Grund", object=item.code,
                       period=item.valid_from.isoformat() if item.valid_from else "ej fastställd",
                       source="get_valuation_basis", items=tuple(parts))


#: Kapitalbuffertens totaler i den ordning vyn visar dem (services.capital_buffer.compute)
BUFFER_TOTALS = {"e_min_sek": "E_min", "company_balance_sek": "Bolagskontot", "shortfall_sek": "Brist",
                 "stress_gap_sek": "Stressgap", "liquidity_sek": "Likviditetsdel", "stress_value_sek": "V_stress",
                 "capital_sek": "Kundkapital C", "guarantee_sek": "Garanti per månad", "parts": "Uttagsdelar",
                 "parts_with_gap": "Delar med stressgap", "floor_parts": "Delar på golvet",
                 "liquidity_parts": "Delar med rätt nästa månad", "liquidity_m_sek": "ΣM nästa månad"}
BUFFER_STATUS = {"draft": "ogranskad", "reviewed": "granskad", "superseded": "ersatt"}


def buffer(check: dict) -> ViewContext:
    totals = check.get("totals") or {}
    lines = [f"{label}: {_amount(totals[key]) if key.endswith('_sek') else totals[key]}"
             for key, label in BUFFER_TOTALS.items() if key in totals]
    cells = _rows([f"{c['state_label']}: " + (f"dolt ({c['hidden_reason']})" if c.get("parts") is None else
                   f"{c['parts']} delar, {c['parts_with_gap']} med stressgap, V_stress {_amount(c['stress_value_sek'])}, "
                   f"kundkapital {_amount(c['capital_sek'])}, stressgap {_amount(c['stress_gap_sek'])}")
                   for c in check.get("cells") or ()])
    checks = "\n".join(f"{c.get('name', '')}: {'godkänd' if c.get('passed') else 'underkänd'}"
                       for c in check.get("checks") or ())
    outcome = "brist" if check.get("outcome") == "shortfall" else "täckt"
    head = (f"Kapitalbuffert E_min per {check['period_end']} för månaden {check['next_month'][:7]}, version "
            f"{check['version']}, {BUFFER_STATUS.get(check['status'], check['status'])}, kontroll {check['check_id']}")
    return ViewContext(
        key="kapitalbuffert", view="Kapitalbuffert", object=f"kontroll {check['check_id']}", period=check["period_end"],
        source="get_capital_buffer_check",
        items=(ContextItem("totaler", "Nyckeltal", f"{head}. Utfall: {outcome}.\n" + "\n".join(lines)),
               ContextItem("celler", "Tabell: uttagsdelarnas läge", f"Per läge för {head}:\n{cells or 'Inga delar.'}"),
               ContextItem("kontroller", "Kontroller", f"Kontroller för {head}:\n{checks or 'Inga kontroller.'}")))


def rebuild(request, key: str) -> ViewContext:
    """Bygg om vyns kontext ur nyckeln, med samma läsningar som sidan (aldrig ur webbläsarens text)."""
    from web.actuary_presenters import assumption_groups

    if not _KEY.match(key):
        raise HTTPException(404, "Vyn finns inte")
    kind, _, ident = key.partition(":")
    try:
        if kind == "vardering":
            return valuation(read(request, "get_valuation_run", {"run_id": UUID(ident)}))
        if kind == "varderingar":
            return valuations(read(request, "list_valuation_runs", {}).runs)
        if kind == "oversikt":
            return overview(read(request, "list_valuation_runs", {}).runs, read(request, "list_valuation_bases", {}))
        if kind == "antaganden":
            return bases(read(request, "list_valuation_bases", {}))
        if kind == "antagande":
            item = read(request, "get_valuation_basis", {"code": ident})
            return basis(item, assumption_groups(item.assumptions))
        return buffer(read(request, "get_capital_buffer_check", {}).payload)
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 – vyn kunde inte läsas; ingen kontext skickas
        raise HTTPException(409, "Vyn kunde inte läsas igen. Ladda om sidan.") from None


# --- handläggarens vyer (projekt 12 steg 5, B-063 H3–H5) ------------------------------------------------

#: Operationerna handläggarens kontext byggs ur; alla är läsbara för försäkringsteamet (prov vaktar)
HANDLER_SOURCES = frozenset({"get_insured_overview", "list_cases", "list_insured_persons", "get_receivables"})
HANDLER_CONTEXT_IDS = frozenset({"person", "forsakringar", "arenden", "bestand", "fordringar", "fakturor"})
_HANDLER_KEY = re.compile(r"^(forsakrad:\d{12}|arenden:[a-z]{1,20}|forsakrade|premier)$")
POLICY_STATE = {"premium_paying": "premiebetalande", "paid_up": "fribrev"}
#: Ärendelistans urval med sidochatt: adressens värde → (status i tjänstelagret, etikett)
CASE_LISTS = {"aktiva": ("active", "aktiva"), "stangda": ("closed", "stängda"), "alla": (None, "alla")}


def insured(o) -> ViewContext:
    """En försäkrads översikt; kontaktuppgifter tas inte med."""
    person = (f"{o.first_name} {o.last_name}, personnummer {o.personal_id_number}, status {o.status}. Arbetsgivare "
              f"{o.employer.name} ({o.employer.org_number}), anställd från {o.employment_start_date.isoformat()}"
              f"{' till ' + o.employment_end_date.isoformat() if o.employment_end_date else ''}. Månadslön "
              f"{_amount(o.monthly_salary_sek) if o.monthly_salary_sek is not None else 'saknas'}.")
    policies = _rows([f"{p.policy_number} · {p.product_code} · "
                      f"{POLICY_STATE.get(p.current_state.state, p.current_state.state) if p.current_state else 'inget läge'}"
                      f"{' från ' + p.current_state.valid_from.isoformat() if p.current_state else ''} · kapital "
                      f"{_amount(p.capital_sek)}" for p in o.policies])
    return ViewContext(key=f"forsakrad:{o.personal_id_number}", view="Försäkrad", object=o.personal_id_number,
                       period="aktuell", source="get_insured_overview", subject=o.personal_id_number,
                       items=(ContextItem("person", "Den försäkrade", person),
                              ContextItem("forsakringar", "Försäkringar", policies or "Inga försäkringar.")))


def case_list(cases, key: str, label: str) -> ViewContext:
    rows = _rows([f"{c.case_number} · {c.case_type} · {c.status}"
                  f"{' · ' + c.personal_id_number if c.personal_id_number else ''}"
                  f"{' · ' + c.period_month.isoformat()[:7] if c.period_month else ''} · mottaget "
                  f"{c.received_date.isoformat()}" for c in cases.cases])
    return ViewContext(key=f"arenden:{key}", view="Ärenden", object=f"urval {label}", period="aktuell",
                       source="list_cases",
                       items=(ContextItem("arenden", f"Tabell: ärenden ({cases.count})", rows or "Inga ärenden."),))


def insured_list(result) -> ViewContext:
    rows = _rows([f"{r.personal_id_number} · {r.first_name} {r.last_name} · {r.status} · {r.employer.name} · "
                  f"{len(r.policies)} försäkringar" for r in result.persons])
    return ViewContext(key="forsakrade", view="Bestånd", object="första sidan utan urval", period="aktuell",
                       source="list_insured_persons",
                       items=(ContextItem("bestand", f"Tabell: försäkrade ({result.total})", rows or "Inga."),))


def premiums(receivables) -> ViewContext:
    head = (f"Premiefordringar {_amount(receivables.receivables_sek)}, fakturerat {_amount(receivables.invoiced_sek)}, "
            f"inbetalt {_amount(receivables.bank_total_sek)}.")
    rows = _rows([f"{i.invoice_number} · {i.employer_org_number} · {i.period_month.isoformat()[:7]} · förfaller "
                  f"{i.due_date.isoformat()} · {_amount(i.total_sek)}" for i in receivables.open_invoices])
    return ViewContext(key="premier", view="Premier och betalningar", object="öppna fakturor", period="aktuell",
                       source="get_receivables",
                       items=(ContextItem("fordringar", "Fordringar", head),
                              ContextItem("fakturor", "Tabell: öppna fakturor", rows or "Inga öppna fakturor.")))


def rebuild_handler(request, key: str) -> ViewContext:
    """Handläggarens vy ur nyckeln, med samma läsningar som sidan (aldrig ur webbläsarens text)."""
    if not _HANDLER_KEY.match(key):
        raise HTTPException(404, "Vyn finns inte")
    kind, _, ident = key.partition(":")
    try:
        if kind == "forsakrad":
            return insured(read(request, "get_insured_overview", {"personal_id_number": ident}))
        if kind == "arenden":
            if ident not in CASE_LISTS:
                raise HTTPException(404, "Vyn finns inte")
            status, label = CASE_LISTS[ident]
            return case_list(read(request, "list_cases", {"status": status}), ident, label)
        if kind == "forsakrade":
            return insured_list(read(request, "list_insured_persons", {"page": 1, "page_size": 25}))
        return premiums(read(request, "get_receivables", {}))
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 – vyn kunde inte läsas; ingen kontext skickas
        raise HTTPException(409, "Vyn kunde inte läsas igen. Ladda om sidan.") from None
