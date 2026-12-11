# Beslutsförslag: standardflöden på schema, med människa och agent bara för undantag

> **Status:** Valen SF1–SF10 godkända av Karl i chatten 2026-12-11 enligt rekommendationerna (”Godkänn alla”).
> Loggat som **B-064** efter Karls OK samma dag (”Logga och bygg”). Etapp 1 är byggd och mergad 2026-12-11 (`main` `b996690`) och prövad i SQLite och isolerad Postgres ([tjänstelager §9.23](../../02_system/tjänstelager.md)); ingenting är kört mot Lakebase.
> **Etapp 2 (SF9):** [utkastet till beslutsförslag](STANDARDFLODEN_ETAPP2_BESLUTSFORSLAG.md) är skrivet 2026-12-11, och valen beslutas efter januariutbetalningen.
> **Datum:** 2026-12-11, på `main` `98f284f` (H9-policyn `case-work-v3` med `review_required: false` påslagen).
> **Uppdrag:** Karl påpekade 2026-12-11 att standardfall, till exempel månadens premier, inte ska kräva en agent
> eller ett handgrepp. Bara manuella undantag ska kräva människa eller agent.
> **Underlag:** [tjänstelagret §4–7 och §9.9–9.21](../../02_system/tjänstelager.md),
> [operationsförteckningen](../../02_system/tjänstelager_operationer.md),
> [ärendedialog och automation](../../02_system/arendedialog_och_automation.md),
> [handläggar-UI](../../02_system/handläggar-ui.md), [paket C:s månadssimulator](../../02_system/manadssimulator_designstopp.md),
> [P1-PREMIE-001](PREMIEFLODE_DESIGNSTOPP.md) §4–8 och §13, [P1-PENSION-001](PENSIONSAVRAKNING_DESIGNSTOPP.md),
> `src/services/access_register.yaml`, `src/services/operations/` och `scripts/simulation/period_2026_11/`.
> **Bygger på:** B-017, B-028, B-043, B-046, B-047, B-050, B-054 och B-063.

---

## 1. Kort

Alla steg i premiekedjan, månadsstängningen och utbetalningskedjan är redan deterministisk tjänstelagerkod
utan modell. Det som saknas är en betrodd körning som startar dem. I dag startas nästan varje steg av Karl,
antingen på `/premier` och `/pensioner` eller med periodskript i `scripts/simulation/`. Det enda som går på
schema är ärendearbetaren.

Förslaget är en **standardflödeskörning**: ett nytt betrott skript som körs i samma Windows-uppgift som
ärendearbetaren, före den, varje vardag. Den tar emot arbetsgivarnas och bankens filer, godkänner en
löneunderlagsfil som klarar fasta kontroller, fakturerar, bevakar förfall, läser in betalningar och stänger
påminnelser som blivit betalda. Allt den inte kan avgöra blir ett ärende. Månadsstängningen, AVK,
utbetalningens bankfil och alla externa handlingar förblir mänskliga. Inga agentbefogenheter ändras.

## 2. Läget i dag

### 2.1 Stegen, hur de startas och vad koden tillåter

*Register* är agentnivån i `access_register.yaml`. Den styr bara agenter. Systemaktören behandlas som
handläggare i åtkomstkontrollen (tjänstelagret §5), så det som avgör om ett steg kan köras på schema är om
operationen själv nekar systemaktören (kolumnen *Systemaktör*).

**Premie- och betalningskedjan (paket A, B-046)**

| Steg | Operation | Modell | Register | Systemaktör | Startas i dag | Idempotens och bindning |
|---|---|---|---|---|---|---|
| Ta emot löneunderlagsfil | `import_salary_file` | Nej | `HUMAN_ONLY` | Tillåten | Handläggaren laddar upp på `/premier/filer`, eller periodskriptet genererar filen med simulatorn och läser in den | Kontrollsumma över innehållet; samma fil ger `already_received`, samma referens med annat innehåll ger konflikt |
| Granska och godkänna filen | `get_salary_file`, `approve_salary_file` | Nej | `HUMAN_ONLY` | Tillåten i koden; B-046 punkt 2 kräver handläggare | Handläggaren på `/premier/fil`, eller skriptet med Karls OK | `expected_digest` binder granskningen; ändrat bestånd ger konflikt; en avgjord fil ändras inte |
| Premieunderlag | `create_premium_from_salary_report` | Nej | `HUMAN_ONLY` | Tillåten | Inuti godkännandet, samma transaktion | En premie per person, arbetsgivare och månad; samma version ger `unchanged` |
| Avvikelseärenden ur filen | (inuti godkännandet) | Nej | – | Systemväg `salary_file_intake` | Inuti godkännandet | Samma transaktion som godkännandet |
| Fakturera | `create_invoice` | Nej | `HUMAN_ONLY` | Tillåten | Handläggaren på `/premier/fakturera`, eller skriptet | Fakturerar bara öppna premierader; en ny körning utan nya rader skapar ingen faktura. Ingen faktura skickas |
| Förfallobevakning | `check_overdue_invoices` | Nej | `HUMAN_ONLY` | Tillåten | Handläggaren på `/premier/bevakning`, eller `check_overdue.py` | Ett ärende per faktura; samma dag igen ger ingen ny effekt. Eskalering efter 30 dagar |
| Läsa in bankfil och matcha | `import_bank_file` | Nej | `HUMAN_ONLY` | Tillåten | Handläggaren på `/premier/bankfil`, eller `bank_payments.py` | Per källsystem och händelse-ID; samma händelse igen ger samma kvitto |
| Fördela från avstämningskontot | `allocate_unmatched_payment` | Nej | `HUMAN_ONLY` | Tillåten | Handläggaren på `/premier/fordela` | `request_key` |
| Stänga påminnelse efter betalning | `close_case` | Nej | – | – | Skriptet eller handläggaren, för hand | – |

**Månadsstängningen (paket B steg 3 och 5, B-050, B-053)**

| Steg | Operation | Modell | Register | Systemaktör | Startas i dag | Idempotens och bindning |
|---|---|---|---|---|---|---|
| Anta AVK för månaden | `adopt_valuation_basis` (A4) | Nej | `HUMAN_ONLY` | – | Aktuarien/Karl, med skript i `paket_b_steg9/` | Antagande med giltighetsdag och beslutsreferens |
| Granska stängningen | `prepare_month_close` | Nej | `HUMAN_ONLY` | Läsning, tillåten | Skript i `paket_b_steg3/` och `paket_b_steg9/` | `review_checksum` över sammanställningen och raderna |
| Boka stängningen | `close_policy_month` | Nej | `HUMAN_ONLY` | **Nekas i koden** (S7) | Skriptet med Karls OK | Granskningssumman och transaktionslås; samma innehåll ger ingen ny effekt |

**Utbetalningskedjan (paket B steg 6–7, B-054, B-055)**

| Steg | Operation | Modell | Register | Systemaktör | Startas i dag |
|---|---|---|---|---|---|
| Bankfil för betalningsdagen | `create_payout_orders` | Nej | `HUMAN_ONLY` | **Nekas i koden** (X12) | `/pensioner` eller skript; första skarpa tidigast efter decembers stängning |
| Godkänna bankfilen (extern handling) | `approve_payout_order` | Nej | `HUMAN_ONLY` | **Nekas** | `/pensioner` |
| Bankens kvitton | `import_payout_receipts` | Nej | `HUMAN_ONLY` | **Nekas i koden** | `/pensioner` |
| Folkbokföringens avisering | `import_death_notices` | Nej | `HUMAN_ONLY` | **Nekas i koden** | `/pensioner` |

**Ärendena:** ärendearbetaren (`scripts/agents/run_case_worker.py`) är det enda steget med modell. Den väljer
arbetsgivarens `salary_report`-ärenden enligt `case-work-v3` och avslutar sedan 2026-12-11 de som klarar
B-063 H9 utan godkännande.

### 2.2 Vad som är schemalagt

Bara Windows-uppgiften `Artificiellalecta-arendearbetare`. Den kör `run_case_worker.py --db lakebase --once`
vardagar 07.05 från huvudutcheckningen, med `.venv\Scripts\python.exe -X utf8`, bara när Karl är inloggad,
med tidsgränsen en timme, och en missad start körs vid nästa inloggning. Utdata går till
`logs/case_worker.log`.

### 2.3 Iakttagelser

1. **Ingen modell behövs för standardfallen.** Varje steg ovan är betrodd kod med kontrollsummor. Det enda
   som skiljer standardfall från undantag i dag är att en människa tittar.
2. **Paket A var tänkt som systemsteg.** Designstoppet §6 anger `create_invoice`, `import_bank_file` och
   `check_overdue_invoices` som ”även systemsteg”. §4.5 säger att bevakningen körs dagligen som systemsteg,
   och §13 lämnade öppet om det ska ske i ärendearbetarens varv eller i ett eget steg i samma schemauppgift.
   Koden tillåter redan systemaktören i alla paket A:s operationer.
3. **Filgodkännandet är en beslutsregel, inte ett kodskydd.** `approve_salary_file` nekar inte systemaktören.
   Kravet att en handläggare godkänner varje fil kommer från B-046 punkt 2. Att automatisera det ändrar den
   punkten.
4. **Paket B nekar systemaktören med flit.** Stängningen, bankfilen, kvittona och aviseringen nekar
   systemaktören i koden (PB12, S7, X12, Y-valen). Att automatisera dem kräver kodändring och nya beslut.
5. **Det finns ingen mottagningsväg.** Filer kommer i dag bara genom att handläggaren laddar upp dem eller
   att ett periodskript anropar motpartssimulatorn. En schemalagd körning behöver en plats där filer landar.
6. **Periodskripten är körloggar.** `period_2026_10/` och `period_2026_11/` har spärrdatum, väntade belopp och
   scenarion inbyggda per period. De är inte drift och ska inte schemaläggas.
7. **Mönstret finns redan lokalt.** Paket C:s kalenderdrivare (`src/simulation/premium_calendar.py`) kör
   kedjan som `system:premium_simulation`, stannar vid filgranskning och stängning och avstämmer mot
   domänkvitton efter avbrott. Den kör bara mot isolerade SQLite-kopior och har ett låst öresfacit som kan
   återanvändas för att pröva standardflödet.
8. **Lakebase-regeln.** I dag kräver varje skrivande körning mot Lakebase backup och Karls OK per punkt
   (AGENTS.md §4.5). Ett schema kan inte vänta på ett OK per varv. Beslutet behöver därför ge ett stående OK
   för uppräknade operationer inom en granskad policy, och ersätta per-punkt-OK:t med automatiska skydd.

## 3. Principen

**Ett standardfall** är ett steg där betrodd kod kan avgöra utfallet helt utan bedömning:

- underlaget klarar alla deterministiska kontroller och är bundet med kontrollsumma;
- steget är idempotent, så att ett nytt varv efter ett avbrott aldrig ger dubbel effekt;
- steget är internt, utan extern handling (MASTER_CONTEXT §3.5);
- steget inför inget nytt läge som binder bolaget, som en stängd månad, en antagen AVK eller en plan.

**Ett undantag** är allt annat. Det blir ett ärende i handläggarens arbetslista och väntar där. Därifrån kan
handläggaren eller handläggaragenten ta det, under samma regler som i dag.

Fyra saker ändras inte:

- **Agenterna får inget nytt.** Standardflödet körs av systemaktören i betrodd kod. Registret, B-028:s golv
  och agentrollernas databasrättigheter är oförändrade.
- **Människan kan alltid ta över.** Alla knappar på `/premier` och `/pensioner` finns kvar (B-017, §3.7).
  Det handläggaren gör först körs inte av schemat, eftersom stegen är idempotenta.
- **Externa handlingar är mänskliga.** Godkännandet av utbetalningens bankfil förblir handläggarens.
- **Projekt 5 rörs inte.** Kapitalförvaltningens körningar (`run_capital_watch.py` med flera) ingår inte.

## 4. Förslaget steg för steg

### 4.1 Vad som går automatiskt och när

Ett *varv* är en körning av standardflödet. Det körs vardagar 07.05, före ärendearbetaren, så att ärenden
som varvet skapar kan väljas samma morgon. Stegen körs i ordningen nedan.

| # | Steg | Automatiskt | Stoppregel | Undantaget blir |
|---|---|---|---|---|
| 1 | Ta emot löneunderlagsfiler ur inkorgen | Ja | Fel kontrollsumma, ogiltig period eller mottagningsdag, samma referens med annat innehåll | Ärende med skälkod `intake_error`; filen flyttas till `avvisade/` |
| 2 | Godkänna en fil utan avvikelser | Ja, inom gränserna i §4.2 | Något kriterium i §4.2 håller inte, eller granskningen har ändrats | Filen väntar på `/premier`; ärende med skälkod `file_review` och filens avvikande kriterier |
| 3 | Premieunderlag och avvikelseärenden | Ja, inuti godkännandet | Som i dag | Som i dag: `salary_report` eller `salary_file_deviation` |
| 4 | Fakturera godkända filers premieperiod | Ja, samma varv som godkännandet, oavsett om filen godkändes av handläggaren eller av varvet | Fakturan redovisar rader i `skipped` | Ärende `salary_file_deviation` med skälkod `invoice_skipped` per rad |
| 5 | Förfallobevakning | Ja, varje varv | Som i dag | Som i dag: `payment_overdue`, eskalerat efter 30 dagar |
| 6 | Läsa in bankfiler ur inkorgen och matcha | Ja | Fel kontrollsumma, dubbla händelse-ID, framtida bankdag, samma händelse med annat innehåll | Ärende med skälkod `intake_error`; filen flyttas till `avvisade/`. Omatchat blir som i dag `payment_unmatched` |
| 7 | Stänga påminnelser som blivit betalda | Ja | Fakturan har öppet belopp | – (`payment_overdue` stängs som `no_action` när öppet belopp är noll) |
| 8 | Förbereda månadsstängningen | Ja, från första bankdagen efter månaden, när föregående månad är stängd | Granskningen visar hinder, saknad AVK eller kontroll som inte går ihop | Ärende till operatören med granskningssumman eller hindren (§4.3) |

Fördelning från avstämningskontot (`allocate_unmatched_payment`) förblir mänsklig: den kräver att någon
verifierar betalaren.

### 4.2 Stoppregeln för filgodkännandet

Varvet läser filen med `get_salary_file`, som validerar om mot dagens bestånd och ger en aktuell
granskningssumma. Filen godkänns med den summan bara när allt detta håller:

- inga avvikande rader, inga saknade rader och inga rader där premien inte kan skapas;
- bara nya rapporter (`kind: new`); en fil med rättelser går till handläggaren;
- varje person har en registrerad tidigare månad, och lönen avviker högst ±20 % från den, samma gräns som
  B-063 H9 för nya rapporter;
- filens lönesumma avviker högst ±20 % från arbetsgivarens förra godkända fil, och antalet rader är lika
  med antalet premiebetalande personer hos arbetsgivaren;
- ingen fil från samma arbetsgivare och period väntar redan, och inget öppet ärende finns för arbetsgivaren
  och perioden.

`approve_salary_file` prövar granskningssumman igen i samma transaktion. Har något ändrats mellan läsning
och godkännande blir det konflikt utan effekt, och nästa varv prövar filen på nytt.

**Stickprov:** den första automatiskt godkända filen och därefter var tionde blir ett ärende med skälkod
`sample`, som handläggaren stänger som `no_action` när filen är granskad i efterhand. Samma princip som H9.

### 4.3 Det som förblir mänskligt, och varför

| Steg | Varför |
|---|---|
| Månadsstängningen (`close_policy_month`) | Den låser månadens kapital och garanti för hela kollektivet i journalen, som är bolagets enda källa för C och G (B-047). En stängd månad kan bara ändras genom en rättelse. Koden nekar systemaktören (S7). Varvet förbereder och lägger granskningssumman i ett ärende, så att stängningen blir ett enda granskat klick |
| AVK för månaden | Ett aktuariellt antagande (A4). Saknad AVK blockerar stängningen, vilket varvet redovisar i ärendet |
| Godkännandet av utbetalningens bankfil | Extern handling (§3.5, X7) |
| Bankfil och kvitton för utbetalning, avisering om dödsfall | Koden nekar systemaktören. Ingen utbetalning är gjord skarpt ännu; första tidigast efter decembers stängning. Föreslås som etapp 2 (SF9) |
| Uttagsplaner, delning, skattestatus, konton, dödsfallsverifiering, bolagskapital | Beslut om en enskild person eller om bolagets kapital |
| Fördelning från avstämningskontot | Kräver verifierad betalare |
| Löneunderlag utanför filen och rättelser | Ärendeflödet enligt B-043 och B-063 H9 som i dag |

### 4.4 Hur undantagen blir ärenden

- **Befintliga typer där de passar:** `salary_report`, `salary_file_deviation`, `payment_overdue` och
  `payment_unmatched` skapas som i dag av samma systemvägar. Ärendearbetaren väljer `salary_report` som förut.
- **Nya skälkoder i befintliga typer:** `file_review`, `invoice_skipped` och `sample` under
  `salary_file_deviation`, med arbetsgivare och period. Skälkoden står i ärendets uppgifter och kräver ingen
  schemaändring.
- **En ny ärendetyp för det som saknar person och arbetsgivare:** `flow_exception`, för en fil som inte gick
  att läsa (avsändaren kan vara okänd) och för månadsstängningens ärende. `cases` har en kontroll på tillåtna
  typer, så typen kräver en migration i Lakebase med backup och Karls OK (SF8).
- **Inga tysta omförsök:** ett objekt som har ett öppet stoppärende prövas inte igen av varvet förrän
  ärendet är stängt. Samma regel som ärendearbetarens dagliga urval.
- **Ärendenas kanal** är `employer_file` för filernas ärenden och `system` för övriga, som i dag.

### 4.5 Aktör, händelselogg, idempotens och hashbindning

**Aktör.** Varje steg anropar tjänstelagret med `Actor.system("standard_flow:<steg>")`, till exempel
`standard_flow:salary_file`, `standard_flow:invoice` och `standard_flow:overdue`. Varvet har ett eget
`run_id` (`SF-<datum>-<löpnummer>`). Motiveringen anger beslutet, policyns id och de första tecknen i dess
SHA-256. I `operation_events` står `actor_type = system`, aktörens id, `run_id` och motiveringen. Ett
automatiskt filgodkännande har `decided_by = standard_flow:salary_file` och en beslutsanteckning som säger
att det skett enligt policyn. Ingen mänsklig granskare uppfinns.

**Policy.** En versionsbunden fil `src/services/standard_flow_policy.yaml` anger vilka steg som är påslagna
och gränserna i §4.2. Varje varv binder policyns hash, och ett byte kräver commit och merge som
ärendepolicyn. En spärrfil `drift/PAUS` i huvudutcheckningen (utanför git) stoppar varvet direkt, utan merge,
så att Karl kan pausa allt med ett handgrepp.

**Idempotens.** Varvet bygger på operationernas egen idempotens och lägger till två regler:

- En fil flyttas från inkorgen till `behandlade/` först efter kvitto. Avbryts varvet emellan läses filen in
  igen nästa varv och ger `already_received`.
- Varvet tar ett transaktionsoberoende Postgres-lås för hela körningen (`pg_advisory_lock`). Ett andra varv
  eller ett manuellt körskript som tar samma lås stoppas, så att standardflödet och ett handgrepp aldrig
  skriver samtidigt.

**Hashbindning.** Filgodkännandet binder `review_digest`, som i dag. Månadsstängningens ärende bär
`review_checksum` ur `prepare_month_close`. Ändras underlaget före stängningen uppdaterar varvet ärendet med
den nya summan i stället för att skapa ett nytt, och `close_policy_month` prövar summan som i dag.

### 4.6 Hur ett fel stoppar kedjan

- **Affärsstopp** gäller bara objektet: filen, arbetsgivarens period eller fakturan. Stegen efter i samma
  kedja körs inte för det objektet, och ett ärende skapas. Andra arbetsgivare och fakturor fortsätter.
- **Tekniskt fel** (anslutning, schema, oväntat undantag) stoppar hela varvet utan fler skrivningar. Varvet
  skriver en statusrad utan personuppgifter och slutar med kod 1, som ärendearbetaren. Varje steg är en egen
  transaktion, så det som redan är gjort är helt gjort.
- **Ärendearbetaren körs ändå.** Den är oberoende och ska kunna arbeta med befintliga ärenden även när
  standardflödet stoppat.
- **Statusraden** i `logs/standard_flow.log` visar per varv: mottagna filer, automatiskt godkända, väntande på
  handläggare, fakturor, bankhändelser, nya ärenden per typ och om varvet stoppades.

### 4.7 Mottagningsvägen

En inkorg utanför repot, i huvudkatalogen: `inkorg/lonefiler/`, `inkorg/bankfiler/` med `behandlade/` och
`avvisade/`. Motpartssimulatorn levererar dit enligt en egen kalender i en separat körning, och skriver som
förut aldrig i databasen (PA8). Simulatorn kör före varvet i samma uppgift. Kalendern anger när varje
arbetsgivare lämnar sin fil och hur den betalar, med scenarier som i dag. Facit hålls utanför inkorgen.

## 5. Valen

Varje val kan godkännas för sig. Rekommendationen står först. *Karl godkände alternativ 1 i samtliga val
2026-12-11.*

### SF1. Omfattning i första etappen

1. **Paket A:s kedja och förberedd månadsstängning (§4.1 steg 1–8).** *Rekommenderas.* Täcker Karls exempel,
   månadens premier, och gör stängningen till ett granskat klick.
2. Bara bevakning, fakturering och bankfil (steg 4–7). Filerna godkänns fortfarande av handläggaren.
3. Som 1, och dessutom utbetalningskedjan nu (se SF9).

### SF2. Filgodkännandet

1. **Automatiskt när filen klarar alla kriterier i §4.2, med stickprov på den första och var tionde.**
   *Rekommenderas.* Ändrar B-046 punkt 2 för dessa filer.
2. Alltid handläggaren, som i dag. Resten av kedjan går automatiskt efter godkännandet.
3. Automatiskt för varje fil utan avvikande eller saknade rader, utan lönegränser.

### SF3. Mottagningsväg för filer

1. **Inkorg i huvudkatalogen och en motpartskalender som levererar dit (§4.7).** *Rekommenderas.* Håller
   motpart och bolag isär, och samma väg fungerar för riktiga filer.
2. Varvet anropar simulatorn direkt. Enklare, men bolagets körning skulle då själv skapa sina motparters filer.
3. Handläggaren laddar upp filerna på `/premier` som i dag; resten sker automatiskt.

### SF4. Körväg och schema

1. **Ett nytt skript `scripts/operations/run_standard_flow.py --db <db> --once` i samma Windows-uppgift,
   före ärendearbetaren, vardagar 07.05.** *Rekommenderas.* Ingen ny schemaläggare, som designstoppet §13
   förutsåg. Uppgiften ändras av Karl: simulatorn, varvet och ärendearbetaren körs efter varandra, och
   ärendearbetaren körs även om varvet stoppat.
2. Ett steg i ärendearbetarens eget varv. Färre delar, men en standardkörning utan modell blandas med
   modellarbetet och dess budget.
3. En egen uppgift i Schemaläggaren.

### SF5. Aktör och spår

1. **`Actor.system("standard_flow:<steg>")`, ett `run_id` per varv och motivering med beslut och policyhash
   (§4.5).** *Rekommenderas.*
2. En gemensam aktör `standard_flow` för alla steg, med steget i motiveringen.

### SF6. Policy och stopp

1. **Versionsbunden policy med steg och gränser, och en spärrfil som pausar utan merge (§4.5); affärsstopp per
   objekt och tekniskt fel stoppar varvet (§4.6).** *Rekommenderas.*
2. Bara policyn. En paus kräver då commit och merge.

### SF7. Lakebase: stående OK och skydd

1. **Beslutet ger ett stående OK för stegen i SF1 inom policyn. Varvet tar en backup med
   `backup_database.py` innan det skriver något, hoppar över backupen när det inte finns något att göra, och
   tar låset i §4.5. Migrationer och manuella körskript kräver som förut backup och Karls OK, och görs med
   `drift/PAUS` på.** *Rekommenderas.* Backuperna gallras efter 30 dagar; den gallringen beslutas separat.
2. Som 1, men utan automatisk backup; Karl tar en veckobackup.
3. Inget stående OK. Varje varv kräver Karls OK, vilket inte löser uppdraget.

### SF8. Ärenden för undantagen

1. **Befintliga typer och nya skälkoder där de passar, och en ny ärendetyp `flow_exception` utan person och
   arbetsgivare (§4.4).** *Rekommenderas.* Typen kräver en migration i Lakebase med backup och Karls OK.
2. Bara befintliga typer. Filer från okänd avsändare och månadsstängningen syns då bara i statusraden och på
   `/pensioner`, inte i arbetslistan.

### SF9. Utbetalningskedjan

1. **Etapp 2 med ett eget designstopp efter den första skarpa utbetalningen (tidigast januari 2027).**
   *Rekommenderas.* Då kan `create_payout_orders` och `import_payout_receipts` bli systemsteg, medan
   godkännandet av bankfilen förblir mänskligt. Det ändrar B-054 X12.
2. Nu, i samma bygge som etapp 1.

### SF10. Införande

1. **Bygg och pröva i demo och `svc_test` med paket C:s kalender som facit, kör sedan i Lakebase med
   `--dry-run` i en vecka (visar vad varvet skulle göra, skriver inget), och slå sedan på stegen i Lakebase ett
   och ett efter Karls OK.** *Rekommenderas.* Det första skarpa varvet kommer tidigast efter period 2026-11:s
   punkt 4 (2026-12-16), så att periodskripten avslutas först.
2. Slå på alla steg samtidigt efter verifieringen i `svc_test`.

## 6. Konsekvenser om rekommendationerna väljs

- **Beslut som ändras eller preciseras:** B-046 punkt 2 (filgodkännandet) och punkt 6 (systemstegen),
  designstoppets öppna fråga om bevakningsvarvet (§13), B-043 punkt D (driften) och AGENTS.md §4.5 för de
  uppräknade stegen. B-050 S7 och B-054 X12 är oförändrade i etapp 1.
- **Kod:** `scripts/operations/run_standard_flow.py`, en betrodd modul för varvet i `src/services/`,
  policyfilen, en mottagningsmodul för inkorgen, motpartskalendern i `src/simulation/`, låset och en
  migration för `flow_exception`.
- **Dokument:** tjänstelagret §9.10–9.13 och §9.16, arendedialog_och_automation (driften), handläggar-UI
  (`/premier` visar vem som godkände en fil), skriptkatalogen, P1-PREMIE-001 §13, MASTER_CONTEXT §3.7 och
  §4, ATT_GORA och AGENTS.md §4.5.
- **Windows-uppgiften** ändras av Karl efter bygget.
- **Det som aldrig sker utan människa:** månadsstängning, AVK, uttagsplaner, bolagskapital, externa
  handlingar, fördelning från avstämningskontot och allt som stoppat i ett ärende.

## 7. Iakttagelse utanför uppdraget

I `02_system/arendedialog_och_automation.md`, under *Verifiering och kvarstående delar*, står fortfarande
att automatisk slutbehandling inte är aktiverad (B-043 val C). Sedan 2026-12-11 gäller `review_required: false`
enligt B-063 H9, vilket samma dokument säger tidigare. Raden är inte rättad här.

## 8. Beslutsposten (loggad som B-064 2026-12-11)

> ### B-064 | 2026-12-11 | Standardflöden på schema: paket A:s kedja körs av betrodd kod, undantag blir ärenden
>
> **Beslut:** Operatören godkände valen SF1–SF10 i
> [beslutsförslaget](projekt/01_ärendehantering/STANDARDFLODEN_BESLUTSFORSLAG.md) enligt rekommendationerna i
> chatten 2026-12-11: ”Godkänn alla”.
>
> 1. **Omfattning (SF1).** Etapp 1 omfattar paket A:s kedja och en förberedd månadsstängning: ta emot
>    löneunderlagsfiler, godkänna filer inom gränserna, fakturera, bevaka förfall, läsa in bankfiler och
>    stänga påminnelser som blivit betalda, samt granska månadsstängningen och lägga granskningssumman i ett ärende.
> 2. **Filgodkännande (SF2).** En fil godkänns av betrodd kod när den saknar avvikande och saknade rader och
>    rader utan premie, bara har nya rapporter, varje lön ligger inom ±20 % av personens förra registrerade månad,
>    lönesumman inom ±20 % av arbetsgivarens förra godkända fil, radantalet är lika med de premiebetalande och
>    inget annat underlag eller ärende väntar för arbetsgivaren och perioden. Godkännandet binder granskningssumman.
>    Den första och därefter var tionde blir stickprov. Allt annat väntar på handläggaren.
> 3. **Mottagning (SF3).** Filer landar i en inkorg i huvudkatalogen. Motpartssimulatorn levererar dit enligt en
>    egen kalender och skriver aldrig i databasen (PA8).
> 4. **Körväg (SF4).** `scripts/operations/run_standard_flow.py --once` körs i samma Windows-uppgift som
>    ärendearbetaren, före den, vardagar 07.05. Ärendearbetaren körs även om varvet stoppat.
> 5. **Aktör och spår (SF5).** `Actor.system("standard_flow:<steg>")`, ett `run_id` per varv och en motivering
>    med beslut och policyhash. Ingen mänsklig granskare uppfinns.
> 6. **Policy och stopp (SF6).** Versionsbunden `standard_flow_policy.yaml` med steg och gränser, och en
>    spärrfil `drift/PAUS` som stoppar varvet utan merge. Ett affärsstopp gäller objektet och blir ett ärende;
>    ett tekniskt fel stoppar varvet med slutkod 1. Ett objekt med öppet stoppärende prövas inte igen.
> 7. **Lakebase (SF7).** Stående OK för stegen i punkt 1 inom policyn. Varvet tar backup innan det skriver och
>    ett lås mot samtidiga körningar. Migrationer och manuella körskript kräver som förut backup och Karls OK,
>    och görs med varvet pausat.
> 8. **Ärenden (SF8).** Befintliga ärendetyper och nya skälkoder (`intake_error`, `file_review`,
>    `invoice_skipped`, `sample`), och en ny ärendetyp `flow_exception` utan person och arbetsgivare, införd i
>    Lakebase efter backup och Karls OK.
> 9. **Utbetalningen (SF9).** Bankfil och kvitton för utbetalning blir etapp 2 med eget designstopp efter den
>    första skarpa utbetalningen. Godkännandet av bankfilen förblir mänskligt.
> 10. **Införande (SF10).** Demo och `svc_test` med paket C:s kalender som facit, en vecka `--dry-run` i Lakebase,
>     därefter steg för steg efter Karls OK, tidigast efter period 2026-11:s punkt 4 (2026-12-16).
>
> **Motivering:** Alla steg är deterministisk tjänstelagerkod utan modell, med kontrollsummor och idempotens.
> Att en människa startar varje steg ger ingen kontroll som koden inte redan gör, men gör bolaget beroende av
> handgrepp. Undantagen blir ärenden, där människa och agent arbetar som förut.
>
> **Övervägda alternativ:** Att bara automatisera fakturering och bevakning, att låta handläggaren godkänna
> varje fil, att varvet anropar simulatorn direkt, ett steg i ärendearbetaren eller en egen uppgift, och att
> ta med utbetalningskedjan nu (förslagets §5).
>
> **Konsekvenser:**
> - Inga agentbefogenheter ändras; registret och B-028:s golv består.
> - Månadsstängning, AVK, uttagsplaner, bolagskapital, fördelning från avstämningskontot och externa
>   handlingar sker aldrig utan människa.
> - Windows-uppgiften ändras av operatören efter bygget.
> - Tjänstelagret §9.10–9.13 och §9.16, arendedialog_och_automation, handläggar-UI, skriptkatalogen,
>   P1-PREMIE-001 §13, MASTER_CONTEXT, ATT_GORA och AGENTS.md §4.5 uppdateras vid bygget.
>
> **Ändrar:** B-046 punkt 2 och 6 och AGENTS.md §4.5 för stegen i punkt 1. **Preciserar:** B-043 punkt 4
> och P1-PREMIE-001 §13. **Bygger på:** B-028, B-046, B-047, B-050 och B-063.
