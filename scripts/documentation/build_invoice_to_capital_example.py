"""Bygg exempelrapporten "Från faktura till kapital" i Digital klarhet.

Skiss till projekt 12 (F3): så kan en rapport från dialogytan se ut. Siffrorna kommer
från simuleringens period 2026-10 och novembers stängning, så som de redovisas i
ATT_GORA och databasschema.md §12. Ett räkneexempel för en försäkrad är illustrativt.
Ingen databas eller AI anropas.

    python scripts/documentation/build_invoice_to_capital_example.py [--font-dir tmp/pdfs/fonts]

Kräver reportlab och lokala DM Sans-TTF-filer (se 06_design/rapportmall.md).
"""

import argparse
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect

from reporting.template import (
    CW,
    C,
    ChartStyle,
    Cover,
    Report,
    ReportMetadata,
    register_dm_sans,
)

OUT = ROOT / "projekt" / "12_arbetsytor_och_granssnitt" / "skisser" / "exempelrapport_fran_faktura_till_kapital.pdf"

# Period 2026-10 (paket A steg 8) och novembers stängning (paket B steg 3).
INVOICES = [
    ("INV-000001", "SvenskIndustries AB #02", Decimal("30724.48"), Decimal("15362.24")),
    ("INV-000002", "TeknikNorden AB #01", Decimal("36261.66"), Decimal("36261.66")),
    ("INV-000003", "SvenskIndustries AB #02", Decimal("1392.12"), Decimal(0)),
]
SUSPENSE = Decimal("36261.66")  # TeknikNordens andra betalning, CASE-000011
CAPITAL = {
    "ib": Decimal("73967223.57"),
    "return": Decimal("147934.45"),
    "premiums": Decimal("51623.90"),
    "fee": Decimal("-12327.90"),
    "tax": Decimal("-21820.32"),
    "ub": Decimal("74132633.70"),
}


def sek(value: Decimal, decimals: int = 2) -> str:
    # Vanligt minustecken: rapportmallen högerställer bara tal med ASCII-tecken.
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def check() -> None:
    invoiced = sum(i[2] for i in INVOICES)
    paid = sum(i[3] for i in INVOICES)
    assert invoiced == Decimal("68378.26")
    assert paid == CAPITAL["premiums"], "fördelade inbetalningar ska vara novembers premier"
    assert invoiced - paid == Decimal("16754.36"), "öppna fordringar"
    assert paid + SUSPENSE == Decimal("87885.56"), "inbetalt"
    flows = CAPITAL["return"] + CAPITAL["premiums"] + CAPITAL["fee"] + CAPITAL["tax"]
    assert CAPITAL["ib"] + flows == CAPITAL["ub"], "kapitalbryggan"


def _box(d, s, x, y, w, h, title, sub, *, filled=False):
    d.add(Rect(x, y, w, h, rx=7, ry=7, fillColor=C["brand"] if filled else C["accent_soft"] if title.startswith("1") else C["surface"],
               strokeColor=C["brand"] if filled else C["border"], strokeWidth=0.8))
    s.text(d, x + 10, y + h - 18, title, size=9.5, bold=True, color=C["on_brand"] if filled else None)
    s.text(d, x + 10, y + 12, sub, size=8, color=C["accent_soft"] if filled else C["text_muted"])


def _arrow(d, x1, y1, x2, y2):
    d.add(Line(x1, y1, x2, y2, strokeColor=C["text_muted"], strokeWidth=1))
    if x1 == x2:
        tip = (x2, y2, x2 - 3.5, y2 + 6, x2 + 3.5, y2 + 6) if y2 < y1 else (x2, y2, x2 - 3.5, y2 - 6, x2 + 3.5, y2 - 6)
    else:
        tip = (x2, y2, x2 - 6, y2 - 3.5, x2 - 6, y2 + 3.5) if x2 > x1 else (x2, y2, x2 + 6, y2 - 3.5, x2 + 6, y2 + 3.5)
    d.add(Polygon(list(tip), fillColor=C["text_muted"], strokeColor=None))


def flow_chart(s: ChartStyle) -> Drawing:
    d = Drawing(CW, 150)
    w, h, gap = 148, 46, (CW - 3 * 148) / 2
    xs = [0, w + gap, 2 * (w + gap)]
    top, bottom = 96, 8
    _box(d, s, xs[0], top, w, h, "1 Löneunderlag", "Arbetsgivarens fil per månad")
    _box(d, s, xs[1], top, w, h, "2 Premie per försäkrad", "Premiemotorn, PR-ITP1-001")
    _box(d, s, xs[2], top, w, h, "3 Faktura", "Per arbetsgivare och period")
    _box(d, s, xs[2], bottom, w, h, "4 Betalning och matchning", "Bankfil mot OCR och betalare")
    _box(d, s, xs[1], bottom, w, h, "5 Garantidel", "Ny del per mottagen premie")
    _box(d, s, xs[0], bottom, w, h, "6 Kapital per försäkrad", "Kapitaljournalen", filled=True)
    mid_top, mid_bottom = top + h / 2, bottom + h / 2
    _arrow(d, xs[0] + w + 3, mid_top, xs[1] - 3, mid_top)
    _arrow(d, xs[1] + w + 3, mid_top, xs[2] - 3, mid_top)
    _arrow(d, xs[2] + w / 2, top - 3, xs[2] + w / 2, bottom + h + 3)
    _arrow(d, xs[2] - 3, mid_bottom, xs[1] + w + 3, mid_bottom)
    _arrow(d, xs[1] - 3, mid_bottom, xs[0] + w + 3, mid_bottom)
    return d


def invoice_chart(s: ChartStyle) -> Drawing:
    d = Drawing(CW, 150)
    label_w, top, row = 118, 118, 38
    scale = (CW - label_w - 80) / float(Decimal("72523.32"))
    for i, (number, _, amount, paid) in enumerate(INVOICES):
        y = top - i * row
        s.text(d, 0, y + 2, number, size=8.5, bold=True)
        s.rect(d, label_w, y + 6, float(amount) * scale, 9, C["border"])
        if paid:
            s.rect(d, label_w, y - 5, float(paid) * scale, 9, C["brand"])
        s.text(d, label_w + float(amount) * scale + 6, y + 7, f"{sek(amount)} kr", size=8)
        if number == "INV-000002":
            # Dubbelbetalningen ritas efter den fördelade delen. Den fördelade summan står
            # inne i stapeln, så att beloppet efter den grå delen inte läses som fördelat.
            extra = float(SUSPENSE) * scale
            s.rect(d, label_w + float(paid) * scale, y - 5, extra, 9, C["text_muted"])
            s.text(d, label_w + float(paid) * scale - 5, y - 2.5, f"{sek(paid)} kr", size=7,
                   color=C["on_brand"], anchor="end")
            s.text(d, label_w + float(paid) * scale + extra + 6, y - 4,
                   f"+{sek(SUSPENSE)} kr", size=8, color=C["text_muted"])
        elif paid:
            s.text(d, label_w + float(paid) * scale + 6, y - 4, f"{sek(paid)} kr", size=8, color=C["text_muted"])
        else:
            s.text(d, label_w + 6, y - 4, "ej betald", size=8, color=C["text_muted"])
    s.line(d, label_w, 0, label_w, 140, C["border"])
    s.legend(d, [("Fakturerat", C["border"]), ("Fördelat på fakturan", C["brand"]),
                 ("Dubbelbetalning, avstämningskonto", C["text_muted"])], 4)
    return d


def capital_chart(s: ChartStyle) -> Drawing:
    d = Drawing(CW, 160)
    items = [("Avkastning", CAPITAL["return"]), ("Premier", CAPITAL["premiums"]),
             ("Avgift", CAPITAL["fee"]), ("Skatt", CAPITAL["tax"]),
             ("Förändring", CAPITAL["ub"] - CAPITAL["ib"])]
    zero, scale = 40, 100 / 170000
    bar_w, step = 54, (CW - 20) / len(items)
    s.line(d, 0, zero, CW, zero, C["border"])
    for i, (label, value) in enumerate(items):
        x = 20 + i * step
        height = abs(float(value)) * scale
        color = C["link"] if label == "Förändring" else C["brand"] if value > 0 else C["text_muted"]
        s.rect(d, x, zero if value > 0 else zero - height, bar_w, height, color)
        s.text(d, x + bar_w / 2, (zero + height + 5) if value > 0 else zero - height - 11,
               ("+" if value > 0 else "") + sek(value, 0), size=8, anchor="middle", bold=label == "Förändring")
        s.text(d, x + bar_w / 2, 4, label, size=8.5, anchor="middle", color=C["text_muted"])
    return d


CONTENT = f"""<!-- page: cover | COVER | Från faktura till kapital -->
<!-- page: summary | 01 / SAMMANFATTNING | Varje krona i kapitalet går att spåra till en faktura -->
**Slutsats:** I oktober fakturerades {sek(sum(i[2] for i in INVOICES))} kr till två arbetsgivare. Av det blev {sek(CAPITAL['premiums'])} kr premier i försäkringskapitalet vid novembers stängning. Varje premie går att följa bakåt från kapitalrörelsen till garantidelen, betalningen, fakturaraden och raden i arbetsgivarens löneunderlag.

<!-- kpis: summary -->

## Det som återstår

- **Öppna fordringar {sek(Decimal('16754.36'))} kr:** resten av INV-000001 och hela INV-000003. Förfallobevakningen börjar 2026-12-09 respektive 2026-12-15.
- **Avstämningskontot {sek(SUSPENSE)} kr:** TeknikNordens andra betalning av INV-000002 ligger kvar i ärendet CASE-000011 och blir inte kapital.
- Kapitalet ändras först när en betalning är fördelad på en faktura. Fakturerat men obetalt ger ingen garantidel.

<!-- page: flow | 02 / FLÖDET | Sex steg från löneunderlag till kapital -->
Flödet går från arbetsgivarens löneunderlag till den försäkrades kapital. Varje steg sparar en referens till steget före, och därför går det att spåra bakåt.

![Flödet i sex steg](figures/flow.svg)

| Steg | Vad händer | Spåras med |
| --- | --- | --- |
| 1 Löneunderlag | Arbetsgivaren lämnar en fil per månad. Avvikelser blir ärenden | Filens id och rad |
| 2 Premie | Premiemotorn räknar premien per försäkrad | Premierad med beräkningsunderlag |
| 3 Faktura | En faktura per arbetsgivare och period, med OCR | Fakturarad per premierad |
| 4 Betalning | Bankfilen matchas mot OCR och betalare | Bankhändelse och fördelning |
| 5 Garantidel | Mottagen premie blir en ny garantidel | Garantidelens premie-id |
| 6 Kapital | Kapitaljournalen bokar premien i månadens stängning | Verifikation per månad |

<!-- page: october | 03 / PERIOD 2026-10 | Tre fakturor, en delbetalning och en dubbelbetalning -->
SvenskIndustries delbetalade hälften av INV-000001. TeknikNorden betalade INV-000002 två gånger. INV-000003 är en tilläggsfaktura efter en kompletterande löneunderlagsfil och förfaller 2026-12-14.

![Fakturerat och fördelat per faktura](figures/invoices.svg)

| Faktura | Arbetsgivare | Fakturerat | Fördelat | Öppet |
| --- | --- | ---: | ---: | ---: |
""" + "\n".join(
    f"| {n} | {e} | {sek(a)} | {sek(p)} | {sek(a - p)} |" for n, e, a, p in INVOICES
) + f"""
| Summa | | {sek(sum(i[2] for i in INVOICES))} | {sek(CAPITAL['premiums'])} | {sek(Decimal('16754.36'))} |

- Inbetalt {sek(Decimal('87885.56'))} kr = fördelat {sek(CAPITAL['premiums'])} kr + avstämningskonto {sek(SUSPENSE)} kr.
- Källa: premieflödets tabeller för period 2026-10, kontrollerade 2026-11-14.

<!-- page: capital | 04 / KAPITALET | Novembers stängning bokade premierna som kapital -->
Novembers stängning tog in oktobers fördelade premier. Kapitalet ökade med {sek(CAPITAL['ub'] - CAPITAL['ib'])} kr, varav premierna stod för knappt en tredjedel.

![Kapitalets förändring i november, kr](figures/capital.svg)

| November 2026 | Kr |
| --- | ---: |
| Ingående kapital | {sek(CAPITAL['ib'])} |
| Avkastning (AVK +0,20 %) | {sek(CAPITAL['return'])} |
| Premier | {sek(CAPITAL['premiums'])} |
| Avgift | {sek(CAPITAL['fee'])} |
| Avkastningsskatt | {sek(CAPITAL['tax'])} |
| Utgående kapital | {sek(CAPITAL['ub'])} |

## Spåra en krona (illustrativt)

En försäkrad hos TeknikNorden med månadslönen 45 000 kr får premien 4,5 % = 2 025,00 kr (PR-ITP1-001). Premieraden står på INV-000002, betalningen 2026-11-09 fördelas på raden, raden blir betald och premien blir en garantidel och en kapitalrörelse i novembers stängning.

<!-- page: basis | 05 / UNDERLAG | Källor, antaganden och nästa steg -->
## Källor

- Premieflödet, period 2026-10: fakturor, bankhändelser och fördelningar (kontroller 31 av 31, 18 av 18 och 15 av 15).
- Kapitaljournalen: novembers stängning, verifikation bokad 2026-12-06.
- Produktregler: PR-ITP1-001 (premie) och PR-ITP1-018 (premiemottagning).

## Antaganden och osäkerhet

- Simulerad verksamhet med syntetiska arbetsgivare och försäkrade. Inga riktiga kunder eller pengar.
- Räkneexemplet för en försäkrad är illustrativt och pekar inte på en verklig rad.
- Rapporten är en skiss för projekt 12. Den är inte framtagen av bolagets agenter och inte granskad.

## Nästa steg

- Förfallobevakningen för INV-000001 och INV-000003 från 2026-12-09 respektive 2026-12-15.
- Hantering av överbetalningen i CASE-000011 när återbetalning finns.
"""

COVER = Cover(
    eyebrow="EXEMPELRAPPORT / PREMIEFLÖDET",
    title_lines=("Från faktura", "till kapital."),
    description="Hur premien går från arbetsgivarens löneunderlag till den försäkrades kapital, med period 2026-10 och novembers stängning som exempel.",
    highlight_value=f"{sek(CAPITAL['premiums'], 0)} kr",
    highlight_label="blev premier i kapitalet.",
    highlight_detail="Fördelat på INV-000001 och INV-000002.",
    highlight_note="Fakturerat men obetalt blir inte kapital.",
    metrics=(
        (f"{sek(Decimal('68378.26'), 0)} kr", "fakturerat"),
        (f"{sek(Decimal('16754.36'), 0)} kr", "öppna fordringar"),
        (f"{sek(SUSPENSE, 0)} kr", "på avstämningskonto"),
    ),
    note="Simulerad verksamhet. Siffrorna kommer från simuleringen av period 2026-10 och novembers stängning; räkneexemplet för en försäkrad är illustrativt.",
    footer="6 december 2026 / Skiss projekt 12 / Digital klarhet 1.0",
)

KPIS = [
    ("Fakturerat i oktober", f"{sek(Decimal('68378.26'))} kr", "3 fakturor, 2 arbetsgivare"),
    ("Blev kapital", f"{sek(CAPITAL['premiums'])} kr", "I novembers stängning"),
    ("Öppna fordringar", f"{sek(Decimal('16754.36'))} kr", "INV-000001 och INV-000003"),
]


def table_widths(headers):
    if headers[0] == "Steg":
        return [100, 239.27, 160]
    if headers[0] == "Faktura":
        return [78, 150, 90.27, 90, 91]
    if headers[0] == "November 2026":
        return [349.27, 150]
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir", type=Path, default=ROOT / "tmp/pdfs/fonts")
    args = parser.parse_args()
    check()
    try:
        fonts = register_dm_sans(args.font_dir)
    except FileNotFoundError as exc:
        raise SystemExit(str(exc)) from exc
    style = ChartStyle(fonts)
    drawings = {"flow": flow_chart(style), "invoices": invoice_chart(style), "capital": capital_chart(style)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    report = Report(OUT, ReportMetadata(
        title="Från faktura till kapital – exempelrapport",
        header="PERIOD 2026-10",
        footer="EXEMPELRAPPORT / SKISS PROJEKT 12 / SIMULERAD VERKSAMHET",
        author="Certa",
        eyebrow="PREMIEFLÖDET / RAPPORT",
        mark="certa",
    ), fonts=fonts)
    report.render(CONTENT, drawings=drawings, kpis=KPIS, cover=COVER, table_widths=table_widths)
    for page in report.audit:
        print(page)
    print(OUT)


if __name__ == "__main__":
    main()
