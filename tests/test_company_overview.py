"""Bolagets läge som aggregat för bolagsorkestratorn (projekt 12 steg 3, B-062 G13b)."""

from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from agents.ecosystem import Ecosystem
from services import (
    Actor,
    AgentAccess,
    OperationContext,
    ServiceLayer,
    default_registry,
)
from services.db import session_factory_for
from services.operations import common
from services.operations.company_overview import _cells
from utils.demo_data import create_demo_database

pytestmark = pytest.mark.filterwarnings("ignore:Dialect sqlite:sqlalchemy.exc.SAWarning")

OPERATIONS = ("get_case_overview", "get_receivables_overview", "get_pension_overview")
AGENT = OperationContext(actor=Actor.agent("company_orchestrator"))
HUMAN = OperationContext(actor=Actor.human("karl"))


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setattr(common, "today", lambda: date(2026, 11, 15))
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    create_demo_database(engine, with_proposals=False)
    return ServiceLayer(session_factory=session_factory_for(engine))


def test_aggregaten_ar_agentnivå_utan_personuppgifter_och_monteras_bara_for_centralen(service):
    eco = Ecosystem.load()
    for name in OPERATIONS:
        op = default_registry.get(name)
        assert (op.kind.value, op.pii) == ("read", False)
        assert service.decision(name).effective == AgentAccess.AGENT
        assert eco.pod_of(name) == "bolagslage"
    assert eco.pods["bolagslage"].mountable_by == ("operator_central",)

    # B-063 H5: listorna hör till försäkringens arbetslistmandat.
    worklists = eco.pods["arbetslistor"]
    assert worklists.mountable_by == ("forsakring",)
    for name in ("list_cases", "list_insured_persons", "list_invoices", "get_receivables"):
        assert default_registry.get(name).kind.value == "read"
        assert service.decision(name).effective == AgentAccess.AGENT
        assert worklists.skills[name].service_operation == name
        assert worklists.skills[name].worklist_mandate
    assert service.decision("get_pension_status").effective == AgentAccess.HUMAN_ONLY


def test_smaceller_doljs_sa_att_de_inte_kan_raknas_fram():
    cells = {c.key: c for c in _cells({"a": 3, "b": 12, "c": 0, "d": 40})}
    assert cells["a"].count is None and cells["a"].hidden
    assert cells["b"].count is None, "kompletterande döljning: annars ger totalen den dolda cellen"
    assert cells["c"].count == 0 and cells["d"].count == 40


def test_arendelaget_visar_antal_men_inga_arenden(service):
    out = service.execute("get_case_overview", AGENT, {}).output.model_dump(mode="json")
    assert set(out) == {"as_of_date", "open_total", "open_by_type", "open_by_status", "closed_total"}
    assert out["as_of_date"] == "2026-11-15"
    visible = [c["count"] for c in out["open_by_type"] if c["count"] is not None]
    assert all(n == 0 or n >= 10 for n in visible)
    assert "CASE-" not in str(out)
    assert service.execute("get_case_overview", HUMAN, {}).output == service.execute(
        "get_case_overview", AGENT, {}).output


def test_fordringarna_som_bolagstotaler(service):
    out = service.execute("get_receivables_overview", AGENT, {}).output
    full = service.execute("get_receivables", HUMAN, {}).output
    assert out.receivables_sek == full.receivables_sek and out.balanced == full.balanced
    assert out.open_invoices == len(full.open_invoices) and out.overdue_invoices <= out.open_invoices
    dumped = out.model_dump(mode="json")
    assert "employer_org_number" not in str(dumped) and "invoice_number" not in str(dumped)


def test_uttagsflodet_utan_arendenummer(service):
    out = service.execute("get_pension_overview", AGENT, {}).output.payload
    assert set(out) >= {"months", "parts", "open_cases_by_type", "balances", "introduced_steps"}
    assert "case_number" not in str(out) and "personal_id_number" not in str(out)
    if out["parts"] is not None:
        visible = [c["count"] for c in out["parts"]["by_state"] if c["count"] is not None]
        assert all(n == 0 or n >= 10 for n in visible)
