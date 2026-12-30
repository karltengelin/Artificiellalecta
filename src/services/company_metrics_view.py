"""Skyddad läsväg för bolagsmått i Postgres."""

from dataclasses import replace
from datetime import UTC, datetime

from sqlalchemy import text

from services.contract import OperationRegistry
from services.errors import AccessDeniedError, InvalidInputError, ServiceConfigError
from services.operations import common
from services.operations.management import CompanyMetrics, CompanyMetricsQuery
from services.service import ServiceLayer


def read_company_metrics(ctx, data: CompanyMetricsQuery) -> CompanyMetrics:
    today = common.today()
    distance = (today.year - data.month.year) * 12 + today.month - data.month.month
    if not 0 <= distance <= 11:
        raise InvalidInputError("Välj aktuell månad eller någon av de elva föregående")
    row = ctx.require_session().execute(text("""
        SELECT as_of_date, period_from, period_to, insured_count, insured_suppressed, paid_sek, paid_state
        FROM company_metrics_aggregate WHERE period_from = :month
    """), {"month": data.month}).mappings().one_or_none()
    if row is None or row["as_of_date"] != today:
        raise ServiceConfigError("Bolagsvyn saknas för perioden eller har ett annat affärsdatum")
    return CompanyMetrics(read_at=datetime.now(UTC), **row)


class CompanyViewService(ServiceLayer):
    """Tillåt enbart registrerade skyddade läsvägar."""

    def execute(self, name, ctx, data, *, proposal_id=None):
        if name != "get_company_metrics":
            raise AccessDeniedError("Bolagsläsningen saknar en skyddad läsväg", operation=name, actor_id=ctx.actor.id)
        return super().execute(name, ctx, data, proposal_id=proposal_id)


def company_view_service(factory, trusted):
    registry = OperationRegistry()
    for op in trusted.registry:
        registry.add(replace(op, func=read_company_metrics) if op.name == "get_company_metrics" else op)
    if "get_company_metrics" not in registry:
        raise ServiceConfigError("Bolagsmåtten saknas i operationsregistret")
    return CompanyViewService(session_factory=factory, registry=registry, register=trusted.register, rules=trusted.rules)
