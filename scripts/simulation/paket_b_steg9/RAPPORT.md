# Paket B steg 9 – nytt startläge med pensionärer: rapport och körordning

> **Design:** [P1-PENSION-001 §12.1](../../../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#121-val-för-steg-9-nytt-startläge-med-pensionärer), Karls val Q1–Q10 (2026-11-28, ”Godkänn alla”), loggade som **B-057** samma dag (”Logga och bygg”). Q1 och Q3 justerades efter loggningen (”Ja, bygg så”); justeringarna står i §12.1 och är loggade som tillägg till B-057 (”Logga tillägget”).
> **Status 2026-11-28:** byggt och verifierat lokalt och mot `svc_test` på branchen `claude/nifty-lovelace-d19817`. **Mergat till main 2026-11-28** efter Karls OK, efter synk med main `f4f1e96`. **Punkt 1–5 körda i Lakebase 2026-11-29 och punkt 6–7 2026-12-06**, var och en efter Karls OK (se nedan). Punkt 8, decembers AVK och stängning, kan göras tidigast 2027-01-01 och kräver backup och Karls separata OK.

## Vad som är byggt

- **Beståndet** (`src/simulation/pension_population.py`), 35 personer, alla fiktiva och fasta:
  - kohorten `OLDER_COHORT` (B-035 val K), 31 personer födda 1959–1962, med premier dragna med ett fast frö i hela
    10 000 kr mellan 300 000 och 1 500 000 kr;
  - fyra pensionärer som har passerat 66:

    | Person | Startpremie | Plan från december 2026 | Skatt 2027 |
    |---|---|---|---|
    | David Dahl (1959) | 900 000 kr | livsvarig | sidoinkomst 30 % |
    | Margareta Berg (1958) | 1 200 000 kr | tidsbegränsad, 120 månader | sidoinkomst 30 % |
    | Lars Ekström (1960) | 450 000 kr | livsvarig | individuellt beslut 25 % |
    | Karin Sjöberg (1959) | 700 000 kr | delning från november: del 1 livsvarig, del 2 (40 %) på 60 månader | sidoinkomst 30 % |

  - Alla har fribrev från en avslutad anställning hos den första ITP-arbetsgivaren efter organisationsnummer (Q2).
  - Varje försäkring får en syntetisk premie, märkt `declared_opening` i `calculation_basis` och betald 2026-10-30
    (Q3, justerad). S-04 räknar fram C och G som för övrigt bestånd.
  - Tillägget har en granskningssumma, stoppar vid krock med befintligt personnummer och ger ingen ny effekt när
    det görs igen.
- **Ersättningen av det ingående läget** (`src/services/ledger_reopening.py`, Q4):
  - Granskningen bygger det nya läget ur S-04 och jämför per försäkring med det bokade. Den läser det sparade
    utdraget, inte journalens rader, eftersom SQLite lagrar G som flyttal.
  - Ersättningen stoppas när journalen har någon annan verifikation, när en befintlig försäkring får annat C
    eller G och när en försäkring faller bort.
  - Bokningen sker i en transaktion med låset för det ingående läget. Den tar bort den gamla verifikationens
    kontroller, kapitalposter och garantidelar och bokar det nya läget med `capital_ledger.apply_opening`.
    Därefter prövar den de befintliga försäkringarna en gång till.
  - Det gamla lägets sammanställning lämnas i svaret (`replaced_content`), och körskriptet sparar den i loggen.
    Det sparade S-04-utdraget för det gamla läget ligger kvar i `valuation_extracts`.
- **Underlaget för pensionärernas operationer** (samma modul): delning, begäran om start per uttagsdel,
  skattestatus, konto i den simulerade banken (clearing 0000) och bolagsinsättningen, 24 × decembers
  månadsbelopp uppåt till hela 10 000 kr (Q6).
- **Körskripten** i den här mappen, se körordningen nedan.
- Inga nya tabeller, operationer eller agentbefogenheter (Q9).

## Verifierat

`tests/test_pension_population.py` (9 prov) kör hela ordningen på paket A:s testbestånd. Det började med journalens
första ingående läge, som i Lakebase sedan 2026-11-15:

- **Befintliga försäkringar oförändrade:** alla har exakt samma C och G per försäkring, och bara de 35 nya tillkommer.
- **De nya:** C är lika med startpremien per försäkring, och G är större än noll.
- **Novembers stängning** går igenom med 11 ärenden `payout_review`, ett per person som passerat 66 utan plan
  (7 i kohorten och de 4 pensionärerna, vars begäran registreras först efter stängningen).
- **Decembers stängning och bankfilen** stämmer mot ett facit som räknas i provet, utanför koden, på öret:

  | Person | Brutto | Skatt | Netto |
  |---|---|---|---|
  | Margareta Berg | 10 540,68 | 3 162 | 7 378,68 |
  | Karin Sjöberg (två delar) | 6 262,15 | 1 878 | 4 384,15 |
  | David Dahl | 3 278,70 | 983 | 2 295,70 |
  | Lars Ekström (25 %) | 1 583,10 | 395 | 1 188,10 |
  | **Summa** | **21 664,63** | **6 418** | **15 246,63** |

  - Summa brutto är lika med summa M för planerna. Bolagsinsättningen blir 520 000 kr (24 × 21 664,63 = 519 951,12).
  - Efter bankens kvitton är pensionsskulden noll per januari, skatteskulden 6 418 kr, och alla fem anspråk är
    betalda.
- **Ersättningen** är idempotent och stoppas efter en stängning.
- **Körskripten** körs i provet i Q5:s ordning mot provets databas: granskning, sedan `--apply` med granskningens
  summa. Samma fas igen ger ingen ny effekt, och `verify.py` ger sju godkända kontroller och facit.
- **Mot `svc_test`** (isolerad Postgres): samma kedja från det första ingående läget till kvittona
  (`test_kedjan_mot_postgres`), med låset. Grupperna `pensions` och `payments` med `--postgres`: 261 godkända,
  inga överhoppade. Provfilen kördes igen efter de sista ändringarna: 9 av 9, också mot Postgres.

Bygget hittade ett fel: avrundningen uppåt av bolagsinsättningen gick nedåt, eftersom `Decimal` delar mot noll.
Provet med 12 345,67 kr fångade det, och felet är rättat (`ROUND_CEILING`).

Beloppen i Lakebase blir desamma för de nya försäkringarna om grunderna är desamma: SIM-G, AVK-SIM-2026-02 med
+0,002 för november och samma premier. Decembers avkastning påverkar C men inte månadsbeloppen.

## Körordning i Lakebase (Q5)

**Spärrar:** novembers AVK och stängning tidigast 2026-12-01, decembers tidigast 2027-01-01. Varje skrivande punkt
kräver en färsk backup (`scripts/maintenance/backup_database.py`), samordning enligt AGENTS.md §4.5 och Karls
separata OK. Varje skript granskar `READ ONLY` som standard och skriver loggen till huvudkatalogens
`logs/simulation/paket-b-steg9/`.

1. Backup.
2. Migrationerna för steg 4–7 i ordning, var och en torrkörd först: `migrate_payout_plans.py`,
   `migrate_pension_claims.py`, `migrate_payout_orders.py` och `migrate_death_reports.py`.
3. `add_population.py`, sedan `--apply --backup <mapp> --reviewed-checksum <summa>`.
4. `reopen_ledger.py` på samma sätt. Granskningen ska visa 492 oförändrade, 0 ändrade, 0 bortfallna och 35 nya.
5. `pensioners.py --phase split` – Karin Sjöbergs delning, före novembers stängning.
6. Tidigast 2026-12-01: `../paket_b_steg3/adopt_avk.py` och `../paket_b_steg3/close_month.py`.
7. `pensioners.py --phase start`, `--phase inputs` och `--phase capital`.
8. Tidigast 2027-01-01: `adopt_avk_december.py --rate 0.002` (satsen +0,20 % beslutad 2026-11-29, tillägg till B-057), och
   `../paket_b_steg3/close_month.py --month 2026-12-01`. Därefter bankfil, godkännande och kvitton på pensionssidan
   (steg 8).
   Före stängningen ska paket A:s period 2026-11 vara körd ([`../period_2026_11/`](../period_2026_11/RAPPORT.md), med
   bankdelen tidigast 2026-12-16). Då bokar decembers stängning också novembers premier och oktobers rester, 16 754,36 kr.
   De gäller bara premiebetalande försäkringar. De 35 nya har fribrev, så pensionärernas månadsbelopp och facit ovan
   påverkas inte.
9. `verify.py` efter varje punkt, med `--replaced <loggen från punkt 4>` från och med punkt 4.

## Utfört i Lakebase 2026-11-29

Varje skrivande punkt kördes efter Karls separata OK i chatten, med en färsk backup i huvudkatalogens `backups/` och utan andra klientanslutningar mot databasen. Ärendearbetarens schema var inte igång.

| Punkt | Backup | Utfall |
|---|---|---|
| 1. Backup | `20261129T101944Z` | 40 tabeller och 48 814 rader, filerna stämmer mot manifestet |
| 2. Steg 4:s migration | `20261129T101944Z` | Införd. `paket_b_steg4/verify.py` 11 av 12 (se nedan) |
| 2. Steg 5:s migration | `20261129T102705Z` | Införd. `paket_b_steg5/verify.py` 13 av 14 (se nedan) |
| 2. Steg 6:s migration | `20261129T103157Z` | Införd. Efterkontroll med bara läsning utan avvikelser |
| 2. Steg 7:s migration | `20261129T103835Z` | Införd. 0 avlidna; efterkontroll utan avvikelser |
| 3. `add_population.py` | `20261129T110104Z` | 35 personer, 4 pensionärer, 11 som passerat 66, inga krockar; AL-000500–AL-000534 och 31 880 000 kr i startpremier |
| 4. `reopen_ledger.py` | `20261129T111630Z` | 492 oförändrade, 0 ändrade, 0 bortfallna, 35 nya, inga andra verifikationer. Ny verifikation `71d1263d…`: 527 försäkringar, C 73 967 223,57 kr, G 228 880,53 kr/mån |
| 5. `pensioners.py --phase split` | `20261129T114627Z` | Karin Sjöbergs begäran (i tid, CASE-000012) och delning: 420 000 + 280 000 kr, G 1 491,85 + 994,57 kr/mån |

- **Agentrollerna** har inga rättigheter på steg 4–7:s tabeller eller journalen (Q9).
- **`verify.py`** gav inga avvikelser efter punkt 3, 4 och 5, med `--replaced` från punkt 4. Kvar som ej gjorda: novembers stängning, planerna och decembers stängning.
- **Körloggen från punkt 4:** `C:\Claude\Artificiellalecta\logs\simulation\paket-b-steg9\reopen_ledger_postgresql.json` (`replaced_content`). Använd den som `--replaced` i fortsättningen.
- **Steg 4:s och 5:s `verify.py`** visade en avvikelse i radantalskontrollen: den räknade inte arkivtabellerna `flows`, `flow_steps` och `flow_gate_decisions` (egen metadata) och visade dem som avvikelse; en direkt räkning av alla tabeller visade dem oförändrade. *Rättat 2026-11-29:* `_row_counts` räknar nu alla tabeller i databasen som backupens manifest, så kontrollen ger inte längre avvikelsen.
- **Kvar efter 2026-11-29:** punkt 6–9, se nästa avsnitt.

## Utfört i Lakebase 2026-12-06

Varje skrivande punkt efter Karls separata OK i chatten och med en färsk backup i huvudkatalogens `backups/`,
kontrollerad mot sitt manifest. Webbgränssnittets anslutning från 2026-11-29 fanns inte kvar, och det var söndag, så
ärendearbetaren körde inte.

| Punkt | Backup | Utfall |
|---|---|---|
| 6. AVK och novembers stängning | `20261206T075348Z` | Se [steg 3:s rapport](../paket_b_steg3/RAPPORT.md#utfört-i-lakebase-2026-12-06): UB 74 132 633,70 kr, 11 ärenden `payout_review`, delningen genomförd |
| 7. `pensioners.py --phase start` | `20261206T080355Z` | Fem begäranden (mottagna 2026-11-16) och planer från december, granskningssumma `4bd3500a…7efe` |
| 7. `pensioners.py --phase inputs` | `20261206T082129Z` | Skattestatus 2027 (tre sidoinkomst 30 %, Lars Ekström individuellt beslut 25 %) och fyra verifierade simulerade konton, granskningssumma `f034fdf3…3fde` |
| 7. `pensioners.py --phase capital` | `20261206T082419Z` | 520 000,00 kr på bolagskontot (24 × 21 664,63 = 519 951,12, uppåt till hela 10 000 kr), granskningssumma `dd51b605…a957d` |

Planerna från december (M är kapitalets belopp i alla fem, strax över garantigolvet):

| Uttagsdel | Person | Form | Kapital | G kr/mån | M kr/mån |
|---|---|---|---|---|---|
| AL-000500 del 1 | David Dahl | livsvarig | 901 384,50 | 3 263,69 | 3 278,70 |
| AL-000501 del 1 | Margareta Berg | 120 månader | 1 201 846,00 | 10 491,96 | 10 540,68 |
| AL-000502 del 1 | Lars Ekström | livsvarig | 450 692,25 | 1 575,89 | 1 583,10 |
| AL-000503 del 1 | Karin Sjöberg | livsvarig | 420 646,10 | 1 491,86 | 1 498,60 |
| AL-000503 del 2 | Karin Sjöberg | 60 månader, till 2031-11 | 280 430,73 | 4 742,10 | 4 763,55 |
| **Summa** | | | | | **21 664,63** |

Margareta Bergs M stämmer på öret med provets facit.

- **`verify.py --replaced`** efter `capital`: inga avvikelser; bara decembers stängning är inte gjord. Mellan `start`
  och `capital` visade kontrollen av bolagsinsättningen väntat FEL, eftersom den prövas så snart planer finns.
- **`paket_b_steg3/verify.py --expected none`** efter stängningen: 13 av 17 med fyra kända avvikelser, se steg 3:s
  rapport. Kontrollen är rättad samma dag och ger 16 av 16 utan `--backup`.
- **E_min:** ATT_GORA förutsåg den första E_min per 2026-11-30 före `--phase capital`. A8:s migration var inte införd
  när insättningen gjordes, så den gjordes efter Q6 utan E_min. Migrationen infördes senare samma dag, och utkastet
  till E_min per 2026-11-30 gav 3 071 077,66 kr mot bolagskontots 520 000,00 kr, en brist på 2 551 077,66 kr. Karl
  granskade E_min (G1) och fyllde på bolagskontot med 10 000 000 kr samma dag (`company_capital.py`, steg `review` och
  `deposit`). En ny kontroll, version 2, ger brist 0,00 kr och är granskad i G1 ([A8 §10](../../../projekt/06_avdelningsfunktioner/A8_BUFFERT_OCH_BOKSLUT_DESIGNSTOPP.md#10-införande-i-lakebase-2026-12-06)).
- **Ärendena `payout_review`:** genomgången (`review_cases.py`) visade alla 11 öppna. De fyra pensionärernas ärenden
  (CASE-000014, -015, -021 och -023) stängdes efter Karls OK med `no_action` och en anteckning om planen
  (`close_pensioner_cases.py`, backup `20261206T101917Z`, granskningssumma `fef908aa…780f`). Planerna registrerades
  utan ärendenumret, så `approved` var inte möjligt. Kohortens sju (CASE-000013, -016–020 och -022) står kvar öppna:
  ingen har begäran eller plan, och planen beslutas först efter kundens begäran (V6).
- **Kvar:** punkt 8 tidigast 2027-01-01, efter paket A:s period 2026-11.

## Att känna till

- **Äldre körskripts väntade värden** gäller läget före punkt 4. `paket_b_steg2/verify.py` och
  `paket_b_steg3/verify.py` jämför mot det första ingående läget (utdragshashen `023946…3fefa` och
  42 087 223,57 kr). Efter punkt 4 körs steg 3:s kontroll med `--expected none`.
- **P6-MANAD-001:s månadsförsök** (`services.premium_month_inputs`) kräver den frysta utdragshashen och att
  ingen har en plan som startat. Efter punkt 3–4 går det inte att köra mot Lakebase. Det var ett engångsförsök
  för oktober–november 2026 och är redan gjort (2026-11-03).
- **2027 års kundbelastning** (`customer_tax_rate`, PR-ITP1-023) behövs inte för decembers stängning. Den behövs
  före januaris stängning och läggs in som parameterändring, när SLR för november 2026 är känd.
- **Huvudinkomst med skattetabell** (X4) är ett eget steg och ingår inte. Pensionärerna har sidoinkomst eller
  individuellt beslut.
- **Kohortens 24 födda 1961–1962** får standardstart från februari 2027 (V4). Det kräver januaris stängning och
  bolagskapital för deras belopp.

## Prov

```
python scripts/testing/run_tests.py --suite pensions --suite payments --run
python scripts/testing/run_tests.py --suite pensions --suite payments --run --postgres
```
