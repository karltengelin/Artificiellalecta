"""Flödesbilder i Digital klarhet: noder och pilar som data, ritade i betrodd kod (B-062 G14).

Bilden använder samma snäva SVG-dialekt som `analysis_chart` (text, rect, circle och path med
M/L/H/V i en enda grupp, 900 × 460), så att den kan bäddas in i rapportens PDF med
`analysis_drawing`. Inga script, länkar, bilder eller externa typsnitt. Etiketterna escapas.
"""

from __future__ import annotations

from html import escape

from reporting.analysis_chart import TOKENS

WIDTH, HEIGHT = 900, 460
MAX_NODES, MAX_EDGES, MAX_LABEL = 12, 20, 40
_TOP, _BOTTOM, _LEFT, _RIGHT = 84, 400, 30, 870
_NODE_H = 54


def _wrap(label: str, width: int = 20) -> list[str]:
    words, lines, line = label.split(), [], ""
    for word in words:
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    lines.append(line)
    if len(lines) > 3:
        lines = [*lines[:2], " ".join(lines[2:])[: width - 1] + "…"]
    return lines


def layout(nodes: list[dict], edges: list[dict]) -> dict[str, tuple[int, int]]:
    """Kolumn och rad per nod: kolumnen är längsta vägen från en startnod, pilar bakåt räknas inte."""
    ids = [n["id"] for n in nodes]
    order = {ident: i for i, ident in enumerate(ids)}
    rank = dict.fromkeys(ids, 0)
    forward = [(e["source"], e["target"]) for e in edges if order[e["source"]] < order[e["target"]]]
    for _ in ids:  # högst n varv: grafen framåt saknar cykler
        for source, target in forward:
            rank[target] = max(rank[target], rank[source] + 1)
    rows: dict[int, int] = {}
    place = {}
    for ident in ids:
        column = rank[ident]
        place[ident] = (column, rows.get(column, 0))
        rows[column] = rows.get(column, 0) + 1
    return place


def check_graph(nodes: list[dict], edges: list[dict]) -> None:
    ids = [n["id"] for n in nodes]
    if not 2 <= len(ids) <= MAX_NODES or len(edges) > MAX_EDGES:
        raise ValueError(f"En flödesbild har 2–{MAX_NODES} noder och högst {MAX_EDGES} pilar")
    if len(set(ids)) != len(ids):
        raise ValueError("Nodernas id måste vara unika")
    known = set(ids)
    for edge in edges:
        if edge["source"] not in known or edge["target"] not in known or edge["source"] == edge["target"]:
            raise ValueError("En pil måste gå mellan två olika noder i bilden")
    place = layout(nodes, edges)
    if max(c for c, _ in place.values()) >= 6 or max(r for _, r in place.values()) >= 5:
        raise ValueError("Flödet ryms inte: högst sex steg i följd och fem noder i samma steg")


def render_flow_diagram(title: str, nodes: list[dict], edges: list[dict], *, note: str = "") -> str:
    """SVG för ett kontrollerat flöde. Noder: {id, label}. Pilar: {source, target, label}."""
    check_graph(nodes, edges)
    color = TOKENS["color"]
    place = layout(nodes, edges)
    columns = max(c for c, _ in place.values()) + 1
    per_column = {c: sum(1 for cc, _ in place.values() if cc == c) for c in range(columns)}
    slot = (_RIGHT - _LEFT) / columns
    # Etiketter på pilarna står i mellanrummet mellan stegen, så det görs bredare när de finns
    gap = 70 if any(e.get("label") for e in edges) else 34
    node_w = min(190, slot - gap)
    node_font = 13 if node_w >= 96 else 11

    def centre(ident):
        column, row = place[ident]
        rows = per_column[column]
        gap = (_BOTTOM - _TOP) / rows
        return _LEFT + slot * (column + 0.5), _TOP + gap * (row + 0.5)

    def text(x, y, value, size=12, anchor="start", fill=None):
        fill_attr = f' fill="{fill}"' if fill else ""
        return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}"{fill_attr}>'
                f"{escape(value)}</text>")

    out = [(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" '
           'aria-labelledby="title desc">'),
           f'<title id="title">{escape(title)}</title><desc id="desc">{escape(note)}</desc>',
           f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{color["surface"]}"/>',
           f'<g fill="{color["text"]}" font-family="DM Sans, Segoe UI, sans-serif">',
           text(30, 38, title[:100], 20)]
    for edge in edges:
        (x1, y1), (x2, y2) = centre(edge["source"]), centre(edge["target"])
        forward = x2 > x1
        start = x1 + node_w / 2 if forward else x1
        end = x2 - node_w / 2 - 2 if forward else x2
        y_start = y1 if forward else y1 + _NODE_H / 2
        y_end = y2 if forward else y2 + _NODE_H / 2 + 2
        if forward:
            middle = (start + end) / 2
            out.append(f'<path d="M{start:.2f} {y_start:.2f}H{middle:.2f}V{y_end:.2f}H{end:.2f}" '
                       f'fill="none" stroke="{color["text_muted"]}" stroke-width="1.6"/>')
            out.append(f'<path d="M{end - 8:.2f} {y_end - 5:.2f}L{end:.2f} {y_end:.2f}L{end - 8:.2f} {y_end + 5:.2f}" '
                       f'fill="none" stroke="{color["text_muted"]}" stroke-width="1.6"/>')
            if abs(y_end - y_start) < 1:  # rak pil: etiketten ovanför, mitt i mellanrummet
                label_x, label_y, anchor, room = middle, y_start - 6, "middle", slot - node_w - 6
            else:  # knäckt pil: etiketten till vänster om den lodräta delen, mellan noderna
                label_x, label_y, anchor, room = middle - 5, (y_start + y_end) / 2 + 4, "end", slot * 0.75
        else:  # tillbaka eller inom samma steg: under noderna
            low = max(y_start, y_end) + 18
            out.append(f'<path d="M{start:.2f} {y_start:.2f}V{low:.2f}H{end:.2f}V{y_end:.2f}" '
                       f'fill="none" stroke="{color["text_muted"]}" stroke-width="1.6"/>')
            out.append(f'<path d="M{end - 5:.2f} {y_end + 8:.2f}L{end:.2f} {y_end:.2f}L{end + 5:.2f} {y_end + 8:.2f}" '
                       f'fill="none" stroke="{color["text_muted"]}" stroke-width="1.6"/>')
            label_x, label_y, anchor, room = (start + end) / 2, low + 13, "middle", abs(end - start) + node_w
        if edge.get("label"):
            chars = max(6, int(room / 5.2))
            label = edge["label"] if len(edge["label"]) <= chars else edge["label"][: chars - 1] + "…"
            out.append(text(label_x, label_y, label, 10, anchor, color["text_muted"]))
    for node in nodes:
        x, y = centre(node["id"])
        out.append(f'<rect x="{x - node_w / 2 - 1.5:.2f}" y="{y - _NODE_H / 2 - 1.5:.2f}" width="{node_w + 3:.2f}" '
                   f'height="{_NODE_H + 3:.2f}" fill="{color["brand"] if node.get("emphasis") else color["border"]}"/>')
        out.append(f'<rect x="{x - node_w / 2:.2f}" y="{y - _NODE_H / 2:.2f}" width="{node_w:.2f}" '
                   f'height="{_NODE_H:.2f}" fill="{color["accent_soft"] if node.get("emphasis") else color["surface"]}"/>')
        lines = _wrap(node["label"], max(8, int(node_w / (node_font * 0.55))))
        first = y + 4 - 7 * (len(lines) - 1)
        out += [text(x, first + 14 * i, line, node_font, "middle") for i, line in enumerate(lines)]
    out += [text(30, 434, ("Källa: " + note[:110]) if note else "Digital klarhet · Flödesbild ur kontrollerad data", 10,
                 fill=color["text_muted"]),
            "</g></svg>"]
    return "".join(out)
