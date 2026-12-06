"""Complianceöversynen: varje kontroll mot ett litet påhittat repo, plus en körning mot det riktiga."""

from datetime import date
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
          "| K-IBB-2027 | förordning |\n| K-A-1 / K-B-2 | två källor |\n")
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


def test_årsskiftesrutinen_visas_från_oktober_och_bara_om_nästa_års_ibb_saknas(tmp_path):
    clean_repo(tmp_path)
    assert findings(tmp_path, "årsskifte") == []  # K-IBB-2027 finns
    register = tmp_path / "04_regulatoriskt/kallregister.md"
    register.write_text(register.read_text(encoding="utf-8").replace("K-IBB-2027", "K-IBB-2026"), encoding="utf-8")
    result = findings(tmp_path, "årsskifte")
    assert len(result) == 1 and "K-IBB-2027" in result[0].message
    assert findings(tmp_path, "årsskifte", today=date(2026, 9, 30)) == []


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


@pytest.mark.parametrize("bad", ["", "saknas"])
def test_hjälpfunktionerna_tål_felaktiga_datum(tmp_path, bad):
    clean_repo(tmp_path)
    text = POLICY_HEADER.replace("**Nästa översyn:** 2027-01-01", f"**Nästa översyn:** {bad}")
    write(tmp_path, "05_styrdokument/03_riktlinjer/riktlinje.md",
          text + "\n[LTF](../../04_regulatoriskt/01_huvudregim/ltf.md) [DORA](../../04_regulatoriskt/02_tvärgående/dora.md)\n")
    assert [f for f in findings(tmp_path, "styrdokument-status") if f.severity == "varning"] == []
