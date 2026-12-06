# Paket B steg 3 – månadsstängning för sparandet: rapport och körordning

> **Design:** [P1-PENSION-001 §7](../../../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#7-månadsstängningen-pb5), B-047 punkt 3, Karls val S1–S7 (2026-11-19, ”Godkänn alla”).
> **Status 2026-11-19:** byggt och verifierat lokalt och mot `svc_test`, mergat till main efter Karls OK (`b6b9ebb`). **Migrationen införd i Lakebase 2026-11-19** efter backup `backups/20261119T201517Z`. **Novembers AVK och stängning bokade i Lakebase 2026-12-06** (se nedan). Valen är loggade som B-050.

## Vad som är byggt

- **Stängningen** (`src/services/month_close.py`): PR-ITP1-020 steg 1–4 och 8 för hela kollektivet.
  - Avkastning, kapitalavgift och skattebelastning per kapitalspår.
  - Månadens premier ur paket A vid månadsslut, med garantidel och utan avkastning.
  - Elva kontrollposter.
- **Granskning och rättelse:**
  - `prepare_month_close` räknar utan att skriva.
  - `close_policy_month` bokar med granskningssumman.
  - `get_month_close` visar versionerna.
  - Alla tre är `HUMAN_ONLY`.
  - En rättelse är en ny verifikation med motposter som pekar på versionen den ersätter.
- **Migrationen** (`scripts/migrations/migrate_month_close.py`):
  - lägger till `ledger_batches.supersedes_id`;
  - vidgar verifikationsslagen med `month_close` och `month_correction`;
  - lägger till versionskedjans villkor. Inga rader ändras.
- **Ledger-utdraget och A6** täcker varje stängd månads slut.

## Verifierat

| Fall | Var | Utfall |
|---|---|---|
| 13 | `tests/test_month_close.py` | C0 = 100 000,00 kr och r = 1 % ger +1 000,00, −16,67 och −29,50 kr, alltså C1 = 100 953,83 kr |
| 15 | lokalt | En premie på en ej startad del medan en annan del på försäkringen pågår ger en egen garantidel med referensplan från 66-årsmånaden. Den får ingen avkastning, och den pågående delen rörs inte |
| 16 | lokalt och `svc_test` | Samma stängning igen ger ingen ny post. Ändrad AVK ger en rättelse med bara avkastningens motposter. Bara den senast stängda månaden kan rättas |
| 17 | lokalt och `svc_test` | Saknad eller bara föreslagen AVK blockerar, och ingenting skrivs |
| 37 i stängningen | lokalt | Novembers premier bokas vid månadsslut. Avstämningskontot och mottagningar efter månadsslutet ger ingen effekt. En sen registrering bokas i nästa öppna månad |
| Migrationen | `svc_test` | Från Lakebase-läget efter steg 2 blir resultatet identiskt med `create_all`. Den är idempotent, och delvis infört stoppar. Det ingående läget är orört, och novemberstängningen går igenom med låset |

Körskripten är provade hela vägen på en lokal SQLite-kopia med dagen satt till 2026-12-01:
- AVK-granskningen och antagandet;
- stängningen, som blockeras utan AVK, granskas och bokas, och ger ingen ny effekt andra gången;
- `verify.py --backup`, med 16 av 16 kontroller.

## Körordning i Lakebase (val S6)

Varje skarpt steg kräver Karls separata OK i chatten och samordning enligt AGENTS.md §4.5.

1. **Efter merge** (*gjort 2026-11-19:* backup `backups/20261119T201517Z`, sex satser, radantalen oförändrade och inga agenträttigheter):
   1. Ta en backup med `scripts/maintenance/backup_database.py`.
   2. Torrkör `python scripts/migrations/migrate_month_close.py`.
   3. Kör `--apply --backup backups/<mapp>` (**OK**).
2. **Tidigast 2026-12-01, efter novembers sista bankfil:**
   1. Granska AVK med `python scripts/simulation/paket_b_steg3/adopt_avk.py`.
   2. Anta AVK med `--apply --backup <mapp> --reviewed-checksum <summa>` (**OK**). Skriptet stoppar före 2026-12-01.
3. Granska stängningen med `python scripts/simulation/paket_b_steg3/close_month.py`.
4. Boka den med `--apply --backup <mapp> --reviewed-checksum <summa>` (**OK**).
5. Kontrollera med `python scripts/simulation/paket_b_steg3/verify.py --backup <mapp>`. Det är bara läsning.

Väntade värden i Lakebase (`common.py`) gäller det första ingående läget, som ersattes 2026-11-29 av paket B
steg 9. Efter det körs kontrollen med `--expected none`:
- öppningskapitalet 42 087 223,57 kr;
- novembers premier 51 623,90 kr, varav SvenskIndustries 15 362,24 kr;
- avstämningskontot 36 261,66 kr utan effekt.

Avkastning, avgift och skatt för november ger granskningen. Den ska läsas och godkännas före bokningen.

## Utfört i Lakebase 2026-12-06

Varje skrivande steg efter Karls separata OK i chatten, med backup `backups/20261206T075348Z` (56 tabeller och
49 182 rader, filerna stämmer mot manifestet). Lakebase-endpointen var avstängd när arbetet började och slogs på av
Karl. En annan klientanslutning fanns (inaktiv, från endpointens aktivering), inte webbgränssnittet. Det var söndag,
så ärendearbetaren (vardagar 07.05) körde inte.

| Steg | Utfall |
|---|---|
| `adopt_avk.py --apply` | AVK-SIM-2026-02 från 2026-11-01, kontrollsumma `b75912c4…ef13`; AVK-SIM-2026-01 gäller till 2026-10-31. En ny granskning ger ingen ny effekt |
| `close_month.py --apply` | Verifikation `93f00e71-e8eb-5a84-ad80-4cbfaacd4271`, granskningssumma `2d79ad0d…0cf4`, 17 av 17 kontrollposter |
| `verify.py --backup … --expected none` | 13 av 17, se nedan |

Stängningens summor:
- **Kapital:** IB 73 967 223,57 + avkastning 147 934,45 − avgift 12 327,90 − skattebelastning 21 820,32 + premier
  51 623,90 = UB 74 132 633,70 kr, i 15 160 kapitalspår.
- **Premierna:** 27 allokeringar ur paket A, inga sena. Avstämningskontot 36 261,66 kr (överbetalning) följer inte med.
- **Garantin:** 228 880,53 + 157,19 kr/mån för premierna = 229 037,72 kr/mån; delningen ändrar inte summan.
- **Pensionsdelen:** Karin Sjöbergs delning genomförd (två garantiversioner från 2026-11-01). 12 ej startade delar
  vars ägare fyllt 66: 11 nya ärenden `payout_review` och 1 med ärende sedan tidigare. Inga planer, rätter, anspråk
  eller dödsfall; bolagskontot 0 kr.

**De fyra avvikelserna i `verify.py`** kommer av att kontrollen skrevs före steg 4–9. Kapitalsummorna stämmer:
- *fall 37 (två kontroller):* delningens två garantiversioner har värdedag 2026-11-01 och bär hela premien,
  700 000 kr, och räknas därför som premier (29 i stället för 27, 1 451 623,90 kr);
- *radernas antal enligt verifikationerna:* 29 garantidelar mot 27 nya ur premierna, av samma skäl;
- *övriga radantal:* 11 ärenden, en uttagsdel och ett delningsläge undantas inte.

*Rättat 2026-12-06:* kontrollen räknar bara nya garantidelar som premier och godtar pensionsdelens rader ur stängningen; mot Lakebase ger den 16 av 16 utan `--backup`. Med `--backup` godtas ärenden med källan `month_close:2026-11-30`, uttagsdelar och lägen ur delningar och lägesändringar, standardplaner och rader med verifikationens `batch_id`. Backupen ska vara tagen före stängningen och kontrollen köras före nästa skrivande steg; efter steg 9 punkt 7 visar `--backup 20261206T075348Z` därför punktens egna rader.

## Kvar och öppet

- **December:** AVK för december 2026 är beslutad 2026-11-29 (tillägg till B-057): AVK-SIM-2026-03 med syntetisk +0,20 %, antas med `paket_b_steg9/adopt_avk_december.py` tidigast 2027-01-01.
- **Beslutsloggen:** valen S1–S7 är loggade som B-050.
