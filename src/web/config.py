"""Inställningar för handläggar-UI:t – läses ur miljön (och `.env`).

| Variabel          | Standard | Innehåll                                                       |
|-------------------|----------|----------------------------------------------------------------|
| `HANDLAGGARE_ID`  | `karl`   | Handläggarens id – aktören `Actor.human(id)` i händelseloggen  |
| `HANDLAGGARE_DB`  | `demo`   | `demo` (lokal SQLite), `svc_test` (förhandsmiljön: kopia av    |
|                   |          | Lakebase i isolerad Postgres, B-065) eller `lakebase`          |
|                   |          | (beståndet via `DATABASE_URL` – bara uttryckligen)             |

Lakebase-beståndet väljs aldrig av sig självt: `DATABASE_URL` finns i `.env`
men används bara med `HANDLAGGARE_DB=lakebase`.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from utils.preview_environment import TEST_URL, PreviewNotice, is_sealed
from web.development_github import DEFAULT_REPOSITORY, REPOSITORY_PATTERN

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

REPO_ROOT = Path(__file__).resolve().parents[2]

#: Databaser UI:t kan köras mot, med etikett för sidhuvudet.
DATABASES = {
    "demo": "DEMO – lokal övningsdata",
    "svc_test": "FÖRHANDSMILJÖ – kopia av Lakebase",
    "lakebase": "Lakebase – gemensamt bestånd",
}

DEFAULT_PORTS = {"lakebase": 8765, "svc_test": 8766, "demo": 8767}
SWITCHABLE_DATABASES = {
    "lakebase": "Lakebase – gemensamt bestånd (Postgres)",
    "demo": "Demo – lokal övningsdata (SQLite)",
}

_HANDLER_ID = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,99}$")

#: Teamrollernas konton (B-062 G6), ett namngivet konto per roll i `.env`:
#: roll → (variabel för inloggningsnamn, variabel för Argon2id-hash, standardnamn).
#: Operatören och handläggaren har sina äldre variabler (OPERATOR_*, HANDLAGGARE_*).
TEAM_ACCOUNTS = {
    "aktuarie": ("AKTUARIE_LOGIN_ID", "AKTUARIE_PASSWORD_HASH", "aktuarie"),
    "kapitalforvaltare": ("KAPITALFORVALTARE_LOGIN_ID", "KAPITALFORVALTARE_PASSWORD_HASH", "kapitalforvaltare"),
    "compliance": ("COMPLIANCE_LOGIN_ID", "COMPLIANCE_PASSWORD_HASH", "compliance"),
    "utvecklare": ("UTVECKLARE_LOGIN_ID", "UTVECKLARE_PASSWORD_HASH", "utvecklare"),
}


def team_accounts_from(values) -> tuple[tuple[str, str, str], ...]:
    """(roll, inloggningsnamn, hash) för de teamroller som har en hash i miljön eller `.env`."""
    accounts = []
    for role, (id_key, hash_key, default) in TEAM_ACCOUNTS.items():
        encoded = (values.get(hash_key) or "").strip()
        if encoded:
            accounts.append((role, (values.get(id_key) or "").strip() or default, encoded))
    return tuple(accounts)


class WebConfigError(ValueError):
    """Ogiltig inställning för handläggar-UI:t."""


@dataclass(frozen=True)
class WebSettings:
    handler_id: str = "karl"
    database: str = "demo"
    demo_path: Path = REPO_ROOT / "data" / "handlaggare_demo.db"  # *.db är gitignorerat
    #: Värdar som får anropa UI:t (Host-huvudet) – skydd mot DNS-rebinding
    allowed_hosts: tuple[str, ...] = field(default=("127.0.0.1", "localhost"))
    operator_manifest: Path | None = None
    operator_dataset_id: str | None = None
    operator_id: str = "karl"
    operator_password_hash: str | None = field(default=None, repr=False)
    handler_login_id: str = "handlaggare"
    handler_password_hash: str | None = field(default=None, repr=False)
    #: (roll, inloggningsnamn, hash) för aktuarie, kapitalförvaltare, compliance och utvecklare
    team_accounts: tuple[tuple[str, str, str], ...] = field(default=(), repr=False)
    # Webbstarter från miljön använder plattformsinloggning. Explicita äldre
    # appinstanser kan fortfarande använda den avgränsade operatörsinloggningen.
    portal_login: bool = False
    actuary_workspace: bool = False
    company_orchestrator: bool = False
    development_github_repository: str = DEFAULT_REPOSITORY
    development_github_token: str | None = field(default=None, repr=False)
    #: Simulerad affärsdag för en lokal provkörning (paket B steg 8, Z13): visas i sidhuvudet och sätts per
    #: förfrågan av `python -m web --affarsdag`. Aldrig mot Lakebase.
    business_day: date | None = None
    #: Demodatabasens schema lämnas som det är (inga tabeller läggs till) – för prov utan steg 4–7 (Z13)
    keep_schema: bool = False
    capital_read_database_url: str | None = field(default=None, repr=False)
    capital_period_file: Path | None = None
    capital_period_checksum: str | None = None
    capital_period_decision: str | None = None
    capital_model_scenario: str | None = None
    capital_order_test_url: str | None = field(default=None, repr=False)
    #: Förhandsmiljöns notis (B-065, AP9): kopians ursprung och koden som körs. Sätts av `python -m web` i svc_test.
    preview: PreviewNotice | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        if not _HANDLER_ID.match(self.handler_id):
            raise WebConfigError(
                f"Ogiltigt HANDLAGGARE_ID '{self.handler_id}' – små bokstäver, siffror, _ . -, högst 100 tecken"
            )
        if self.database not in DATABASES:
            raise WebConfigError(
                f"Okänd databas '{self.database}' – välj {', '.join(DATABASES)} (HANDLAGGARE_DB)"
            )
        if self.preview is not None and self.database != "svc_test":
            raise WebConfigError("Förhandsmiljöns notis gäller bara svc_test")
        if (self.business_day is not None or self.keep_schema) and self.database != "demo":
            raise WebConfigError("Simulerad affärsdag och oförändrat schema gäller bara den lokala demodatabasen")
        if self.operator_dataset_id is not None and not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,100}", self.operator_dataset_id):
            raise WebConfigError("OPERATOR_DATASET_ID ska vara en kort datasetreferens utan personuppgifter")
        if not _HANDLER_ID.fullmatch(self.operator_id):
            raise WebConfigError("Ogiltigt OPERATOR_ID – små bokstäver, siffror, _ . -, högst 100 tecken")
        if not _HANDLER_ID.fullmatch(self.handler_login_id):
            raise WebConfigError("Ogiltigt HANDLAGGARE_LOGIN_ID – små bokstäver, siffror, _ . -, högst 100 tecken")
        if self.handler_password_hash and self.handler_login_id == self.operator_id:
            raise WebConfigError("Handläggare och operatör måste ha olika inloggningsnamn")
        names = [self.operator_id] + ([self.handler_login_id] if self.handler_password_hash else [])
        for role, user_id, _ in self.team_accounts:
            if role not in TEAM_ACCOUNTS:
                raise WebConfigError(f"Okänd roll för ett webbkonto: {role}")
            if not _HANDLER_ID.fullmatch(user_id):
                raise WebConfigError(f"Ogiltigt {TEAM_ACCOUNTS[role][0]} – små bokstäver, siffror, _ . -, högst 100 tecken")
            names.append(user_id)
        if len(names) != len(set(names)):
            raise WebConfigError("Varje roll måste ha ett eget inloggningsnamn")
        if not re.fullmatch(REPOSITORY_PATTERN, self.development_github_repository):
            raise WebConfigError("DEVELOPMENT_GITHUB_REPOSITORY ska anges som ägare/repo")
        from web.operator_auth import validate_password_hash

        try:
            validate_password_hash(self.operator_password_hash)
            validate_password_hash(self.handler_password_hash, variable="HANDLAGGARE_PASSWORD_HASH")
            for role, _, encoded in self.team_accounts:
                validate_password_hash(encoded, variable=TEAM_ACCOUNTS[role][1])
        except ValueError as exc:
            raise WebConfigError(str(exc)) from None

    @property
    def capital_order_test(self) -> bool:
        return self.database == "svc_test" and bool(self.capital_order_test_url)

    @property
    def dataset_ref(self) -> str:
        return self.operator_dataset_id or f"{self.database}:current"

    @property
    def database_label(self) -> str:
        return DATABASES[self.database]

    @property
    def is_production(self) -> bool:
        """Sant mot Lakebase-beståndet – UI:t visar då en tydlig varning."""
        return self.database == "lakebase"

    @classmethod
    def from_env(cls) -> WebSettings:
        if load_dotenv is not None:
            load_dotenv()
        capital_period_file = (os.environ.get("KAPITAL_PERIODUNDERLAG_FIL") or "").strip()
        return cls(
            handler_id=os.environ.get("HANDLAGGARE_ID", "karl").strip() or "karl",
            database=os.environ.get("HANDLAGGARE_DB", "demo").strip() or "demo",
            operator_manifest=Path(os.environ["OPERATOR_TELEMETRY_MANIFEST"]) if os.environ.get("OPERATOR_TELEMETRY_MANIFEST") else None,
            operator_dataset_id=os.environ.get("OPERATOR_DATASET_ID") or None,
            operator_id=os.environ.get("OPERATOR_ID", "karl").strip() or "karl",
            operator_password_hash=os.environ.get("OPERATOR_PASSWORD_HASH") or None,
            handler_login_id=os.environ.get("HANDLAGGARE_LOGIN_ID", "handlaggare").strip() or "handlaggare",
            handler_password_hash=os.environ.get("HANDLAGGARE_PASSWORD_HASH") or None,
            team_accounts=team_accounts_from(os.environ),
            portal_login=True,
            actuary_workspace=_enabled("WEB_ACTUARY_WORKSPACE"),
            company_orchestrator=_enabled("WEB_COMPANY_ORCHESTRATOR"),
            development_github_repository=os.environ.get("DEVELOPMENT_GITHUB_REPOSITORY", DEFAULT_REPOSITORY).strip(),
            development_github_token=(os.environ.get("DEVELOPMENT_GITHUB_TOKEN") or "").strip() or None,
            capital_read_database_url=(os.environ.get("KAPITAL_DRIFTLASARE_DATABASE_URL") or "").strip() or None,
            capital_period_file=Path(capital_period_file) if capital_period_file else None,
            capital_period_checksum=(os.environ.get("KAPITAL_PERIODUNDERLAG_SHA256") or "").strip() or None,
            capital_period_decision=(os.environ.get("KAPITAL_PERIODUNDERLAG_BESLUT") or "").strip() or None,
            capital_model_scenario=(os.environ.get("KAPITAL_MODELLPORTFOLJ_SCENARIO") or "").strip() or None,
            capital_order_test_url=(os.environ.get(TEST_URL) if _enabled("KAPITAL_ORDERPROV")
                                    and is_sealed(os.environ) else None),
        )


def _enabled(variable: str) -> bool:
    value = (os.environ.get(variable) or "").strip().lower()
    if value not in {"", "0", "1", "false", "true"}:
        raise WebConfigError(f"{variable} måste vara true eller false")
    return value in {"1", "true"}
