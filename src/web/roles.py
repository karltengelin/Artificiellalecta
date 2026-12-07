"""Roller och arbetsytor ur den granskade konfigurationen `roles.yaml` (B-062 G4–G5).

Samma objekt styr sidomenyn och serverns behörighet, så att det en roll ser och det
servern tillåter inte kan glida isär.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml

from web.operator_auth import Role

CONFIG = Path(__file__).with_name("roles.yaml")


@dataclass(frozen=True)
class Page:
    path: str
    label: str
    also: tuple[str, ...] = ()
    count: str | None = None
    environments: tuple[str, ...] | None = None

    def is_current(self, path: str, siblings: tuple[Page, ...]) -> bool:
        """Den längsta matchande sidan i ytan är aktiv, så att Översikt inte lyser under Värderingar."""
        best = max(
            ((len(prefix), page) for page in siblings for prefix in (page.path, *page.also) if _within(path, prefix)),
            default=(0, None), key=lambda item: item[0],
        )[1]
        return best is self


@dataclass(frozen=True)
class Area:
    id: str
    label: str
    prefixes: tuple[str, ...]
    pages: tuple[Page, ...]
    environments: tuple[str, ...] | None = None
    dialog: bool = False  # rollens dialogyta (G9): överst i menyn, inte bland arbetsytorna

    def available_in(self, database: str) -> bool:
        return self.environments is None or database in self.environments

    def current_page(self, path: str) -> Page | None:
        return next((page for page in self.pages if page.is_current(path, self.pages)), None)

    def missing_in(self, database: str, path: str) -> bool:
        """Sidan finns inte i miljön: ytan eller den aktuella sidan är begränsad till andra miljöer."""
        if not self.available_in(database):
            return True
        page = self.current_page(path)
        return page is not None and page.environments is not None and database not in page.environments


@dataclass(frozen=True)
class RoleConfig:
    role: Role
    label: str
    start: str
    areas: tuple[str, ...]
    decisions: tuple[str, ...] | None  # None: alla beslut
    pending: str | None = None
    everywhere: bool = False  # areas: all – också adresser utanför ytorna, så att 404 visas som vanligt


def _within(path: str, prefix: str) -> bool:
    return path == prefix or path.startswith(prefix.rstrip("/") + "/")


@dataclass(frozen=True)
class Roles:
    areas: tuple[Area, ...]
    roles: dict[Role, RoleConfig]
    common: tuple[str, ...]

    def area_for(self, path: str) -> Area | None:
        """Den längsta matchande adressen avgör ytan."""
        matches = [(len(prefix), area) for area in self.areas for prefix in area.prefixes if _within(path, prefix)]
        return max(matches, key=lambda item: item[0])[1] if matches else None

    def role(self, role: Role) -> RoleConfig:
        return self.roles[role]

    def areas_for(self, role: Role) -> tuple[Area, ...]:
        allowed = self.roles[role].areas
        return tuple(area for area in self.areas if area.id in allowed)

    def allows(self, role: Role | None, path: str) -> bool:
        if role is None:
            return False
        if self.roles[role].everywhere or any(_within(path, prefix) for prefix in self.common):
            return True
        area = self.area_for(path)
        return area is not None and area.id in self.roles[role].areas

    def may_decide(self, role: Role | None, operation: str) -> bool:
        if role is None:
            return False
        decisions = self.roles[role].decisions
        return decisions is None or operation in decisions

    def decision_scope(self, role: Role | None) -> tuple[str, ...] | None:
        """Godkännandeoperationerna rollen ser i kön; None betyder alla."""
        return () if role is None else self.roles[role].decisions

    def dialog_for(self, role: Role | None) -> Area | None:
        """Rollens dialogyta, om den har en (G9)."""
        return next((area for area in self.areas_for(role) if area.dialog), None) if role is not None else None

    def start_for(self, role: Role | None) -> str:
        return self.roles[role].start if role is not None else self.roles[Role.OPERATOR].start


def parse(raw: dict) -> Roles:
    if raw.get("version") != 1:
        raise ValueError("roles.yaml: okänd version")
    areas = tuple(
        Area(
            ident,
            item["label"],
            tuple(item["prefixes"]),
            tuple(Page(page["path"], page["label"], tuple(page.get("also", ())), page.get("count"),
                       tuple(page["environments"]) if "environments" in page else None)
                  for page in item["pages"]),
            tuple(item["environments"]) if "environments" in item else None,
            bool(item.get("dialog", False)),
        )
        for ident, item in raw["areas"].items()
    )
    area_ids = tuple(area.id for area in areas)
    common = tuple(raw.get("common", ()))
    if set(raw["roles"]) != {role.value for role in Role}:
        raise ValueError("roles.yaml: rollerna ska vara exakt " + ", ".join(role.value for role in Role))
    roles = {}
    for key, item in raw["roles"].items():
        role = Role(key)
        listed = area_ids if item["areas"] == "all" else tuple(item["areas"])
        unknown = set(listed) - set(area_ids)
        if unknown:
            raise ValueError(f"roles.yaml: rollen {key} har okända arbetsytor {sorted(unknown)}")
        decisions = None if item["decisions"] == "all" else tuple(item["decisions"])
        roles[role] = RoleConfig(role, item["label"], item["start"], listed, decisions, item.get("pending"),
                                 everywhere=item["areas"] == "all")
    result = Roles(areas, roles, common)
    for area in areas:
        for page in area.pages:
            if result.area_for(page.path) is not area:
                raise ValueError(f"roles.yaml: sidan {page.path} ligger utanför ytan {area.id}")
    for config in roles.values():
        if not result.allows(config.role, config.start):
            raise ValueError(f"roles.yaml: startsidan för {config.role.value} ligger utanför rollens ytor")
    return result


@cache
def load(path: Path = CONFIG) -> Roles:
    return parse(yaml.safe_load(path.read_text(encoding="utf-8")))
