# Beslutsförslag: standardflödet etapp 2, utbetalningskedjan på schema

> **Status:** Utkast 2026-12-11 och ännu inte beslutat. Enligt B-064 punkt 9 ska etapp 2 få sitt designstopp
> *efter* den första skarpa utbetalningen. Utkastet skrivs nu för att januariutbetalningen ska kunna observeras
> mot frågorna i §6. Valen SF11–SF17 beslutas när §7 är ifylld, tidigast när bankens kvitton för betalningsdagen
> 2027-01-04 är inlästa. Ingen kod är skriven och ingenting är kört mot Lakebase.
> **Datum:** 2026-12-11, på `main` `b996690` (B-064 etapp 1 mergad).
> **Uppdrag:** Karl godkände 2026-12-11 att utkastet skrivs medan Lakebase väntar på etapp 1:s spärrdatum.
> **Underlag:** [B-064:s beslutsförslag](STANDARDFLODEN_BESLUTSFORSLAG.md) (särskilt §2.1, §4.3 och SF9),
> [tjänstelager §9.19–9.20 och §9.23](../../02_system/tjänstelager.md),
> [P1-PENSION-001](PENSIONSAVRAKNING_DESIGNSTOPP.md) §8–9 och §12, `src/services/operations/payout_orders.py`,
> `src/services/operations/death_reports.py`, `src/services/standard_flow.py` och
> `src/simulation/counterparties.py`.
> **Bygger på:** B-054, B-055, B-056, B-057 och B-064.

---

## 1. Kort

Etapp 1 kör paket A:s kedja och förbereder månadsstängningen. Utbetalningskedjan startas fortfarande helt av
handläggaren på `/pensioner`: bankfilen, godkännandet, bankens kvitton och folkbokföringens avisering. Koden
nekar systemaktören alla fyra stegen (B-054 X12, B-055 Y11).

Förslaget är att låta varvet sköta tre av de fyra stegen:

- läsa in folkbokföringens aviseringar som misstänkta dödsfall;
- läsa in bankens kvitton;
- skapa bankfilen och lägga den i ett ärende för godkännande.

**Godkännandet av bankfilen förblir mänskligt.** Det är den externa handlingen (X7, B-064 punkt 9). Varje
månad återstår två mänskliga klick: stängningen och godkännandet. Etapp 2 kräver ingen migration.

## 2. Läget i dag

### 2.1 Utbetalningskedjan

| Steg | Operation | Systemaktör i dag | Vad som sker vid stopp |
|---|---|---|---|
| Folkbokföringens avisering | `import_death_notices` | Nekas (Y11) | Besked registreras som misstänkt med kanalen `system` och öppnar ärendet `death_report`. Okända personnummer redovisas, och samma besked-id med annat innehåll ger konflikt för hela filen |
| Bankfil för betalningsdagen | `create_payout_orders` | Nekas (X12) | Blockerade personer får ärenden (`tax_status`, `payout_hindrance`), och skulden står kvar. En ej godkänd fil ersätts när underlaget ändrats, och samma underlag ger samma fil |
| Godkänna bankfilen | `approve_payout_order` (`external`) | Nekas | Ändrat underlag eller ändrad utförandedag ger konflikt |
| Bankens kvitton | `import_payout_receipts` | Nekas (X12) | Avvisat och återkommet ger ärende om nytt konto. Otillåten övergång ger konflikt för hela filen. Utfört bokas som `payout_settlement` i första öppna månaden |

Alla fyra är `HUMAN_ONLY` i registret, och agenterna nekas i operationerna. Läsningarna (`list_payout_orders`,
`get_death_settlement`) tillåter redan systemaktören.

### 2.2 Kalendern

- **Månadsrätterna skapas i stängningen.** Rätten för månad M bokas när M stängs. Stängningen kan göras
  tidigast första bankdagen efter M, och det är samma dag som rättens betalningsdag (`pension_claims.payment_day`).
- **Utförandedagen** är den senare av betalningsdagen och närmaste bankdag från i dag. En senare dag
  redovisas som försening (dröjsmålsränta är ett senare steg).
- **Första utbetalningen:** decembers rätter för fem planer, sammanlagt M 21 664,63 kr. De fyra
  pensionärerna har skattestatus för 2027 och verifierade konton sedan 2026-12-06. Betalningsdagen är
  2027-01-04. Decembers stängning görs tidigast 2027-01-01 (steg 9 punkt 8), och filen skapas därefter.
- **Andra utbetalningen:** januaris rätter med betalningsdagen 2027-02-01, som också är första dagen januari
  kan stängas.

### 2.3 Iakttagelser

1. **Bankfilen och kvittona är interna steg.** Bankfilen är ett förslag tills den godkänts, och kvittona
   registrerar vad banken redan gjort. Det är godkännandet som är den externa handlingen.
2. **Aviseringen är inget dödsfallsbeslut.** `import_death_notices` registrerar bara misstänkta besked.
   Verifieringen och avräkningen förblir mänskliga (`verify_death_report`, PR-ITP1-031). Ett misstänkt
   besked blockerar personens uppdrag (`death_suspected`). Ju tidigare aviseringen läses in, desto
   mindre är risken att betala till en avliden.
3. **Tidpunkten är snäv.** Varvet går 07.05, och stängningen görs av en människa samma dag. Varvet skapar
   därför filen först nästa morgon, och betalningen blir en bankdag sen, om inte handläggaren skapar filen
   direkt efter stängningen. Etapp 1 har samma mönster för månadsstängningens ärende.
4. **Mönstren finns i etapp 1.** Inkorg, stoppärenden med kontrollsumma (`month_close_ready`), lås,
   torrkörning och statusrad kan återanvändas. De nya skälkoderna ryms i `flow_exception`, så ingen migration
   behövs.
5. **Paket C har ett facit.** Pensionsprovet (`premium_calendar.py start partial --pension`) kör decemberpension,
   avisering och dödsfall med låst facit på en SQLite-bild och kan pröva varvet utan Lakebase.

## 3. Principen

Samma som i etapp 1 (B-064 §3): ett standardfall är deterministiskt, idempotent, internt och inför inget nytt
bindande läge. Allt annat blir ett ärende. Två saker gäller särskilt här:

- **Pengar lämnar bolaget bara efter ett mänskligt godkännande** av en fil med känd kontrollsumma.
- **Ett dödsfall avgörs alltid av en människa.** Varvet får registrera misstanken men aldrig verifiera den.

## 4. Förslaget steg för steg

### 4.1 Nya steg i varvet

Stegen läggs efter etapp 1:s åtta, i den här ordningen. Aviseringen kommer först, så att ett misstänkt
dödsfall blockerar filen i samma varv. Kvittona kommer före filen, så att en retur hinner blockera nästa
försök.

| # | Steg | Automatiskt | Stoppregel | Undantaget blir |
|---|---|---|---|---|
| 9 | Läsa in folkbokföringens aviseringar ur inkorgen | Ja | Fel kontrollsumma, samma besked-id med annat innehåll | `flow_exception` med `intake_error`, och filen flyttas till `avvisade/`. Varje besked blir som i dag ett misstänkt `death_report` som handläggaren verifierar |
| 10 | Läsa in bankens kvitton ur inkorgen | Ja | Fel kontrollsumma, dubbla kvitto-id, framtida bankdag, otillåten övergång, okänt uppdrag | `intake_error` som ovan. Avvisat och återkommet ger som i dag `payout_hindrance` |
| 11 | Skapa bankfilen för varje betalningsdag med betalbara anspråk utan godkänd fil | Ja | Inga betalbara anspråk; filen redan godkänd | Blockerade personer får som i dag `tax_status` eller `payout_hindrance`. Filen läggs i ett ärende (§4.2) |

### 4.2 Ärendet för godkännandet

Ett `flow_exception` med skälkoden `payout_file_ready` per betalningsdag, tilldelat operatören, med
`source_reference` `utbetalning:<betalningsdag>`. Ärendet innehåller:

- filens kontrollsumma, utförandedag och eventuell försening;
- antal uppdrag, bruttot, skatten och nettot;
- jämförelsen med förra månadens fil: tillkomna, avslutade och ändrade belopp per person (utan personnummer
  i ärendetexten);
- blockerade personer med skäl och ärendenummer.

Ändras underlaget skapar operationen en ny fil, och varvet uppdaterar ärendet med den nya kontrollsumman i
stället för att skapa ett nytt. Det är samma regel som för månadsstängningens ärende. Godkännandet görs på
`/pensioner` och binder kontrollsumman som i dag. Nästa varv stänger ärendet som `no_action` när filen är
godkänd. Skälkoden `payout_file_late` används när utförandedagen är senare än betalningsdagen.

### 4.3 Befogenheten

- `create_payout_orders`, `import_payout_receipts` och `import_death_notices` tillåter systemaktören bara när
  aktörens id börjar med `standard_flow:`. Alla andra systemaktörer nekas som i dag.
- `approve_payout_order` nekar alla som inte är människor, som i dag.
- Registret är oförändrat (`HUMAN_ONLY`), och agenterna får inget nytt.
- Aktörerna blir `standard_flow:death_notices`, `standard_flow:payout_receipts` och
  `standard_flow:payout_orders`, med `run_id` och policyhash som i etapp 1.

### 4.4 Inkorgen och motparterna

- **Inkorgen:** `inkorg/utbetalningskvitton/` och `inkorg/aviseringar/`, med samma `behandlade/` och
  `avvisade/` som i etapp 1.
- **Banken:** motpartskalendern läser godkända filer utan kvitto (bara läsning, PA8) och levererar
  kvittofilen på utförandedagen. Alla uppdrag blir utförda om inte kalendern anger ett scenario, till exempel
  en retur för en namngiven person.
- **Folkbokföringen:** aviserar bara dödsfall som står som scenario i kalendern. Utan scenario levereras
  ingen fil. Facit hålls utanför inkorgen.

### 4.5 Policy, spärr och Lakebase

- Tre nya steg i `standard_flow_policy.yaml`, var och en med egen av/på-knapp. Ingen ny gräns, eftersom
  godkännandet är mänskligt och operationerna redan stoppar det som är fel.
- `drift/PAUS`, låset, torrkörningen och backupen före skrivning gäller som i etapp 1.
- B-064:s stående OK (SF7) utvidgas till de tre stegen inom policyn.
- Ingen migration: skälkoderna ryms i `flow_exception`, och utbetalningens tabeller finns i Lakebase sedan
  2026-11-29.

## 5. Valen

Varje val kan godkännas för sig. Rekommendationen står först.

### SF11. När valen beslutas

1. **Som B-064 punkt 9: efter januariutbetalningen, med §7 ifylld.** *Rekommenderas.* Januari görs för hand
   på `/pensioner`. Februari blir första månaden med varvet i torrkörning (SF17), oavsett om beslutet fattas
   nu eller i januari, så att vänta kostar ingen månad.
2. Nu, som ett tillägg till B-064 punkt 9. Bygget kan då göras i december, men utan erfarenheten från en
   skarp utbetalning.

### SF12. Omfattning

1. **Avisering, kvitton och bankfil (§4.1 steg 9–11).** *Rekommenderas.*
2. Kvitton och bankfil. Aviseringen läses in av handläggaren som i dag.
3. Bara kvitton.

### SF13. Bankfilens tidpunkt

1. **Varvet skapar filen varje morgon när det finns betalbara anspråk utan godkänd fil. Om handläggaren
   stänger månaden på betalningsdagen skapar hen filen direkt på `/pensioner`, i samma arbetsmoment. Varvet
   tar annars över nästa morgon.** *Rekommenderas.* Detta kräver inget nytt schema, och samma underlag ger
   samma fil.
2. Ett andra varv på eftermiddagen, bara för utbetalningsstegen. Detta kräver en ändring i Windows-uppgiften.

### SF14. Ärendet för godkännandet

1. **`flow_exception` med `payout_file_ready` eller `payout_file_late`, kontrollsumma, summor, jämförelse
   med förra filen och blockerade personer (§4.2).** *Rekommenderas.*
2. Inget ärende. Filen syns bara på `/pensioner` och i statusraden.

### SF15. Befogenheten

1. **Bara aktörer med `standard_flow:` får köra de tre skrivande operationerna, och godkännandet förblir
   mänskligt (§4.3).** *Rekommenderas.* Detta ändrar B-054 X12 och B-055 Y11 för just dessa aktörer.
2. Alla systemaktörer tillåts i de tre operationerna.

### SF16. Motparterna

1. **Banken svarar på godkända filer på utförandedagen, och folkbokföringen aviserar bara kalenderns
   scenarier (§4.4).** *Rekommenderas.*
2. Kvitton och aviseringar läses fortfarande in av handläggaren från simulatorn. Varvet tar bara det som
   ligger i inkorgen.

### SF17. Införande

1. **Bygg och pröva med paket C:s pensionsprov som facit i demo och `svc_test`, och torrkör sedan februaris
   cykel i Lakebase. Handläggaren skapar februarifilen för hand, och torrkörningens kontrollsumma ska
   vara densamma. Stegen slås sedan på ett och ett efter Karls OK, tidigast från mars (betalningsdagen
   2027-03-01).** *Rekommenderas.*
2. Slå på stegen direkt i februari efter verifieringen i `svc_test`.

## 6. Vad januariutbetalningen ska visa

Den här listan ska bockas av när utbetalningen görs för hand i januari. Svaren förs in i §7. Generalrepetitionen
2026-12-11 på en kopia i `svc_test` gav facit för punkt 1–4: fyra uppdrag och fem rader, brutto 21 664,63 kr, skatt
6 418 kr, inga blockerade, i tid när stängning och godkännande görs 2027-01-04, och skulden noll efter kvittona
([rapporten](../../scripts/simulation/januari_repetition/RAPPORT.md)).

1. Hur många dagar efter betalningsdagen 2027-01-04 decembers stängning, filen, godkännandet och kvittona
   kom, och om förseningen syntes i filen.
2. Om filen fick fyra uppdrag med fem rader (ett uppdrag per person, och Sjöberg har två delar) med det
   väntade bruttot på 21 664,63 kr, och om skatten blev den väntade.
3. Om något blockerades och vilka ärenden som skapades.
4. Om kvittona bokades som `payout_settlement` i första öppna månaden, och om skulden gick till noll för
   de betalda rätterna.
5. Vilka handgrepp på `/pensioner` som var rutin och vilka som krävde bedömning, alltså vad ärendet i §4.2
   behöver visa.
6. Om något i kedjan borde stoppa automatiken som inte redan stoppar den.

## 7. Iakttagelser från januariutbetalningen

*Fylls i efter att kvittona för 2027-01-04 är inlästa.*

## 8. Konsekvenser om rekommendationerna väljs

- **Beslut som ändras:** B-054 X12 och B-055 Y11 för aktörer med `standard_flow:`, B-064 punkt 1 (omfattning)
  och punkt 7 (stående OK) med de tre stegen. B-064 punkt 9 är därmed fullföljd.
- **Kod:** tre nya steg i `src/services/standard_flow.py`, policyn, aktörskontrollen i
  `operations/payout_orders.py` och `operations/death_reports.py`, skälkoderna i
  `operations/standard_flow.py`, inkorgens två nya mappar och motpartskalendern.
- **Dokument:** tjänstelager §9.19, §9.20 och §9.23, `arendedialog_och_automation.md`, handläggar-UI
  (`/pensioner`), skriptkatalogen, P1-PENSION-001, AGENTS.md §4.5 och ATT_GORA.
- **Lakebase:** ingen migration. De nya stegen slås på efter Karls OK per steg.
- **Det som aldrig sker utan människa:** godkännandet av bankfilen, verifieringen av ett dödsfall, nytt
  konto och skattestatus, dödsboets företrädare och allt som stoppat i ett ärende.

## 9. Utkast till beslutspost

Läggs fram först när valen är gjorda. Numret sätts vid loggningen.

> ### B-0xx | 2027-01-xx | Standardflödet etapp 2: avisering, kvitton och bankfil på schema
>
> **Beslut:** Operatören godkände valen SF11–SF17 i
> [beslutsförslaget](projekt/01_ärendehantering/STANDARDFLODEN_ETAPP2_BESLUTSFORSLAG.md) efter januariutbetalningen.
>
> 1. Varvet läser in folkbokföringens aviseringar och bankens kvitton ur inkorgen och skapar bankfilen för varje
>    betalningsdag med betalbara anspråk (SF12, SF13).
> 2. Filen läggs i ett ärende `payout_file_ready` med kontrollsumma, summor och jämförelse. Godkännandet
>    förblir mänskligt (SF14).
> 3. Bara aktörer med `standard_flow:` får köra de tre operationerna. Registret och agentbefogenheterna är
>    oförändrade (SF15).
> 4. Motparterna levererar till inkorgen enligt kalendern (SF16).
> 5. Februari torrkörs, och stegen slås på ett och ett tidigast från mars efter Karls OK (SF17).
>
> **Ändrar:** B-054 X12, B-055 Y11 och B-064 punkt 1 och 7. **Fullföljer:** B-064 punkt 9.
