# Kodbas och skriptkatalog

**Tillägg 2026-11-03, P6-MANAD-001:**
`scripts/analysis/prepare_premium_month.py` läser Lakebase skrivskyddat och
fryser ett granskat S-04-paket lokalt. `scripts/analysis/run_premium_month.py`
validerar eller kör det enbart i en isolerad SQLite-fil under `tmp/premium_month/`.
`scripts/migrations/migrate_premium_journal.py` förbereder tre tomma journaltabeller;
körning mot Lakebase kräver separat OK och backup. [Kontrakt och körordning](avstamd_fta_manad.md).

## En kodbas, flera ingångar

Bolagets återanvändbara Pythonkod finns i `src/`. Körverktygen i `scripts/` anropar
denna kod eller förbereder miljö och fiktiva startdata. `tests/` verifierar beteendet.
Det finns ingen separat kodbas per delprojekt eller avdelning (B-015/B-024).

| Område i src | Ansvar |
|---|---|
| models | Databasstruktur: personer, arbetsgivare, försäkringar, lägen, premier, löneunderlag och journaler |
| services | Affärsoperationer, in-/utdata, åtkomst, produktregelkontroll, godkännanden och händelser |
| skills/calculation | Ren ITP1-premieberäkning, återanvänd av operationer och analyser |
| ai | Modellroller, leverantörsadaptrar, strukturerade svar, nycklar och anropslogg |
| analytics | Rena beståndsberäkningar: IBB-scenariot, adapter för offline-backup och konsekvensen av en ändrad produktparameter med undertryckning (`parameter_impact.py`, används av `estimate_parameter_change_impact`, 3c-B) |
| design | Digital klarhets tokenfil (B-034), webbens CSS-variabler som härleds ur den (`web_css.py`) och märket som ikon (`icon.py`) |
| reporting | [Återanvändbar rapportmall i Digital klarhet](../06_design/rapportmall.md), [presentationsmall i 16:9](../06_design/presentationsmall.md) och syntetiska exempel: PDF från Markdown och diagram. Källbundna diagram och rapporter används av [aktuariedialogens arbetsbänk](aktuarie_dialog.md) |
| utils | Databasanslutning, backup/återställning, återanvändbar migrationskod, förhandsmiljöns kopia och förseglade miljö (`preview_environment.py`, B-065 AP9) och demobeståndet för handläggar-UI:t, med den äldre kohorten födda 1959–1962 (B-035 val K) |
| web | Handläggar-UI:t (Fas 4): FastAPI-sidor som bara anropar tjänstelagret, och flödena `/floden` genom flödesadaptern, se [handläggar-ui.md](handläggar-ui.md) |
| agents | Harness: körpolicy, skill-register, dispatcher, agentloop, körjournal, ärendekörningar, gatewayerna `regelverk` och `dokument` (`agents/gateways/`, 3c-G), teamen compliance och aktuarie med parametermandat, resultatscheman (`results.py`) och uppdragsmallar (`assignments.py`, 3c-T), bolagsorkestratören med uppdrag, beslut och uppdragsarkiv (`company_*.py`, `mission_archive.py`). Flödesmotorn (`agents/flows/`, 3c-2) och flödet `rule_change_parameter` (3c-3) avvecklades 2026-11-14 |
| testing | Testkatalog, ändringsstyrt urval och pytest-markörer; se [teststrategin](teststrategi.md) |
| simulation | Motpartssimulatorn (B-046 PA8): arbetsgivarens löneunderlagsfil och bankens fil ur beståndet, med seed, uttryckliga avvikelser och facit skilt från filen. Läser beståndet och skriver aldrig i affärstabellerna; filerna går genom `import_salary_file` och `import_bank_file` (`counterparties.py`). Motpartskalendern (`counterparty_calendar.py`, B-064) levererar dem till standardflödets inkorg |
| övriga skill-mappar | Förberedd struktur; ytterligare förmågor byggs enligt fasplanen |

## Var finns körverktygen?

Kör exemplen från repots rot med projektets Pythonmiljö. Alla nedanstående skript
stöder `--help`, som visar användning utan databasanslutning eller AI-anrop.

| Kategori | Skript | Syfte | Sidoeffekt/beroende |
|---|---|---|---|
| testing | [run_tests.py](../scripts/testing/run_tests.py) | Visa grupper eller välj tester efter område/Git-ändringar och beroenden | Planering som standard; `--run` kör lokala tester. `--postgres` tillåter isolerade databasprov enligt AGENTS §4.5. Otestade målområden markeras; se [teststrategin](teststrategi.md) |
| operations | [run_standard_flow.py](../scripts/operations/run_standard_flow.py) | Ett varv av standardflödet (B-064): lönefiler och bankfiler ur inkorgen, filgodkännande inom policyn, fakturering, bevakning, stängning av betalda påminnelser och månadsstängningens förberedelse; undantag blir ärenden | Torrkörning först i varje varv; vid effekt backup (Lakebase) och skarpt varv. `--dry-run` stannar vid torrkörningen. Postgres-lås för hela varvet, `drift/PAUS` stoppar. Skarpt varv kräver `migrate_flow_exception.py`. Statusrad till `logs/standard_flow.log`. Inte i drift i Lakebase |
| simulation | [deliver_counterparty_files.py](../scripts/simulation/deliver_counterparty_files.py) | Motpartskalendern (B-064 SF3): dagens lönefiler och bankfiler till `inkorg/` enligt `src/simulation/counterparty_calendar.yaml` | Läser databasen i en skrivskyddad transaktion och skriver bara filer; facit i `simulering/facit/`, utanför inkorgen. `--as-of` bara SQLite och svc_test |
| simulation | [run_paper_portfolio_month.py](../scripts/simulation/run_paper_portfolio_month.py) | Frys ett lokalt kursutdrag och granska och kör den syntetiska eller historiska portföljmånaden | En ny SQLite-minnesdatabas per körning. Utförande kräver den granskade kontrollsumman och operatörs-id. [Körinstruktioner för projekt 5](../projekt/05_kapitalförvaltning/PROJEKTPLAN.md) |
| simulation | [run_capital_report_case.py](../scripts/simulation/run_capital_report_case.py) | Importera, rätta och återspela Paket D:s Atlas Copco-fall | Eget lokalt SQLite-arkiv. [Körinstruktioner och källrätt](../projekt/05_kapitalförvaltning/KAPITALPAKET_STEG_0_1.md#kör-från-reporoten) |
| simulation | [run_capital_watch.py](../scripts/simulation/run_capital_watch.py) | Kör kapitalteamets morgonbevakning en gång på en låst syntetisk källbild | Lokalt Demo-arkiv. Samma körningsnyckel återger kvittot. [Körinstruktioner och uppföljning](../projekt/05_kapitalförvaltning/KAPITALPAKET_STEG_5.md#manuell-engångskörning-av-morgonbevakningen) |
| simulation | [replay_capital_month.py](../scripts/simulation/replay_capital_month.py) | Verifiera och återspela Paket D:s låsta månadsunderlag med NAV-brygga och tidsviktad avkastning | Läser den angivna JSON-filen. Vid rättelse läses även föregående version. [Körinstruktioner och avstämning](../projekt/05_kapitalförvaltning/KAPITALPAKET_STEG_6.md#återspelning-och-verifiering) |
| simulation | [close_standalone_capital_month.py](../scripts/simulation/close_standalone_capital_month.py) | Avstäm fristående portföljmånad med hashbundet syntetiskt finansieringskvitto | Skrivskyddad lokal SQLite-kopia och kontrollsummelåsta källor. Ny JSON-fil vid varje körning. [Körinstruktioner](../projekt/05_kapitalförvaltning/KAPITALPAKET_STEG_7_HELPROV.md) |
| setup | [create_tables.py](../scripts/setup/create_tables.py) | Skapa tabeller som saknas | Skriver schema; uppgraderar inte befintliga tabeller |
| setup | [grant_agent_role.py](../scripts/setup/grant_agent_role.py) | Ge ett agentteams databasroll exakt sina rättigheter (`harness.md` §5.1) | Torrkörning som standard (förkontroll, nuvarande rättigheter, SQL); `--apply` ändrar rättigheter – samordna enligt AGENTS.md §4.5. `--team forsakring` (standard), `aktuarie` eller `compliance`. Rollen skapas av operatören |
| setup | [seed_base_amounts.py](../scripts/setup/seed_base_amounts.py) | Lägg in/uppdatera IBB 2023–2026 | Skriver årsparametrar; tabellen måste finnas |
| demo | [generate_mock_data.py](../scripts/demo/generate_mock_data.py) | Skapa fiktiva personer och arbetsgivare, med den äldre kohorten födda 1959–1962 (B-035 val K) | Skriver CSV, standardmål `data/`; ingen databas. `--older-cohort-only` skriver bara kohorten till `insured_persons_older_cohort.csv`, kopplad till en befintlig `employers.csv` och med stabila id; `--no-older-cohort` utan den |
| demo | [seed_mock_data.py](../scripts/demo/seed_mock_data.py) | Läs CSV till Lakebase | Skriver personer/arbetsgivare; `--reset` tar bort tabeller/data; `--dry-run` läser bara CSV |
| demo | [generate_premium_history.py](../scripts/demo/generate_premium_history.py) | Skapa fiktiva försäkringar och premiehistorik | Skriver databas; kräver personer och IBB. `--dry-run` läser databasen men skriver inte |
| maintenance | [backup_database.py](../scripts/maintenance/backup_database.py) | Spara faktisk databasstruktur och data | Läser databas och skriver backupfiler |
| maintenance | [restore_database.py](../scripts/maintenance/restore_database.py) | Återställ backup | Skapar schema och skriver data; mål ska vara tomt enligt återställningskontrollerna. Löpnumrens sekvenser ställs efter de återställda raderna. `--prov-svc-test` återställer i stället till ett tillfälligt schema i `svc_test`, jämför radantal och sekvenser och tar bort schemat; Lakebase rörs inte |
| migrations | [migrate_t3_schema.py](../scripts/migrations/migrate_t3_schema.py) | Uppgradera till T3-schema | Skriver schema; kräver backup vid skarp körning. `--dry-run` ansluter och läser |
| migrations | [migrate_cases.py](../scripts/migrations/migrate_cases.py) | Skapa tabellen `cases` (Fas 5, B-033) | Torrkörning som standard; `--apply` kräver `--backup`. Skapar bara `cases`, inga andra tabeller. Samordna enligt AGENTS.md §4.5 |
| migrations | [migrate_product_parameters.py](../scripts/migrations/migrate_product_parameters.py) | Skapa `product_parameters` med startvärden (Fas 3c, B-035), eller uppgradera en befintlig tabell med nya nycklar och saknade startvärden, t.ex. kapitalavgift och skattebelastning per år (A5) | Torrkörning som standard, även den räknar om alla premier i en transaktion som rullas tillbaka; `--apply` kräver `--backup`. Avvikande premie rullar tillbaka allt. Kör `grant_agent_role.py --apply` efteråt. Samordna enligt AGENTS.md §4.5 |
| migrations | [migrate_valuation_bases.py](../scripts/migrations/migrate_valuation_bases.py) | Skapa antagandebiblioteket `valuation_bases` med startgrunderna (A4, B-042), eller uppgradera en befintlig tabell med nya familjer och saknade startgrunder (A5) | Torrkörning som standard; `--apply` kräver `--backup`. Prövar startgrundernas kontrollsummor; därefter `grant_agent_role.py --team aktuarie`. Samordna enligt AGENTS.md §4.5 |
| migrations | [migrate_valuation_runs.py](../scripts/migrations/migrate_valuation_runs.py) | Skapa värderingsmotorns tabeller `valuation_extracts`, `valuation_runs` och `valuation_results` tomma (A6, B-042) | Torrkörning som standard; `--apply` kräver `--backup`. Kräver `valuation_bases`; därefter `grant_agent_role.py --team aktuarie`. Samordna enligt AGENTS.md §4.5 |
| operations | [check_guardrails.py](../scripts/operations/check_guardrails.py) | Guardrail-kontrollen (B-065 K2): försöker det agenterna inte får göra (G01–G16) och kontrollerar att varje försök nekas med skäl, se [guardrailkartan](guardrailkarta.md) | Lokalt (SQLite i minnet) som standard; `--miljo svc_test` i ett eget schema i förhandsmiljön som tas bort efteråt (`--keep` behåller det). Belägg som JSON och Markdown i `logs/guardrails/`; `--belagg` skriver också `02_system/guardrailkontroll_belagg.md` (bara svc_test). Felkod 1 om något släpps igenom, 2 om ett fall inte kan prövas. Driftadresserna stängs innan något importeras; aldrig Lakebase. Inga modellanrop |
| migrations | [migrate_premium_flow.py](../scripts/migrations/migrate_premium_flow.py) | Inför premieflödet (paket A steg 8, B-046): fem tomma tabeller och tre vidgade CHECK-villkor på `cases`, i en transaktion | Torrkörning som standard, i en skrivskyddad transaktion: visar SQL, villkorens nuvarande definitioner, schemaskillnader, hinder och radantal. `--apply` kräver `--backup`. Inga agenträttigheter. Separat OK från Karl och samordning enligt AGENTS.md §4.5 |
| migrations | [migrate_payout_parts.py](../scripts/migrations/migrate_payout_parts.py) | Inför uttagsdelar och tre förlopp (paket B steg 1, B-047): två tabeller, uttagsdel 1 per förmån, flyttade uttagslägen med rekonstruktionsärende och två bytta CHECK-villkor, i en transaktion | Torrkörning som standard, i en skrivskyddad transaktion: visar SQL, villkoren, övergångens plan, schemaskillnader, hinder och radantal. `--apply` kräver `--backup`. Inga agenträttigheter. Separat OK från Karl och samordning enligt AGENTS.md §4.5 |
| migrations | [migrate_capital_ledger.py](../scripts/migrations/migrate_capital_ledger.py) | Inför kapital- och garantijournalen (paket B steg 2, B-047): fyra tomma tabeller med index och villkor, i en transaktion | Torrkörning som standard, i en skrivskyddad transaktion: visar SQL, schemaskillnader, hinder och radantal. `--apply` kräver `--backup`. Inga agenträttigheter. Införd i Lakebase 2026-11-15 |
| migrations | [migrate_month_close.py](../scripts/migrations/migrate_month_close.py) | Vidgar kapitaljournalen för månadsstängning (paket B steg 3, B-047): `ledger_batches.supersedes_id`, slagen `month_close` och `month_correction` och versionskedjans villkor, i en transaktion | Torrkörning som standard, i en skrivskyddad transaktion: visar SQL, läget per del, hinder och radantal. `--apply` kräver `--backup`. Inga rader ändras, inga agenträttigheter. Separat OK från Karl och samordning enligt AGENTS.md §4.5 |
| migrations | [migrate_payout_plans.py](../scripts/migrations/migrate_payout_plans.py) | Begäran, uttagsplaner och delning (paket B steg 4, B-047, P1-PENSION-001 §5): `payout_requests`, `payout_plans` och `payout_splits` tomma, ärendetyperna `payout_request` och `payout_review` och `ledger_guarantee_parts.plan_id` med villkor och index, i en transaktion | Torrkörning som standard, i en skrivskyddad transaktion: visar SQL, läget per del, hinder och radantal. Kräver steg 1–3. `--apply` kräver `--backup`. Inga rader ändras, inga agenträttigheter. Körd i Lakebase 2026-11-29 före novembers stängning (B-057 Q5), efter Karls OK och samordning enligt AGENTS.md §4.5 |
| migrations | [migrate_pension_claims.py](../scripts/migrations/migrate_pension_claims.py) | Beloppsbeslut, månadsrätt och bolagskonto (paket B steg 5, B-047, P1-PENSION-001 §5.5): `payout_amounts`, `pension_claims` och `pension_claim_fundings` tomma, slaget och postorsaken `company_capital`, villkoret att skuld och bolagskonto aldrig blir negativa och ärendetypen `company_capital`, i en transaktion | Torrkörning som standard, i en skrivskyddad transaktion: visar SQL, läget per del, hinder och radantal. Kräver steg 1–4. `--apply` kräver `--backup`. Inga rader ändras, inga agenträttigheter. Körd i Lakebase 2026-11-29 efter steg 4:s migration (B-057 Q5), efter Karls OK och samordning enligt AGENTS.md §4.5 |
| migrations | [migrate_payout_orders.py](../scripts/migrations/migrate_payout_orders.py) | Skatt, konto, bankuppdrag och kvitton (paket B steg 6, B-047, B-054, P1-PENSION-001 §8): `tax_statuses`, `payout_accounts`, `payout_files`, `payout_orders`, `payout_order_lines` och `payout_receipts` tomma, slaget `payout_settlement`, orsakerna `payout`, `withholding` och `payout_returned`, skatteskulden i villkoret om icke-negativa konton och ärendetyperna `payout_hindrance` och `tax_status`, i en transaktion | Torrkörning som standard, i en skrivskyddad transaktion: visar SQL, läget per del, hinder och radantal. Kräver steg 1–5. `--apply` kräver `--backup`. Inga rader ändras, inga agenträttigheter. Körd i Lakebase 2026-11-29 efter steg 5:s migration, efter Karls OK och samordning enligt AGENTS.md §4.5 |
| migrations | [migrate_death_reports.py](../scripts/migrations/migrate_death_reports.py) | Dödsfall, avräkning, arvsvinst och dödsbo (paket B steg 7, B-047, B-055, P1-PENSION-001 §9.1): `death_reports`, `death_settlements`, `pension_claim_reversals` och `estate_authorities` tomma, orsaken `death_reversal`, arvsvinstpoolen i villkoret om icke-negativa konton, garantiorsaken `death` och ärendetyperna `death_report`, `death_recovery` och `inheritance_pool` (den sista utan person), i en transaktion | Torrkörning som standard, i en skrivskyddad transaktion: visar SQL, läget per del, hinder och radantal. Kräver steg 1–6. `--apply` kräver `--backup`. Inga rader ändras, inga agenträttigheter. Körd i Lakebase 2026-11-29 efter steg 6:s migration, efter Karls OK och samordning enligt AGENTS.md §4.5 |
| migrations | [migrate_actuarial_checks.py](../scripts/migrations/migrate_actuarial_checks.py) | Aktuariens kontroller och kvartalsbokslut (A8 steg b–c, B-059): `actuarial_checks` och `valuation_closings` tomma och ärendetypen `capital_buffer` (utan person) i `ck_cases_type` och `ck_cases_subject`, i en transaktion | Torrkörning som standard, i en skrivskyddad transaktion. Kräver paket B steg 1–7. `--apply` kräver `--backup`. Inga rader ändras, inga agenträttigheter; läsrätten för `agent_aktuarie` ges efteråt med `grant_agent_role.py`. Införd i Lakebase 2026-12-06 |
| migrations | [migrate_flow_exception.py](../scripts/migrations/migrate_flow_exception.py) | Standardflödets ärendetyp `flow_exception` (B-064 SF8, utan person och arbetsgivare) i `ck_cases_type` och `ck_cases_subject`, i en transaktion | Torrkörning som standard, i en skrivskyddad transaktion. Kräver A8:s migration. `--apply` kräver `--backup`; görs med `drift/PAUS`. Inga rader ändras, inga agenträttigheter. Inte införd i Lakebase (kräver Karls OK, tidigast efter 2026-12-16) |
| migrations/legacy | [rebuild_insurance_tables.py](../scripts/migrations/legacy/rebuild_insurance_tables.py) | Historisk ombyggnad för B-022 | Tar bort tabeller/data; inte dagens uppgraderingsväg |
| diagnostics | [test_db_connection.py](../scripts/diagnostics/test_db_connection.py) | Verifiera anslutning med SELECT 1 | Läser databasen; namnet betyder manuell diagnos, inte pytest-test |
| diagnostics | [smoke_test_ai.py](../scripts/diagnostics/smoke_test_ai.py) | Prova leverantörer, strukturerade svar och verktygsloop | Riktiga API-anrop, kostnad och anropslogg |
| diagnostics | [smoke_test_company_mission.py](../scripts/diagnostics/smoke_test_company_mission.py) | Prova Fråga bolaget från fiktiv regelkälla till verifierad demoaktivering, med omstart vid granskning | Ny SQLite-fil. `start` och `finish` med `--scripted`, `--run-model` eller `--managed` för hostad orkestratör. Simulerade operatörsbeslut. Protokoll, modellkostnad och körspår. Se [modellprovet](bolagsorkestrator_modellprov.md) |
| diagnostics | [smoke_test_agent.py](../scripts/diagnostics/smoke_test_agent.py) | Kör handläggaragenten genom hela harness mot demobeståndet i minnet (bara läsning och beräkning) | Utan `--run` inga anrop; med `--run` riktiga API-anrop (tak 0,10 USD per leverantör), körjournal i `logs/agent_runs/`. Ingen Lakebase |
| diagnostics | [smoke_test_delegation.py](../scripts/diagnostics/smoke_test_delegation.py) | Röktest av delegering compliance → aktuarie med riktiga modeller (3c-1, B-039) | Utan `--run` inga anrop; med `--run` billigaste modellen per leverantör för rollen deep, `--deep` de konfigurerade. Demobeståndet i minnet med simulerade teamroller; compliance högst 1,00 USD inom körpolicyns rotbudget. Ingen Lakebase |
| diagnostics | [smoke_test_case_flow.py](../scripts/diagnostics/smoke_test_case_flow.py) | Röktest av hela ärendeflödet (F5-6): ärende → handläggaragent → förslag → godkännande eller avslag → stängt, genom ärendepanelens adapter | Utan `--run` inga anrop; mot Lakebase då bara läsning av radantal och verifieringspersonens underlag. Med `--run` riktiga API-anrop, högst 0,50 USD per ärende, och skrivningar i vald databas. `--db demo`/`svc_test` är tillfälliga; `lakebase` kräver märkt verifieringsperson, backup och operatörens OK |
| diagnostics | [smoke_test_case_schedule.py](../scripts/diagnostics/smoke_test_case_schedule.py) | Röktest av dagligt urval, stoppvägar och uppföljning genom arbetarens varv (F5-7, B-043) | Utan `--run` inga anrop; mot Lakebase då bara läsning och kontroll att inga öppna löneärenden eller aktiva uppdrag finns. Med `--run` riktiga API-anrop, högst 0,50 USD per ärende. Stoppvägar och automatisk slutbehandling bara i demo/`svc_test` med tillfällig policykopia; `lakebase` kräver märkt verifieringsperson, backup och operatörens OK |
| diagnostics | [smoke_test_premium_chain.py](../scripts/diagnostics/smoke_test_premium_chain.py) | Röktest av premiekedjan med simulerade motparter (paket A steg 5, B-046): löneunderlagsfil → godkännande → faktura → bankfil → matchning → förfallobevakning → restbetalning → avstämning | Inga modellanrop. `--db demo` (SQLite i minnet), `svc_test` (eget schema, tas bort efteråt) eller `svc_test_migrerad` (schemat byggs som Lakebase före steg 8 och förs fram med `migrate_premium_flow` innan kedjan körs). Sätter operationernas dagsfunktion till kedjans affärsdatum, bara inom röktestet. `--utdata` skriver de simulerade filerna och facit. Jämför radantal i alla tabeller. Ingen Lakebase |
| diagnostics | [s04_extract_summary.py](../scripts/diagnostics/s04_extract_summary.py) | Bygg datautdraget S-04 per ett månadsslut och visa aggregat: garantidelar, pensionskapital, kapitalets rörelser per år och kontrollerna (A5, B-042) | Demobeståndet i minnet som standard; `--db lakebase` läser den delade databasen i en skrivskyddad transaktion. Bara aggregat skrivs ut, utdraget sparas inte |
| diagnostics | [valuation_summary.py](../scripts/diagnostics/valuation_summary.py) | Provvärdera beståndet per ett månadsslut och visa aggregat: FTA, därav driftkostnader, villkorad återbäring, underskott, segment med småcellsskydd och kontrollerna (A6, B-042) | Demobeståndet i minnet som standard; `--db lakebase` läser i en skrivskyddad transaktion. Scenario med SIM-V-2026-01 och FI-SIM-2026-10 som standard; ingen körning sparas |
| analysis | [analyze_premium_impact.py](../scripts/analysis/analyze_premium_impact.py) | Jämför premieeffekt av hypotetiskt IBB | Ren beräkning på demo eller offline-backup; stdout eller rapportfil |
| documentation | [list_operations.py](../scripts/documentation/list_operations.py) | Generera operationsförteckning med behörigheter | Skriver Markdown; `--check` jämför utan att skriva. Ingen databas eller AI |
| documentation | [list_decision_rights.py](../scripts/documentation/list_decision_rights.py) | Generera beslutsrätten per roll och agentteam (B-065 K11): vad agenten gör själv, föreslår och vad bara en människa får göra | Skriver `02_system/beslutsratt_per_roll.md`; `--check` jämför utan att skriva. Ingen databas eller AI |
| documentation | [list_skills.py](../scripts/documentation/list_skills.py) | Uppdatera körpolicyns skills i skillkatalogen | Skriver tabellen i `03_skills/skillkatalog.md`; `--check` jämför utan att skriva. Ingen databas eller AI |
| documentation | [show_agent_profile.py](../scripts/documentation/show_agent_profile.py) | Visa en agents effektiva verktyg enligt `src/agents/ecosystem.yaml`, med skäl för dolda | Skriver till stdout; `--date` prövar regelstatus mot ett datum. Ingen databas eller AI |
| documentation | [build_agent_usage_example.py](../scripts/documentation/build_agent_usage_example.py) | Bygg den fiktiva rapporten om agentnyttjande i Digital klarhet | Läser enbart exempel-JSON, Markdown och designvärden; skriver PDF, Markdown och SVG i `output/pdf/` samt lokal kontroll i `tmp/pdfs/`. Kräver `reportlab` och lokala DM Sans-TTF-filer; se [exemplet](../06_design/exempel/README.md). Ingen databas eller AI |
| documentation | [build_invoice_to_capital_example.py](../scripts/documentation/build_invoice_to_capital_example.py) | Bygg exempelrapporten *Från faktura till kapital*, en skiss i projekt 12 | Siffrorna ligger i skriptet (simuleringens period 2026-10 och novembers stängning) och stäms av innan PDF:en skrivs till `projekt/12_arbetsytor_och_granssnitt/skisser/`. Kräver `reportlab` och lokala DM Sans-TTF-filer. Ingen databas eller AI |
| documentation | [build_presentation.py](../scripts/documentation/build_presentation.py) | Generera 16:9-presentation med fem bildtyper i Digital klarhet | Läser Markdown och gemensamma designvärden; skriver lokal PDF. Återanvänder rapportens font- och diagramhantering; lokala DM Sans-TTF-filer eller uttrycklig `--helvetica`. Se [presentationsmallen](../06_design/presentationsmall.md). Ingen databas, AI eller gateway |
| web | [build_design_tokens.py](../scripts/web/build_design_tokens.py) | Generera handläggar-UI:ts CSS-variabler ur Digital klarhets tokenfil | Skriver `src/web/static/tokens.css`; `--check` jämför utan att skriva. Ingen databas eller AI |
| web | [install_desktop_shortcut.py](../scripts/web/install_desktop_shortcut.py) | Installera vanlig Lakebase-genväg och separat DEMO-genväg med märket som ikon (Windows) | Uppdaterar genvägarna på skrivbordet och ikonen i `%LOCALAPPDATA%\Artificiellalecta\`; `--db` installerar bara valt läge, `--port` kräver `--db`, `--dry-run` visar bara. Ingen databas eller AI |
| web | [open_ui.ps1](../scripts/web/open_ui.ps1) | Starta och öppna handläggar-UI:t med verifierat databasläge | Startar `start_ui.py` dolt och öppnar i Chrome app-läge/helskärm (`--app`, `--start-fullscreen`, fallback till standardwebbläsare); standard Lakebase på 8765, förhandsmiljön på 8766, demo på 8767. Fel eller okänt läge på en upptagen port blockeras; stoppar inga processer |
| web | [set_operator_password.py](../scripts/web/set_operator_password.py) | Sätter en lokal lösenfras för operatören (OC-3a H–I), handläggaren (`--handlaggare`) eller en teamroll (`--roll`, B-062 G6) | Dold interaktiv inmatning; skriver kontots namn och Argon2id-hash till `.env`, bevarar övrig konfiguration. Ingen databas, AI eller utskrift av lösenfras/hash; se [operatörsinloggning](operator_inloggning.md) |
| web | [start_ui.py](../scripts/web/start_ui.py) | Starta handläggar-UI:t på 127.0.0.1 | `--db demo` (standard) skapar en lokal SQLite med demobestånd; `--db svc_test` är förhandsmiljön: kopian av Lakebase i schemat `forhandsmiljo`, med förseglad miljö och miljönotis, och vägrar om kopian saknas; `--db lakebase` läser och skriver beståndet via tjänstelagret |
| preview | [start_preview.py](../scripts/preview/start_preview.py) | Starta förhandsmiljön (B-065 AP9): webben ur en worktree mot kopian av Lakebase i `svc_test`, port 8766, med miljönotis | Vägrar i huvudkatalogen och i en worktree utan AP9-stödet. Förseglar miljön: driftens adresser spärras och AI- och GitHub-nycklar byts mot `FORHANDSMILJO_<namn>` eller töms. Ansluter bara till `svc_test`; `--kontroll` visar bara vad som skulle startas. Inga jobb eller scheman startas |
| preview | [reset_preview.py](../scripts/preview/reset_preview.py) | Återställ förhandsmiljöns kopia från en Lakebase-backup på disk (januarirepetitionens metod) | Kontrollerar backupens kontrollsummor, läser in den i ett nytt schema i `svc_test` och byter in det som `forhandsmiljo` i ett steg. Vägrar om förhandsmiljöns server kör. Kvitto i `logs/preview/`. Läser aldrig Lakebase; en färskare kopia kräver först en ny backup med Karls OK. `--visa` visar nuvarande kopia |

## Isolerad premiemånad (Paket C)

[premium_calendar.py](../scripts/simulation/premium_calendar.py) skapar en ny lokal SQLite-kopia för varje
körning och läser samt skriver i arbetskopians `logs/simulation/paket-c/`. Börja med `start partial`.
Granska oktoberfilen och använd dess kör-ID, revision och kontrollsumma vid beslut. Novemberavstämningen och
decemberuppföljningen sparas var för sig. [Kommandon och acceptans](manadssimulator_designstopp.md)

För samprovet A → B används `python scripts/simulation/premium_calendar.py start partial --savings`.
Granska och boka med `open-ledger`, `approve` och `close-month` i visad ordning, med revision,
aktuell granskningssumma och motivering. I samma körkatalog finns novemberprotokollet,
`sparande.md` med kapitalbryggan och `sparande.json` med verifikation och allokeringsspår.
[Körkommandon och öresfacit](manadssimulator_designstopp.md#samprova-delbetalningen-med-sparandets-novemberstängning)

`python scripts/simulation/premium_calendar.py start partial --pension` fortsätter med
decembers pensionsrätt, verifierat dödsfall, arvsvinst och bankkvitto den simulerade 4 januari 2027.
I körkatalogen finns `pension.md`, `pension.json` och de syntetiska motpartsfilerna.
[Körordning och öresfacit](manadssimulator_designstopp.md#samprova-decemberpension-dödsfall-och-arvsvinst)

## Körskript för operativa perioder (2026-11-14)

Körningar av en verklig period i Lakebase versioneras i `scripts/simulation/<period>/`. Skripten är
körprotokoll: de visar exakt vad som kördes och kan köras om för kontroll med bara läsning, men
skrivande skript körs inte om. Utdata, simulerade filer och facit skrivs till huvudkatalogens
`logs/simulation/`, som är gitignorerad, även när skriptet körs från en worktree (`common.py`).

| Skript i `scripts/simulation/period_2026_10/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [intake_and_invoicing.py](../scripts/simulation/period_2026_10/intake_and_invoicing.py) | Paket A steg 8: filintag, godkännande och fakturering för period 2026-10 (B-046) | Skriver Lakebase; stoppar på annat datum än 2026-11-08, då det kördes |
| [verify_intake_and_invoicing.py](../scripts/simulation/period_2026_10/verify_intake_and_invoicing.py) | Kontroll av §7-fallen efter intag och fakturering | Bara läsning; kontrollerar läget före bankdelen, så tre kontroller faller efter 2026-11-14 |
| [bank_payments.py](../scripts/simulation/period_2026_10/bank_payments.py) | Bankdelen: delbetalning, dubbelbetalning och samma händelser i en andra fil (fall 12, 13, 15) | Bara läsning utan `--skarp`; `--skarp` skriver Lakebase. Kördes skarpt 2026-11-14 |
| [verify_bank_payments.py](../scripts/simulation/period_2026_10/verify_bank_payments.py) | Kontroll av bankdelen och avstämningen | Bara läsning; räknar med fordringarna före INV-000003, så den kontrollen faller efter 2026-11-14 |
| [salary_file_cases.py](../scripts/simulation/period_2026_10/salary_file_cases.py) | CASE-000009–000010: kompletterande fil, tilläggsfaktura och stängning | `--db demo` är ett generalprov i SQLite; utan flagga bara läsning i Lakebase; `--skarp` skriver. Kördes skarpt 2026-11-14 |
| [verify_salary_file_cases.py](../scripts/simulation/period_2026_10/verify_salary_file_cases.py) | Kontroll av ärendena, den sena premien och avstämningen | Bara läsning |

Period 2026-11 (novemberlönerna, Karls val P1–P5 2026-11-29) följer paket B:s mönster. Granskning i `READ ONLY` är standard. `--apply` kräver `--backup` och granskningssumman, spärrdatumen ligger i koden, och `--as-of` godtas bara i SQLite och `svc_test`. Körordning och väntade värden finns i [rapporten](../scripts/simulation/period_2026_11/RAPPORT.md).

| Skript i `scripts/simulation/period_2026_11/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [common.py](../scripts/simulation/period_2026_11/common.py) | Period, spärrdatum, arbetsgivare, scenarier, betalningsmönster och läget efter oktober | Ingen |
| [intake_and_invoicing.py](../scripts/simulation/period_2026_11/intake_and_invoicing.py) | Punkt 1: två filer utan avvikelser (de 35 med fribrev kommer inte med), intag, fall 6–7, godkännande och fakturering | Bara läsning utan `--apply`. Kördes i Lakebase 2026-12-08, med 28 av 28 godkända efterkontroller |
| [check_overdue.py](../scripts/simulation/period_2026_11/check_overdue.py) | Punkt 2–3: förfallobevakningen (fall 17) för oktobers rester på INV-000001 och INV-000003 | Som ovan; tidigast 2026-12-09 respektive 2026-12-15. Punkt 2 kördes i Lakebase 2026-12-10 (CASE-000030, 30 av 30 godkända efterkontroller) |
| [bank_payments.py](../scripts/simulation/period_2026_11/bank_payments.py) | Punkt 4: novembers betalningar och oktobers sena rester i en bankfil, fall 15 och stängning av påminnelserna | Som ovan; tidigast 2026-12-16. Inte körd |
| [verify.py](../scripts/simulation/period_2026_11/verify.py) | Kontrollerna efter varje punkt (`--phase intake`, `overdue` eller `bank`), med vad decembers stängning väntas boka | Bara läsning |

| Skript i `scripts/simulation/paket_b_steg1/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [preflight.py](../scripts/simulation/paket_b_steg1/preflight.py) | Förkontroll före uttagsdelarnas migration: andra klientanslutningar, tabellerna, gamla uttagslägen och agentrollernas rättigheter (AGENTS.md §4.5) | Bara läsning (`READ ONLY`). Kördes 2026-11-14 före migrationen |
| [verify.py](../scripts/simulation/paket_b_steg1/verify.py) | Kontroll efter migrationen mot backupens manifest; `--grants` prövar agentrollernas egna anslutningar (B-048) | Bara läsning; rollproven rullas tillbaka och anropar inga operationer, så inga loggrader skrivs |

| Skript i `scripts/simulation/paket_b_steg2/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [common.py](../scripts/simulation/paket_b_steg2/common.py) | Sökvägar för körskripten | Ingen |
| [open_ledger.py](../scripts/simulation/paket_b_steg2/open_ledger.py) | Journalens ingående läge från S-04 per 2026-10-31: granskning och bokning med `open_capital_ledger` | Bara läsning (`READ ONLY`) utan `--apply`; `--apply` kräver `--backup` och granskningssumman. Kördes skarpt i Lakebase 2026-11-15 |
| [verify.py](../scripts/simulation/paket_b_steg2/verify.py) | Kontroll av fall 36 och 37, agenträttigheter och radantal mot backupen | Bara läsning. Det ingående lägets kontroller gäller fortfarande; kontrollen "inga premier bokade" faller när november är stängd |

| Skript i `scripts/simulation/paket_b_steg3/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [common.py](../scripts/simulation/paket_b_steg3/common.py) | Sökvägar, väntade Lakebase-värden och ordningen i Lakebase (Karls val S6) | Ingen |
| [adopt_avk.py](../scripts/simulation/paket_b_steg3/adopt_avk.py) | AVK-SIM-2026-02 för november enligt P6-MANAD-001 D5, föreslagen och antagen genom A4 med Karl som aktör (S5) | Bara läsning utan `--apply`; `--apply` kräver `--backup`, granskningssumman och tidigast 2026-12-01. Granskningen körd i Lakebase 2026-11-19; antagandet inte gjort |
| [close_month.py](../scripts/simulation/paket_b_steg3/close_month.py) | Månadsstängningen för sparandet: granskning och bokning med `close_policy_month` | Bara läsning (`READ ONLY`) utan `--apply`; `--apply` kräver `--backup` och granskningssumman. Granskningen körd 2026-11-19 och stoppade som väntat (november inte slut) |
| [verify.py](../scripts/simulation/paket_b_steg3/verify.py) | Kontroll efter novembers stängning: versionskedjan, AVK, fall 16 och 37, ledger-utdraget och A6 per 2026-11-30, agenträttigheter och radantal mot backupen | Bara läsning |

| Skript i `scripts/simulation/paket_b_steg4/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [common.py](../scripts/simulation/paket_b_steg4/common.py) | Sökvägar och ordningen i Lakebase (Karls val V11) | Ingen |
| [survey.py](../scripts/simulation/paket_b_steg4/survey.py) | Översikt över vad nästa stängning gör med steg 4: standardstarter, ärenden `payout_review`, planer, delningar och rätt enligt plan. Fungerar också före migrationen | Bara läsning (`READ ONLY`); skriver inga personuppgifter. Körd i Lakebase 2026-11-29; stoppar tills månaden är slut |
| [verify.py](../scripts/simulation/paket_b_steg4/verify.py) | Kontroll efter steg 4:s migration: tabellerna och villkoren, det ingående läget och stängda månader orörda, ledger-utdraget, agenträttigheter och radantal mot backupen | Bara läsning. Körd i Lakebase 2026-11-29: 11 av 12, eftersom radantalskontrollen inte räknade arkivtabellerna (`flows` m.fl.); rättat samma dag |

| Skript i `scripts/simulation/paket_b_steg5/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [common.py](../scripts/simulation/paket_b_steg5/common.py) | Sökvägar och ordningen i Lakebase (Karls val W12) | Ingen |
| [survey.py](../scripts/simulation/paket_b_steg5/survey.py) | Översikt över vad nästa stängning gör med steg 5: standardplaner, beloppsbeslut, månadsrätter, debitering, bolagsstöd, ej finansierat, skuld och bolagskonto, innehållna premier och kontrollerna. Fungerar också före migrationen | Bara läsning (`READ ONLY`); skriver inga personuppgifter. Provad på en lokal SQLite-kopia; körd i Lakebase 2026-11-29, stoppar tills månaden är slut |
| [verify.py](../scripts/simulation/paket_b_steg5/verify.py) | Kontroll efter steg 5:s migration: tabellerna och villkoren, det ingående läget och stängda månader orörda, bolagskontot och skulden, ledger-utdraget, agenträttigheter och radantal mot backupen | Bara läsning. Körd i Lakebase 2026-11-29: 13 av 14, eftersom radantalskontrollen inte räknade arkivtabellerna; rättat samma dag |
| [compare_main.py](../scripts/simulation/paket_b_steg5/compare_main.py) | B-052: novembers stängning med main:s och branchens kod på samma databas, utan steg 4:s och steg 5:s tabeller och med steg 4:s men utan steg 5:s, med och utan ägare som fyllt 66 | Bara lokal SQLite i en tillfällig mapp; `--main` är en utpackad kopia av main. Rör ingen delad databas |

| Skript i `scripts/simulation/paket_b_steg6/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [compare_main.py](../scripts/simulation/paket_b_steg6/compare_main.py) | B-052 (X10): novembers stängning med main:s och branchens kod på samma databas utan steg 6:s tabeller, i lägena `steg3`, `steg4`, `steg5`, `steg5-ung` och `steg5-66` | Bara lokal SQLite i en tillfällig mapp; `--main` är en utpackad kopia av main. Rör ingen delad databas |

| Skript i `scripts/simulation/paket_b_steg7/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [survey.py](../scripts/simulation/paket_b_steg7/survey.py) | Översikt före steg 7:s migration och nästa stängning: personer med status `deceased` och deras delar och anspråk; efter migrationen besked per läge, avräknade delar, återföringar och öppna ärenden; med `--month` stängningens avräkningar, poolen och kontrollerna | Bara läsning (`READ ONLY`); skriver inga personuppgifter. Körd i Lakebase 2026-11-29: 0 avlidna |
| [compare_main.py](../scripts/simulation/paket_b_steg7/compare_main.py) | B-052 (Y13): novembers stängning med main:s och branchens kod på samma databas utan steg 7:s tabeller, i steg 6:s fem lägen och `steg6` och `steg6-avliden`; `--write-shape` skriver main:s form till `main_shape.json`, som regressionstestet låser | Bara lokal SQLite i en tillfällig mapp; `--main` är en utpackad kopia av main. Rör ingen delad databas |

| Skript i `scripts/simulation/paket_b_steg9/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [common.py](../scripts/simulation/paket_b_steg9/common.py) | Sökvägar, datum och ordningen i Lakebase (B-057 Q5) | Ingen |
| [add_population.py](../scripts/simulation/paket_b_steg9/add_population.py) | De 35 nya personerna med fribrev och syntetisk startpremie (`simulation.pension_population`) | Bara läsning (`READ ONLY`) utan `--apply`; `--apply` kräver `--backup` och granskningssumman. Körd i Lakebase 2026-11-29 |
| [reopen_ledger.py](../scripts/simulation/paket_b_steg9/reopen_ledger.py) | Journalens nya ingående läge per 2026-10-31 (`services.ledger_reopening`); det gamla lägets sammanställning sparas i körloggen | Som ovan. Stoppar om någon månad är stängd. Körd i Lakebase 2026-11-29; körloggen `reopen_ledger_postgresql.json` är `--replaced` för `verify.py` |
| [pensioners.py](../scripts/simulation/paket_b_steg9/pensioners.py) | Pensionärernas delning, begäran och planer, skatt och konto samt bolagsinsättningen, i faserna `split`, `start`, `inputs` och `capital` | Som ovan; `split` före novembers stängning, övriga efter. `split` körd i Lakebase 2026-11-29, `start`, `inputs` och `capital` 2026-12-06 |
| [company_capital.py](../scripts/simulation/paket_b_steg9/company_capital.py) | Efter punkt 7: G1 för E_min per 2026-11-30 (`review`), påfyllningen av bolagskontot med 10 000 000 kr (`deposit`) en ny E_min efter insättningen (`rerun`) och stängningen av kapitalärendet (`close-case`) | Granskning som standard; `--apply` med backup, granskningssumma och Karls OK |
| [adopt_avk_december.py](../scripts/simulation/paket_b_steg9/adopt_avk_december.py) | AVK-SIM-2026-03 för december med syntetisk sats (`--rate`, beslutad +0,002 enligt tillägget till B-057) | Som ovan; `--apply` tidigast 2027-01-01. Inte körd i Lakebase |
| [preview_december_close.py](../scripts/simulation/paket_b_steg9/preview_december_close.py) | Prognos för decembers stängning med AVK-serien ur granskningen, innan den är antagen | `READ ONLY`, inget `--apply`. Ersätter inte granskningen med `close_month.py` |
| [verify.py](../scripts/simulation/paket_b_steg9/verify.py) | Q10:s kontroller efter varje punkt: beståndet, startläget, novembers stängning, planerna, insättningen och decembers månadsrätter med skattefacit | Bara läsning |
| [review_cases.py](../scripts/simulation/paket_b_steg9/review_cases.py) | Genomgång av ärendena `payout_review` från novembers stängning: försäkring, 66-årsmånad, kapital C, plan i december, begäranden och skrivningar med ärendenumret | Bara läsning. Körd i Lakebase 2026-12-06 |
| [close_pensioner_cases.py](../scripts/simulation/paket_b_steg9/close_pensioner_cases.py) | Stänger pensionärernas ärenden `payout_review` med `no_action` när uttagsdelen har en plan i december; kohortens ärenden utan plan står kvar | Granskning som standard; `--apply` med backup, granskningssumma och Karls OK. Körd i Lakebase 2026-12-06 (4 ärenden) |

Generalrepetitionen av januari (2026-12-11) kör det som väntar i Lakebase fram till den första utbetalningen på en
kopia i `svc_test`, med simulerade datum. Utfallet står i [rapporten](../scripts/simulation/januari_repetition/RAPPORT.md).

| Skript i `scripts/simulation/januari_repetition/` | Syfte | Sidoeffekt/beroende |
|---|---|---|
| [rehearse.py](../scripts/simulation/januari_repetition/rehearse.py) | Läser in en Lakebase-backup i ett tillfälligt schema i `svc_test` och kör bevakningen 2026-12-15, bankdelen 2026-12-16, decembers AVK och stängning, den första bankfilen med godkännande och kvitton, och standardflödets varv som torrkörning, med periodskripten i processen | Bara `svc_test` och backupen som läses. `DATABASE_URL` sätts till en ogiltig adress under körningen, så Lakebase kan inte nås. Loggarna skrivs till `logs/simulation/januari-repetition/`, och schemat tas bort efteråt om inte `--keep` anges |

## Aktuariedialogens körverktyg, tillbyggnad 2026-11-02

| Skript | Syfte och gräns |
|---|---|
| [migrate_actuarial_workspace.py](../scripts/migrations/migrate_actuarial_workspace.py) | Fyra nya tabeller. Torrkörning som standard; skarp körning kräver backup och databassamordning |
| [import_actuarial_dataset.py](../scripts/analysis/import_actuarial_dataset.py) | Validerar versionsmärkt erfarenhetsdata utan DB-anslutning. Import kräver `--apply`, operatör och motivering |
| [smoke_test_actuarial_dialogue.py](../scripts/diagnostics/smoke_test_actuarial_dialogue.py) | Separat lokal demodatabas; `--run-model` provar katalog, grundläsning, analys, diagram och rapport mot riktig modell inom teamets budget |

Dialogen ansluts till ordinarie webbstart med `--actuary-workspace`.

## Handläggarens samtal, tillbyggnad 2026-12-08 (B-063)

| Skript | Syfte och gräns |
|---|---|
| [migrate_team_conversations.py](../scripts/migrations/migrate_team_conversations.py) | Teamens samtal (`team_conversations`, `team_turns`), tomma. Torrkörning som standard; skarp körning kräver `--apply --backup`, backup och operatörens OK |
| [migrate_change_requests.py](../scripts/migrations/migrate_change_requests.py) | Ändringsärendena i projekt 11 (`change_requests`, `change_request_events`, `change_release_events`), tomma (B-065 AP9). Torrkörning som standard; mot Lakebase kräver skarp körning `--apply --backup`, backup och operatörens OK. `--forhandsmiljo` kör mot kopian i `svc_test` med förseglad miljö och utan backup |

Samtalet ansluts i webben när handläggaragenten och ärendedialogen finns ([handlaggare_dialog.md](handlaggare_dialog.md)).
Se [arbetsväg och drift](aktuarie_dialog.md).

## Typiska arbetsflöden

### Förbereda en ny demomiljö

```mermaid
flowchart TD
    A["setup/create_tables.py: tom miljö får tabeller"] --> B["setup/seed_base_amounts.py: årsparametrar"]
    A --> C["demo/generate_mock_data.py: CSV"]
    C --> D["demo/seed_mock_data.py: personer och arbetsgivare"]
    B --> E["demo/generate_premium_history.py: fiktiv historik"]
    D --> E
    P["Gemensam premiemotor i src/skills/calculation"] --> E
```

Detta är startdata, inte en process för löpande premiehantering. Generatorn använder en
förenklad antagen lönehistorik och ett bestämt historikfönster. Ordinarie handläggning
går genom tjänstelagret, exempelvis `register_salary_report`; den genererar inte premiehistorik.
Setup-/demo-/underhållsverktygen har direkt databasåtkomst för sina avgränsade uppgifter
och är inte fria agentverktyg. Körningar mot delad Lakebase koordineras enligt AGENTS §4.5.

### Uppgradera, återställa eller analysera

- **Uppgradering av befintligt schema:** backup → migrationskontroll/dry-run → migration.
  Följ ordningen i [databasschema.md](databasschema.md); `create_tables` ersätter inte migrationer.
- **Återställning:** välj backup och tom målmiljö → `maintenance/restore_database.py`.
  Återställning använder backupens schema och data; kör inte demo-seed som ersättning för journaler.
- **Analys:** offline-backup → `analysis/analyze_premium_impact.py` → rapport. Ingen ändring i beståndet.
- **Operationsförteckning:** ändrad operation/regel/åtkomst → `documentation/list_operations.py` → `--check`/tester.
- **Beslutsrätt och skydd:** ändrad åtkomst, körpolicy, databasroll eller webbroll → `documentation/list_decision_rights.py` → `operations/check_guardrails.py` lokalt och med `--miljo svc_test`.

```powershell
python scripts/documentation/list_operations.py --check
python scripts/analysis/analyze_premium_impact.py --scenario-ibb 85000
python scripts/demo/seed_mock_data.py --dry-run
python scripts/migrations/migrate_t3_schema.py --help
```

## Namn och historiska hänvisningar

`seed_supabase.py` heter nu `scripts/demo/seed_mock_data.py`: databasen är Lakebase.
Övriga skript har behållit filnamnet men flyttats från `scripts/` till kategorin i tabellen.
Äldre beslutsloggsposter beskriver sökvägarna vid beslutstillfället och skrivs inte om.

`scripts/smoke_test_ai.py` finns kvar som en liten kompatibilitetsingång till
`scripts/diagnostics/smoke_test_ai.py`, eftersom separata demoanteckningar hänvisar till den.
Den innehåller ingen egen AI-logik. Nya instruktioner använder kategorisökvägen.
Gamla schemalagda kommandon och instruktioner utanför repot behöver uppdateras separat.

## Ärendeuppdrag (2026-10-31)

- `scripts/agents/run_case_worker.py --db demo --once|--serve`: hämtar den
  varaktiga kön, följer upp beslut och tillämpar aktiverade dagliga regler.
  Använder AI-lager/harness/tjänstelager och kan göra modellanrop och
  policytillåtna affärsändringar. Policyn `case-work-v3` (B-043, B-063) väljer från 07.00
  högst 5 ärenden per dag: arbetsgivarens nya rapporter och rättelser, inte manuella
  underlag. Inget körs förrän arbetaren startas; i drift `--once` från Windows
  Schemaläggaren. Varje varv skriver en tidsstämplad rad med antal uppdrag att följa upp.
- `scripts/migrations/migrate_case_work.py`: torrkörning mot DATABASE_URL;
  införande kräver `--apply --backup`, backup och databassamordning.
- `scripts/diagnostics/smoke_test_case_work.py --run`: riktig modell, bara
  läsning/beräkning i tillfällig lokal demodatabas; utan flaggan inga anrop.
- `scripts/diagnostics/smoke_test_case_flow.py --run [--db demo|svc_test|lakebase] [--avslag]`:
  hela ärendeflödet med riktig modell – överlämnat ärende, agentförslag, godkännande
  med automatiskt avslut och (med `--avslag`) avslag. Jämför radantal i alla tabeller.
  Demo och `svc_test` är tillfälliga; mot Lakebase krävs märkt verifieringsperson
  (`--pnr`, `--arbetsgivare`, `--lon`), backup och operatörens OK. Utan `--run` bara läsning.
- `scripts/diagnostics/smoke_test_case_schedule.py --run [--db demo|svc_test|lakebase] [--provider]`:
  dagligt urval med levererad policy genom arbetarens varv, godkännande och avslag med
  uppföljning, stoppvägar (schematak, dagens försök, policybyte) och automatisk
  slutbehandling med tillfällig policykopia. Mot Lakebase bara urvalsdelen, efter
  förkontroll, backup och operatörens OK (`--pnr`, `--arbetsgivare`, `--manad`, `--lon`).

Fulla driftgränser finns i [ärendedialogen](arendedialog_och_automation.md).

## När ett nytt verktyg läggs till

Placera det efter användning, inte efter vilken agent som skrev det. Återanvändbar logik
hör hemma i `src/`; håll kommandoradsingången liten. Uppdatera katalogen med syfte,
beroenden och vad kommandot läser/skriver. Vanliga affärsoperationer använder tjänstelagret.
Tester hör hemma i `tests/`. Det historiska migrationsskriptet är uttryckligen märkt legacy.

Sökvägar till repo, `src/`, `.env`, data och backup ska fortsätta fungera när verktyget körs
från sin kategorimapp. Katalogens körordning och dokumentlänkar ska kontrolleras vid flytt.
