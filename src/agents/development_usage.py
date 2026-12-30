"""Mätning av enskilda CLI-försök. CLI-belopp är användningsvärden tills fakturan stämts av."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from agents.development import CoderUsage, CodingError
from ai.costs import CostRecord


class CoderMeter:
    def __init__(self, provider, auth, budget_usd):
        self.usage = CoderUsage(provider=provider, auth=auth, budget_usd=budget_usd, estimated=True)
        self.last_cost_record: CostRecord | None = None

    def start_attempt(self, task):
        attempt = uuid4().hex
        self.last_cost_record = CostRecord(
            record_id=f"attempt:{attempt}", attempt_id=attempt, timestamp=datetime.now(UTC),
            category="build", task_id=str(task.case_id), provider=self.usage.provider,
            billing_route="subscription" if self.usage.auth == "subscription" else "api",
            outcome="unknown",
        )
        self.usage = self.usage.model_copy(update={
            "calls": self.usage.calls + 1, "unknown_calls": self.usage.unknown_calls + 1,
        })

    def finish_attempt(self, *, amount=None, model=None, usage=None, outcome="ok"):
        record = self.last_cost_record
        if record is None:
            raise CodingError("CLI-försöket saknar identitet.")
        if amount is not None:
            amount = Decimal(str(amount))
            if not amount.is_finite() or amount < 0:
                amount = None
        basis = ("subscription_value" if self.usage.auth == "subscription" else "price_estimate") \
            if amount is not None else "unknown"
        self.last_cost_record = record.model_copy(update={
            "amount": amount, "basis": basis, "model": model, "usage": usage, "outcome": outcome,
        })
        self.usage = self.usage.model_copy(update={
            "model": model or self.usage.model,
            "cost_usd": round(self.usage.cost_usd + float(amount or 0), 6),
            "unknown_calls": self.usage.unknown_calls - int(amount is not None),
        })
