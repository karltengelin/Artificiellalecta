"""Uppdragskostnad från individuella observationer. Journalens summor är avstämningsvärden."""

from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal

from ai.costs import CostRecord, unique_costs


def rollup(records: Iterable[CostRecord], *, root: str) -> dict:
    unique, conflicts = unique_costs(records)
    parents = {}
    ambiguous = set()
    for r in unique:
        if r.run_id and r.parent_run_id:
            if r.run_id in parents and parents[r.run_id] != r.parent_run_id:
                ambiguous.add(r.run_id)
            parents[r.run_id] = r.parent_run_id

    def belongs(r):
        if r.root_run_id:
            return r.root_run_id == root
        current, seen = r.run_id, set()
        while current and current not in seen and current not in ambiguous:
            if current == root:
                return True
            seen.add(current)
            current = parents.get(current)
        return False

    selected = [r for r in unique if belongs(r)]
    missing = [r.record_id for r in unique if not r.root_run_id and not belongs(r)
               and (not r.run_id or r.run_id in ambiguous or r.run_id not in parents)]
    groups = {key: {} for key in ("team", "agent", "model", "run_id", "task_id", "parent_run_id")}
    totals = defaultdict(Decimal)
    own = defaultdict(Decimal)
    unknown = []
    priced = 0
    # Faktura och uppskattning för samma försök får aldrig adderas inom en grund.
    for r in selected:
        if r.basis == "not_sent":
            continue
        if r.basis == "unknown":
            unknown.append(r.record_id)
            continue
        if r.basis not in ("direct_billed", "price_estimate", "subscription_value", "verified_zero"):
            continue
        priced += 1
        key = (r.basis, r.currency)
        totals[key] += r.amount
        if r.run_id == root:
            own[key] += r.amount
        for field, group in groups.items():
            label = getattr(r, field) or "saknas"
            bucket = group.setdefault(label, defaultdict(Decimal))
            bucket[key] += r.amount
    observed = len({r.attempt_id or r.record_id for r in selected if r.basis != "not_sent"})
    priced_attempts = len({r.attempt_id or r.record_id for r in selected
                          if r.basis in ("direct_billed", "price_estimate", "subscription_value", "verified_zero")})
    return {"root": root, "totals": dict(totals), "own": dict(own), "groups": groups, "unknown": unknown,
            "unlinked": missing, "conflicts": sorted(conflicts), "priced_observations": priced,
            "observed_attempts": observed, "priced_attempts": priced_attempts,
            "ambiguous_runs": sorted(ambiguous),
            "coverage_verified": False}


def reconcile_journal(summary: dict, *, basis: str, currency: str, journal_total: Decimal) -> Decimal | None:
    """Avvikelse mot journalen. Journalbeloppet ingår aldrig i anropssumman."""
    observed = summary["totals"].get((basis, currency))
    return None if observed is None else observed - journal_total
