"""Tester för AIClient: rollupplösning, reservkedja, strukturerade svar och loggning.

Alla anrop går mot FakeProvider – inga nätverksanrop, ingen kostnad.
"""

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import BaseModel

from ai import (
    AIClient,
    AIConfig,
    ConfigError,
    InvalidRequestError,
    Message,
    MissingKeyError,
    ProviderUnavailableError,
    StructuredOutputError,
    ToolResult,
    ToolSpec,
)
from ai.costs import (
    CostRecord,
    d10_summary,
    normalize_ai_call,
    normalize_cli_event,
    unique_costs,
)
from ai.providers.fake import FakeProvider, text_result, tool_call_result
from ai.tracing import MemoryTraceSink


def make_config() -> AIConfig:
    price = {"input": 10.0, "output": 20.0}
    return AIConfig.from_dict(
        {
            "providers": {
                "alpha": {"type": "fake", "api_key_env": "ALPHA_KEY"},
                "beta": {"type": "fake", "api_key_env": "BETA_KEY"},
            },
            "models": {
                "alpha:big": {"price": price, "capabilities": {"effort": True}},
                "alpha:plain": {"price": price, "capabilities": {"tools": False, "structured_output": False}},
                "beta:big": {"price": price, "capabilities": {"effort": True}},
            },
            "roles": {
                "standard": {"model": "alpha:big", "fallbacks": ["beta:big"], "effort": "medium"},
                "plain": {"model": "alpha:plain", "fallbacks": ["beta:big"]},
            },
        }
    )


def make_client(alpha=None, beta=None, *, environ=None, sink=None) -> AIClient:
    overrides = {}
    if alpha is not None:
        overrides["alpha"] = alpha
    if beta is not None:
        overrides["beta"] = beta
    return AIClient(
        make_config(),
        sink=sink if sink is not None else MemoryTraceSink(),
        provider_overrides=overrides,
        environ=environ if environ is not None else {},
    )


def test_cost_records_bind_attempts_and_preserve_price_version():
    sink = MemoryTraceSink()
    alpha = FakeProvider([ProviderUnavailableError("syntetiskt fel", provider="alpha")])
    beta = FakeProvider([text_result("klart")])
    ai = make_client(alpha, beta, sink=sink).bind(
        team="compliance", agent="testagent", run_id="run-1", cost_category="test",
        environment_id="demo", dataset_ref="demo:fixture", task_id="task-1",
    )
    ai.ask("syntetiskt", step="1")
    first, second = sink.records
    assert first.attempt_id != second.attempt_id
    assert second.previous_attempt_id == first.attempt_id
    assert first.cost_basis == "unknown" and first.cost_amount is None
    assert second.cost_basis == "price_estimate" and second.cost_amount == Decimal("0.0014")
    assert second.price_version.startswith("sha256:") and second.effort == "medium"
    assert second.environment_id == "demo" and second.cost_category == "test"
    assert second.task_id == "task-1"
    normalized = normalize_ai_call(second.model_dump(mode="json"), source_id="fixture", position=0)
    assert normalized.amount == second.cost_amount and normalized.usage["input_tokens"] == 100


def test_d10_separates_charges_estimates_subscriptions_and_periods():
    base = {"timestamp": datetime(2026, 12, 12, tzinfo=UTC), "category": "build", "currency": "USD"}
    charge = CostRecord(record_id="charge:1", attempt_id="a", basis="direct_billed",
                        amount=Decimal(2), billing_route="api", source_ref="invoice:test:1", **base)
    estimate = CostRecord(record_id="attempt:a", attempt_id="a", basis="price_estimate",
                          amount=Decimal(3), billing_route="api", **base)
    subscription = CostRecord(record_id="attempt:b", attempt_id="b", basis="subscription_value",
                              amount=Decimal(4), billing_route="subscription", **base)
    fee = CostRecord(record_id="fee:1", basis="subscription_fee", amount=Decimal(5), **base)
    shared = CostRecord(record_id="allocation:1", basis="allocated_shared", amount=Decimal(1), **base)
    unknown = CostRecord(record_id="attempt:c", attempt_id="c", billing_route="api", **base)
    old = charge.model_copy(update={"record_id": "old", "timestamp": datetime(2026, 12, 11, 23, 59, tzinfo=UTC)})
    operations = charge.model_copy(update={"record_id": "operations", "category": "operations"})
    summary = d10_summary([charge, charge, estimate, subscription, fee, shared, unknown, old, operations],
                          until=datetime(2027, 3, 1, tzinfo=UTC))
    assert summary["direct_usd"] == Decimal(2)
    assert summary["totals"][("subscription_value", "USD")] == Decimal(4)
    assert summary["totals"][("subscription_fee", "USD")] == Decimal(5)
    assert summary["totals"][("allocated_shared", "USD")] == Decimal(1)
    assert summary["unknown"] == ["attempt:b", "attempt:c"] and not summary["coverage_verified"]
    assert summary["open_reservations_usd"] is None and summary["verified_remaining_usd"] is None
    reserved = d10_summary([], until=datetime(2027, 3, 1, tzinfo=UTC), open_reservations_usd=Decimal("1.5"))
    assert reserved["open_reservations_usd"] == Decimal("1.5") and reserved["verified_remaining_usd"] is None


def test_d10_period_end_and_verified_zero_require_evidence():
    from pydantic import ValidationError

    end = datetime(2027, 2, 8, tzinfo=UTC)
    base = {"timestamp": datetime(2026, 12, 12, tzinfo=UTC), "category": "test"}
    with pytest.raises(ValidationError):
        CostRecord(record_id="zero", basis="verified_zero", amount=0, **base)
    zero = CostRecord(record_id="zero", attempt_id="z", basis="verified_zero", amount=0,
                      source_ref="receipt:zero", **base)
    unknown = CostRecord(record_id="attempt:z", attempt_id="z", **base)
    late = CostRecord(record_id="late", basis="direct_billed", amount=5, source_ref="receipt:late",
                      timestamp=end, category="test")
    assert d10_summary([zero, unknown, late], until=end)["unknown"] == []
    assert d10_summary([zero, unknown, late], until=end)["direct_usd"] is None
    assert d10_summary([], until=datetime(2027, 3, 1, tzinfo=UTC))["direct_usd"] is None


def test_cost_identity_legacy_conflicts_and_cli_snapshots():
    row = {"timestamp": "2026-12-12T00:00:00Z", "outcome": "error"}
    a = normalize_ai_call(row, source_id="original", position=0)
    b = normalize_ai_call(row, source_id="original", position=10)
    assert a.record_id != b.record_id and a.amount is None
    assert normalize_cli_event({"type": "development_coder_usage", "cost_usd": 3}) is None
    event = {"type": "development_coder_attempt", "cost_record": a.model_dump(mode="json")}
    assert normalize_cli_event(event) == a
    records, conflicts = unique_costs([a, a.model_copy(update={"source_ref": "copy"}),
                                       a.model_copy(update={"outcome": "ok"}), b])
    assert records == [b] and conflicts == {a.record_id}


def test_missing_price_and_server_fallback_keep_usage_without_inventing_cost():
    config = make_config()
    config.models["alpha:big"].price = None
    sink = MemoryTraceSink()
    client = AIClient(config, sink=sink, provider_overrides={"alpha": FakeProvider([text_result("klart")])}, environ={})
    client.ask("syntetiskt")
    assert sink.records[0].usage_known and sink.records[0].cost_basis == "unknown"
    assert sink.records[0].cost_amount is None and sink.records[0].price_version is None

    config = make_config()
    config.models["alpha:big"].options["server_side_fallback"] = True
    sink = MemoryTraceSink()
    client = AIClient(config, sink=sink, provider_overrides={"alpha": FakeProvider([text_result("klart")])}, environ={})
    client.ask("syntetiskt")
    assert sink.records[0].usage_known and sink.records[0].cost_amount is None


def test_local_price_configuration_and_price_changes_are_versioned():
    from ai.config import DEFAULT_CONFIG_PATH, Price, load_config
    from ai.types import Usage

    config = load_config(DEFAULT_CONFIG_PATH, environ={})
    for spec in config.models.values():
        assert spec.price is not None
        assert spec.price.version(spec.ref).startswith("sha256:")
    price = Price(input=2, output=10, cached_input=0.2, cache_write=2.5)
    changed = price.model_copy(update={"input": 3})
    usage = Usage(input_tokens=100, cached_input_tokens=40, cache_write_tokens=10, output_tokens=20)
    assert price.cost_decimal(usage) == Decimal("0.000333")
    assert price.version("p:m") != changed.version("p:m")
    assert price.cost_decimal(usage) != changed.cost_decimal(usage)


def test_missing_or_invalid_usage_is_unknown():
    from types import SimpleNamespace

    from ai.providers.base import usage_is_known

    assert not usage_is_known(None)
    assert not usage_is_known(SimpleNamespace(input_tokens=0, output_tokens=None))
    assert not usage_is_known(SimpleNamespace(input_tokens=-1, output_tokens=1))
    assert usage_is_known(SimpleNamespace(input_tokens=0, output_tokens=0))


def test_cost_rollup_root_children_retries_and_duplicates():
    from ai.cost_rollup import reconcile_journal, rollup

    base = {"timestamp": datetime(2026, 12, 12, tzinfo=UTC), "root_run_id": "root"}
    rows = []
    for i, (run, team, agent, model) in enumerate([
        ("root", "ledning", "chef", "a"), ("one", "a", "a1", "a"),
        ("one", "a", "a1", "a"), ("one", "a", "a1", "b"),
        ("two", "b", "b1", "b"), ("continued", "b", "b1", "b"),
    ]):
        rows.append(CostRecord(record_id=f"a{i}", attempt_id=f"a{i}", run_id=run,
                               parent_run_id=None if run == "root" else "root", team=team,
                               agent=agent, model=model, basis="direct_billed", amount=Decimal("0.10"),
                               source_ref=f"invoice:{i}", **base))
    unknown = CostRecord(record_id="unknown", run_id="two", **base)
    summary = rollup([*rows, rows[0], unknown], root="root")
    assert summary["totals"][("direct_billed", "USD")] == Decimal("0.60")
    assert summary["own"][("direct_billed", "USD")] == Decimal("0.10")
    assert summary["groups"]["team"]["a"][("direct_billed", "USD")] == Decimal("0.30")
    assert summary["unknown"] == ["unknown"] and not summary["coverage_verified"]
    assert summary["observed_attempts"] == 7 and summary["priced_attempts"] == 6
    assert reconcile_journal(summary, basis="direct_billed", currency="USD", journal_total=Decimal("0.60")) == 0


class Bedomning(BaseModel):
    kraver_eskalering: bool
    motivering: str


class TestGrundanrop:
    def test_ask_ger_text_och_loggar_med_kontext(self):
        sink = MemoryTraceSink()
        alpha = FakeProvider([text_result("Hej", input_tokens=1000, output_tokens=500)])
        ai = make_client(alpha, sink=sink).bind(team="forsakring", agent="case_handler", run_id="r1")

        assert ai.ask("Säg hej") == "Hej"

        (record,) = sink.records
        assert record.outcome == "ok"
        assert (record.team, record.agent, record.run_id) == ("forsakring", "case_handler", "r1")
        assert record.model_ref == "alpha:big"
        # 1000 × 10 + 500 × 20 per miljon tokens
        assert record.cost_usd == pytest.approx(0.02)
        assert record.content is None  # inget innehåll loggas som standard (B-006)

    def test_rollens_effort_skickas_och_kan_overstyras(self):
        alpha = FakeProvider([text_result("a"), text_result("b")])
        ai = make_client(alpha)
        ai.ask("x")
        ai.ask("x", effort="high")
        assert [r.effort for r in alpha.requests] == ["medium", "high"]

    def test_effort_skickas_inte_till_modell_utan_stod(self):
        alpha = FakeProvider([text_result("a")])
        make_client(alpha).ask("x", model="alpha:plain", effort="high")
        assert alpha.requests[0].effort is None

    def test_systeminstruktion_och_tokengrans_nar_adaptern(self):
        alpha = FakeProvider([text_result("a")])
        make_client(alpha).ask("x", system="Du är handläggare.", max_output_tokens=123)
        request = alpha.requests[0]
        assert (request.system, request.max_output_tokens, request.model) == (
            "Du är handläggare.", 123, "big",
        )

    def test_innehallsloggning_kan_slas_pa_for_felsokning(self):
        sink = MemoryTraceSink()
        alpha = FakeProvider([text_result("Svar")])
        make_client(alpha, sink=sink, environ={"AI_LOG_CONTENT": "true"}).ask("Fråga")
        content = sink.records[0].content
        assert content["response_text"] == "Svar"
        assert content["messages"][0]["text"] == "Fråga"


class TestReservkedja:
    def test_driftstorning_byter_till_reservmodell(self):
        sink = MemoryTraceSink()
        alpha = FakeProvider([ProviderUnavailableError("529 overloaded", provider="alpha")])
        beta = FakeProvider([text_result("från beta")])
        response = make_client(alpha, beta, sink=sink).complete([Message.user("x")])

        assert response.text == "från beta"
        assert response.model_ref == "beta:big"
        assert response.fallback_from == ("alpha:big",)
        assert [r.outcome for r in sink.records] == ["error", "ok"]
        assert sink.records[1].fallback_from == ["alpha:big"]

    def test_fel_i_anropet_byter_inte_modell(self):
        alpha = FakeProvider([InvalidRequestError("400 bad request", provider="alpha")])
        beta = FakeProvider([text_result("ska inte nås")])
        with pytest.raises(InvalidRequestError):
            make_client(alpha, beta).ask("x")
        assert beta.requests == []

    def test_saknad_nyckel_hoppar_till_reserv(self):
        # alpha har ingen override och ingen nyckel i miljön -> hoppas över
        sink = MemoryTraceSink()
        beta = FakeProvider([text_result("från beta")])
        response = make_client(beta=beta, sink=sink, environ={}).complete([Message.user("x")])

        assert response.model_ref == "beta:big"
        skipped = sink.records[0]
        assert (skipped.outcome, skipped.error_type) == ("skipped", "MissingKeyError")
        assert "ALPHA_KEY" in skipped.error_message

    def test_inga_nycklar_alls_ger_samlat_fel(self):
        with pytest.raises(MissingKeyError) as info:
            make_client(environ={}).ask("x")
        assert info.value.variables == ["ALPHA_KEY", "BETA_KEY"]

    def test_alla_modeller_nere_ger_sista_felet(self):
        alpha = FakeProvider([ProviderUnavailableError("nere", provider="alpha")])
        beta = FakeProvider([ProviderUnavailableError("också nere", provider="beta")])
        with pytest.raises(ProviderUnavailableError, match="också nere"):
            make_client(alpha, beta).ask("x")

    def test_modell_utan_verktygsstod_hoppas_over(self):
        alpha = FakeProvider([text_result("ska inte nås")])
        beta = FakeProvider([text_result("ok")])
        tool = ToolSpec(name="t", description="d", parameters={"type": "object", "properties": {}})
        response = make_client(alpha, beta).complete([Message.user("x")], model="plain", tools=[tool])
        assert response.model_ref == "beta:big"
        assert alpha.requests == []

    def test_explicit_modell_utan_stod_ger_configerror(self):
        tool = ToolSpec(name="t", description="d", parameters={"type": "object", "properties": {}})
        with pytest.raises(ConfigError, match="verktyg"):
            make_client(FakeProvider()).complete([Message.user("x")], model="alpha:plain", tools=[tool])


class TestStruktureradeSvar:
    def test_svaret_valideras_till_pydantic_instans(self):
        alpha = FakeProvider([text_result('{"kraver_eskalering": true, "motivering": "Oklart"}')])
        result = make_client(alpha).ask_structured("Bedöm", Bedomning)
        assert result == Bedomning(kraver_eskalering=True, motivering="Oklart")
        schema = alpha.requests[0].output_schema
        assert schema["additionalProperties"] is False
        assert alpha.requests[0].output_schema_name == "Bedomning"

    def test_ogiltigt_svar_ger_structuredoutputerror(self):
        alpha = FakeProvider([text_result('{"kraver_eskalering": "kanske"}')])
        with pytest.raises(StructuredOutputError) as info:
            make_client(alpha).ask_structured("Bedöm", Bedomning)
        assert "kanske" in info.value.raw_text

    def test_avklippt_svar_anger_utdatataket(self):
        cut = replace(text_result('{"kraver_eskalering": tr'), stop_reason="max_tokens")
        with pytest.raises(StructuredOutputError, match="utdatataket") as info:
            make_client(FakeProvider([cut])).ask_structured("Bedöm", Bedomning)
        assert info.value.stop_reason == "max_tokens"

    def test_avbojt_svar_ger_structuredoutputerror_i_ask_structured(self):
        refusal = replace(text_result(""), stop_reason="refusal")
        with pytest.raises(StructuredOutputError, match="refusal"):
            make_client(FakeProvider([refusal])).ask_structured("x", Bedomning)


class TestVerktygsloop:
    def test_tva_varv_med_verktygsanrop(self):
        alpha = FakeProvider(
            [
                tool_call_result("get_income_base_amount", {"year": 2026}, call_id="c1"),
                text_result("IBB 2026 är 83 400 kr."),
            ]
        )
        ai = make_client(alpha)
        tool = ToolSpec(
            name="get_income_base_amount",
            description="Hämtar inkomstbasbeloppet för ett år",
            parameters={"type": "object", "properties": {"year": {"type": "integer"}}},
        )
        messages = [Message.user("Vad är IBB 2026?")]

        first = ai.complete(messages, tools=[tool])
        assert first.stop_reason == "tool_use"
        messages.append(first.to_message())
        call = first.tool_calls[0]
        messages.append(Message.from_tool_results([ToolResult(call_id=call.id, content="83400")]))

        second = ai.complete(messages, tools=[tool])
        assert second.text == "IBB 2026 är 83 400 kr."

        sent = alpha.requests[1].messages
        assert [m.role for m in sent] == ["user", "assistant", "user"]
        assert sent[1].tool_calls[0].arguments == {"year": 2026}
        assert sent[2].tool_results[0].content == "83400"


class TestBind:
    def test_bind_andrar_inte_ursprungsklienten(self):
        ai = make_client(FakeProvider())
        bound = ai.bind(team="kapital")
        assert ai.context.team is None
        assert bound.context.team == "kapital"
        assert bound.config is ai.config

    def test_tomt_meddelande_avvisas(self):
        with pytest.raises(ValueError):
            make_client(FakeProvider()).complete([])
