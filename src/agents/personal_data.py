"""Kontroll mot personuppgifter i det som delas mellan team (D3, B-066 och uppföljningen 2026-12-19).

Öppna uppdrag är utan personuppgifter redan genom vad de kan läsa: bara verktyg utan `pii`, inga arbetslistor eller
ärenden, och tjänstelagrets aggregat. Den här kontrollen är ett andra lås som prövar själva innehållet, både när ett
uppdrag beställs och vid varje läsning av ett annat teams resultat. Den känner igen:

- personnummer och samordningsnummer (tio eller tolv siffror),
- e-postadresser, svenska telefonnummer och IBAN,
- ärendenummer (`CASE-…`), som pekar ut en person indirekt,
- fält vars *namn* anger en person: personnummer, för- och efternamn, e-post, telefon, adress, kontonummer,
  person-, försäkrad-, kund- eller medlems-id och födelsedatum.

Kontrollen svarar bara med skälet, aldrig med värdet. Den är ett skydd mot slarv, inte ett bevis: ett förnamn, ett
smeknamn eller en adress i löpande text utan fältnamn kan inte hittas med mönster. Det som verkligen hindrar personuppgifter
är att uppdragen saknar källor till dem (se `02_system/oppna_uppdrag_kontrakt.md`).
"""

from __future__ import annotations

import re
from typing import Any

from agents.delegation import PERSONAL_NUMBER

_PATTERNS = (
    ("personnummer", PERSONAL_NUMBER),
    ("e-postadress", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("telefonnummer", re.compile(r"(?<!\d)(?:\+46|0046|0)[\s-]?7[02369][\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)")),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}\b")),
    ("ärendenummer", re.compile(r"\bCASE-\d{6}\b")),
)

_PERSON_KEYS = re.compile(
    r"(?:^|_)(?:personal_?number|personnummer|samordningsnummer|ssn|first_?name|last_?name|full_?name|surname|"
    r"förnamn|efternamn|e_?mail|e_?post|phone|telefon|mobil|address|adress|street|postal_?code|postnummer|iban|"
    r"account_?number|kontonummer|bankgiro|plusgiro|person_?id|insured_?id|customer_?id|member_?id|case_?number|"
    r"date_?of_?birth|birth_?date|födelsedatum|dob)(?:$|_)", re.IGNORECASE)


def personal_data_findings(value: Any) -> list[str]:
    """Vilka slags personuppgifter som verkar finnas i texten eller strukturen (tom lista: inget hittat)."""
    found: list[str] = []

    def add(reason: str) -> None:
        if reason not in found:
            found.append(reason)

    def walk(node: Any, key: str = "") -> None:
        if key and _PERSON_KEYS.search(key) and node not in (None, "", [], {}):
            add(f"fält som anger en person ({key})")
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, str(k))
        elif isinstance(node, (list, tuple)):
            for v in node:
                walk(v, key)
        elif isinstance(node, str):
            for label, pattern in _PATTERNS:
                if pattern.search(node):
                    add(label)

    walk(value)
    return found
