# Skill: complianceöversyn – spårbarhet mellan regelverk, tolkningar, produktregler och styrdokument

> **Implementation:** `src/skills/regulatory/compliance_review.py` (kontrollerna) och
> `scripts/compliance/compliance_review.py` (körning och rapport) |
> **Tester:** `tests/test_compliance_review.py` (gruppen `compliance`)
> **Status:** 🟡 Byggd och testad lokalt 2026-12-06. Kopplingen som agentverktyg för compliance-agenten
> är inte gjord (se *Att göra*).

## Syfte

Ta fram misstänkta avvikelser i bolagets regelverksunderlag så att en människa eller compliance-agenten
kan bedöma dem. Skillen ger underlag till compliance-funktionens uppgift att samordna strukturen och granska
regelverksspårbarheten (B-011, SD-STYR-001 §2). Den ersätter inte bedömningen.

**Den bedömer inte** om en tolkning är juridiskt riktig, om ett styrdokument räcker i sak eller om en källa
fortfarande gäller. Ett fynd är ett skäl att titta, inte ett avgörande. Resultatet är deterministiskt:
samma dokument och samma datum ger samma rapport. Skillen läser bara dokument i repot, ingen databas och
inga personuppgifter, och skriver ingenting utom rapporten på begäran.

## Kontroller

| Kontroll | Vad som kontrolleras | Grad |
|---|---|---|
| länkar | Relativa Markdown-länkar i `04_regulatoriskt/`, `05_styrdokument/` och produktreglerna pekar på filer som finns | fel |
| käll-ID | Hänvisade `K-…`-ID finns i källregistret eller som bevakningsunderlag. Register-ID som ingen hänvisar till | fel / info |
| produktregler | Hänvisade `PR-ITP1-NNN` finns. Regelfiler som saknas i regelkatalogen | fel / varning |
| regelverkskarta | Regelverksdokument och bevakningsrutinen tas upp i regelverkskartan | varning |
| tolkningar | Tolkningar har version, status och ägare i huvudet och anger minst ett käll-ID | varning |
| styrdokument-metadata | Styrdokument har standardmetadata enligt SD-STYR-001 §4 och en versionshistorik | varning |
| styrdokument-status | Styrdokument som inte är antagna. Passerad gäller-från-dag för ett icke antaget dokument. Passerad översynsdag | info / varning |
| styrdokument-täckning | Regelverk som inget styrdokument hänvisar till. Mappar i `05_styrdokument/` utan dokument | info |
| källkontroll | Källkontrolldatum äldre än gränsen (standard 180 dagar) | varning |
| årsskifte | Källregistret saknar nästa års IBB (`K-IBB-<år>`) från och med oktober, enligt rutinen i `03_bevakning/kallandringar.md` punkt 1 | info |

`styrdokument-täckning` utgår från att ett styrdokument länkar till regelverket det bygger på. Ett regelverk som
täcks utan länk syns som fynd. Det är då en dokumentationslucka och inte nödvändigtvis en saknad policy.

## Användning

```powershell
python scripts/compliance/compliance_review.py
python scripts/compliance/compliance_review.py --output logs/compliance_review.md
python scripts/compliance/compliance_review.py --fail-on fel
```

`--fail-on fel` (eller `varning`) ger slutkod 1 om något fynd av den graden finns, så att skriptet går att
schemalägga. Rapporten är Markdown med en sammanfattning per kontroll och fynden sorterade fel, varning, info.

## Första körningen (2026-12-06)

0 fel, 0 varningar och 18 informationsfynd. Länkar, käll-ID, produktregler, kartan, tolkningarna och
metadata stämmer. Informationsfynden är de verkliga luckorna:

- Placeringsriktlinjen och styrdokumentshierarkin är utkast som inte är antagna.
- Åtta regelverk saknar styrdokument som hänvisar till dem: FAL, ITP-plan, AI-förordningen, distribution, DORA,
  GDPR, penningtvätt och skatt. Mapparna `01_styrelse`, `02_policies` och `04_processer` är tomma. Det stämmer med
  regelverkskartan, som lägger dataskydds- och kontinuitetspolicies i respektive verksamhetsprojekt.
- Fyra källor i registret används inte av någon tolkning eller regel: `K-AMF-UTTAG`, `K-FFFS-RAPPORT`,
  `K-FFFS-REDOVISNING` och `K-GARANTI-AMF`.
- Källregistret saknar `K-IBB-2027`, och årsskiftesrutinen kräver att nästa års IBB, SLR, pensionsskattetabell,
  SINK och bankkalender fastställs.

## Att göra

- **Agentverktyg.** Ett läsverktyg (till exempel `run_compliance_review`) i podden `regelverk` för
  compliance-agenten ändrar körpolicyn i `src/agents/ecosystem.yaml` och kräver ett beslut om mandatet.
  Inte gjort.
- **Schemaläggning.** Skriptet är avsett att kunna köras regelbundet, till exempel månadsvis. Ingen uppgift är skapad.
- **Fler kontroller** vid behov: processer i `05_styrdokument/04_processer/` mot processöversikten, och att
  tolkningarnas "Berörda regler" stämmer med reglernas egna källhänvisningar.
