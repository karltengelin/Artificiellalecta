"""Gatewayen för rapporter, presentationer och flödesbilder (projekt 12 steg 3, B-062 G14).

Tre gemensamma verktyg i podden `dokument`: `create_documentation`, `create_presentation` och
`create_flow_diagram`. Modellen lämnar Markdown eller noder och pilar som data. Gatewayen prövar
att innehållet går att återge med rapport- och presentationsmallen i Digital klarhet och sparar
källan i körningens egen arbetsyta (`logs/agent_documents/<team>/<run_id>/`, gitignorerat).
PDF och SVG ritas av betrodd kod när operatören öppnar dokumentet; samma källa ger samma fil.

Gränser som för utkasten (harness.md §5.2): ingen överskrivning, inget exekverbart innehåll och
inga personuppgifter. Talen i ett dokument följer med kvittot (`figures`), så att harness kan
kontrollera dem mot det som lästes i körningen (agents.results).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agents.gateways.common import REPO_ROOT, GatewayError, checked_path
from agents.gateways.drafts import _check_content

DEFAULT_ROOT = REPO_ROOT / "logs" / "agent_documents"
MAX_DOCUMENT_BYTES = 100 * 1024
MAX_DOCUMENTS_PER_RUN = 8
MANIFEST = "manifest.jsonl"
NAME = r"^[a-z0-9]{1,40}$"
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")
_SUFFIX = {"report": ".md", "presentation": ".deck.md", "diagram": ".json"}
_SPACES = r"[   ]"
_FIGURE = re.compile(r"(?<![\w§.,-])\d{4}-\d{2}(?:-\d{2})?(?![\w-])"
                     rf"|(?<![\w§.,-])\d{{1,3}}(?:{_SPACES}\d{{3}})+(?:[.,]\d+)?(?![\w-])"
                     r"|(?<![\w§.,-])\d+(?:[.,]\d+)?(?![\w-])")
_LIST_MARKER = re.compile(r"^\s*\d+\.\s", re.MULTILINE)
DocumentKind = Literal["report", "presentation", "diagram"]


class CreateDocumentationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=NAME, description="Kort namn, gemener och siffror, t.ex. bolagslaget")
    title: str = Field(min_length=1, max_length=120, description="Rapportens titel")
    content: str = Field(min_length=1, description="Markdown enligt rapportmallen: rubriker med ##, stycken, "
                         "punktlistor och tabeller. En flödesbild från samma körning tas med som "
                         "![Text](chart:namn). Högst 100 KiB. Inga personuppgifter")


class CreatePresentationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=NAME, description="Kort namn, gemener och siffror")
    title: str = Field(min_length=1, max_length=120, description="Presentationens titel")
    content: str = Field(min_length=1, description="Presentationsmallens Markdown: YAML-huvud med title, period, "
                         "date, version, author och source som strängar inom citattecken, och varje bild inledd med "
                         "<!-- slide: id | title|content|kpis|table|chart | Rubrik -->. Inga personuppgifter")


class FlowNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9_]{1,24}$")
    label: str = Field(min_length=1, max_length=40)
    emphasis: bool = Field(default=False, description="Markera noden som flödets huvudpunkt")


class FlowEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(pattern=r"^[a-z0-9_]{1,24}$")
    target: str = Field(pattern=r"^[a-z0-9_]{1,24}$")
    label: str = Field(default="", max_length=24)


class CreateFlowDiagramInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=NAME, description="Kort namn, gemener och siffror; används som chart:namn i en rapport")
    title: str = Field(min_length=1, max_length=100)
    nodes: list[FlowNode] = Field(min_length=2, max_length=12, description="Stegen i den ordning flödet går")
    edges: list[FlowEdge] = Field(max_length=20)
    note: str = Field(default="", max_length=110, description="Källa eller förklaring under bilden")


class DocumentReceipt(BaseModel):
    kind: DocumentKind
    name: str
    title: str
    team: str
    run_id: str
    sha256: str
    bytes: int
    created_at: str
    figures: list[str] = Field(description="Tal och datum i dokumentet, för harness kontroll")
    reference: str


def figures(text: str) -> list[str]:
    """Tal och ISO-datum i en text, utan numreringen i listor."""
    return [m[0] for m in _FIGURE.finditer(_LIST_MARKER.sub(" ", text))]


def _fonts():
    """Rapportens DM Sans om typsnitten finns lokalt, annars den uttalade tekniska exporten med Helvetica."""
    from reportlab.pdfbase import pdfmetrics

    from reporting.template import DEFAULT_FONTS, Fonts, register_dm_sans

    try:
        pdfmetrics.getFont(DEFAULT_FONTS.regular)
        return DEFAULT_FONTS
    except KeyError:
        pass
    try:
        return register_dm_sans(Path(os.environ.get("WEB_REPORT_FONT_DIR") or REPO_ROOT / "tmp" / "pdfs" / "fonts"))
    except FileNotFoundError:
        return Fonts.helvetica()


class DocumentGateway:
    """Dokumentkällor per team och körning under en egen rot."""

    def __init__(self, root: Path = DEFAULT_ROOT) -> None:
        self.root = root

    def _run_dir(self, team: str, run_id: str, *, create: bool) -> Path | None:
        for what, value in (("team", team), ("run_id", run_id)):
            if not _ID.match(value):
                raise GatewayError("security", f"Ogiltigt {what}: {value!r}", security=True)
        if create:
            self.root.mkdir(parents=True, exist_ok=True)
            for relative in (Path(team), Path(team) / run_id):
                checked_path(self.root, relative, must_exist=False).mkdir(exist_ok=True)
        if not (self.root / team / run_id).exists():
            return None
        return checked_path(self.root, Path(team) / run_id)

    def list_documents(self, team: str, run_id: str) -> list[DocumentReceipt]:
        run_dir = self._run_dir(team, run_id, create=False)
        if run_dir is None or not (run_dir / MANIFEST).exists():
            return []
        lines = (run_dir / MANIFEST).read_text(encoding="utf-8").splitlines()
        return [DocumentReceipt(**json.loads(line)) for line in lines if line]

    def read(self, team: str, run_id: str, name: str) -> tuple[DocumentReceipt, str]:
        if not re.match(NAME, name):
            raise GatewayError("security", f"Ogiltigt namn: {name!r}", security=True)
        receipt = next((d for d in self.list_documents(team, run_id) if d.name == name), None)
        if receipt is None:
            raise GatewayError("not_found", f"Inget dokument {name} i {team}/{run_id}")
        content = checked_path(self.root, Path(team) / run_id / (name + _SUFFIX[receipt.kind])).read_text(encoding="utf-8")
        if hashlib.sha256(content.encode("utf-8")).hexdigest() != receipt.sha256:
            raise GatewayError("conflict", "Dokumentets kontrollsumma stämmer inte")
        return receipt, content

    # --- verktygen -------------------------------------------------------------------------------

    def create_documentation(self, team: str, run_id: str, data: CreateDocumentationInput) -> DocumentReceipt:
        content = data.content if data.content.endswith("\n") else data.content + "\n"
        _check_content(data.title + "\n" + content)
        self._render_report(team, run_id, data.title, content, final=False)
        return self._save(team, run_id, "report", data.name, data.title, content, figures(data.title + "\n" + content))

    def create_presentation(self, team: str, run_id: str, data: CreatePresentationInput) -> DocumentReceipt:
        content = data.content if data.content.endswith("\n") else data.content + "\n"
        _check_content(data.title + "\n" + content)
        self._render_presentation(content, final=False)
        return self._save(team, run_id, "presentation", data.name, data.title, content, figures(content))

    def create_flow_diagram(self, team: str, run_id: str, data: CreateFlowDiagramInput) -> DocumentReceipt:
        from reporting.flow_diagram import check_graph

        graph = data.model_dump(mode="json", exclude={"name"})
        text = "\n".join([data.title, data.note, *(n.label for n in data.nodes), *(e.label for e in data.edges)])
        _check_content(text)
        try:
            check_graph(graph["nodes"], graph["edges"])
        except ValueError as exc:
            raise GatewayError("invalid", str(exc)) from None
        content = json.dumps(graph, ensure_ascii=False, sort_keys=True) + "\n"
        return self._save(team, run_id, "diagram", data.name, data.title, content, figures(text))

    # --- återgivning (betrodd kod) -----------------------------------------------------------------

    def render(self, team: str, run_id: str, name: str) -> tuple[bytes, str, str]:
        """Filens innehåll, mediatyp och filnamn."""
        receipt, content = self.read(team, run_id, name)
        if receipt.kind == "diagram":
            return self._svg(content).encode("utf-8"), "image/svg+xml", f"{name}.svg"
        if receipt.kind == "presentation":
            return self._render_presentation(content, final=True), "application/pdf", f"{name}.pdf"
        return self._render_report(team, run_id, receipt.title, content, final=True,
                                   footer=f"{receipt.reference} · {receipt.sha256[:12]}"), "application/pdf", f"{name}.pdf"

    @staticmethod
    def _svg(content: str) -> str:
        from reporting.flow_diagram import render_flow_diagram

        graph = json.loads(content)
        return render_flow_diagram(graph["title"], graph["nodes"], graph["edges"], note=graph.get("note", ""))

    def _render_report(self, team, run_id, title, content, *, final, footer=""):
        from reporting import ReportMetadata, render_report
        from reporting.analysis_chart import analysis_drawing
        from reporting.template import Fonts

        fonts = _fonts() if final else Fonts.helvetica()
        charts = {}
        for name in re.findall(r"\]\(chart:([a-z0-9]+)\)", content):
            diagram = next((d for d in self.list_documents(team, run_id) if d.name == name and d.kind == "diagram"), None)
            if diagram is None:
                raise GatewayError("invalid", f"Flödesbilden {name} finns inte i körningen – skapa den först")
            _, source = self.read(team, run_id, name)
            charts[name] = analysis_drawing(self._svg(source), font_name=fonts.regular)
        metadata = ReportMetadata(title=title, eyebrow="BOLAGSORKESTRATORN / RAPPORT", header="Artificiellalecta",
                                  footer=footer, mark="certa")
        try:
            return render_report(content, metadata, fonts=fonts, charts=charts)
        except ValueError as exc:
            raise GatewayError("invalid", f"Rapporten går inte att återge: {exc}") from None

    @staticmethod
    def _render_presentation(content, *, final):
        from reporting.presentation import Presentation
        from reporting.template import Fonts

        try:
            return Presentation(fonts=_fonts() if final else Fonts.helvetica()).render_bytes(content)
        except ValueError as exc:
            raise GatewayError("invalid", f"Presentationen går inte att återge: {exc}") from None

    def _save(self, team, run_id, kind, name, title, content, found) -> DocumentReceipt:
        raw = content.encode("utf-8")
        if len(raw) > MAX_DOCUMENT_BYTES:
            raise GatewayError("limit", f"Dokumentet är större än {MAX_DOCUMENT_BYTES // 1024} KiB")
        existing = self.list_documents(team, run_id)
        if any(d.name == name for d in existing):
            raise GatewayError("conflict", f"Dokumentet {name} finns redan i körningen – välj ett nytt namn")
        if len(existing) >= MAX_DOCUMENTS_PER_RUN:
            raise GatewayError("limit", f"Körningen har redan {MAX_DOCUMENTS_PER_RUN} dokument")
        run_dir = self._run_dir(team, run_id, create=True)
        final = run_dir / (name + _SUFFIX[kind])
        temporary = run_dir / f".{name}.{uuid.uuid4().hex}.tmp"
        with open(temporary, "xb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, final)  # misslyckas om namnet redan finns – ingen överskrivning
        except FileExistsError:
            raise GatewayError("conflict", f"Dokumentet {name} finns redan") from None
        finally:
            temporary.unlink(missing_ok=True)
        receipt = DocumentReceipt(
            kind=kind, name=name, title=title, team=team, run_id=run_id, sha256=hashlib.sha256(raw).hexdigest(),
            bytes=len(raw), created_at=datetime.now(UTC).isoformat(timespec="seconds"), figures=found[:200],
            reference=f"dokument:{team}/{run_id}/{name}",
        )
        with open(run_dir / MANIFEST, "a", encoding="utf-8") as manifest:
            manifest.write(json.dumps(receipt.model_dump(), ensure_ascii=False) + "\n")
            manifest.flush()
            os.fsync(manifest.fileno())
        return receipt
