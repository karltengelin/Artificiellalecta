"""Complianceöversynen: varje kontroll mot ett litet påhittat repo, plus en körning mot det riktiga."""

import importlib.util
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from skills.regulatory.compliance_review import Finding, review_compliance

TODAY = date(2026, 12, 6)
REPO_ROOT = Path(__file__).resolve().parents[1]

POLICY_HEADER = """# Riktlinje

> **Dokument-ID:** SD-X-001 | **Version:** 1.0 | **Dokumentdatum:** 2026-01-01
> **Status:** Gällande
> **Syfte:** Syfte
> **Dokumentägare:** Operatören
> **Beslutas av:** Styrelsen
> **Beslutsreferens och beslutsdatum:** B-1, 2026-01-01
> **Gäller från:** 2026-01-01 | **Nästa översyn:** 2027-01-01
> **Omfattning:** Allt
> **Regelverksgrund:** LTF
> **Ersätter:** Inget

## Innehåll

Text.

## Versionshistorik

- 2026-01-01, v1.0: Första.
"""


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def clean_repo(root: Path) -> Path:
    """Ett litet repo utan avvikelser."""
    write(root, "04_regulatoriskt/kallregister.md",
          "# Källregister\n\n> **Kontrolldatum:** 2026-11-01\n\n| ID | Källa |\n|---|---|\n| K-LTF | lag |\n"
          "| K-IBB-2026 | förordning |\n| K-IBB-2027 | förordning |\n| K-A-1 / K-B-2 | två källor |\n")
    write(root, "04_regulatoriskt/regelverkskarta.md",
          "# Karta\n\n> **Kontrolldatum:** 2026-11-01\n\n[LTF](01_huvudregim/ltf.md) [DORA](02_tvärgående/dora.md)\n"
          "[Bevakning](03_bevakning/kallandringar.md)\n")
    write(root, "04_regulatoriskt/01_huvudregim/ltf.md", "# LTF\n\n> **Version:** 1.0 | K-LTF\n")
    write(root, "04_regulatoriskt/02_tvärgående/dora.md", "# DORA\n")
    write(root, "04_regulatoriskt/03_bevakning/kallandringar.md", "# Bevakning\n")
    write(root, "04_regulatoriskt/tolkningar/T-ITP1-001-x.md",
          "# T-ITP1-001\n\n> **Version:** 1.0 | **Status:** Klar | **Ägare:** Operatören\n\nK-LTF, K-A-1, K-B-2 och PR-ITP1-001.\n")
    write(root, "01_domän/produktregler/README.md",
          "# Regler\n\n| ID | Regel |\n|---|---|\n| [001](PR-ITP1-001-x.md) | Premie |\n")
    write(root, "01_domän/produktregler/PR-ITP1-001-x.md", "# PR-ITP1-001\n\nGrund: K-LTF.\n")
    write(root, "05_styrdokument/03_riktlinjer/riktlinje.md",
          POLICY_HEADER + "\n[LTF](../../04_regulatoriskt/01_huvudregim/ltf.md) "
          "[DORA](../../04_regulatoriskt/02_tvärgående/dora.md)\n")
    return root


def findings(root, check, severity=None, **kwargs):
    report = review_compliance(root, today=kwargs.pop("today", TODAY), **kwargs)
    return [f for f in report.findings if f.check == check and (severity is None or f.severity == severity)]


def test_rent_repo_ger_inga_fel_eller_varningar(tmp_path):
    report = review_compliance(clean_repo(tmp_path), today=TODAY)
    assert [f for f in report.findings if f.severity != "info"] == []
    assert report.checked["produktregler"] == 1 and report.checked["tolkningar"] == 1


def test_bruten_länk_är_fel_men_externa_länkar_ankare_och_kodblock_ignoreras(tmp_path):
    clean_repo(tmp_path)
    write(tmp_path, "04_regulatoriskt/02_tvärgående/dora.md",
          "# DORA\n\n[finns inte](saknas.md) [ok](../kallregister.md#avsnitt) [ext](https://example.org/x.md) [a](#ank)\n"
          "```\n[exempel](i_kodblock.md)\n```\n")
    result = findings(tmp_path, "länkar")
    assert [(f.severity, f.location) for f in result] == [("fel", "04_regulatoriskt/02_tvärgående/dora.md")]
    assert "saknas.md" in result[0].message


def test_okänt_käll_id_är_fel_och_flera_id_i_första_cellen_räknas(tmp_path):
    clean_repo(tmp_path)
    write(tmp_path, "04_regulatoriskt/tolkningar/T-ITP1-002-y.md",
          "# T\n\n> **Version:** 1 | **Status:** Klar | **Ägare:** O\n\nK-LTF och K-FINNS-INTE och K-A-1.\n")
    result = findings(tmp_path, "käll-ID", "fel")
    assert len(result) == 1 and "K-FINNS-INTE" in result[0].message


def test_käll_id_definierat_med_kolon_utanför_tabell_räknas(tmp_path):
    clean_repo(tmp_path)
    with (tmp_path / "04_regulatoriskt/kallregister.md").open("a", encoding="utf-8") as f:
        f.write("\nK-NY-1 / K-NY-2: beskrivning\nK-NY-3: annan\n")
    write(tmp_path, "04_regulatoriskt/tolkningar/T-ITP1-002-y.md",
          "# T\n\n> **Version:** 1 | **Status:** K | **Ägare:** O\n\nK-NY-1 K-NY-2 K-NY-3\n")
    assert findings(tmp_path, "käll-ID", "fel") == []


def test_bevakningsunderlag_räknas_som_definierat_käll_id(tmp_path):
    clean_repo(tmp_path)
    write(tmp_path, "04_regulatoriskt/03_bevakning/K-SIM-ITP-2027-x.md", "# Fiktiv källa\n")
    write(tmp_path, "04_regulatoriskt/tolkningar/T-ITP1-002-y.md",
          "# T\n\n> **Version:** 1 | **Status:** K | **Ägare:** O\n\nK-SIM-ITP-2027 och K-LTF.\n")
    assert findings(tmp_path, "käll-ID", "fel") == []


def test_källa_som_ingen_hänvisar_till_ger_info(tmp_path):
    clean_repo(tmp_path)
    with (tmp_path / "04_regulatoriskt/kallregister.md").open("a", encoding="utf-8") as f:
        f.write("| K-OANVAND-1 | oanvänd |\n")
    result = findings(tmp_path, "käll-ID", "info")
    unused = {f.message.split()[0] for f in result}
    assert "K-OANVAND-1" in unused and "K-LTF" not in unused and "K-A-1" not in unused


def test_hänvisning_till_produktregel_som_saknas_är_fel_och_oklistad_fil_en_varning(tmp_path):
    clean_repo(tmp_path)
    write(tmp_path, "01_domän/produktregler/PR-ITP1-002-y.md", "# PR-ITP1-002\n")
    write(tmp_path, "05_styrdokument/03_riktlinjer/riktlinje.md",
          POLICY_HEADER + "\nSe PR-ITP1-099 och [LTF](../../04_regulatoriskt/01_huvudregim/ltf.md) "
          "[DORA](../../04_regulatoriskt/02_tvärgående/dora.md)\n")
    result = findings(tmp_path, "produktregler")
    assert sorted((f.severity, f.location) for f in result) == [
        ("fel", "05_styrdokument/03_riktlinjer/riktlinje.md"), ("varning", "01_domän/produktregler/README.md")]


def test_regelverk_som_kartan_inte_tar_upp_är_varning(tmp_path):
    clean_repo(tmp_path)
    write(tmp_path, "04_regulatoriskt/02_tvärgående/gdpr.md", "# GDPR\n")
    result = findings(tmp_path, "regelverkskarta")
    assert [(f.severity, f.location) for f in result] == [("varning", "04_regulatoriskt/02_tvärgående/gdpr.md")]


def test_styrdokument_utan_standardmetadata_och_versionshistorik_ger_varning(tmp_path):
    clean_repo(tmp_path)
    write(tmp_path, "05_styrdokument/02_policies/policy.md", "# Policy\n\n> **Version:** 1.0\n\nText utan historik.\n")
    result = findings(tmp_path, "styrdokument-metadata", "varning")
    assert len(result) == 2 and all(f.location.endswith("policy.md") for f in result)
    assert "Dokument-ID" in result[0].message and "Nästa översyn" in result[0].message
    assert any("versionshistorik" in f.message for f in result)


def test_utkast_ger_info_och_passerad_giltighetsdag_samt_översyn_ger_varning(tmp_path):
    clean_repo(tmp_path)
    text = (POLICY_HEADER.replace("**Status:** Gällande", "**Status:** Utkast för beslut; inte antaget")
            .replace("**Nästa översyn:** 2027-01-01", "**Nästa översyn:** 2026-06-30"))
    write(tmp_path, "05_styrdokument/03_riktlinjer/riktlinje.md",
          text + "\n[LTF](../../04_regulatoriskt/01_huvudregim/ltf.md) [DORA](../../04_regulatoriskt/02_tvärgående/dora.md)\n")
    result = findings(tmp_path, "styrdokument-status")
    kinds = sorted((f.severity, f.message.split()[0]) for f in result)
    assert [s for s, _ in kinds] == ["info", "varning", "varning"]
    assert any("inte antaget" in f.message and f.severity == "varning" for f in result)
    assert any("nästa översyn 2026-06-30" in f.message for f in result)


def test_utkast_med_gäller_från_i_framtiden_ger_bara_info(tmp_path):
    clean_repo(tmp_path)
    text = (POLICY_HEADER.replace("**Status:** Gällande", "**Status:** Utkast")
            .replace("**Gäller från:** 2026-01-01", "**Gäller från:** 2027-02-01"))
    write(tmp_path, "05_styrdokument/03_riktlinjer/riktlinje.md",
          text + "\n[LTF](../../04_regulatoriskt/01_huvudregim/ltf.md) [DORA](../../04_regulatoriskt/02_tvärgående/dora.md)\n")
    assert [f.severity for f in findings(tmp_path, "styrdokument-status")] == ["info"]


def policy_status(root, status, *, today=TODAY, effective="2026-01-01", decision="B-1, 2026-01-01", review="2027-12-01"):
    """Statusfynden för ett annars komplett styrdokument, som (grad, meddelande)."""
    clean_repo(root)
    text = (POLICY_HEADER.replace("> **Status:** Gällande\n", f"> **Status:** {status}\n" if status is not None else "")
            .replace("**Gäller från:** 2026-01-01", f"**Gäller från:** {effective}")
            .replace("B-1, 2026-01-01", decision)
            .replace("**Nästa översyn:** 2027-01-01", f"**Nästa översyn:** {review}"))
    write(root, "05_styrdokument/03_riktlinjer/riktlinje.md", text)
    return [(f.severity, f.message) for f in findings(root, "styrdokument-status", today=today)]


@pytest.mark.parametrize("status", ["Utkast för beslut; inte antaget", "Ej antagen", "Gällande utkast"])
def test_uttryckligt_utkast_är_inte_antaget(tmp_path, status):
    result = policy_status(tmp_path, status, effective="efter beslut")
    assert [s for s, _ in result] == ["info"] and "inte antaget" in result[0][1]


@pytest.mark.parametrize("status", ["beslutsunderlag och provpolicy i Certa Test.", "Antagen", "Klar", "inte gällande"])
def test_okänd_status_räknas_som_inte_antagen_och_ska_rättas(tmp_path, status):
    result = policy_status(tmp_path, status, effective="efter beslut")
    assert [s for s, _ in result] == ["varning", "info"]
    assert "hierarkins värden" in result[0][1] and "inte antaget" in result[1][1]


def test_saknad_status_räknas_som_inte_antagen(tmp_path):
    result = policy_status(tmp_path, None, effective="efter beslut")
    assert [s for s, _ in result] == ["info"] and "status: saknas" in result[0][1]


def test_beslutade_statusvärden_godtas(tmp_path):
    assert policy_status(tmp_path, "Gällande") == []
    assert policy_status(tmp_path, "gällande version 1.0") == []
    assert policy_status(tmp_path, "Antagen, kommande", effective="2027-02-01") == []
    assert policy_status(tmp_path, "Ersatt av v2.0", review="2026-06-30") == []  # ses inte längre över


def test_antaget_dokument_måste_ha_beslut_och_status_som_stämmer_med_datumet(tmp_path):
    for kwargs in ({"effective": "efter beslut"}, {"decision": "saknas"}):
        result = policy_status(tmp_path, "Gällande", **kwargs)
        assert [s for s, _ in result] == ["varning"] and "saknar datum" in result[0][1]
    early = policy_status(tmp_path, "Gällande", effective="2027-02-01")
    late = policy_status(tmp_path, "Antagen, kommande", effective="2026-12-06")
    assert [s for s, _ in early + late] == ["varning", "varning"]
    assert "gäller-från är 2027-02-01" in early[0][1] and "gäller-från är 2026-12-06" in late[0][1]


def test_regelverk_utan_styrdokument_och_tomma_mappar_ger_info(tmp_path):
    clean_repo(tmp_path)
    write(tmp_path, "05_styrdokument/03_riktlinjer/riktlinje.md", POLICY_HEADER + "\n[LTF](../../04_regulatoriskt/01_huvudregim/ltf.md)\n")
    (tmp_path / "05_styrdokument/04_processer").mkdir()
    result = findings(tmp_path, "styrdokument-täckning", "info")
    assert sorted(f.location for f in result) == ["04_regulatoriskt/02_tvärgående/dora.md", "05_styrdokument/04_processer"]


def test_tolkning_utan_huvudfält_eller_källa_ger_varning(tmp_path):
    clean_repo(tmp_path)
    write(tmp_path, "04_regulatoriskt/tolkningar/T-ITP1-002-y.md", "# T\n\n> **Version:** 1\n\nIngen källa här.\n")
    result = findings(tmp_path, "tolkningar", "varning")
    assert len(result) == 2
    assert any("Status, Ägare" in f.message for f in result) and any("käll-ID" in f.message for f in result)


def test_gammal_källkontroll_ger_varning_enligt_gränsen(tmp_path):
    clean_repo(tmp_path)
    write(tmp_path, "04_regulatoriskt/01_huvudregim/ltf.md", "# LTF\n\n> **Källkontroll:** 2026-01-10\n\nK-LTF\n")
    result = findings(tmp_path, "källkontroll", "varning")
    assert [f.location for f in result] == ["04_regulatoriskt/01_huvudregim/ltf.md"]
    assert findings(tmp_path, "källkontroll", "varning", stale_days=400) == []


def without_source(root: Path, source: str) -> None:
    register = root / "04_regulatoriskt/kallregister.md"
    register.write_text(register.read_text(encoding="utf-8").replace(f"| {source} | förordning |\n", ""), encoding="utf-8")


def test_nästa_års_ibb_efterfrågas_från_oktober(tmp_path):
    clean_repo(tmp_path)
    assert findings(tmp_path, "årsskifte") == []  # både 2026 och 2027 finns
    without_source(tmp_path, "K-IBB-2027")
    assert findings(tmp_path, "årsskifte", today=date(2026, 9, 30)) == []
    for day in (date(2026, 10, 1), date(2026, 12, 31)):
        result = findings(tmp_path, "årsskifte", today=day)
        assert [f.severity for f in result] == ["info"] and "K-IBB-2027 för nästa år" in result[0].message


@pytest.mark.parametrize("day", [date(2027, 1, 1), date(2027, 6, 15), date(2027, 9, 30)])
def test_innevarande_års_ibb_kontrolleras_hela_året(tmp_path, day):
    clean_repo(tmp_path)
    assert findings(tmp_path, "årsskifte", today=day) == []
    without_source(tmp_path, "K-IBB-2027")
    result = findings(tmp_path, "årsskifte", today=day)
    assert [f.severity for f in result] == ["varning"] and "K-IBB-2027 för innevarande år" in result[0].message


def test_båda_åren_kan_saknas_samtidigt_och_en_omnämnd_källa_räcker_inte(tmp_path):
    clean_repo(tmp_path)
    without_source(tmp_path, "K-IBB-2026")
    without_source(tmp_path, "K-IBB-2027")
    with (tmp_path / "04_regulatoriskt/kallregister.md").open("a", encoding="utf-8") as f:
        f.write("\nK-IBB-2027 läggs in när förordningen är publicerad.\n| K-LTF | ersätter inte K-IBB-2026 |\n")
    assert [f.severity for f in findings(tmp_path, "årsskifte")] == ["varning", "info"]


def test_rapporten_är_sorterad_deterministisk_och_i_markdown(tmp_path):
    clean_repo(tmp_path)
    write(tmp_path, "04_regulatoriskt/02_tvärgående/dora.md", "# DORA\n\n[x](saknas.md)\n")
    with (tmp_path / "04_regulatoriskt/kallregister.md").open("a", encoding="utf-8") as f:
        f.write("| K-OANVAND-1 | x |\n")
    first = review_compliance(tmp_path, today=TODAY)
    assert first == review_compliance(tmp_path, today=TODAY)
    assert [f.severity for f in first.findings] == sorted((f.severity for f in first.findings),
                                                           key=("fel", "varning", "info").index)
    markdown = first.to_markdown()
    assert markdown.startswith("# Complianceöversyn 2026-12-06")
    assert "## Fel (1)" in markdown and "## Info" in markdown and "bedömer inte" in markdown


def test_tomt_repo_ger_rapport_utan_krasch(tmp_path):
    report = review_compliance(tmp_path, today=TODAY)
    assert report.findings == () and "Inga fynd." in report.to_markdown()


def test_körning_mot_det_riktiga_repot_ger_en_komplett_rapport():
    report = review_compliance(REPO_ROOT, today=TODAY)
    assert report.checked["länkar"] > 0 and report.checked["produktregler"] >= 34
    assert all(isinstance(f, Finding) for f in report.findings)
    assert "styrdokument-täckning" in report.to_markdown()


def test_årets_basbelopp_är_samma_i_registret_regelverket_och_seedunderlaget():
    """IBB står på tre ställen. Brytpunkterna i tabellerna ska vara 7,5 och 30 IBB delat med 12."""
    def table(rel: str) -> dict[int, tuple[Decimal, ...]]:
        rows = re.findall(r"^\| (\d{4}) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|", (REPO_ROOT / rel).read_text(encoding="utf-8"), re.M)
        return {int(year): tuple(Decimal(re.sub(r"[*\s]", "", v).replace(",", ".")) for v in values) for year, *values in rows}

    register = table("01_domän/parametrar/PARAMETERREGISTER.md")
    spec = importlib.util.spec_from_file_location("seed_base_amounts", REPO_ROOT / "scripts/setup/seed_base_amounts.py")
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    assert register[2027][0] == Decimal(86600)
    assert register == table("01_domän/ITP1_regelverk.md")
    assert {year: ibb for year, (ibb, _, _) in register.items()} == {
        row["year"]: row["income_base_amount_sek"] for row in seed.BASE_AMOUNTS}
    assert all((low, high) == (ibb * Decimal("7.5") / 12, ibb * 30 / 12) for ibb, low, high in register.values())


def test_repots_dokument_har_inga_fel():
    """Brutna länkar och okända käll- och regel-ID beror inte på dagens datum och ska stoppa en ändring."""
    assert [f for f in review_compliance(REPO_ROOT, today=TODAY).findings if f.severity == "fel"] == []


@pytest.mark.parametrize("bad", ["", "saknas"])
def test_hjälpfunktionerna_tål_felaktiga_datum(tmp_path, bad):
    clean_repo(tmp_path)
    text = POLICY_HEADER.replace("**Nästa översyn:** 2027-01-01", f"**Nästa översyn:** {bad}")
    write(tmp_path, "05_styrdokument/03_riktlinjer/riktlinje.md",
          text + "\n[LTF](../../04_regulatoriskt/01_huvudregim/ltf.md) [DORA](../../04_regulatoriskt/02_tvärgående/dora.md)\n")
    assert [f for f in findings(tmp_path, "styrdokument-status") if f.severity == "varning"] == []
