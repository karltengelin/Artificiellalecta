"""Rapporter, presentationer och flödesbilder i Digital klarhet (projekt 12 steg 3, B-062 G14)."""

import pytest

from agents.gateways import GATEWAY_TOOLS, GatewayError
from agents.gateways.documents import (
    CreateDocumentationInput,
    CreateFlowDiagramInput,
    CreatePresentationInput,
    DocumentGateway,
    figures,
)
from reporting.analysis_chart import analysis_drawing
from reporting.flow_diagram import render_flow_diagram

TEAM, RUN = "operator_central", "run-test"
FLOW = {"name": "flode", "title": "Från lön till kapital", "note": "Processöversikten §4",
        "nodes": [{"id": "lon", "label": "Lön rapporteras"}, {"id": "premie", "label": "Premie beräknas"},
                  {"id": "kapital", "label": "Kapital i journalen", "emphasis": True},
                  {"id": "arende", "label": "Avvikelse blir ärende"}],
        "edges": [{"source": "lon", "target": "premie"}, {"source": "premie", "target": "kapital"},
                  {"source": "premie", "target": "arende", "label": "avvikelse"}]}
DECK = """---
title: Bolagets läge
period: Oktober 2026
date: "2026-11-15"
version: "1"
author: Bolagsorkestratorn
source: Bolagets mått
---
<!-- slide: lage | content | Bolagets läge -->
Beståndet och premierna i oktober.
"""


@pytest.fixture
def gateway(tmp_path):
    return DocumentGateway(tmp_path / "docs")


def test_verktygen_ligger_i_den_gemensamma_dokumentpodden():
    for name in ("create_documentation", "create_presentation", "create_flow_diagram"):
        tool = GATEWAY_TOOLS[name]
        assert (tool.pod, tool.side_effect, tool.pii) == ("dokument", "write", False)


def test_flodesbilden_ritas_i_rapportens_vektordialekt_och_escapar_etiketter():
    nodes = [{"id": "a", "label": "<script>alert(1)</script>"}, {"id": "b", "label": "Steg & nästa"}]
    svg = render_flow_diagram("Flöde", nodes, [{"source": "a", "target": "b", "label": "sedan"}])
    assert "<script>" not in svg and "&lt;script&gt;" in svg and "&amp;" in svg
    assert analysis_drawing(svg, font_name="Helvetica").width == 900
    with pytest.raises(ValueError, match="två olika noder"):
        render_flow_diagram("Flöde", nodes, [{"source": "a", "target": "x"}])
    many = [{"id": f"n{i}", "label": str(i)} for i in range(7)]
    with pytest.raises(ValueError, match="ryms inte"):
        render_flow_diagram("Flöde", many, [{"source": f"n{i}", "target": f"n{i + 1}"} for i in range(6)])


def test_rapport_med_flodesbild_blir_pdf_och_kan_inte_skrivas_over(gateway):
    diagram = gateway.create_flow_diagram(TEAM, RUN, CreateFlowDiagramInput(**FLOW))
    assert diagram.kind == "diagram" and diagram.reference == f"dokument:{TEAM}/{RUN}/flode"
    report = gateway.create_documentation(TEAM, RUN, CreateDocumentationInput(
        name="lage", title="Bolagets läge", content="## Läget\n\nI oktober 2026 var 492 försäkrade registrerade.\n\n"
                                                    "![Flödet](chart:flode)\n"))
    assert report.figures == ["2026", "492"]
    pdf, media, filename = gateway.render(TEAM, RUN, "lage")
    assert pdf.startswith(b"%PDF") and media == "application/pdf" and filename == "lage.pdf"
    svg, media, _ = gateway.render(TEAM, RUN, "flode")
    assert media == "image/svg+xml" and b"Kapital i journalen" in svg
    with pytest.raises(GatewayError, match="finns redan"):
        gateway.create_flow_diagram(TEAM, RUN, CreateFlowDiagramInput(**FLOW))
    with pytest.raises(GatewayError, match="finns inte i körningen"):
        gateway.create_documentation(TEAM, RUN, CreateDocumentationInput(
            name="annan", title="Annan", content="![Bild](chart:saknas)\n"))


def test_presentation_och_personuppgifter(gateway):
    deck = gateway.create_presentation(TEAM, RUN, CreatePresentationInput(name="lage", title="Bolagets läge",
                                                                          content=DECK))
    assert deck.kind == "presentation"
    assert gateway.render(TEAM, RUN, "lage")[0].startswith(b"%PDF")
    with pytest.raises(GatewayError, match="personnummer"):
        gateway.create_documentation(TEAM, RUN, CreateDocumentationInput(
            name="pnr", title="Ärende", content="Gäller 19800101-1234.\n"))
    with pytest.raises(GatewayError, match="går inte att återge"):
        gateway.create_presentation(TEAM, RUN, CreatePresentationInput(name="trasig", title="X", content="Ingen mall"))


def test_andrad_kalla_upptacks(gateway):
    gateway.create_flow_diagram(TEAM, RUN, CreateFlowDiagramInput(**FLOW))
    path = gateway.root / TEAM / RUN / "flode.json"
    path.write_text(path.read_text(encoding="utf-8").replace("Lön", "Bonus"), encoding="utf-8")
    with pytest.raises(GatewayError, match="kontrollsumma"):
        gateway.render(TEAM, RUN, "flode")


def test_talen_utan_listnumrering():
    assert figures("1. Inledning\n2. Läget: 12 345 kr den 2026-10-31") == ["12 345", "2026-10-31"]
