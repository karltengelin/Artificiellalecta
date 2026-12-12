# Generalrepetition av januari 2027 på en kopia i `svc_test`

> **Status 2026-12-11:** körd tre gånger med `rehearse.py` på Lakebase-backupen `backups/20261210T200656Z`. Den
> första körningen stannade på ett fel i repetitionsskriptet: kopian saknade periodens körloggar. De två
> följande gick igenom utan avvikelser. **Lakebase är inte rört.** Körningarna läste backupen och skrev bara i ett
> tillfälligt schema i `svc_test`, som togs bort efteråt. Under körningen var `DATABASE_URL` satt till en ogiltig
> adress.
> **Uppdrag:** Karl 2026-12-11 (”Kör repetitionen”): pröva det som väntar i Lakebase fram till den första
> utbetalningen, innan det körs skarpt.

## Vad som kördes

Backupen togs efter förfallobevakningen 2026-12-10 och innehåller CASE-000030. Den lästes in i ett eget schema
(94 813 rader i 60 tabeller). De 28 raderna i den avvecklade flödesmotorns tabeller (`flows`, `flow_steps` och
`flow_gate_decisions`) har inga modeller längre och lästes inte in. Därefter kördes de riktiga skripten i
Lakebase-ordningen med simulerade datum. Varje skrivande punkt granskades först och kördes sedan med
granskningens summa, som i Lakebase.

| Simulerad dag | Steg | Utfall |
|---|---|---|
| 2026-12-15 | Standardflödets varv, torrkörning | En ny påminnelse förutsedd, inget annat. Månadsstängningen `2026-12 pågår` |
| 2026-12-15 | `period_2026_11/check_overdue.py` | INV-000003 (1 392,12 kr, en dag förfallen) fick en påminnelse. INV-000001 hade redan CASE-000030 och fick inget nytt. Efterkontroll 30 av 30 |
| 2026-12-16 | `period_2026_11/bank_payments.py` | Fyra bankhändelser: novembers fakturor 34 073,61 och 36 261,66 kr (bankdag 2026-12-09), oktobers rester 15 362,24 kr (2026-12-10) och 1 392,12 kr (2026-12-16). Efterkontroll 36 av 36 |
| 2026-12-17 | Varvet, torrkörning | Inget att göra. Bankskriptet hade redan stängt påminnelserna |
| 2027-01-01 | `paket_b_steg9/adopt_avk_december.py --rate 0.002` | AVK-SIM-2026-03 antagen, kontrollsumma `27f70a72…1de8` |
| 2027-01-04 | Varvet, torrkörning | Månadsstängningen `2026-12 redo`, och ett ärende `flow_exception/month_close_ready` förutsett |
| 2027-01-04 | `paket_b_steg3/close_month.py --month 2026-12-01` | Alla 17 kontroller godkända. Premier ur paket A 87 089,63 kr = novembers 70 335,27 kr + oktobers rester 16 754,36 kr |
| 2027-01-04 | `paket_b_steg9/verify.py --replaced …` | Sju av sju kontroller godkända. Den åttonde är facit för utbetalningen och visar bara väntade belopp |
| 2027-01-04–05 | Bankfil, godkännande och kvitton genom tjänstelagret | Se nedan |

## Den första utbetalningen

| Mått | Utfall | Facit (steg 9:s rapport) |
|---|---|---|
| Betalningsdag och utförandedag | 2027-01-04 och 2027-01-04, inte försenad | Betalningsdag 2027-01-04 |
| Anspråk och uppdrag | 5 anspråk i 4 uppdrag, inga blockerade | 5 rätter, 4 personer |
| Brutto | 21 664,63 kr | 21 664,63 kr |
| Skatt | 6 418 kr | 6 418 kr |
| Netto | 15 246,63 kr | 15 246,63 kr |
| Kvitton | 4 utförda, 0 återkomna, inga ärenden | – |
| Efter kvittona | Pensionsskulden 0,00 kr och skatteskulden 6 418,00 kr per januari, alla anspråk `paid` | Skulden noll och skatteskulden 6 418 kr |

Bankfilens kontrollsumma `b89d8ec2…411a` blev densamma i båda körningarna.

## Iakttagelser

1. **Kedjan håller.** Ingen punkt stoppade, och alla efterkontroller och belopp stämde med facit på öret.
2. **Stängning på betalningsdagen ger betalning i tid.** Stängdes december och godkändes filen den 2027-01-04
   blev utförandedagen samma dag. Det förutsätter att stängning, fil och godkännande görs samma dag. Görs
   stängningen redan 2027-01-01 (en helgdag) kan filen förberedas i förväg; det prövades inte här.
3. **Varvet och skripten är överens.** Torrkörningarna förutsåg samma påminnelse som bevakningsskriptet. Efter
   bankdelen hade varvet inget att göra, och 2027-01-04 förberedde det stängningen.
4. **Stängningens granskningssumma** skilde sig mellan körningarna (`7120b3b8…` och `b56536c6…`), eftersom
   underlaget innehåller id:n som skapas vid körningen. Summan binder granskningen inom en körning, som avsett.
   Bankfilens summa är densamma.
5. **Kopian har schemat efter alla migrationer.** Återställningen skapar tabellerna med dagens modeller, så kopian
   har redan ärendetypen `flow_exception`, som inte är införd i Lakebase. Det påverkar bara varvets torrkörningar,
   som i Lakebase räknar sådana ärenden utan att skapa dem.

## Köra igen

```
python -X utf8 scripts/simulation/januari_repetition/rehearse.py --backup <huvudkatalog>/backups/<senaste>
```

`--keep` behåller schemat i `svc_test` för granskning, och det tas då bort för hand. Loggarna hamnar i
`logs/simulation/januari-repetition/<schema>/`, med `repetition.json` som sammanfattning.
