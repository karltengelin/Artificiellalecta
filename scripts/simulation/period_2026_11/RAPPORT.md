# Paket A period 2026-11 – novemberlönerna: rapport och körordning

> **Design:** [P1-PREMIE-001](../../../projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) (B-046), samma flöde som
> den första operativa perioden 2026-10. Karl godkände 2026-11-29 lösningen och valen P1–P5 nedan (”Ja, bygg så”).
> **Status 2026-11-29:** byggt och verifierat lokalt och mot `svc_test` på branchen `claude/vibrant-bhaskara-cdf352`.
> **Lakebase 2026-12-08:** Punkt 1 är körd och efterkontrollen godkänd. Varje skrivande punkt kräver backup,
> samordning enligt AGENTS.md §4.5 och Karls separata OK.

## Syfte

Decembers månadsstängning (paket B, tidigast 2027-01-01) bokar de premier som paket A registrerat som mottagna i
december (`ledger_premiums.premium_intake`, stoppunkten S3). Utan en andra period får december inga nya premier.
Skripten kör novemberlönerna genom hela premieflödet med verklig kalender, så att premierna betalas in i december.
De följer också upp oktobers öppna poster.

## Valen (Karl 2026-11-29)

| Val | Innehåll |
|---|---|
| **P1: struktur** | En ny mapp `period_2026_11/`. Oktoberskripten lämnas orörda som körlogg. Allt som gäller perioden ligger i `common.py`. Granskning i `READ ONLY` är standard, och `--apply` kräver `--backup` och granskningssumman. Spärrdatumen ligger i koden. `--as-of` godtas bara i SQLite och `svc_test` |
| **P2: arbetsgivare** | Samma två som i oktober: SvenskIndustries AB #02 (5553972661) och TeknikNorden AB #01 (5507466372). Filerna tar med alla som betalar premie i november. De 35 från paket B steg 9 är anställda hos TeknikNorden, men de har fribrev senast från 2026-10-01 och kommer inte med (P1-PENSION-001 §12.1 Q2) |
| **P3: filernas innehåll** | Inga avvikelser. Den som saknades i oktober och den som rapporterades med lönen noll rapporteras nu normalt |
| **P4: novembers betalning** | Båda arbetsgivarna betalar hela fakturan dagen efter fakturadagen. CASE-000011 och avstämningskontots 36 261,66 kr rörs inte (Karls beslut 2026-11-14) |
| **P5: oktobers rester** | SvenskIndustries betalar sent, två dagar efter förfallodagen: resten av INV-000001, 15 362,24 kr, med bankdag 2026-12-10 och INV-000003, 1 392,12 kr, med bankdag 2026-12-16. Påminnelseärendena stängs som `no_action` efter betalningen |

## Körordning i Lakebase

Före varje skrivande punkt:
- ta backup med `scripts/maintenance/backup_database.py`;
- bekräfta att ingen annan agent kör mot databasen;
- tänk på att webben (port 8765) och ärendearbetaren kör mot Lakebase.

Granskning och `--apply` görs samma dag, eftersom granskningssumman binder dagen.

| # | Tidigast | Kommando | Väntat |
|---|---|---|---|
| 1 | 2026-12-08 | `python scripts/simulation/period_2026_11/intake_and_invoicing.py`, sedan `--apply --backup backups/<mapp> --reviewed-checksum <summa>` | Två filer utan avvikelser, fall 6 och 7, godkännande och två fakturor. Med fakturadag 2026-12-08 blir förfallodagen 2027-01-07 |
| | | `verify.py --phase intake` | Alla kontroller godkända |
| 2 | 2026-12-09 | `check_overdue.py`, sedan `--apply …` | Ett ärende `payment_overdue` för INV-000001, 15 362,24 kr |
| 3 | 2026-12-15 | `check_overdue.py`, sedan `--apply …` | Ett ärende för INV-000003, 1 392,12 kr; inget nytt för INV-000001 |
| | | `verify.py --phase overdue` | Ett öppet ärende per förfallen rest, ingen eskalering |
| 4 | 2026-12-16 | `bank_payments.py`, sedan `--apply …` | En bankfil med fyra händelser, samma fil igen och samma händelser i en andra fil (fall 15), sedan stängs påminnelseärendena |
| | | `verify.py --phase bank` | Allt betalt, inga öppna fordringar. Vad decembers stängning väntas boka är novembers fakturor plus 16 754,36 kr |

Granskningen visar också:
- vem i filerna som fyller 66 i november (premien blir 0, fall 18);
- vem som fyller 66 i december. Den personens novemberpremie kan hållas utanför decembers stängning med ett ärende
  `premium_after_start` (W9), om delen startar i december.

Varje skript stoppar:
- före sitt spärrdatum;
- utan backup;
- med fel eller saknad granskningssumma;
- när läget efter oktober inte stämmer: resterna 15 362,24 kr och 1 392,12 kr, avstämningskontot 36 261,66 kr och
  att CASE-000011 är öppet.

En punkt som redan är körd ger ingen ny effekt. Bevakningen kan köras flera gånger samma dag utan ny effekt. Om
resterna inte betalas eskalerar bevakningen ärendena till operatören från 2027-01-07 respektive 2027-01-13.

## Skripten

| Skript | Gör |
|---|---|
| `common.py` | Period, spärrdatum, arbetsgivare, scenarier och betalningsmönster, läget efter oktober, granskningssumma, backupkrav och regeln för simulerad dag |
| `intake_and_invoicing.py` | Simulatorns filer. Intagets validering i `READ ONLY` (`_validate`) med förhandsberäknad premie. Kontrollen av de 35. Sedan intag, godkännande och fakturering |
| `check_overdue.py` | Vilka debetfakturor som är förfallna och vad bevakningen gör. Sedan `check_overdue_invoices` |
| `bank_payments.py` | Två simulerade bankfiler slås ihop till en (november `on_time`, oktober `late`). Sedan import, fall 15 och stängning av påminnelserna |
| `verify.py` | Kontrollerna per fas. Skriver `verify_<fas>_<dialekt>.json` och avslutas med kod 1 om någon kontroll faller |

Utdata hamnar i huvudkatalogens `logs/simulation/paket-a-2026-11/`: förhandsgranskningar, körloggar, simulerade filer
och facit.

## Filintag och fakturering i Lakebase 2026-12-08

På Karls uppdrag godkändes båda lönefilerna utan avvikelser. Totalt registrerades 29 löneunderlag och 29 premierader.
Fakturorna daterades 2026-12-08 och förfaller 2027-01-07.

| Arbetsgivare | Faktura | Rader | Belopp |
|---|---|---:|---:|
| SvenskIndustries AB #02 | INV-000004 | 14 | 34 073,61 kr |
| TeknikNorden AB #01 | INV-000005 | 15 | 36 261,66 kr |
| **Totalt** | | **29** | **70 335,27 kr** |

Före körningen verifierades backupen `backups/20261208T211018Z` (61 tabeller, 94 738 rader). Granskningssumman
`b630636fb6c1558e9510b20962b54c835c108b94d4eaf632eac247b449cf78a8` band de två underlagen till körningen.
Den skrivskyddade efterkontrollen `verify.py --phase intake` gav 28 av 28 godkända. Den bekräftade bland annat
fakturabeloppen, att upprepad fakturering inte skapade dubletter och att oktobers öppna poster och avstämningskontot
stämde. Körkvittot och kontrollresultatet finns i `intake_postgresql.json` och `verify_intake_postgresql.json`
i periodens loggmapp.

## Förfallobevakning i Lakebase 2026-12-10

Punkt 2, med spärrdatum 2026-12-09, kördes 2026-12-10. Före körningen togs backupen `backups/20261210T180143Z`.
Förhandsgranskningen fann en förfallen faktura: INV-000001, två dagar efter förfallodagen 2026-12-08, med
15 362,24 kr öppet. Granskningssumman `e218a6f09fb45e26d01b0d644e20bb78206564a4e54e30e2c3466591b6cc87f0` band körningen.
Den skapade påminnelseärendet CASE-000030 (`payment_overdue`), och bara `cases` och `operation_events` fick en rad var.
Fordringen står kvar, utan avgift, ränta eller eskalering (PR-ITP1-017). Den skrivskyddade efterkontrollen
`verify.py --phase overdue` gav 30 av 30. Den bekräftade bland annat att oktobers rester och avstämningskontot är
oförändrade, och att novembers fakturor inte är förfallna. Körkvittot och kontrollresultatet finns i
`check_overdue_20261210_postgresql.json` och `verify_overdue_postgresql.json` i periodens loggmapp.

## Verifiering 2026-11-29

`tests/test_period_2026_11_scripts.py` bygger ett läge som Lakebase efter oktober på ett litet bestånd: två
arbetsgivare och de 35 från steg 9 hos den första. Oktober körs med en saknad rad, en sen faktura INV-000003,
delbetalning av INV-000001 och dubbelbetalning. Därefter körs skripten i ordningen ovan med `--as-of`, och kontrollen
efter varje punkt ger:

| Kontroll | Utfall i provet |
|---|---|
| `verify.py --phase intake` | 28 av 28 |
| `verify.py --phase overdue` 2026-12-09 och 2026-12-15 | 30 av 30 vardera |
| `verify.py --phase bank` | 36 av 36 |

Provet kontrollerar också:
- att skripten stoppar före spärrdatumen, utan backup och med fel summa;
- att en körning igen inte ger någon ny effekt;
- att granskningen stoppar när läget efter oktober avviker;
- att `--as-of` aldrig godtas mot Lakebase.

Samma kedja körs mot en isolerad Postgres (`svc_test`) i `test_kedjan_mot_postgres`, och den är godkänd. Hela sviten
med Postgres gav 2026-11-29 2 191 godkända prov och inga fel.
