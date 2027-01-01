"""Complianceöversyn: kontroll av spårbarheten mellan regelverk, tolkningar, produktregler och styrdokument.

    report = review_compliance(REPO_ROOT, today=date(2026, 12, 6))
    print(report.to_markdown())

Översynen läser repots dokument (bara läsning, ingen databas, inga personuppgifter) och tar fram
*misstänkta avvikelser* som en människa eller compliance-agenten sedan bedömer. Den kontrollerar
struktur och spårbarhet, till exempel:

- länkar som pekar ut i intet,
- hänvisningar till käll-ID eller produktregler som inte finns,
- regelverksdokument som regelverkskartan inte tar upp,
- styrdokument som saknar standardmetadata, inte är antagna eller har passerat sin översynsdag,
- regelverk som inget styrdokument hänvisar till,
- källkontroller som är gamla och inkomstbasbelopp som saknas för innevarande eller kommande år.

Den bedömer inte om en tolkning är juridiskt riktig, om ett styrdokument räcker eller om en källa
fortfarande gäller i sak. Ett fynd är ett skäl att titta, inte ett avgörande. Resultatet är
deterministiskt: samma dokument och samma datum ger samma rapport.

Allvarlighetsgrader: `fel` (ett fakta som inte stämmer, till exempel en bruten länk), `varning`
(något som sannolikt ska rättas eller beslutas) och `info` (ett läge att känna till, till exempel
att ett styrdokument ännu inte är antaget).
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Literal

Severity = Literal["fel", "varning", "info"]
SEVERITY_ORDER: tuple[Severity, ...] = ("fel", "varning", "info")

REGULATORY = "04_regulatoriskt"
POLICIES = "05_styrdokument"
RULES = "01_domän/produktregler"
DOMAIN = "01_domän"

#: Fält som varje styrdokument ska ange överst enligt SD-STYR-001 §4 (standardmetadata).
POLICY_FIELDS = (
    "Dokument-ID", "Version", "Dokumentdatum", "Status", "Syfte", "Dokumentägare", "Beslutas av",
    "Beslutsreferens", "Gäller från", "Nästa översyn", "Omfattning", "Regelverksgrund", "Ersätter",
)
INTERPRETATION_FIELDS = ("Version", "Status", "Ägare")

DEFAULT_STALE_DAYS = 180

_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
_SOURCE_ID = re.compile(r"\bK-[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+")
_RULE_ID = re.compile(r"\bPR-ITP1-(\d{3})\b")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_CONTROL_DATE = re.compile(r"\*\*(?:Kontrolldatum|Källkontroll):\*\*\s*(\d{4}-\d{2}-\d{2})")
_DRAFT = re.compile(r"utkast|(?:inte|ej) antag", re.IGNORECASE)
#: Statusvärdena för beslutade styrdokument enligt SD-STYR-001 §2. Allt annat räknas som inte antaget.
_DECIDED = re.compile(r"(antagen, kommande|gällande|ersatt)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Finding:
    check: str
    severity: Severity
    location: str  # sökväg relativt repots rot, med / som avgränsare
    message: str


@dataclass(frozen=True)
class ReviewReport:
    review_date: date
    findings: tuple[Finding, ...]
    checked: dict[str, int] = field(default_factory=dict)  # antal granskade objekt per kontroll

    def count(self, severity: Severity) -> int:
        return sum(1 for f in self.findings if f.severity == severity)

    def to_markdown(self) -> str:
        lines = [
            f"# Complianceöversyn {self.review_date.isoformat()}",
            "",
            ("Maskinell genomgång av spårbarheten mellan regelverk, källregister, tolkningar, produktregler "
             "och styrdokument. Fynden är skäl att titta närmare, inte avgöranden. Översynen bedömer inte om "
             "en tolkning är juridiskt riktig eller om ett styrdokument räcker i sak."),
            "",
            (f"**Sammanfattning:** {self.count('fel')} fel, {self.count('varning')} varningar, "
             f"{self.count('info')} informationsfynd."),
            "",
            "| Kontroll | Granskat | Fel | Varningar | Info |",
            "|---|---|---|---|---|",
        ]
        per_check = Counter((f.check, f.severity) for f in self.findings)
        for check, total in self.checked.items():
            lines.append(
                f"| {check} | {total} | {per_check[(check, 'fel')]} | {per_check[(check, 'varning')]} | "
                f"{per_check[(check, 'info')]} |"
            )
        for severity in SEVERITY_ORDER:
            items = [f for f in self.findings if f.severity == severity]
            if not items:
                continue
            lines += ["", f"## {severity.capitalize()} ({len(items)})", ""]
            lines += [f"- **{f.check}** `{f.location}`: {f.message}" for f in items]
        if not self.findings:
            lines += ["", "Inga fynd."]
        return "\n".join(lines) + "\n"


# --- Hjälpfunktioner ---

def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _md_files(root: Path, folder: str) -> list[Path]:
    base = root / folder
    return sorted(p for p in base.rglob("*.md") if p.is_file()) if base.is_dir() else []


def _outside_code(text: str) -> str:
    """Texten utan kodblock, så att exempel i ``` inte tolkas som länkar eller hänvisningar."""
    out, fenced = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            out.append(line)
    return "\n".join(out)


def _header(text: str) -> str:
    """Dokumentets huvud: allt före första underrubriken (`## `)."""
    head = []
    for line in text.splitlines():
        if line.startswith("## "):
            break
        head.append(line)
    return "\n".join(head)


def _field(header: str, name: str) -> str | None:
    match = re.search(rf"\*\*{re.escape(name)}[^:*]*:\*\*\s*([^|\n]*)", header)
    return match.group(1).strip() if match else None


def _iso(value: str | None) -> date | None:
    match = _DATE.search(value or "")
    if not match:
        return None
    try:
        return datetime.strptime(match.group(0), "%Y-%m-%d").date()
    except ValueError:
        return None


def _linked_targets(root: Path, path: Path) -> set[str]:
    """Länkmål (sökvägar relativt roten) för de relativa länkarna i en fil."""
    targets = set()
    for target in _LINK.findall(_outside_code(_read(path))):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        resolved = (path.parent / target.split("#", 1)[0]).resolve()
        try:
            targets.add(resolved.relative_to(root.resolve()).as_posix())
        except ValueError:
            continue
    return targets


# --- Kontrollerna ---

def _check_links(root: Path, findings: list[Finding], checked: dict[str, int]) -> None:
    files = _md_files(root, REGULATORY) + _md_files(root, POLICIES) + _md_files(root, RULES)
    count = 0
    for path in files:
        for target in _LINK.findall(_outside_code(_read(path))):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            count += 1
            if not (path.parent / target.split("#", 1)[0]).resolve().exists():
                findings.append(Finding("länkar", "fel", _rel(root, path), f"länken `{target}` pekar på en fil som inte finns"))
    checked["länkar"] = count


def _defined_sources(root: Path) -> set[str]:
    defined: set[str] = set()
    register = root / REGULATORY / "kallregister.md"
    if register.is_file():
        for line in _read(register).splitlines():
            stripped = line.strip()
            if stripped.startswith("|"):
                cells = stripped.split("|")
                head = cells[1] if len(cells) > 1 else ""  # första kolumnen; kan ha flera ID med snedstreck
            elif stripped.startswith("K-") and ":" in stripped:
                head = stripped.split(":", 1)[0]  # "K-A / K-B: beskrivning" eller "K-A: beskrivning"
            else:
                continue
            defined.update(_SOURCE_ID.findall(head))
    for path in _md_files(root, f"{REGULATORY}/03_bevakning"):
        match = _SOURCE_ID.match(path.stem)
        if match:
            defined.add(match.group(0))
    return defined


def _documents_using_references(root: Path) -> list[Path]:
    register = (root / REGULATORY / "kallregister.md").resolve()
    files = _md_files(root, REGULATORY) + _md_files(root, POLICIES) + _md_files(root, DOMAIN)
    return [p for p in files if p.resolve() != register and "historik" not in p.relative_to(root).parts]


def _check_source_ids(root: Path, findings: list[Finding], checked: dict[str, int]) -> None:
    defined = _defined_sources(root)
    used: set[str] = set()
    for path in _documents_using_references(root):
        for source in sorted(set(_SOURCE_ID.findall(_read(path)))):
            used.add(source)
            if source not in defined:
                findings.append(Finding("käll-ID", "fel", _rel(root, path),
                                        f"hänvisar till {source}, som varken finns i källregistret eller som bevakningsunderlag"))
    for source in sorted(defined - used):
        findings.append(Finding("käll-ID", "info", f"{REGULATORY}/kallregister.md",
                                f"{source} finns i registret men ingen tolkning, regel eller styrdokument hänvisar till den"))
    checked["käll-ID"] = len(defined)


def _check_product_rules(root: Path, findings: list[Finding], checked: dict[str, int]) -> None:
    rule_files = sorted((root / RULES).glob("PR-ITP1-*.md"))
    existing = {m.group(1) for p in rule_files if (m := re.match(r"PR-ITP1-(\d{3})", p.name))}
    readme = root / RULES / "README.md"
    if readme.is_file():
        listed = set(re.findall(r"^\|\s*\[(\d{3})\]\(PR-ITP1-", _read(readme), re.MULTILINE))
        for number in sorted(existing - listed):
            findings.append(Finding("produktregler", "varning", f"{RULES}/README.md",
                                    f"PR-ITP1-{number} har en fil men saknas i regelkatalogen"))
    for path in _documents_using_references(root):
        for number in sorted(set(_RULE_ID.findall(_read(path)))):
            if number not in existing:
                findings.append(Finding("produktregler", "fel", _rel(root, path),
                                        f"hänvisar till PR-ITP1-{number}, som inte finns bland produktreglerna"))
    checked["produktregler"] = len(rule_files)


def _regulatory_docs(root: Path) -> list[Path]:
    return sorted(
        p for folder in ("01_huvudregim", "02_tvärgående")
        for p in (root / REGULATORY / folder).glob("*.md")
    )


def _check_map_coverage(root: Path, findings: list[Finding], checked: dict[str, int]) -> None:
    karta = root / REGULATORY / "regelverkskarta.md"
    docs = _regulatory_docs(root)
    docs += [p for p in [root / REGULATORY / "03_bevakning" / "kallandringar.md"] if p.is_file()]
    if karta.is_file():
        linked = _linked_targets(root, karta)
        for path in docs:
            if _rel(root, path) not in linked:
                findings.append(Finding("regelverkskarta", "varning", _rel(root, path), "tas inte upp i regelverkskartan"))
    checked["regelverkskarta"] = len(docs)


def _policy_docs(root: Path) -> list[Path]:
    return [p for p in _md_files(root, POLICIES) if p.name.lower() != "readme.md"]


def _check_policy_metadata(root: Path, findings: list[Finding], checked: dict[str, int]) -> None:
    docs = _policy_docs(root)
    for path in docs:
        text = _read(path)
        header = _header(text)
        missing = [name for name in POLICY_FIELDS if _field(header, name) is None]
        if missing:
            findings.append(Finding("styrdokument-metadata", "varning", _rel(root, path),
                                    "saknar standardmetadata: " + ", ".join(missing)))
        if "versionshistorik" not in text.lower():
            findings.append(Finding("styrdokument-metadata", "varning", _rel(root, path), "saknar versionshistorik"))
    checked["styrdokument-metadata"] = len(docs)


def _decided_status(status: str) -> str | None:
    """`antagen, kommande`, `gällande` eller `ersatt`; None om dokumentet inte är antaget.

    Statusen måste börja med ett av hierarkins värden. Ett okänt värde är alltså inte antaget, så att
    till exempel "beslutsunderlag och provpolicy" inte tyst tolkas som ett gällande styrdokument.
    """
    match = _DECIDED.match(status)
    return match.group(1).lower() if match and not _DRAFT.search(status) else None


def _check_policy_status(root: Path, today: date, findings: list[Finding], checked: dict[str, int]) -> None:
    docs = _policy_docs(root)

    def add(path: Path, severity: Severity, message: str) -> None:
        findings.append(Finding("styrdokument-status", severity, _rel(root, path), message))

    for path in docs:
        header = _header(_read(path))
        status = _field(header, "Status") or ""
        decided = _decided_status(status)
        effective = _iso(_field(header, "Gäller från"))
        review = _iso(_field(header, "Nästa översyn"))
        if decided is None:
            add(path, "info", f"är inte antaget (status: {status or 'saknas'}); gäller inte som beslutat styrdokument")
            if status and not _DRAFT.search(status):
                add(path, "varning", f"statusen \"{status}\" är inte ett av styrdokumentshierarkins värden "
                                     "(utkast / antagen, kommande / gällande / ersatt)")
            if effective is not None and effective <= today:
                add(path, "varning", f"anger gäller-från {effective.isoformat()} som har passerat, men dokumentet är inte antaget")
        elif decided != "ersatt":
            if effective is None or _iso(_field(header, "Beslutsreferens")) is None:
                add(path, "varning", f"har status {decided} men saknar datum för beslut eller gäller-från")
            if effective is not None and (effective <= today) != (decided == "gällande"):
                add(path, "varning", f"har status {decided} men gäller-från är {effective.isoformat()}")
        if decided != "ersatt" and review is not None and review < today:
            add(path, "varning", f"nästa översyn {review.isoformat()} har passerat")
    checked["styrdokument-status"] = len(docs)


def _check_policy_coverage(root: Path, findings: list[Finding], checked: dict[str, int]) -> None:
    referenced: set[str] = set()
    for path in _policy_docs(root):
        referenced |= _linked_targets(root, path)
    docs = _regulatory_docs(root)
    for path in docs:
        if _rel(root, path) not in referenced:
            findings.append(Finding("styrdokument-täckning", "info", _rel(root, path),
                                    "inget styrdokument hänvisar till det här regelverket"))
    for folder in sorted(p for p in (root / POLICIES).iterdir() if p.is_dir()) if (root / POLICIES).is_dir() else []:
        if not any(folder.glob("*.md")):
            findings.append(Finding("styrdokument-täckning", "info", _rel(root, folder), "mappen har inga styrdokument"))
    checked["styrdokument-täckning"] = len(docs)


def _check_interpretations(root: Path, findings: list[Finding], checked: dict[str, int]) -> None:
    docs = sorted((root / REGULATORY / "tolkningar").glob("T-ITP1-*.md"))
    for path in docs:
        text = _read(path)
        header = _header(text)
        missing = [name for name in INTERPRETATION_FIELDS if _field(header, name) is None]
        if missing:
            findings.append(Finding("tolkningar", "varning", _rel(root, path), "saknar i huvudet: " + ", ".join(missing)))
        if not _SOURCE_ID.search(text):
            findings.append(Finding("tolkningar", "varning", _rel(root, path), "anger inget käll-ID ur källregistret"))
    checked["tolkningar"] = len(docs)


def _check_control_dates(root: Path, today: date, stale_days: int, findings: list[Finding],
                         checked: dict[str, int]) -> None:
    files = [root / REGULATORY / "kallregister.md", root / REGULATORY / "regelverkskarta.md"]
    files += sorted((root / REGULATORY / "tolkningar").glob("T-ITP1-*.md")) + _regulatory_docs(root)
    count = 0
    for path in files:
        if not path.is_file():
            continue
        match = _CONTROL_DATE.search(_read(path))
        if not match:
            continue
        count += 1
        controlled = datetime.strptime(match.group(1), "%Y-%m-%d").date()
        age = (today - controlled).days
        if age > stale_days:
            findings.append(Finding("källkontroll", "varning", _rel(root, path),
                                    f"senast källkontrollerad {controlled.isoformat()}, {age} dagar sedan (gräns {stale_days})"))
    checked["källkontroll"] = count


def _check_year_end(root: Path, today: date, findings: list[Finding], checked: dict[str, int]) -> None:
    """Årsskiftesrutinen i `03_bevakning/kallandringar.md` punkt 1, med IBB som markör för året.

    Innevarande år kontrolleras hela året: saknas dess IBB är årsskiftet redan missat (varning).
    Nästa år kontrolleras från oktober, när förordningen brukar vara på väg (info).
    """
    register = root / REGULATORY / "kallregister.md"
    checked["årsskifte"] = 0
    if not register.is_file():
        return
    years: list[tuple[int, Severity, str]] = [(today.year, "varning", "innevarande år")]
    if today.month >= 10:
        years.append((today.year + 1, "info", "nästa år"))
    checked["årsskifte"] = len(years)
    defined = _defined_sources(root)
    for year, severity, label in years:
        if f"K-IBB-{year}" not in defined:
            findings.append(Finding(
                "årsskifte", severity, f"{REGULATORY}/kallregister.md",
                f"källregistret saknar K-IBB-{year} för {label}. Bevakningsrutinen (kallandringar.md punkt 1) kräver att "
                f"IBB, SLR/avkastningsskattesats, pensionsskattetabell, SINK och bankkalender för {year} fastställs",
            ))


def review_compliance(root: Path, today: date | None = None, stale_days: int = DEFAULT_STALE_DAYS) -> ReviewReport:
    """Kör alla kontroller mot repot under `root` och returnerar en sorterad rapport."""
    today = today or date.today()
    root = Path(root)
    findings: list[Finding] = []
    checked: dict[str, int] = {}
    _check_links(root, findings, checked)
    _check_source_ids(root, findings, checked)
    _check_product_rules(root, findings, checked)
    _check_map_coverage(root, findings, checked)
    _check_interpretations(root, findings, checked)
    _check_policy_metadata(root, findings, checked)
    _check_policy_status(root, today, findings, checked)
    _check_policy_coverage(root, findings, checked)
    _check_control_dates(root, today, stale_days, findings, checked)
    _check_year_end(root, today, findings, checked)
    order = {severity: i for i, severity in enumerate(SEVERITY_ORDER)}
    findings.sort(key=lambda f: (order[f.severity], f.check, f.location, f.message))
    return ReviewReport(today, tuple(findings), checked)
