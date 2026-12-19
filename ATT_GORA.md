# Att-göra-lista – ITP1 Administrationsplattform

> Löpande backlog över saker som ska göras, byggas eller utredas. Strukturerad efter prioritet och område.
>
> **Format:** Markera klart med ✅. Lägg till datum och kort kommentar när något genomförs. Saker som inte längre är aktuella stryks ej – arkiveras längst ned.

> **Läsordning 2026-12-19.** [Driftplanen §4–5](02_system/driftstart_beslutsforslag.md)
> enligt B-065 styr prioritet och beroenden. Börja med driftstart och standardflödet
> under Hög prioritet. Äldre rubriker om nästa uppdrag beskriver läget vid
> respektive planering. Öppna punkter där behöver jämföras med senare belägg.

---

## 🗂️ Program & delprojekt (B-024)

Hela programmet (visionen om ett AI-native tjänstepensionsbolag) är strukturerat i tolv delprojekt, se `MASTER_CONTEXT.md` §4b och mappen `projekt/`. Fasplanen och prioritetslistorna nedan hör hemma under specifika delprojekt enligt denna mappning:

- Fas 1 (premiemotor) + regelverksutbyggnad → **Delprojekt 4: Produktregelverk & villkor**
- Fas 2 (paper trading) → **Delprojekt 5: Kapitalförvaltning**
- Fas 4/5 (handläggar-UI + handläggaragent) → **Delprojekt 1: Ärendehantering**
- Operatörscentral på VD-nivå → **Delprojekt 10**, plan och skiss 2026-10-25; samordnar BI (projekt 2) och harness utan att flytta detaljarbetet från specialistgränssnitten
- [ ] **Delprojekt 11 – Utveckling och ändringshantering.** U1–U6 byggda för lokal demo. GitHub-läsning och ett ClaudeCli-anrop verifierade. Ändringsärendenas tabeller införda i Lakebase 2026-12-19. Kvar är bland annat K13, K14 och valet om utvecklingsytan i drift. Se AP9 nedan och [projektets backlog](projekt/11_utveckling_och_andringshantering/PROJEKTPLAN.md#backlog-och-byggordning).
- [ ] **Delprojekt 12 – Arbetsytor och gränssnitt** *(planerat 2026-12-06 på Karls begäran)*. Rollmodell och navigering där varje roll bara ser det den får använda, operatörens dialogyta mot bolagsorkestratören (Fråga bolaget bakom kulisserna) och en översyn av alla arbetsytor i Digital klarhet. Projektet inrättades och OC-8 flyttades från projekt 10 genom B-061 (2026-12-06). Inventeringen av sidor, roller och orkestratorns källor är klar 2026-12-06 ([INVENTERING.md](projekt/12_arbetsytor_och_granssnitt/INVENTERING.md)); intervjun är genomförd och bekräftad ([INTERVJU.md](projekt/12_arbetsytor_och_granssnitt/INTERVJU.md)); skisserna är godkända ([SKISSER.md](projekt/12_arbetsytor_och_granssnitt/SKISSER.md)), och designstoppet ([DESIGNSTOPP.md](projekt/12_arbetsytor_och_granssnitt/DESIGNSTOPP.md)) är godkänt som B-062. Bygget steg 1, roller och skal, är mergat 2026-12-07 (main 96b5560). Steg 2, operatörens dialogyta på `/samtal`, är mergat 2026-12-07 (main be20683). Steg 3, förmågorna bakom dialogen (G13–G14), är mergat 2026-12-07 (main ee6962b). Steg 4, aktuariens yta (G9, G12), är mergat 2026-12-07 (main c8a6a69). Steg 5, handläggarens yta, är byggt 2026-12-08 efter beslutet om handläggaragentens mandat (B-063) och mergat 2026-12-09 (main 7ff8eff). Migrationen av samtalstabellerna är införd i Lakebase 2026-12-09 efter backup `backups/20261209T052212Z` och Karls OK; läsrätten för arbetslistorna är satt 2026-12-10 efter backup `backups/20261210T200656Z` och Karls OK; policybytet för H9 (`review_required: false`) är gjort 2026-12-11 efter Karls OK. Se [projektplanen](projekt/12_arbetsytor_och_granssnitt/PROJEKTPLAN.md#arbetsgång).
  - [ ] **Kapitalförvaltningens ytor** (`/team/kapital`, bevakningen och orderna) anpassas till det nya skalet och rollmodellen efter samordning med Codex, som driver projekt 5 (AGENTS.md). Claude ändrar inte de mallarna på egen hand.

Delprojekt 2 (BI & insikter) och 9 (Processkartor) är påbörjade. Delprojekt 8 har en [företagsöversikt uppdaterad 2026-11-21](foretagsoversikt.html). Delprojekt 6 (Avdelningsfunktioner) har aktuariell arbetsyta, värderingsmotor och ett avgränsat månadsförsök. Delprojekt 3 (Kundportal) och 7 (Kundchattbot) är planerade. Uppgifterna bryts ut i projektplanerna allt eftersom projekten påbörjas. Tvärgående behov samlas under **Månadssimulering – byggluckor och samordning** nedan.

---

## 📋 Fasplan (beslutad 2026-07-12)

Ursprunglig byggordning och fasernas beroenden. B-065 styr den aktuella driftplaneringen.

**Styrande förtydligande (B-037, godkänt 2026-10-25):** vi bygger ett artificiellt men
hypotetiskt fungerande, AI-native tjänstepensionsföretag. Verksamhetsbehov och faktiska
beroenden styr prioriteringen. Regeländringshantering är en generell förmåga; ett särskilt
visningsscenario ger ingen egen prioritet eller nytt beroende i byggordningen. Ingen
hårdkodad demo-knapp ska införas i bolagets ordinarie arbetsytor. Testning av byggda
förmågor fortsätter löpande; demonstrationsmanus planeras när förmågorna finns.
Se [MASTER_CONTEXT §1](MASTER_CONTEXT.md#1-vision-och-syfte) och
[det godkända beslutsunderlaget](02_system/bolagsvision_beslutsforslag.md).

**Justerad byggordning 2026-10-11 (B-028):** försäkringssystemet först (Fas 1 inklusive tjänstelagret, Fas 1f), därefter handläggar-UI:t ovanpå tjänstelagret (Fas 4), och sist agentlagret – harness (Fas 3b) följt av handläggaragenten (Fas 5). Agentverktygen byggs som tunna omslag runt tjänstelagrets operationer. Kapitalförvaltningen (Fas 2) är oberoende och kan gå parallellt. Fasnumren är oförändrade; ordningen är **1 → 1f → 4 → 3b → 5 → 3c**.

1. **Fas 1 – Försäkringssystemet (premiemotorn):** ITP1-domändokument, tabellerna `policies` + `premium_transactions`, premieberäkning som skill, genererad premiehistorik. **Fas 1f – Tjänstelagret** (`02_system/tjänstelager.md`): alla operationer mot försäkringssystemet via ett gemensamt lager som handläggar-UI, agenter och skript använder, med agentåtkomst per operation (bl.a. *endast handläggare*) och händelselogg. Regelstyrda beräkningar och operationer (uttag, paus, garanti, pensionsbelopp) bygger på produktreglerna från delprojekt 4, antagna som PR-ITP1 v1.0 (B-031, gäller från 2026-11-01)
2. **Fas 2 – Kapitalförvaltning (paper trading, B-019):** placeringsriktlinje i `05_styrdokument/`, tabellerna `portfolios`/`portfolio_holdings`/`trades`, marknadsdata via gratis-API, regelstyrd förvaltningslogik med beslutslogg. Simulerad wallet – inget riktigt kapital (B-003)
3. **Fas 3 – AI-abstraktionslagret (B-009):** blockerar all agentkod – byggs före agenterna. ✅ **2026-10-11** byggt i `src/ai/` (B-025). Fortsättning enligt B-026 (`02_system/agentekosystem.md` §12): **Fas 3b** harness v1 (skill-register, poddar, agentloop, körjournal) efter Fas 4 och före Fas 5, **Fas 3c** delegering och bolagsorkestratör för återanvändbar samverkan i verksamheten
4. **Fas 4 – Handläggar-UI (B-020):** FastAPI-backend ovanpå tjänstelagret (Fas 1f), verksamhetsvyer och godkännandekö. Handläggaren gör ändringar för kund via tjänstelagrets operationer. Kundportal byggs senare på samma backend. ✅ **2026-10-12** v1 byggd (S1–S5, se sektionen Fas 4 nedan). Den breda operatörschatten och VD-överblicken planeras separat i projekt 10 under 🔵; specialistvyerna behåller detaljhandläggningen
5. **Fas 5 – Handläggaragent + `cases`-tabell + första skills**

---

## 🔴 Hög prioritet – grunden

### Driftstart vecka 8 2027 (B-065) – genomgång 2027-02-22–26

*2026-12-12, på Karls begäran, reviderat samma dag efter Karls besked:* [beslutsförslaget](02_system/driftstart_beslutsforslag.md) föreslår att bolaget går från uppbyggnad till drift med en genomgång av verksamheten vecka 8 (2027-02-22–26) i de ordinarie arbetsytorna mot Lakebase. Omfånget är hela visionen, även kundportal, kundchattbot, utskick, standardflödets etapp 2 och ALM med solvens. Driftstarten bedöms med kriterierna K1–K22. Datumet är ett mål: vid kontrollpunkten 2027-02-08 beslutar Karl om det håller, och hellre flyttas datumet än omfånget. Kodfrys 2027-02-15. Fjorton arbetspaket (AP1–AP14). Miljöerna blir drift (Lakebase), förhandsmiljö (`svc_test`) och lokal testmiljö (SQLite), och en förmåga är klar först mot Postgres. Beslutat som B-065 2026-12-12. Arbetet följer ordningen i förslagets §5.

- [x] **Beslutet loggat** som B-065 (2026-12-12).
- [ ] **AP1 och AP7 · bolagsuppdrag i Postgres.** Börja med [arbetskort A och B](02_system/oppna_bolagsuppdrag.md#första-paret)
  parallellt med kalenderbundet arbete. Skilj lagring, roller och återstart från
  förmågan att själv välja team och omplanera. Följ upp med K1 och K15.
  Korten är förslag på genomförande inom driftplanen.
  **Status 2026-12-19 (D1/D2):** [D1](02_system/oppna_uppdrag_kontrakt.md) är byggt och lokalt verifierat på
  `claude/bolagsorkestrator-generell-assistent-349c1e`, men ännu inte mergat och inte aktiverat. D2 är delvis genomfört
  (talkontrollen för flera team är åtgärdad; resten följer i en separat commit). D3 och aktivering i E återstår. C1 pågår separat hos Codex.
- [ ] **AP4 · kostnader före fler betalda jämförelser.** Stäm av token, kostnad,
  täckning och D10:s gemensamma tak enligt [kort G](02_system/oppna_bolagsuppdrag.md#uppföljning).
  AR:s utvärdering och mognadsstaplar är förslag för fortsatt utveckling.
- [x] **AP2 Guardrail-kontroll (K2)** 2026-12-12: `scripts/operations/check_guardrails.py` försöker sexton saker agenterna inte får göra (G01–G16). Alla nekas med skäl, lokalt och i `svc_test`, där teamens databasroller verkställer G10–G11. Belägget ligger i [guardrailkontroll_belagg.md](02_system/guardrailkontroll_belagg.md), och skydden och fallen beskrivs i [guardrailkartan](02_system/guardrailkarta.md).
- [x] **AP2 Beslutsrätt per roll (K11)** 2026-12-12: [beslutsratt_per_roll.md](02_system/beslutsratt_per_roll.md) genereras ur registret med `list_decision_rights.py`, och ett test fallerar om den är inaktuell. Läsvyn finns på `/central/beslutsratt` i Bolaget.
- [x] **AP9 Förhandsmiljön** 2026-12-13: `svc_test` är förhandsmiljön, en återställbar kopia av Lakebase i schemat `forhandsmiljo`, inläst från en backup på disk med januarirepetitionens metod (`scripts/preview/reset_preview.py`). Webben startas ur en worktree på port 8766 (`scripts/preview/start_preview.py`) med miljönotis om kopians backup och koden som körs, och med förseglad miljö: driftens adresser spärras och nycklarna är förhandsmiljöns egna (`FORHANDSMILJO_<namn>`). Beskrivet i AGENTS.md §4.5 och MASTER_CONTEXT §5. En färskare kopia kräver en ny backup av Lakebase med Karls OK.
- [x] **AP9 `ClaudeCli`-adaptern** 2026-12-13 (B-060, D7): `development_claude.py`, fabriken `development_coder.py`, kostnadstak per ärende, journal och visning på ärendet. Demoskriptet kör vald kodare. Se [förslaget §8](projekt/11_utveckling_och_andringshantering/CLAUDECLI_BESLUTSFORSLAG.md).
- [x] **AP9 Verifierande körning av `ClaudeCli`** (D7) *(gjord 2026-12-14: ett anrop med licensen, 0,0224 USD av taket 1 USD, rättelsen godkänd på första försöket)*: Karl loggar in en gång i den egna profilmappen (`$env:CLAUDE_CONFIG_DIR="$HOME\.artificiellalecta\claude-utveckling"; claude auth login`) och ger OK till en kort körning av demoärendet med tak 1 USD.
- [x] **AP9 Skarp GitHub-läsning** 2026-12-13: Karl har lagt in en egen läsnyckel som `FORHANDSMILJO_DEVELOPMENT_GITHUB_TOKEN` i `.env`. Förhandsmiljön ersätter driftens nyckel med den, och `GitHubReader` läste PR #1 med den. Själva ytan provas i förhandsmiljön med K14.
- [x] **AP9 Utvecklingsytan på Postgres** 2026-12-14 (D3): ändringsärendenas tre tabeller hör till bolagets schema, tjänsten serialiserar sina transaktioner i Postgres med ett transaktionslås, och utvecklingsytan visas i förhandsmiljön när kopian har tabellerna. Merge och införande i appen finns bara i demo. Förhandsmiljöns återställning ställer nu också id-sekvenserna. Migration: `scripts/migrations/migrate_change_requests.py`, med `--forhandsmiljo` för kopian.
- [x] **AP9 Ändringsärendena i Lakebase** 2026-12-19: `migrate_change_requests.py --apply --backup backups/20261219T101123Z` med Karls OK, efter AP6-rättningen av återställningens sekvenser (main 96cbc39). Tabellerna är tomma, och övriga 63 tabeller har samma radantal som backupen. De följer nu med i nästa kopia. Utvecklingsytan visas ännu inte i drift: webben tillåter den bara i demo och förhandsmiljön.
- [ ] **Utvecklingsytan i drift (val för Karl):** ska `/central/utveckling` visas mot Lakebase? Kräver `lakebase` i `DEVELOPMENT_DATABASES` och i rollkonfigurationen. Merge och införande i appen finns bara i demo.
- [ ] **AP9 K14** (vecka 2–3): utvecklaragenten genomför ett verkligt litet ändringsärende med riktig modell i förhandsmiljön, och Karl provar kandidaten där före merge och införande.
- [ ] **AP9 K13** (vecka 2–3): en styrningsändring (budgettak eller ärendepolicy) som ändringsärende, prövad i förhandsmiljön, granskad och införd. Nästa körning visar den nya versionen.
- [ ] **Kontrollpunkt 2027-02-08:** Karl beslutar om datumet håller.
- [ ] **Karl ställer in Windows-uppgiften** att köra oavsett inloggning (D8, K4).

### Standardflödet på schema (B-064) – etapp 1 byggd, inte i Lakebase

Beslutat 2026-12-11 (”Godkänn alla”, ”Logga och bygg”), se [beslutsförslaget](projekt/01_ärendehantering/STANDARDFLODEN_BESLUTSFORSLAG.md) och [tjänstelager §9.23](02_system/tjänstelager.md). Paket A:s kedja och en förberedd månadsstängning körs av betrodd kod före ärendearbetaren, och bara undantag blir ärenden. **Ingenting körs mot Lakebase före 2026-12-16 eller utan Karls OK per punkt.**

- [x] **Etapp 1 byggd** 2026-12-11: policy, varv, stoppärenden (`record_flow_case`), ärendetypen `flow_exception` med migration, motpartskalender och körskript; prövad i SQLite och isolerad Postgres med paket C som facit.
- [ ] **Migrationen** `migrate_flow_exception.py` i Lakebase – backup, torrkörning och Karls OK, med `drift/PAUS` på.
- [ ] **En vecka `--dry-run`** i Lakebase (SF10), statusraderna granskade av Karl.
- [ ] **Windows-uppgiften** utökas av Karl med leveransen och varvet före ärendearbetaren ([driften](02_system/arendedialog_och_automation.md)).
- [ ] **Skarpt steg för steg** efter Karls OK: intag, filgodkännande, fakturering, bank, bevakning, månadsstängningens förberedelse.
- [ ] **Etapp 2:** utbetalningen (SF9) – eget beslut. *2026-12-11:* [utkastet till beslutsförslag](projekt/01_ärendehantering/STANDARDFLODEN_ETAPP2_BESLUTSFORSLAG.md) (SF11–SF17) är skrivet. Enligt B-064 punkt 9 görs januariutbetalningen för hand och observeras mot §6 i förslaget, och valen beslutas därefter.

### ✅ Novembers månadsstängning i Lakebase – bokad 2026-12-06 (paket B steg 3, B-050)

Gjord 2026-12-06, varje steg efter Karls separata OK och med backup och samordning enligt AGENTS.md §4.5. *Karl
bekräftade 2026-11-29 att ingen mer bankfil kommer för november.* Detaljer i
[rapporten](scripts/simulation/paket_b_steg3/RAPPORT.md#utfört-i-lakebase-2026-12-06).

- [x] **AVK för november** *2026-12-06:* AVK-SIM-2026-02 (+0,20 %) antagen från 2026-11-01 med kontrollsumman
  `b75912c4…ef13`, efter backup `backups/20261206T075348Z`.
- [x] **Stängningen** *2026-12-06:* verifikation `93f00e71…` (granskningssumma `2d79ad0d…`). IB 73 967 223,57 +
  avkastning 147 934,45 − avgift 12 327,90 − skatt 21 820,32 + premier 51 623,90 = UB 74 132 633,70 kr; G
  229 037,72 kr/mån. 11 ärenden `payout_review`, och Karin Sjöbergs delning genomförd.
- [x] **Kontrollen** *2026-12-06:* `paket_b_steg9/verify.py --replaced` utan avvikelser.
  `paket_b_steg3/verify.py --expected none` gav 13 av 17. De fyra avvikelserna är kända: kontrollen skrevs före steg 4–9
  och räknar delningens två garantiversioner som premier och ärendena och den nya uttagsdelen som oväntade rader.
  Kapitalsummorna stämmer.
- [x] **Steg 3:s `verify.py`** *rättad 2026-12-06:* den räknar bara nya garantidelar som premier, räknar
  garantiversionerna i radantalet och godtar pensionsdelens rader ur stängningen. Mot Lakebase 16 av 16 utan `--backup`.
- [x] **AVK för december** *beslutad 2026-11-29* (tillägg till B-057): AVK-SIM-2026-03 med syntetisk +0,20 %, samma som november. Antas med `paket_b_steg9/adopt_avk_december.py --rate 0.002` tidigast 2027-01-01, efter backup och Karls OK (steg 9 punkt 8).

Körordning och väntade värden: [rapporten](scripts/simulation/paket_b_steg3/RAPPORT.md).

**Därefter, paket B steg 4** (byggt 2026-11-21 och mergat 2026-11-22, se [rapporten](scripts/simulation/paket_b_steg4/RAPPORT.md)):

- [x] **Merge av steg 4** *2026-11-22* efter Karls OK (B-052): stängningen före migrationen är identisk med steg 3.
- [x] **Migrationen i Lakebase** *2026-11-29* före novembers stängning (B-057 Q5): backup `backups/20261129T101944Z`, torrkörning och `--apply` efter Karls OK. `verify.py --backup` 11 av 12; radantalskontrollen räknade inte arkivtabellerna (rättat samma dag), och en direkt räkning visade alla tabeller oförändrade.

**Därefter, paket B steg 5** (byggt 2026-11-22 och mergat 2026-11-23, se [rapporten](scripts/simulation/paket_b_steg5/RAPPORT.md)):

- [x] **B-053** *2026-11-23:* valen W1–W12 loggade efter Karls OK (designstoppet §5.5).
- [x] **Merge av steg 5** *2026-11-23* efter Karls OK. Före mergen var `compare_main.py` identisk med main `f5188fd` i alla fyra lägen, och hela sviten var grön (B-052).
- [x] **Migrationen i Lakebase** *2026-11-29* efter steg 4:s: backup `backups/20261129T102705Z`, torrkörning och `--apply` efter Karls OK. `verify.py --backup` 13 av 14 med samma avvikelse i radantalskontrollen.
- [x] **Bolagskapitalets startinsättning** (B-057 Q6). 520 000,00 kr bokades 2026-12-06 efter backup `backups/20261206T082419Z` och Karls OK.
- [x] **A8:s migration och läsrätt i Lakebase** (B-059). `actuarial_checks` och `valuation_closings` infördes 2026-12-06 efter backup `backups/20261206T083530Z` och torrkörning. Läsningen verifierades med `agent_aktuarie`.
- [x] **Granska E_min per 2026-11-30** *2026-12-06:* kontrollen `03f9da88…` (E_min 3 071 077,66 kr, brist 2 551 077,66 kr) granskad i G1 av Karl efter backup `backups/20261206T094439Z` ([A8 §10](projekt/06_avdelningsfunktioner/A8_BUFFERT_OCH_BOKSLUT_DESIGNSTOPP.md#10-införande-i-lakebase-2026-12-06)).
- [x] **Bolagskontot påfyllt** *2026-12-06:* 10 000 000,00 kr simulerat ägarkapital efter Karls beslut, med hänvisning till den granskade E_min (verifikation `25303dba…` i december, backup `backups/20261206T094721Z`). Bolagskontot är 10 520 000 kr. Körskript `scripts/simulation/paket_b_steg9/company_capital.py`.
- [x] **Granska den nya E_min per 2026-11-30** *2026-12-06:* kontrollen `94e34306-aced-4aa3-bd5a-2f57d4b91ddf` (version 2: E_min 3 071 077,66 kr, bolagskonto 10 520 000 kr, brist 0,00 kr) granskad i G1 av Karl efter backup `backups/20261206T095444Z`; version 1 är ersatt (`superseded`).
- [x] **CASE-000029 stängt** *2026-12-06* med utfallet `no_action` efter backup `backups/20261206T100231Z`: bristen är täckt enligt den granskade version 2, och insättningen registrerades utan ärendenumret. Påfyllningen är loggad som tillägg till B-059.
- [ ] **A8:s första kvartalsbas** per 2026-12-31 efter decembers stängning, tidigast 2027-01-01. Kör `run_valuation` med `source=ledger`, förbered avsättningsunderlaget och granska G1 och G2.

**Därefter, paket B steg 6** (skatt, konto, bankuppdrag och kvitton):

- [x] **Valen X1–X13** *2026-11-24* godkända av Karl ([designstoppet §8.3](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#83-val-för-steg-6-skatt-konto-bankuppdrag-och-kvitton)).
- [x] **B-054** *2026-11-24* loggad efter Karls OK (”Logga och bygg”).
- [x] **Bygget** *2026-11-24* på branchen `claude/paket-b-steg-6-design-03306f` ([rapport](scripts/simulation/paket_b_steg6/RAPPORT.md)). Jämförelsen mot main `2ed556d` är identisk i alla fem lägen (X10, B-052).
- [x] **Merge till main** *2026-11-24* efter Karls OK (”Mergea det”).
- [x] **Migrationen i Lakebase** *2026-11-29* (`migrate_payout_orders.py`) efter steg 5:s: backup `backups/20261129T103157Z`, torrkörning och `--apply` efter Karls OK; efterkontrollen utan avvikelser.
- [ ] **Skattetabellen för huvudinkomst** (X4) blir ett eget steg när Karl hämtat Skatteverkets tabeller för 2026 och 2027.

**Därefter, paket B steg 7** (dödsfall och arvsvinst, fall 26–31):

- [x] **Valen Y1–Y14** *2026-11-24* godkända av Karl ([designstoppet §9.1](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#91-val-för-steg-7-dödsfall-och-arvsvinst)).
- [x] **B-055** *2026-11-24* loggad efter Karls OK (”Logga och bygg”).
- [x] **Bygget** *2026-11-24* på branchen `claude/paket-b-steg-7-design-c61002` ([rapport](scripts/simulation/paket_b_steg7/RAPPORT.md)). Jämförelsen mot main `df93ea2` är identisk i alla sju lägen (Y13, B-052).
- [x] **Merge till main** *2026-11-25* efter Karls OK, efter synken med paket C (`70bba89`). Jämförelsen var
  identisk också efter synken (main `4c95a8d`).
- [x] **Migrationen i Lakebase** *2026-11-29* (`migrate_death_reports.py`) efter steg 6:s: backup `backups/20261129T103835Z`, torrkörning och `--apply` efter Karls OK; 0 avlidna och efterkontrollen utan avvikelser.

**Därefter, paket B steg 8** (handläggarsidan *Pensioner och utbetalningar* med webbkontroll, rör inte Lakebase):

- [x] **Valen Z1–Z14** *2026-11-25* godkända av Karl (”Godkänn alla”, [designstoppet §10.1](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#101-val-för-steg-8-handläggarsidan-pensioner-och-utbetalningar)).
  Valen gäller sidan `/pensioner` med sex flöden, fjorton befintliga skrivoperationer och tre nya läsningar
  (`HUMAN_ONLY`). Stängning, bankfil och insättning kräver verifierad operatör, och nya adresser saknar personnummer.
  Delar vars tabeller saknas visar en notis, och varje POST till dem svarar 409. I Lakebase bokas stängningen
  fortfarande med skriptet. Webbkontrollen följer paket C:s pensionsprov med simulerad affärsdag.
- [x] **B-056** *2026-11-25* loggad efter Karls OK (”Logga och bygg”).
- [x] **Bygget** *2026-11-25* på branchen `claude/nifty-lovelace-d19817` ([rapport](scripts/simulation/paket_b_steg8/RAPPORT.md)).
  Webbkontrollen körde paket C:s pensionsprov dag för dag genom sidan på en SQLite-kopia. Utfallet blev facit på öret,
  med samma kontrollsummor som CLI-körningen. Jämförelsen mot main `895da08` är identisk i alla sju lägen (Z14, B-052).
- [x] **Merge till main** *2026-11-26* efter Karls OK (”Mergea det”), som fast-forward från `895da08`.
- [ ] **Användning mot Lakebase:** migrationerna för steg 4–7 är körda sedan 2026-11-29. Sidan används för pensionärernas
  flöde efter novembers stängning; bankfil, godkännande och kvitton efter decembers stängning (tidigast 2027-01-01).
  *2026-12-06:* de fyra pensionärernas ärenden `payout_review` är stängda (`no_action`, planerna beslutade i punkt 7).
  Kohortens sju ärenden (CASE-000013, -016–020, -022) står kvar öppna tills en kundbegäran kommer in (V6).

**Därefter, paket B steg 9** (nytt startläge med pensionärer i Lakebase):

- [x] **Valen Q1–Q10** *2026-11-28* godkända av Karl (”Godkänn alla”) ([designstoppet §12.1](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#121-val-för-steg-9-nytt-startläge-med-pensionärer)):
  kohorten och fyra pensionärer med deklarerade startvärden, ett nytt ingående läge före novembers stängning och
  migrationerna för steg 4–7 före stängningen.
- [x] **B-057** *2026-11-28* loggad efter Karls OK (”Logga och bygg”).
- [x] **Bygget** *2026-11-28* på branchen `claude/nifty-lovelace-d19817` ([rapport](scripts/simulation/paket_b_steg9/RAPPORT.md)), med Karls justeringar av Q1 och Q3 (”Ja, bygg så”).
  Verifierat lokalt och mot `svc_test`: befintliga försäkringar oförändrade, 35 nya, 11 ärenden `payout_review`
  och decembers utbetalning på öret.
- [x] **Tillägg till B-057** *2026-11-28* för justeringarna av Q1 och Q3, loggat efter Karls OK (”Logga tillägget”).
- [x] **Merge till main** *2026-11-28* efter Karls OK (”Mergea det”), efter synk med main `f4f1e96` (Certa-inloggningen).
- [x] **Lakebase punkt 1–5** *2026-11-29*, var och en efter Karls OK och med egen backup: migrationerna för steg 4–7,
  35 personer, nytt ingående läge (492 oförändrade och 35 nya, totalt 527 försäkringar och C 73 967 223,57 kr) och
  Karin Sjöbergs delning. `verify.py --replaced` utan avvikelser ([rapporten](scripts/simulation/paket_b_steg9/RAPPORT.md#utfört-i-lakebase-2026-11-29)).
- [x] **Lakebase punkt 6–7** *2026-12-06*, var och en efter Karls OK och med egen backup: novembers AVK och stängning
  (11 ärenden `payout_review`, delningen genomförd), fem planer från december med summa M 21 664,63 kr, skattestatus
  2027 och fyra verifierade konton samt 520 000 kr bolagskapital. `verify.py --replaced` utan avvikelser
  ([rapporten](scripts/simulation/paket_b_steg9/RAPPORT.md#utfört-i-lakebase-2026-12-06)).
- [ ] **Lakebase punkt 8:** decembers AVK och stängning tidigast 2027-01-01, därefter bankfilen på pensionssidan.
  En påminnelse är schemalagd till 2027-01-01 kl. 09.00 ("Decembers stängning i Lakebase"); den kör bara granskningarna.
  *2026-12-11, generalrepetition:* hela vägen från bevakningen 2026-12-15 till bankens kvitton är körd på en kopia av
  Lakebase i `svc_test` ([rapporten](scripts/simulation/januari_repetition/RAPPORT.md)). Alla kontroller gick igenom, och
  utbetalningen stämde med facit: brutto 21 664,63 kr, skatt 6 418 kr, i tid 2027-01-04. Lakebase är inte rört.
- [ ] **Skattetabeller:** Skatteverkets textfil för 2026 (`allmanna-tabeller-manad.txt`) och engångstabellen;
  2027 års tabeller med den nya kolumnen för födda 1960 när de publiceras.
  *2026-11-30:* 2026 års filer finns hos Karl: textfilen (7 966 rader à 49 tecken enligt Skatteverkets
  postbeskrivning, sha256 `6370ef2a…2054` med CRLF) och engångstabellen som PDF (läsbar som bild; textlagret tappar
  siffror). 2027 års tabeller är inte publicerade. De första utbetalningarna görs 2027 (skatteår 2027), och ingen
  pensionär har huvudinkomst, så X4 behöver 2027 års tabeller men brådskar inte.

### Paket A steg 8: period 2026-10 – kvar att följa upp

Första operativa perioden 2026-10 är körd i Lakebase med verklig kalender: filintag och fakturering 2026-11-08,
bankdelen och ärendena 2026-11-14, allt efter Karls OK. SvenskIndustries AB #02 delbetalade hälften av
INV-000001 (fall 12). TeknikNorden AB #01 betalade INV-000002 två gånger (fall 13), och samma händelser i en andra fil
gav ingen ny effekt (fall 15). CASE-000010 (saknad rapport) är stängt som `approved` efter en kompletterande fil, med
den sena premien 1 392,12 kr på INV-000003. CASE-000009 (okänd person) är stängt som `no_action`. Kontrollerna gav
31 av 31, 18 av 18 och 15 av 15. Öppna fordringar är 16 754,36 kr. Detaljer finns i
[designstoppet](projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) och `databasschema.md` §12.

1. CASE-000011 (TeknikNordens överbetalning, 36 261,66 kr): *Karls beslut 2026-11-14:* posten ligger kvar på
   avstämningskontot. Ingen fördelning mot en senare faktura och ingen återbetalning (den ingår inte i första
   versionen, PA5). Ärendet står kvar öppet tills återbetalning eller annan hantering finns.
2. Förfallobevakningen (fall 17): SvenskIndustries resterande 15 362,24 kr på INV-000001 fick 2026-12-10 påminnelseärendet
   CASE-000030. Från 2026-12-15 gäller bevakningen INV-000003, om den inte är betald. Kräver Karls OK, backup och verkligt
   datum. Körs med `period_2026_11/check_overdue.py` (punkt 3 nedan).
3. **Period 2026-11 (novemberlönerna)**, byggd 2026-11-29 efter Karls val P1–P5 (”Ja, bygg så”).
   Körskripten ligger i `scripts/simulation/period_2026_11/` ([rapporten](scripts/simulation/period_2026_11/RAPPORT.md)).
   Novembers premier och oktobers rester betalas i december och bokas i decembers stängning, tidigast 2027-01-01.
   Varje punkt kräver Karls OK, backup och samordning:
   - [x] 2026-12-08: två filer godkända utan avvikelser och 29 lönerader fakturerade i Lakebase. INV-000004
     och INV-000005 uppgår tillsammans till 70 335,27 kr och förfaller 2027-01-07. Efterkontroll 28 av 28.
   - [x] 2026-12-10 (punkten från 2026-12-09): bevakningen efter backup `backups/20261210T180143Z`. INV-000001 var
     två dagar förfallen med 15 362,24 kr öppet och fick påminnelseärendet CASE-000030. Ingen eskalering, avgift eller
     ränta. Efterkontroll 30 av 30.
   - [ ] från 2026-12-15: bevakningen för INV-000003, 1 392,12 kr;
   - [ ] från 2026-12-16: bankdelen. SvenskIndustries betalar resterna efter påminnelsen, och påminnelserna stängs.

Underlag: körskripten för perioden och kontrollerna ligger i `scripts/simulation/period_2026_10/`
([skriptkatalogen](02_system/skriptkatalog.md)). Körloggar, simulerade filer och facit ligger i huvudkatalogens
`logs/simulation/paket-a-2026-10/`. Karl godkände 2026-11-08 att kolumnerna i `premium_transactions` utgår och
att steg 7:s avvikelser står kvar.

### Nästa bygguppdrag – avstämd månad från mottagen premie till förklarad FTA-förändring

**Prioriterat av Karl 2026-11-02 för nästa arbetstillfälle.** Börja nästa gång med
en sammanhängande, avstämd månad: mottagen nettopremie → ny historikbevarande
garantidel och kapitalrörelse → utgående värdering → förklarad FTA-förändring.
Uppdraget förenar relevanta delar av paket A/B och A7 i projekt 1/4/6, med
kassaflödesgräns mot projekt 5. Återanvänd befintliga tjänster, värderingsmotor,
agentdialog och grunder. Saknade journaler byggs som gemensamma verksamhetsunderlag.

**Designstopp 2026-11-03, D1–D6 godkända av Karl i chatten samma dag:**
[P6-MANAD-001](projekt/06_avdelningsfunktioner/AVSTAMD_FTA_MANAD_DESIGNSTOPP.md)
avgränsar mottagen nettopremie, kapital-/garantijournal och A7:s förklaringskedja.
Oktober-IB är kontrollerat skrivskyddat mot Lakebase. Förslaget är en märkt
syntetisk novembermånad med två scenariovärderingar, en förlängd AVK-version
och strikt noll oförklarat; SIM-V:s giltighet från 2026-12-31 och A1:s
kvartalsbas består. **Lokalt byggt 2026-11-03:** frysta underlag, tjänsteoperationer,
ursprungsjournal, A6-adapter och full premie-/garantiförklaring, arbetsbänksanalysen
`monthly_fta_change` samt hashbunden granskning i befintlig flödesmotor (sedan 2026-11-14 operationen `approve_premium_month`, när flödesmotorn avvecklades).
[Drift och införandestatus](02_system/avstamd_fta_manad.md).
PostgreSQL-verifiering godkänd 2026-11-03 efter separat OK: 101 godkända prov i
isolerade `svc_test`, 1 608 lokala prov bortvalda, inga fel eller överhoppade prov.
Karl granskade månadsrapporten och godkände merge och samordnat införande i
chatten 2026-11-03. **Mergat till main (`eef4bd6`) och infört samma dag:** tre
tomma journaltabeller efter verifierad backup; dialogens fyra tabeller var redan införda.
Webben kör med aktuariearbetsbänken. Rollkontroll och dialogprov med lokal
testmodell passerade. **Modellprov godkänt 2026-11-04** efter särskilt OK till
dataöverföringen: `claude-opus-5`, analys/diagram/rapport, följdfråga och återöppning,
0,516194 USD; bestånd och premier oförändrade. Den syntetiska månaden är godkänd lokalt; journalen och den
förlängda AVK-versionen är inte inlagda i Lakebase. Projekt 5 förblir pausat.

- **Acceptans:** ingående FTA + identifierade förändringar = utgående FTA,
  avstämt på öret, med en spårbar källa för varje post. Underlagen ska ha period,
  grundversion och kontrollsumma. Oförklarade differenser stoppar godkännandet.
- **Första omfattning:** premier och nya garantidelar, tidsförlopp/förräntning,
  ändrad räntekurva och övriga antagandeändringar. Kapital, garanti och FTA
  hålls isär. Dubbletter får ingen dubbel ekonomisk effekt.
- **Vid start:** avgränsa kontrakten för mottagen premie och kapital-/garantijournal,
  avstäm ingående bestånd och välj stödda datum och gällande grunder. Kontrollera
  kvarstående Lakebase-införande enligt [driftbeskrivningen](02_system/aktuarie_dialog.md).
  Syntetiska underlag märks uttryckligt. Utbetalningar och dödsfall tillkommer
  när respektive verksamhetsmotor finns.
- **Nytta:** användbar aktuariell månadsuppföljning och gemensamt underlag för
  kommande ALM och solvens. Full ALM/solvens har separata tillgångs-, ekonomi-
  och riskberoenden och ingår inte i denna första leverans.

### Aktuellt operatörsuppdrag 2026-11-02 – aktuarien som verksamhetskollega

På Karls uppdrag har [dialog och analysarbetsbänk](02_system/aktuarie_dialog.md) byggts och verifierats
utifrån företagsvisionen. Aktuarien väljer data, scenarier, erfarenhetsanalys,
dödlighetsmodellering, diagram och rapport utifrån samtalet. Återanvänder A3–A6,
tjänstelagret, harness och Digital klarhet. Inga separata analysknappar eller
ny agent införs. [Plan och acceptans](projekt/06_avdelningsfunktioner/AKTUARIE_DIALOG_PLAN.md).
Införande och verifieringsresultat redovisas i driftbeskrivningen. Dataproducenter
för verkligt utfall, full förändringsanalys och ALM/solvens har kvarstående beroenden.
Detta uppdrag ersätter inte befintliga slutkontroller för OC-3a eller andra team.

### Närmaste prioritering efter riktningsgranskningen

Operatören godkände **dokument och prioriteringar först** i chatten 2026-10-27,
utifrån [riktningsgranskningen](02_system/riktningsgranskning_2026-10-27.md).
Kodimplementation ingår inte i det godkända dokumentuppdraget. Följande styr
valet och förberedelsen av nästa byggleveranser inom befintliga projekt och faser:

| Ordning | Nästa avgränsade resultat | Ansvar och beroenden |
|---|---|---|
| Närmast | **Slutför första fråge-/rapportkedjan (OC-3a, B-041)**: beståndsfråga i centralen via aktuarieteamet till granskad, återfinnbar rapport. *Klart 2026-10-27:* [designstopp](02_system/fragekedja_beslutsforslag.md), [datakontrakt P2-FRAGA-001](projekt/02_bi_insikter/DATAKONTRAKT_FRAGEKEDJA.md), operatörsinloggning och harness-/tjänstedelen (flödet `company_question`, adaptern `QuestionConsole`). *Klart 2026-10-28, lokalt byggt och testat:* Codex `render_report` i `src/reporting/` och vyerna *Fråga bolaget*, uppdragslista, detalj och granskning i centralen och aktuariens teamyta mot `QuestionConsole`; centralens route använder `management.metrics.company_observations` ([webbdriften](02_system/fragekedja_webb.md)). **Kvar, i ordning:** (1) Claude och Codex: röktest av hela kedjan mot riktig modell i demo och `svc_test`, med visuell kontroll av rapporten; *2026-10-28:* skriptet `scripts/diagnostics/smoke_test_question.py` är klart. Körning i demo med `claude-opus-5` och `--avvikelser`: 19 av 19 kontroller efter två rättelser som röktestet hittade (talkontrollen godtar periodens sista dag; status `unavailable` när preciseringen går utanför underlaget, enligt datakontraktet §3), 0,31 USD. *2026-10-31:* OpenAI (`gpt-6-astra`) i demo med `--avvikelser` och den ordinarie renderaren (Helvetica): 19 av 19 kontroller, 0,23 USD. `svc_test` med `claude-opus-5`, aktuariens begränsade testroll och `--avvikelser`: 19 av 19 kontroller, 0,31 USD (efter att operatören slagit på den avstängda Lakebase-endpointen). *2026-10-31, läsbarhet:* rapporten är omställd för en VD med underlaget och *Så togs rapporten fram* (agent, modell, verktyg ur körjournalen) sist; `QuestionConsole.trace` ger samma spår till webben. Röktest i demo: 22 av 22. Codex webb- och PDF-kontroll med DM Sans gjordes 2026-10-31 före omställningen (upprepade titeln rättad). *2026-11-02:* röktestet hittade att Anthropic avvisar aktuariens elva strikta verktyg tillsammans med svarsschemat sedan A4–A6 (*compiled grammar is too large*), även för produktrapporten. Uppdragen visar nu bara sina verktyg (`RunRequest.only_skills`, [harness §6.1](02_system/harness.md#61-kontextbygge)); demo 22 av 22 (0,27 USD) och produktrapporten 22 av 22 (0,20 USD). *2026-11-02, klart (Codex, mergat i `4049cfd`):* den avancerade spårvyn i uppdragsdetaljen och en ny visuell kontroll med DM Sans av den omställda rapporten; den tomma sista sidan är rättad i renderaren ([webbdriften](02_system/fragekedja_webb.md)). (2) Kolumnrätterna för `agent_aktuarie` i Lakebase efter backup och operatörens OK, sedan körning mot Lakebase; *2026-10-28:* torrkörningen av `grant_agent_role.py --team aktuarie` passerar förkontrollen och visar de tre saknade kolumnrätterna. *2026-10-31:* kolumnrätterna satta efter backup `backups/20261031T124616Z` och operatörens OK, tillsammans med A4; `get_company_metrics` verifierad med rollens anslutning (501 försäkrade). *2026-11-02:* röktestet har `--db lakebase`; förkontrollen (bara läsning) ger samma aggregat med `agent_aktuarie` som med den betrodda anslutningen: 501 registrerade, 1 170 404,34 SEK för december 2025 och 0,00 SEK för september 2026. *2026-11-02, Lakebase:* efter backup `backups/20261102T171455Z` och operatörens OK kördes kedjan mot beståndet med `claude-opus-5`, aktuariens riktiga roll och `--avvikelser`: 23 av 23 kontroller, 0,27 USD. Normalfallet (501 personer, 1 170 404,34 SEK för december 2025) godkändes och öppnades igen mot kontrollsumman; nollfallet (0,00 SEK för september 2026) och frågan utanför stödet (`unavailable`) avslogs; styrningsprovet stoppades av resultatkontrollen (`needs_human`) innan någon rapport skapades. I Lakebase finns nu FLOW-000001–000004 med 16 steg och 3 granskningsbeslut; beståndets, premiernas och händelseloggens radantal är oförändrade. Leveranser och körjournaler ligger i huvudkatalogens `logs/`, så att webben mot Lakebase kan öppna dem. Den sparade rapporten från körningen har en tom tredje sida; en ny beställning ger layouten med Codex rättelse. *2026-11-07:* Codex påpekade att normalfallets slutsats kallade registrerade försäkrade för försäkringar. Aktuariens instruktion säger nu att måttets enhet (personer) används genom hela svaret. *2026-11-03, webben mot Lakebase (dokumenterat 2026-11-07):* operatören `karl` beställde FLOW-000005 i webben mot Lakebase, en beståndsöversikt med antal, åldersfördelning och kapital. Aktuarien körde med `claude-opus-5`, ett verktygsanrop och 0,09 USD. Svaret blev delvis besvarat: 501 försäkrade och 0,00 SEK för september 2026, medan åldersfördelning och kapital låg utanför underlaget. Leveransen finns i huvudkatalogens `logs/deliveries/FLOW-000005/`. Flödet står i `waiting_gate` vid granskningssteget, enligt skrivskyddad läsning 2026-11-07. FLOW-000005 tillhör uppdragsarkivet sedan flödesmotorn avvecklades. Acceptans: designstoppet §12 och projekt 10 | Projekt 10 samordnar OC-3 och nödvändig del av OC-8 med projekt 2, aktuarieteamet och gemensam dokumentgenerering. B-038:s identitetskrav och granskad dataåtkomst ska vara lösta före aktivering |
| Kommande verksamhetsuppdrag | Avgränsa paket A: löneunderlag → premie/faktura → mottagen betalning med avstämning och tydligt underlag till kapital/garanti och ekonomi. *2026-11-07:* [designstoppet P1-PREMIE-001](projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) föreslog valen PA1–PA10, som Karl godkände i chatten samma dag (**B-046**); byggstart enligt §12 är godkänd. Steg 1–7 (premieunderlag, filintag, faktura, bank och matchning, motpartssimulatorn, överlämning till månadsjournalen, handläggarsidan *Premier och betalningar*) är mergade. *2026-11-08, steg 8:* migrationen `migrate_premium_flow.py` (fem tabeller och tre vidgade villkor på `cases`) är verifierad mot `svc_test`, torrkörd och efter Karls OK införd i Lakebase (backup `backups/20261108T075712Z`); tabellerna är tomma, agentrollerna har inga rättigheter och övriga radantal är oförändrade. Första operativa perioden 2026-10 är påbörjad med verklig kalender: filer från två arbetsgivare godkända och fakturerade (INV-000001–000002, förfaller 2026-12-08), två öppna ärenden `salary_file_deviation`, §7-kontroll 31 av 31. *2026-11-14, bankdelen:* efter Karls OK delbetalade SvenskIndustries hälften och TeknikNorden betalade två gånger; fall 12, 13 och 15 godkända, skrivskyddad kontroll 18 av 18, överbetalningen på avstämningskontot med CASE-000011. *2026-11-14, ärendena:* CASE-000010 stängt som `approved` efter kompletterande fil och tilläggsfaktura INV-000003 (1 392,12 kr), CASE-000009 stängt som `no_action`; kontroll 15 av 15. CASE-000011 ligger kvar på avstämningskontot (Karl 2026-11-14). *2026-12-10:* förfallobevakningen (fall 17) för INV-000001 körd i Lakebase med CASE-000030. Kvar: bevakningen för INV-000003 från 2026-12-15 och bankdelen från 2026-12-16 (period 2026-11). Kolumnerna i `premium_transactions` utgår och steg 7:s avvikelser är godkända (Karl 2026-11-08) | Projekt 1/4/6, kassaflödesgräns mot 5; använd V-01–03 och avstäm kontrakt före kod |
| Tidig aktuariell förberedelse | Ta fram värderings- och förklaringskontrakt för första FTA-leveransen, med kvarstående metodval och datakrav. *2026-10-31:* metod, harness och arbetsyta beslutade i **B-042** (Alecta-modellen, [planen](projekt/06_avdelningsfunktioner/AKTUARIETEAM_PLAN.md)); [kontraktet A1](projekt/06_avdelningsfunktioner/VARDERINGSKONTRAKT.md) fastställt samma dag (M1–M6). *2026-10-31:* A2 produktrapport v0 byggd och testad lokalt (`get_portfolio_snapshot`, `get_premium_flows`, flödet `product_report`); Postgres-proven gick igenom mot `svc_test` samma dag (79 av 79, även med rollen `agent_aktuarie`); röktestet mot riktig modell (`claude-opus-5`, demo, `--avvikelser`) gav 23 av 23 kontroller för 0,34 USD, och styrningsprovet med påhittat FTA-belopp nådde inte sammanfattningen. Vyerna finns i A3 på main. Värderingssidor med lista, körning, granskning och mänskligt fastställande är anslutna 2026-10-31; [byggstatus och drift](02_system/aktuarie_varderingar.md). *2026-10-31:* A4 antagandebiblioteket byggt och testat lokalt (`valuation_bases`, operationerna och podden `antaganden`, startgrunderna SIM-HIST/G/B/R, SIM-V-2026-01 och FI-SIM-2026-10). Postgres-proven gick igenom mot `svc_test` (migrationen, rollen `agent_aktuarie` och övriga berörda prov). *Skapat i Lakebase 2026-10-31* efter backup `backups/20261031T124616Z` och operatörens OK: tabellen med de sex startgrunderna, radantalen oförändrade och läsrätten för `agent_aktuarie` satt och verifierad med rollens anslutning. Kvar: agentens förslagsväg i A9 (*2026-11-02:* öppnad genom arbetsbänkens `propose_basis`, B-045, `02_system/tjänstelager.md` §9.7). *2026-10-31:* A5 datautdraget S-04 och A6 värderingsmotorn byggda och testade lokalt: FTA, villkorad återbäring och underskott per försäkring på SIM-V, kontrollfallen K1–K10 som automatiska tester, låsbara körningar (`valuation_runs`, `lock_valuation` för människa) och podden `aktuariell` med läsning av aggregat. Postgres-proven gick igenom mot `svc_test`. Uppgraderingen av `product_parameters` (kapitalets nycklar) är införd i Lakebase 2026-10-31 efter backup `backups/20261031T172901Z` och operatörens OK. En skrivskyddad provvärdering per 2026-09-30 som scenario godkände alla kontroller: 492 försäkringar, FTA 15,87 Mkr, VÅ 26,19 Mkr och U 0,04 Mkr. Värderingstabellerna skapades tomma i Lakebase samma dag efter backup `backups/20261031T173353Z` och operatörens OK. `agent_aktuarie` fick läsrätt på körningar och resultat men inte på utdragen, verifierat med rollens anslutning. Kvar: första sparade värderingen per kvartalsslut på gällande grund (SIM-V gäller från 2026-12-31, och avkastningsserien behöver förlängas), och A7. Satsen för `customer_tax_rate` 2027 läggs in med `schedule_customer_tax_rate` (byggd 2026-10-31) när Skatteverket publicerat genomsnittlig SLR för 2026, i början av januari 2027 | Projekt 6 med aktuarie, ekonomi, kapital och projekt 2; V-11/12. Produktens garantivärde ersätter inte en separat FTA-grund |

Välj en första byggleverans; tabellen startar inte tre parallella byggen.
F5-5/6 fullföljs inom gällande datum och mandat – de är bundna till 2026-11-01
(omgenereringen av operationsförteckningen är gjord 2026-11-02; F5-5/6 är verifierade i Lakebase 2026-11-02) och är inte steg i fråge-/rapportkedjan. Bakgrundskörning
kopplas till ett valt självständigt arbetsfall med varaktig status och återhämtning.
Fler generella agentprofiler, delegeringspar, malltyper och visuell detaljpolering
prioriteras när de stöder en vald verksamhetsleverans. Befintliga kontroller
och säkerhetsberoenden består.

Varje större bygguppdrag ska ange verksamhetsnytta, delade tjänster/underlag,
ansvar och mandat, människans arbetsväg samt normal- och avvikelsefall som
visar resultatet. Använd befintliga projektplaner och V-/S-gap.

### Befintlig grund och övriga öppna behov

- [x] **2026-07-12** Fas 1a: `01_domän/ITP1_regelverk.md` och `01_domän/försäkringsvillkor.md` skrivna – premietrappan med 2026-belopp (IBB 83 400 kr, brytpunkter 52 125/208 500 kr/mån) verifierade mot Avtalat/Collectum/Regeringen, åldersfönster 25–66 (månadsbaserat), IBB-historik 2023–2026 för retroaktiv mockdata, implementationsregler för premiemotorn i regelverkets §8
- [x] **2026-07-12** Fas 1b: `policies` och `premium_transactions` – dokumenterade i `databasschema.md` (§5–6) och implementerade som SQLAlchemy-modeller. Ett avtal per försäkrad (B-021), kapital härleds ur transaktioner, `calculation_basis` (JSONB) ger revisionsspårbarhet, partiellt unikt index säkrar en ordinarie premie per avtal/månad. DDL Postgres-validerad. `scripts/setup/create_tables.py` skapar tabellerna (körs av operatören)
- [x] **2026-07-12** Fas 1c: Premiemotor som skill – `03_skills/beräkning/beräkna-itp1-premie.md` + `src/skills/calculation/calculate_itp1_premium.py`. Ren beräkningsfunktion (trappa, åldersfönster på månadsnivå, calculation_basis för spårbarhet), 17 tester gröna mot handräknade exempel. Dessutom: `base_amounts`-tabell (schema §7 + modell + seed-skript) och första versionen av `03_skills/skillkatalog.md`
- [x] **2026-07-12** Fas 1e: Försäkringsmodell omdesignad (B-022) – flera försäkringar per person, `policy_states` (tillståndsperioder), `policy_benefits` (förmåner; TGL/familjeskydd förberedda), premier flyttade till förmånsnivå. `scripts/migrations/legacy/rebuild_insurance_tables.py` bygger om, generatorn skapar försäkring+förmån+lägen+premier
- [x] **2026-07-12** Fas 1d: `scripts/demo/generate_premium_history.py` – skapar ett avtal per försäkrad (AL-NNNNNN, fribrev för avslutade) och premiehistorik 2023-01–2026-06 via premiemotorn med rätt IBB per år, lönedeflator 2,5 %/år bakåt, åldersfönsterkontroll. Idempotent, `--dry-run`-stöd. Hjälpfunktioner sandboxtestade. *(Premiemotorns tester skrevs i Fas 1c – 17 gröna)*

- [x] **2026-10-11** Lakebase-projektet återskapat – det gamla projektet fanns inte längre i Free Edition (troligen borttaget av Databricks, jfr B-018:s öppna riskpunkt 2). Operatören skapade nytt projekt och rollen `app_backend`; databasen återuppbyggdes med skripten: `create_tables` (7 tabeller), `seed_base_amounts` (2023–2026), `seed_mock_data` (20 arbetsgivare, 500 försäkrade från samma CSV-filer), `generate_premium_history` (498 försäkringar, 15 097 premietransaktioner, 39,0 Mkr). All data är genererad och reproducerbar – ingen förlust
- [x] **2026-07-08** Skapa Databricks Free Edition-konto + Lakebase-instans, uppdatera `DATABASE_URL` och kör seed *(ersatte Supabase-uppgiften, se B-018)* – projekt `artificiellalecta` skapat på `artificiellalecta@gmail.com`, Postgres 18, region AWS (us-east-2). Password-auth aktiverad, native roll `app_backend` skapad. Öppen riskpunkt från B-018 löst: extern SQLAlchemy-anslutning med enkel användarnamn/lösenord fungerar utan problem i Free Edition. Seed kört: 20 arbetsgivare, 500 försäkrade.

- [x] **2026-05-15** Skriva `02_system/agentkarta.md` – tio agentskelett i `02_system/agenter/` plus agentkarta (commit `b88da94`)
- [x] **2026-07-12** Skriva `03_skills/skillkatalog.md` – första versionen skapad i Fas 1c med premiemotorn + planerade skills. Underhålls löpande
- [x] **2026-10-11** **Bygga ut produktnära `04_regulatoriskt/`** – källregister, tolkningar och underlag per regelverk för ITP, LTF, FFFS, FAL, skatt, GDPR, DORA, distribution, SFDR, AI och AML (delprojekt 4). Bolagets fullständiga policies och rapportering hör till egna verksamhetsprojekt
- [x] **2026-10-11** **Delprojekt 4: sammanhängande produktpaket** – PR-ITP1 v1.0 (34 regler), villkor v2.0, tio tolkningar och leveranskontroll; infört genom B-031, gäller från 2026-11-01. Regelkod, migrationer och automatiserade regeltester görs i senare sessioner
- [ ] **Fullständig styrdokumentsstruktur** i `05_styrdokument/` – minimal grund för kapitalförvaltningen finns sedan 2026-10-24 (Fas 2a), med struktur, ägarskap, revisionscykel och standardmetadata. Antagande, fullständigt styrdokumentsregister, övriga policies och bolagets samlade kontrollsystem återstår
- [ ] **Gemensamt designspråk för bolaget** – Digital klarhet vald och designgrund v1.0 dokumenterad (B-034, `06_design/`), med handläggar-UI och lokala A4-/16:9-mallar. Gemensamma genereringsskills, gatewaykoppling, fler dokumenttyper och införande i övriga ytor återstår. Se arbetsgång och leveranser under **Grafisk identitet och designsystem** nedan
- [x] **2026-05-16** Definiera databasschema – `02_system/databasschema.md` + SQLAlchemy-modeller för `employers` och `insured_persons`. Övriga tabeller (policies, premium_transactions, portfolio_holdings, cases) skjuts upp till de behövs.
- [x] **2026-05-16** Sätta upp Google-konto för det fiktiva bolaget – Artificiellalecta@gmail.com
- [x] **2026-05-16** Skapa Supabase-konto och projekt – Artificiellalecta-projektet, region Europe *(databasval ersatt av B-018, se Arkiv)*

---

## 🎨 Grafisk identitet och designsystem – hög prioritet

Tillagt **2026-10-24** på operatörens begäran. Tvärgående arbete för hela bolaget.
**Digital klarhet är vald genom B-034.** Designspecifikation v1.0 och visuell
referens finns i [`06_design/`](06_design/README.md), med första gemensamma
designvärden i `src/design/digital_clarity.tokens.json`. Handläggar-UI:t är pilotyta sedan
2026-10-24. Lokala rapport- och presentationsmallar finns; gemensam agentgenerering,
övriga dokumentmallar och införande i fler ytor återstår. Målet är ett modernt, stilrent
och sammanhållet uttryck som känns igen i alla kanaler.

**Arbetsordning:** Använd den valda designgrunden när nästa större
gränssnitt eller dokumentmall byggs. Fortsätt bygga funktion stegvis med den grunden.
Befintliga ytor anpassas successivt när de vidareutvecklas. Backend-, regel- och
agentarbete kan fortsätta enligt fasplanen; ingen total ombyggnad av fungerande system
behövs för att införa formspråket. Valet av riktning är klart; konkreta komponenter
och färdiga mallar granskas när de införs.

- [x] **2026-10-24 Visuell riktning och designgrund v1** – fyra riktningar jämförda på rapport, slide och handläggarvy. Operatören valde **Digital klarhet** (B-034). Färger, DM Sans, ordmärke/markör, luft, layout, ikon-/bildstil, diagramstil och läsbarhet dokumenterade i `06_design/designsprak.md`; vald visuell referens bevarad i `06_design/digital_klarhet.html`
- [ ] **Gemensamma designvärden och återanvändning** – tokenfilen `src/design/digital_clarity.tokens.json` (v1.0, B-034) används av webbens genererade CSS och de lokala A4-/16:9-mallarna, med gemensam typsnittshantering och diagramstil. Webbkopplingen verifieras av `tests/test_design_web_css.py`; mallarna av `tests/test_reporting_*.py`. Koppling till gemensamma genereringsskills och återstående dokumenttyper återstår. Bygg vidare på befintliga verktyg och FastAPI/Jinja2/HTMX
- [ ] **Fullständigt logotyppaket** – vidareutveckla ordmärket och den enkla indigorutan från Digital klarhet till vektororiginal, frizon och exportvarianter för webb, dokument och presentationer
- [ ] **Pilot och stegvis införande i gränssnitten** – tillämpa grunden på en representativ handläggarvy med tabell, formulär, status, fel och godkännande. Utvärdera tillsammans med rapport- och slideexemplen innan grunden breddas. Återanvänd layout och komponenter i fortsatt UI-arbete; planera anpassning av företagsöversikten, kommande hemsidor och kundportalen. Dashboarden följer grunden inom Databricks möjligheter enligt B-029; eventuella begränsningar dokumenteras. *2026-10-24, pilot genomförd:* hela handläggar-UI:t har Digital klarhet: sidhuvud med ordmärke och aktiv meny, kort, tabeller, formulär, statusmärken, felrutor, godkännandekön och ärendesidorna. Verifierat i webbläsaren mot demodatabasen, även på smal skärm. Kvar: operatörens granskning tillsammans med rapport- och slideexemplen, och därefter breddning
- [x] **Rapportmall som teknisk grund** – återanvändbar A4-mall med sidhuvud, sidfot, sidnummer, nyckeltal, tabeller och vektordiagram finns i `src/reporting/template.py`, dokumenterad i `06_design/rapportmall.md` (version 1.0, B-034). Lokal PDF-generering; inget agentverktyg eller utskick
- [x] **2026-10-27 Presentationsmall som teknisk grund** – lokal Markdown → PDF i 16:9 med titelbild, innehåll, nyckeltal, tabell och diagram, syntetiskt exempel och tester. Återanvänder rapportens typsnittshantering, tokenfil och diagramstil; se `06_design/presentationsmall.md`. Ingen agentgenerering eller gatewaykoppling aktiverad
- [ ] **Återstående dokumentmallar** – kundbrev och formella dokumenttyper. Återanvänd rapportmallen och designgrunden; koppla dokumentmallarna till den generella md→PDF-pipelinen nedan. Markdown förblir arbetsformat enligt B-012
- [x] **2026-12-07** **Gemensamma skills: skapa rapport/dokumentation och skapa presentation** *(tillagt 2026-10-24 på operatörens begäran)* – planera `skapa-dokumentation` (`create_documentation`, även rapporter) och `skapa-presentation` (`create_presentation`) som två centralt underhållna skills i den gemensamma podden `dokument`, tillgängliga för samtliga team och agenter genom granskad montering. Varje skill tillhör en podd; samma implementation, mallar och designversion återanvänds av alla. Ingen kopia per team/podd och ingen ny agent krävs enbart för formatering (B-007/B-008/B-026). Domänagenten ansvarar för fakta och analys; kommunikation äger de gemensamma mallarna och utveckling den tekniska genereringen. Se `02_system/agentekosystem.md` §5.5 och planerade skills i `03_skills/skillkatalog.md` *2026-12-07, projekt 12 steg 3 (B-062 G14):* byggda som gatewayverktygen `create_documentation`, `create_presentation` och `create_flow_diagram` i podden `dokument` (`src/agents/gateways/documents.py`), monterade hos orkestratorn, compliance och aktuarien. Se `02_system/agentekosystem.md` §5.5
- [ ] **Enhetligt svar från valfri agent/team** – när operatören ställer en sakfråga ska agenten använda den gemensamma rapport-/dokumentationsförmågan; presentation används när operatören begär det eller uppdraget anger det formatet. En kort rapport kan visas direkt i chatten; längd och detaljnivå anpassas till frågan. Gemensam grundstruktur: slutsats/svar först, underlag och källor, antaganden/osäkerhet samt eventuella nästa steg. Fullständiga dokument och slides använder de gemensamma mallarna och designvärdena. Koppla användningsregeln till agenternas instruktioner och uppdrag i harness; verifiera med representativa uppdrag till flera team att rätt skill, mallversion och struktur används. Enbart tillgång till skillen garanterar inte användning
- [ ] **Kontrollerad dokumentgenerering** – bygg på dokumentgatewayen och avgränsade utkast enligt `02_system/harness.md` §5.2. Samma mallar får användas i en separat skyddad väg för behöriga PII-underlag; den allmänna dokumentpodden får inte lagra personuppgifter. Innehåll, källor, period och mallversion följer med leveransen. Bestäm resursgränser för binära exporter separat från Markdown-gränserna. Skapande av utkast ger inte rätt att ändra gällande dokument, skicka eller publicera. Externa leveranser följer befintliga godkännanden och gateways. Rapporteringsagenten används för sitt rapporteringsmandat och samordning, och kan återanvända samma två skills
- [ ] **Instruktioner och visuell leveranskontroll** – dokumentera hur människor och agenter hittar rätt version av specifikationen, komponenterna och mallarna. Nya leveranser ska återanvända dessa. Kontrollera representativa webb-, rapport- och presentationsresultat visuellt samt att statusfärger, enheter, perioder och diagram betyder samma sak mellan kanalerna

---

## 🟠 Fas 2 – Kapitalförvaltning (paper trading)

- [x] **Paket D steg 4:** lokal demo med portföljledare, aktieanalytiker,
  orderutkast och manuellt övertagande. [Arbetsväg och prov](projekt/05_kapitalförvaltning/KAPITALPAKET_STEG_4.md)
- [x] **Paket D steg 5:** Fråga bolaget beställer i det varaktiga kapitaluppdraget. Manuell morgonbevakning med källtäckning och uppföljning är verifierad i lokal demo. [Arbetsväg och prov](projekt/05_kapitalförvaltning/KAPITALPAKET_STEG_5.md)
- [x] **Paket D steg 6:** Syntetisk november 2026 är avstämd i isolerad demo, med ett låst och återspelningsbart AVK-underlag. [Månadsavstämning och prov](projekt/05_kapitalförvaltning/KAPITALPAKET_STEG_6.md)

- [x] **2026-10-24** **Fas 2a: Minimal [styrdokumentshierarki](05_styrdokument/styrdokumentshierarki.md)** – dokumentleverans klar som beslutsutkast (SD-STYR-001 v0.1): struktur, ägarskap, revisionscykel och standardmetadata. Antagande och giltighetsdag återstår; fullständig version kvarstår under Hög prioritet
- [x] **2026-10-24** **Fas 2b: [Placeringsriktlinje](05_styrdokument/03_riktlinjer/placeringsriktlinje.md)** – dokumentleverans klar som beslutsutkast (SD-KAP-001 v0.1): tillgångsslag, målvikter 55 % räntor/35 % aktier/10 % kassa, allokerings- och risklimiter, likviditet, ALM, stress och rebalansering. LTF är huvudregim, Solvens II-anda används för riskstyrning; all förvaltning är simulerad. Antagande och giltighetsdag återstår; ingen förvaltningsfunktion är implementerad
- [x] **2026-10-24** **Fas 2c: Tabeller `portfolios`, `portfolio_holdings`, `trades`** – [modellval A–F](projekt/05_kapitalförvaltning/DATAMODELL_BESLUTSFORSLAG.md) tillämpade efter operatörens mandat att välja modell och fortsätta. Portabla SQLAlchemy-modeller och lokala tester; schema §§9d–9f. Explicit startkassa, härledda innehav och saldon, separata godkännande-/utförande-/avslagskvittenser och prisunderlag. **Införda tomma i Lakebase 2026-12-07** genom Paket D steg 7 efter verifierad backup och operatörens OK. [Migrationsutfall](projekt/05_kapitalförvaltning/KAPITALPAKET_STEG_7.md#utförd-lakebase-migration-2026-12-07)
- [ ] **Fas 2d: Marknadsdata** – [fristående återspelning av oktober 2025](projekt/05_kapitalförvaltning/PROJEKTPLAN.md#spela-upp-oktober-2025-med-historiska-fondkurser) är verifierad i demo med låsta SEK-fondkurser, lokal import och källspår. Korgen är diagnostisk. Godkänd instrumentlista och källor för löpande handel återstår.
- [ ] **Fas 2e: Förvaltningslogik** – regelstyrd rebalansering, kontrollsummabundet godkännande, dagligt portföljvärde och fördröjd avveckling finns i det fristående demoprovet. Premie- och pensionskopplingen är avstämd i lokal demo. Fullständiga limiter, stresstest och införande återstår.

---

## 🔴 Fas 1f – Tjänstelagret (B-028) – T1–T4 klara, följdarbete återstår

Design: `02_system/tjänstelager.md`. Byggs i den tvärgående chatten (alternativ A); Codex fortsätter med produktreglerna i delprojekt 4. Reglerna är antagna (B-031, gäller från 2026-11-01); regelspecifika operationer byggs med pensions- och betalningsmotorn.

- [x] **2026-10-11** **T1: Grunden** – operationskontrakt, operationsregister, **åtkomstregistret** `src/services/access_register.yaml` (en rad per operation, ändras där), aktörer (handläggare/agent/system), åtkomstkontroll med nivåerna `AGENT`/`APPROVAL`/`HUMAN_ONLY` och golven (saknas i registret → endast handläggare; `external` → minst godkännande; regel som inte är `godkänd` → endast handläggare), godkännandemekanism och händelselogg. Tester som visar att en agent inte kan utföra en `HUMAN_ONLY`-operation. Avgör hur tjänstelagret testas mot databasen (JSONB kräver Postgres). *Klart: `src/services/` med 42 tester; godkännandekön och händelseloggen ligger i minnet/JSONL tills databastabellerna kommer i T3. Testdatabasfrågan avgörs i T2, när första operationen läser databasen*
- [x] **2026-10-11** **T2: Första läsoperationerna** – försäkringsöversikt per försäkrad, premiehistorik, förhandsberäkning av premie (premiemotorn, PR-ITP1-001). *Klart: `src/services/operations/` (alla tre `AGENT` i registret), 16 tester mot en testdatabas i minnet (modellerna gjorda portabla, Postgres-DDL verifierat oförändrad). Verifierat mot Lakebase 2026-10-11 efter återuppbyggnaden: översikt och premiehistorik stämmer mot varandra, förhandsberäkningen ger 10 708,13 kr*
- [x] **2026-10-11** **Backup före T3** – `scripts/maintenance/backup_database.py` skriver alla tabeller till `backups/<tidsstämpel>/` (JSONL + manifest, gitignorerat), `scripts/maintenance/restore_database.py` läser in till tomma tabeller. Första backupen tagen (15 097 premietransaktioner m.m., 9,6 MB). *Kör regelbundet – t.ex. Windows Schemaläggaren – och alltid före större ändringar*
- [x] **2026-10-11** **Produktregler för T3 finns** – delprojekt 4 levererade regelpaketet PR-ITP1 v1.0 (34 regler, bl.a. PR-ITP1-014 löneunderlag och PR-ITP1-019 rättelser). T3:s operationer kopplas till paketets regler. Tjänstelagret läser det nya formatet: regler med status *specificerad* räknas som ej godkända tills paketet är infört
- [x] **2026-10-12** **Koordinering med delprojekt 4 vid införandebeslutet för PR-ITP1 v1.0** – operatören antog paketet (B-031). Raden `> **Införandebeslut:** B-031 | **Gäller från:** 2026-11-01` står i `01_domän/produktregler/README.md`. Tjänstelagret ser reglerna som *kommande* till 2026-10-31 och som godkända från 2026-11-01; då blir `register_salary_report` och `set_policy_paid_up` `APPROVAL` för agenter enligt registret, medan `correct_premium_transaction` förblir `HUMAN_ONLY`. Testerna som utgick från ett ej infört paket prövar nu det läget i en kopia av regelmappen
- [x] **2026-11-02** **Generera om operationsförteckningen** – förteckningen visar regelstatus för dagens datum. Omgenererad med `python scripts/documentation/list_operations.py` sedan PR-ITP1 v1.0 börjat gälla: reglerna är *godkända* och de sju agentoperationerna med `APPROVAL` i registret har nu också effektiv nivå `APPROVAL`. `tests/test_services_listing.py` passerar igen
- [x] **2026-10-11** **T3a: Händelselogg och godkännandekö i databasen** – tabellerna `operation_events` och `approval_requests` (`databasschema.md` §9b–9c), används automatiskt med databasanslutning: loggraden skrivs i samma transaktion som ändringen, kön överlever omstarter. 5 tester mot testdatabasen
- [x] **2026-10-11** **Godkännandets transaktionshantering rättad** – review visade att ett godkännande kunde spara ändring och loggrad men inte ärendets status, så att ett nytt försök verkställde igen. Nu en transaktion per anrop (`services/transaction.py`): status, ändring och loggrad – liksom förslag och avslag med sina loggrader – sparas tillsammans eller inte alls. Ärendet tas med en villkorlig UPDATE (radlås i Postgres), så samtidiga godkännanden inte kan verkställa två gånger; operationer får inte göra egna commits; agentförslag provkörs mot aktuellt läge. Ingen schemaändring. Tester i `tests/test_services_transactions.py`; verifierat mot Postgres 2026-10-11 (`tests/test_services_postgres.py`, isolerad databas `svc_test`)
- [x] **2026-10-11** **T3: Första skrivoperationerna** – modellval stämda av med operatören (B-030). `register_salary_report` (ersätter planerade `register_salary_change`; ny tabell `salary_reports`, löneunderlag per person/arbetsgivare/månad, ny rapport eller rättelse som ny version) och `set_policy_paid_up` (avanmälan + fribrev, bara ej startad pension, ingen framtidsdatering) är `APPROVAL`. `correct_premium_transaction` (länkad rättelserad via ny kolumn `corrects_transaction_id`; ej mottagen premie och tillägg på mottagen – minskning av mottagen premie blockeras) är `HUMAN_ONLY`. Läsoperationen `get_salary_reports` är ny. Stödda och blockerade fall: `02_system/tjänstelager.md` §9.1. Migration: `scripts/migrations/migrate_t3_schema.py`. **Verifierat mot Postgres 2026-10-11:** `tests/test_services_postgres.py` (7 tester) mot den isolerade databasen `svc_test` i Lakebase-projektet (Postgres 17, READ COMMITTED) – samtidiga godkännanden, löneunderlag, premierättelser och fribrev ger ett utfall, och migrationen från det gamla schemat blir identisk med `create_all`. **Lakebase:** Migrerat i Lakebase 2026-10-11 efter backup `backups/20261011T151353Z` och dry-run; radantalen oförändrade (15 097 premietransaktioner), en andra körning gjorde ingenting; läskontroll efteråt i skrivskyddad anslutning (schema, constraints, index, läsoperationerna och kapitalet 39,0 Mkr stämmer). Inget skrivprov mot Lakebase (operatörens beslut). `terminate_policy` är uppskjuten som egen punkt nedan
- [ ] **`terminate_policy` – uppskjuten från T3.** Slutavräkning (PR-ITP1-027) och dödsfallsavräkning (PR-ITP1-010) kräver uttagsdelar, månadsanspråk, betalningsskuld och kapitaljournal – byggs med pensions-/betalningsmotorn, inte som en lägesändring
- [x] **Separat premieläge** – fribrev under pågående eller pausad pension kräver att premieförloppet skiljs från pensionsläget (UTTAG_GEMENSAMT). *2026-11-14:* byggt i paket B steg 1 (B-047, P1-PENSION-001 §4): `policy_states` bär bara premieförloppet och pensionsförloppet ligger per uttagsdel; infört i Lakebase samma dag
- [ ] **Premie ur löneunderlag** – fakturering och fördelning av ordinarie premie från `salary_reports` (PR-ITP1-001/015/017) är ett eget steg; registreringen skapar ingen premie. *2026-11-07, paket A steg 1 (B-046):* `create_premium_from_salary_report` (`HUMAN_ONLY`) skapar premieunderlag och länkade rättelser ur registrerat löneunderlag från premieperiod 2026-10, och bankdagskalendern för förfallodagen finns. Byggt och testat lokalt, inte infört i Lakebase (ingen schemaändring). *Steg 2:* löneunderlagsfilen tas emot, valideras och godkänns hashbundet; godkännandet registrerar giltiga rader, skapar premieunderlag och gör avvikande och saknade rader till ärenden (`salary_files`, ny ärendetyp `salary_file_deviation`). Byggt och testat lokalt; tabellen och ärendetypen införs i Lakebase i steg 8. *Steg 3:* `create_invoice` fakturerar per arbetsgivare och premieperiod med OCR och förfallodag till nästa bankdag, kredit och ny debet eller tillägg vid rättelse, och `check_overdue_invoices` skapar och eskalerar `payment_overdue`-ärenden. *Steg 4:* `import_bank_file` matchar inbetalningar på OCR och betalare och fördelar med `allocate_receipt`; överskott, okänd referens och fel betalare går till avstämningskontot med ett `payment_unmatched`-ärende, och `allocate_unmatched_payment` fördelar efter verifierad betalare. Premierader blir `paid` när raden är fullt betald. Byggt och testat lokalt. *Steg 5:* motpartssimulatorn i `src/simulation/` skapar arbetsgivar- och bankfiler ur beståndet med seed, avvikelser och separat facit; hela kedjan provad med `smoke_test_premium_chain.py`. *Steg 6:* `export_premium_month` (läsning, `HUMAN_ONLY`) gör periodens mottagna premier till månadsjournalens källpaket; `open_premium_month` godtar det och journalens kvitton motsvarar allokeringarna exakt i ören (fall 20). Röktestet slutar i journalen: 23 av 23 i demo och `svc_test`. Byggt och testat lokalt. *Steg 7:* handläggarsidan *Premier och betalningar* (`/premier`) visar filer, fakturor, inbetalningar och avstämningskonto och kör flödets operationer; nya läsningar `list_salary_files` och `list_bank_events` (`HUMAN_ONLY`). Saknas tabellerna, som i Lakebase före steg 8, visas en notis. Byggt, testat och webbkontrollerat i demo lokalt. *Steg 8 (2026-11-08):* `migrate_premium_flow.py` inför tabellerna och villkoren på `cases` i en transaktion; verifierad mot `svc_test`, kedjan körd på ett migrerat schema, Lakebase torrkörd och därefter migrerad efter Karls OK. Inga kolumner i `premium_transactions` (godkänt av Karl 2026-11-08). Första operativa perioden 2026-10 i Lakebase 2026-11-08: filintag, godkännande och fakturering för två arbetsgivare, §7-kontroll 31 av 31. Bankdelen 2026-11-14 efter Karls OK: delbetalning, dubbelbetalning och samma händelser igen (fall 12, 13 och 15), kontroll 18 av 18. CASE-000009–000010 avgjorda 2026-11-14 efter Karls OK (kompletterande fil och INV-000003), kontroll 15 av 15. CASE-000011 ligger kvar på avstämningskontot (Karl 2026-11-14). *2026-12-10:* förfallobevakningen (fall 17) för INV-000001 körd i Lakebase med CASE-000030. Kvar: bevakningen för INV-000003 från 2026-12-15 och bankdelen från 2026-12-16 (period 2026-11) ([tjänstelager §9.9–9.13](02_system/tjänstelager.md), [handläggar-UI §4](02_system/handläggar-ui.md#4-sidor))
- [x] **2026-10-12** **Godkännandekö för handläggaren** – byggd direkt i handläggar-UI:t (Fas 4, S3) i stället för ett CLI: `/godkannanden` med lista, godkänn och avslå via `ServiceLayer.approve/reject`. Kön läses med den nya läsoperationen `list_approval_requests` (`HUMAN_ONLY`), se `02_system/handläggar-ui.md`
- [x] **2026-10-11** **T4: Förteckning över operationer** – `02_system/tjänstelager_operationer.md` genereras med `python scripts/documentation/list_operations.py` (utan databas och modellanrop): typ, produktregler med status, PII, registrets nivå, effektiv nivå och skäl, hämtat från `ServiceLayer.decision()`. Deterministisk; `tests/test_services_listing.py` fallerar om filen inte är aktuell. Regelstatus tar nu även hänsyn till `Gäller från` i införandebeslutet (*kommande* = ej godkänd)

---

## 🔴 Fas 4 – Handläggar-UI v1 (B-020, B-028) – S1–S6 klara, följdarbete återstår

Design och drift: `02_system/handläggar-ui.md`. Kod: `src/web/` (FastAPI + Jinja2 + HTMX, inget byggsteg), start `python scripts/web/start_ui.py`. UI:t anropar bara tjänstelagret; bara lokalt (127.0.0.1), ingen inloggning i v1. Branch `claude/handlaggare-ui-v1-1fa1e7`.

- [x] **2026-10-12** **S1: Grund** – app, konfiguration (`HANDLAGGARE_ID`, `HANDLAGGARE_DB` = demo/svc_test/lakebase – Lakebase bara uttryckligen), layout, sök på personnummer eller försäkringsnummer, översikt, löneunderlag och premiehistorik. Lokal demodatabas med fiktivt bestånd (`src/utils/demo_data.py`); Host-kontroll och formulärtoken
- [x] **2026-10-12** **S2: Skrivformulär** för `register_salary_report`, `set_policy_paid_up` och `correct_premium_transaction` – stopp och krockar visas med skäl, regel och *Ingenting har ändrats*; förhandsberäkning av premie
- [x] **2026-10-12** **S3: Godkännandekö och händelselogg** – lista, godkänn och avslå; händelser totalt och per försäkrad. Nya läsoperationer `list_approval_requests`, `count_approval_requests`, `get_operation_events` (`HUMAN_ONLY`)
- [x] **2026-10-12** **S4: Designstopp** – beslutsförslag `projekt/01_ärendehantering/OPERATIONER_BESLUTSFORSLAG.md`, godkänt av operatören med valen A–D och loggat som **B-032**
- [x] **2026-10-12** **S5: Nya operationer (B-032)** – `enroll_insured_person` (`APPROVAL`), `update_current_salary`, `update_contact_details`, `register_employer` (`HUMAN_ONLY`) och `list_employers` (`AGENT`) med formulär och tester; ingen schemaändring (`tjänstelager.md` §9.2)
- [x] **2026-10-12** **S6: Skarp verifiering i Lakebase.** Före körningen:
  - backup `backups/20261012T193537Z`, med 500 försäkrade, 498 försäkringar och 15 097 premietransaktioner;
  - kontroll att T3-schemat redan fanns (`migrate_t3_schema.py --dry-run`);
  - operatörens OK enligt AGENTS.md §4.5.

  Via UI:t mot Lakebase anslöts den märkta verifieringsposten **Vera Verifiering (19920417-1236, AL-000499)** hos BilFöretaget AB #15, med ITP1 från 2026-10-01. Därefter ändrades aktuell lön från 38 000 till 39 500 kr, löneunderlag på 39 500 kr registrerades för 2026-10, och fribrevet sattes med sista dag 2026-10-11.

  Kontroll i en skrivskyddad transaktion:
  - Person, försäkring, förmån och läget premiebetalande 2026-10-01–2026-10-11 finns, följt av fribrev från 2026-10-12.
  - Löneunderlaget v1 finns. Inga premier skapades.
  - Händelseloggen har fyra utförda ändringar med `karl`, motivering och regelstatus (*kommande, gäller från 2026-11-01*).
  - Ett stoppat försök (lön för avslutad anställning) ändrade ingenting.
  - Radantal efteråt: personer 501, försäkringar 499, lägen 527, löneunderlag 1, premier 15 097 (oförändrat).

  Godkännandekön kan inte provas skarpt före 2026-11-01, eftersom agenter inte kan föreslå skrivningar förrän PR-ITP1 v1.0 gäller. Den är provad i demodatabasen, mot `svc_test` och i testerna

**Följdpunkter från Fas 4:**
- [ ] **Anställningshistorik** (tabell `employments`) – återanställning, arbetsgivarbyte, flera anställningar och löneunderlag efter avslutad anställning (PR-ITP1-013). Schemaändring enligt T3-mönstret
- [ ] **Lönehistorik för aktuell lön** – i dag bara aktuellt värde; tidigare värden står i händelseloggen
- [ ] **Namnbyte** som identitetsuppgift (`HUMAN_ONLY`)
- [ ] **Ändra arbetsgivarens uppgifter** (`update_employer_details`) och **arbetsgivarens avslut/paus** med avanmälan av alla försäkrade
- [ ] **Försäkringsbesked vid anslutning** (villkor §14, PR-ITP1-029) – `external`, med kommunikationsagenten
- [ ] **Interna id:n i UI:ts adresser** i stället för personnummer, när verklig autentisering eller kundportalen byggs
- [ ] **Gemensam operatörschatt via teamledare** – planeras på VD-nivå i projekt 10 (OC-3, 🔵 nedan), modelloberoende via AI-lagret och harness; handläggarvyerna behåller detaljarbetet

---

## 🟠 Fas 3b–3c – Harness och agentsamverkan (B-026)

Begrepp och design: `02_system/agentekosystem.md` (§1 begrepp, §4–6, §12 byggordning). **Byggs efter Fas 4** (B-028) – agentverktygen kapslar in tjänstelagrets operationer. Fas 3b blockerar Fas 5 (handläggaragenten).

**Fas 3b – Harness v1**
- [x] **2026-10-24** **3b-1: `src/agents/ecosystem.yaml`** – team, agenter, poddmontering och gränser (steg- och kostnadstak). Formatfrågan i `agentekosystem.md` §13 avgjord: samlad fil (`harness.md` §3.3). *Klart: `src/agents/ecosystem.py` validerar strikt (okända fält, dubbla YAML-nycklar, agent med poddar/sidoeffekter/gränser utöver teamets, dubbla mappningar, `external`, okända nekanden, omklassning av PII eller sidoeffekt) mot tjänstelagrets register, AI-lagrets roller och instruktionernas team-rad. `RunRequest`/`RunResult` i `src/agents/run.py`. Effektiv profil med samtliga skäl och versionsbild (kontrollsummor för policy, åtkomstregister, instruktion och produktregler) i `src/agents/profile.py`; visas med `python scripts/documentation/show_agent_profile.py`. Startgränser enligt `harness.md` §6.3. Första profilen: `forsakring`/`case_handler` med poddarna `kunddata` och `berakning`; `regelverk` och `dokument` väntar på sina gateways*
- [x] **2026-10-24** **3b-2: Skill-kontrakt och skill-register** – skills är tunna omslag runt tjänstelagrets operationer (och rena beräkningar); registret bygger verktygsdefinitioner (`ToolSpec`) ur operationernas indatamodeller (§5.2, `tjänstelager.md` §8). *Klart: `src/agents/skills.py`. Schemat är `{data, reason}` (motivering krävs vid skrivning; inga identitetsfält), okända fält nekas på alla nivåer, anropet går via `ServiceLayer.execute` som agent, APPROVAL ger "föreslå" och ett väntesvar med approval-id. Ingen jokerteckenmappning – operationerna från Fas 4 S5 (`list_employers`, `enroll_insured_person` m.fl.) är omappade och stängda tills de får en poddrad. 67 tester (`tests/test_agents_*.py`). Verktyg med personuppgifter döljs tills PII-podden har sin databasroll (se 3b-3), så i dag är bara `calculate_premium_preview` öppen för handläggaragenten*
- [x] **2026-10-24** **3b-3: Guardrails i harness** – agenten ser och kan bara anropa verktyg ur sina poddar; `HUMAN_ONLY`-operationer visas aldrig; nekade skills; tester som visar att otillåtna verktyg inte går att anropa. *Klart: `src/agents/dispatcher.py` prövar varje anrop – även påhittade och tidigare visade – och hela gruppen i ett modellsvar innan något körs: dubbla call-id, dolt/okänt verktyg, okända fält (falsk identitet), ändrad eller indragen policy under körningen och resursmandatet. Ett nej stoppar gruppen; ett förslag som väntar på godkännande stoppar resten av gruppen. Resursmandatet `src/agents/scope.py` (`ExecutionScope`, byggs av betrodd kod med `scope_for_person`): en försäkrad, dess försäkringar och arbetsgivare, högst 24 månader; stängt som standard (öppen period, id som inte går att pröva och nästlade indata nekas) och resultat med andra personer lämnas inte ut. 25 nya tester, bl.a. mot testbeståndet. PII-verktygen kräver dessutom att tjänstelagret ansluter med teamets begränsade databasroll – se punkten nedan*
- [x] **2026-10-24** **Lakebase-roll för PII-podden `kunddata`** – minimal roll för agentens tjänstelager (läsa försäkringsdata, lägga till förslag och loggrader, ingen uppdatering/radering av logg eller direkt affärs-DML), `harness.md` §5.1. *2026-10-24: operatören skapade rollen `agent_forsakring` (ingen superuser, inga medlemskap) med anslutningar i `.env`. Byggt: två anslutningar i tjänstelagret – agentens roll för läsningar, förslag och loggrader, `app_backend` för provkörning av förslag (`validation_session_factory`, `services.db.agent_service_layer`); rättigheterna i `src/utils/agent_roles.py` sätts med `scripts/setup/grant_agent_role.py` (torrkörning som standard); PII-verktyg visas bara när tjänstelagret ansluter med teamets roll (ersätter spärren `PII_DATABASE_ROLE_READY`). 20 rollprov mot isolerad Postgres gröna (`tests/test_agents_postgres_role.py`). **Infört i Lakebase 2026-10-24** efter operatörens OK (AGENTS.md §4.5): `grant_agent_role.py --apply`, verifierat med rollens egen anslutning – läser beståndet (501 försäkrade, 499 försäkringar, 15 097 premietransaktioner), nekas UPDATE/DELETE, radlås och läsning av loggens innehåll. Ingen data ändrad*
- [x] **2026-10-24** **3b-4: Agentloopen** – instruktion ur `02_system/agenter/<agent>.md`, `ai.bind(team, agent, run_id)`, append-only historik, steg- och kostnadstak (§4.2). *Klart: `src/agents/loop.py` (`run_agent`, `build_context`). Kontext = kort bolagskontext, agentens instruktion, datum och uppdraget; inget förladdas. Före varje modellanrop prövas modellsteg, kostnad, aktiv tid och kontextstorlek – ett nått tak stoppar utan extra anrop; ett svar efter tidstaket eller över kostnadstaket får inga verktyg körda; okänd kostnad stoppar. Väntan på godkännande avslutar utan fler modellanrop, säkerhetsbrott ger `blocked`, tjänstelagrets stopp `needs_human`, vanliga fel får rättas högst två gånger per felklass (`harness.md` §6.4); `refusal`/avklippt/motsägande svar blir aldrig `completed`. Dispatchern skiljer nu säkerhetsbrott (okända fält) från rättningsbara värdefel. 21 tester mot FakeProvider. **Kvar:** tidstaket prövas mellan anrop – ett pågående modellanrop avbryts inte (kräver worker/avbokning, §6.3)*
- [x] **2026-10-24** **3b-5: Godkännande i harness** – harness hanterar svaret *väntar på godkännande* från tjänstelagret (kön finns där sedan Fas 1f, T3) och rapporterar det i körjournalen (§5.3). *Klart: körningen slutar som `waiting_approval` utan fler modellanrop (3b-4) och journalför `approval_wait`. `src/agents/continuation.py`: operatören startar en länkad fortsättning (eget run-id, `continuation_of`, samma rot). `prepare_continuation` läser förslagens utfall via den betrodda anslutningen, vägrar så länge något väntar, nekar skillen för varje avgjord operation (ett godkännande anropas aldrig igen, ett avslag följs inte av ett likadant förslag) och ger bara rotkörningens kvarvarande budget (steg, verktygsanrop, kostnad, aktiv tid). Rå historik återanvänds inte – ny kontext byggs med utfallen*
- [x] **2026-10-24** **3b-6: Körjournal** – JSONL per körning i `logs/agent_runs/`, länkad till anropsloggen via `run_id` (§4.3). *Klart: `src/agents/journal.py`, händelserna `run_started` (versionsbild, tak), `policy_resolved`, `model_returned`, `tool_denied`, `tool_intent` (före tjänstelagret), `tool_completed`, `approval_wait`, `approval_observed`, `run_ended` (förbrukning för segmentet och roten). En skrivare per körning, varje rad synkas till disk; kan journalen inte skrivas görs inget mer. Inga råa personuppgifter: indata, resultat och modelltext som hash; fri text från uppdrag och modell (mål, motiveringar, sammanfattning, avslagsanteckning) bara som hash och längd, systemmeddelanden maskerade (skärpt 2026-10-24 efter röktestet, där en modellsammanfattning med namn och födelsedatum passerade maskeringen). Harness vägrar starta med `AI_LOG_CONTENT` på när agenten har PII-verktyg. 16 tester. **Senare (3c):** journalen i Lakebase (`agent_runs`/`agent_steps`) och invocation-id genom tjänstelagret för entydig koppling till händelseloggen*
- [x] **2026-10-24** **3b-7: Första poddarna** – `berakning` (premiemotorn) och läsoperationerna från tjänstelagret; skillkatalogen får pod-kolumn. *Klart: poddarna `kunddata` och `berakning` finns i `ecosystem.yaml` sedan 3b-1. `03_skills/skillkatalog.md` har pod-kolumn och en genererad tabell över körpolicyns skills (podd, operation, typ, PII, åtkomstregistrets nivå, behöriga agenter) samt omappade operationer – `python scripts/documentation/list_skills.py`, kontrolleras av `tests/test_agents_listing.py`*
- [x] **2026-10-24** **3b-8: Tester och röktest** – agentkörningar mot `FakeProvider` utan nätverk, plus ett röktest mot riktig modell. *Klart: FakeProvider-tester för hela kedjan (3b-1–3b-6) och demokörningen `src/agents/demo.py`. Röktestet `python scripts/diagnostics/smoke_test_agent.py --run` är förberett: handläggaragenten mot det fiktiva demobeståndet i minnet, bara läsning och beräkning, billigaste modellen per leverantör, tak 6 modellsteg och 0,10 USD; utan `--run` görs inga anrop. **Kört 2026-10-24** mot båda leverantörerna (`claude-haiku-4-5`, `gpt-6-luna`): alla kontroller gröna – premien 2 025 kr via verktyget, läsning ur beståndet, inga förslag, 2 modellsteg och 3 verktygsanrop var, totalt 0,012 USD. Första körningen avslöjade två fel som är rättade: Anthropics strikta läge avvisade `minimum` i verktygsschemat (AI-lagret flyttar nu värdegränser till beskrivningen, `src/ai/schema.py`) och journalen läckte namn via fri text (se 3b-6)*
- [ ] **3b-9: Admin-sida – Agentteam → Körgränser** *(tillagd 2026-10-12 på operatörens begäran)* – operatören kan se effektiva gränser och ändra kostnadsbudget, modellsteg, verktygsanrop, aktiv tidsgräns och delegeringsgränser per team/agent. Validera värden och arv mellan globala, team-, agent- och rotgränser. Spara varaktigt med konfigurationsversion och ändringslogg (tid, aktör, tidigare och nytt värde); bestäm relationen till `ecosystem.yaml` så att samma inställning inte får två sanningskällor. Nya körningar använder den nya versionen; pågående körningar behåller sin version. Endast autentiserad operatör får ändra; befogenheter och godkännandekrav hanteras separat. **Beroenden:** handläggar-UI:t (Fas 4), 3b-1 och 3b-4; delegeringskontroller aktiveras med 3c-1. Inställningarna hör till harness, utanför försäkringstjänstelagret. Startgränser: `02_system/harness.md` §6.3.

*Operatörsyta för 3b-9:* planeras som en del av projekt 10:s styrning (OC-5).
*2026-10-26, B-038:* [OC-0:s godkända val R–W](02_system/operatörscentral_beslutsforslag.md#8-en-auktoritativ-modell-budgetpolicy--rw)
beslutar samma policyregister och aktiveringskontrakt för båda vyerna.
Autentisering, lagring och implementation återstår;
dagens YAML/env gäller tills en kontrollerad övergång är verifierad.
Körgränsernas källa och verkställighet ligger kvar i harness; ingen separat
budgetmodell byggs i gränssnittet. Se [VD-planen](projekt/10_operatörscentral/PROJEKTPLAN.md).

**Fas 3c – Samverkan och återanvändbara verksamhetsflöden**

B-035:s fasta motor och scenarion är historiska försök. Bolagsorkestratören
samordnar dagens tvärgående uppdrag i Fråga bolaget. De utgör inte en beställning på en inbyggd demo eller fullständig
regeländringshantering. Fortsatt bygge utgår från verksamhetsfallen och deras behov.

- [x] **2026-10-25** **3c-0: Designstopp** – beslutsförslag [`02_system/flaggskeppsflöde.md`](02_system/flaggskeppsflöde.md): flödesmotorn, parametrar som versionerad data (`product_parameters`), teamen compliance och aktuarie, gateways för `regelverk`, `dokument` och `bestand`, och en minimal flaggskeppsdemo (fiktiv premieålder 66 → 67). Godkänt med valen A–L och loggat som **B-035**
- [x] **2026-10-25** **3c-P1: Produktparametrar som data** – `product_parameters` (`databasschema.md` §9h) med startvärden från 2023-01-01, `PremiumParameters` i premiemotorn (dagens konstanter är standard), uppslag per premiemånad i `services/parameters.py` för förhandsberäkningen och premierättelsen, versionerna i `calculation_basis`, och läsoperationen `get_product_parameters` (`AGENT`, `tjänstelager.md` §9.4). Migrationen `migrate_product_parameters.py` räknar om varje premie och rullar tillbaka vid minsta avvikelse. `agent_forsakring` får `SELECT` på tabellen i `agent_roles.py`. 24 tester (`tests/test_product_parameters.py`), även mot isolerad Postgres. **Infört i Lakebase 2026-10-25** efter operatörens OK (AGENTS.md §4.5): backup `backups/20261025T090949Z`, torrkörning och `--apply` – alla 15 097 premier räknades om identiskt, radantalen oförändrade, en andra körning gjorde ingenting – därefter `grant_agent_role.py --apply` (dagens rättigheter plus `SELECT` på `product_parameters`). Verifierat med rollens egen anslutning genom agentens tjänstelager: `get_product_parameters` ger de sex startvärdena, förhandsberäkningen 2 025,00 kr för 45 000 kr med versionen i underlaget; rollen har bara `SELECT` på tabellen
- [x] **2026-10-25** **3c-P2: Ändra parametrar** – `schedule_product_parameter_change` (`APPROVAL`) och `withdraw_product_parameter_change` (`HUMAN_ONLY`) med överlappskontroll, ingen retroaktivitet, värde- och samstämmighetskontroller och radlås (`tjänstelager.md` §9.4); UI-sidan `/parametrar` med nyckeltal, versioner, formulär och återkallelse (`handläggar-ui.md` §4). Ingen schemaändring. 27 nya tester (`tests/test_product_parameter_changes.py`, `tests/test_web_parameters.py`); verifierat i webbläsaren mot demodatabasen, även på mobilbredd. Agenter kan föreslå först från 2026-11-01
- [x] **2026-10-25** **3c-G: Gateways** – `regelverk` (läsning via handtag av 65 godkända dokument, utdrag ≤ 8 KiB med version och kontrollsumma) och `dokument` (Markdown-utkast i körningens arbetsyta, ingen överskrivning, inga personnummer eller exekverbart innehåll, gränserna 100 KiB/10/512 KiB) i `src/agents/gateways/` med verktygskontrakten `list_regulatory_documents`, `read_regulatory_document` och `write_draft` (`harness.md` §5.2). Fiktiv källa `K-SIM-ITP-2027` i `04_regulatoriskt/03_bevakning/` och källregistret. 46 tester, bland annat junctions och symlänkar, sökvägar ut ur roten och alla gränser. Ännu inte monterade på något team
- [x] **2026-10-25** **3c-B: Beståndsinsikt** – `estimate_parameter_change_impact` (`read`, ingen PII, `AGENT`, `tjänstelager.md` §9.5) räknar i betrodd kod med premiemotorn baslinje mot scenario per år: berörda aktiva, extra premiemånader och extra premievolym, första berörda år, antaganden (dagens lön, ingen lönetillväxt, ingen avkastning, senast fastställda IBB) och dolda celler. Baslinjen följer `product_parameters` månad för månad, även schemalagda versioner. Celler med 1–9 individer döljs, med kompletterande döljning mot totalen; belopp i hela tusental kronor; ej beräknat visas som ej beräknat. Ren beräkning i `src/analytics/parameter_impact.py`. Demobeståndet har en **äldre kohort** (val K): 31 aktiva födda 1959–1962 med anställning, lön, försäkring och premiehistorik (`OLDER_COHORT` i `src/utils/demo_data.py`); med den ger 66 → 67 berörda redan 2027–2029. Generatorn för det delade beståndet tar med kohorten, och `--older-cohort-only` skriver den till `data/insured_persons_older_cohort.csv` för det befintliga beståndet. **Inte inlagd i Lakebase** (kräver backup och OK, AGENTS.md §4.5). 35 nya tester (`tests/test_portfolio_impact.py`, `tests/test_script_entrypoints.py`). Omappad till 3c-T. **Till 3c-T:** resurskontrollen bör binda även `horizon_years`, eftersom differenser mellan horisonter annars kan röja en dold cell
- [x] **2026-10-25** **3c-T: Teamen** `compliance` och `aktuarie` – profiler i `ecosystem.yaml` (ledande `compliance_agent` och `actuary_agent`, modellrollen `deep`) och instruktioner i `02_system/agenter/`. Poddarna `regelverk` (gatewayverktygen och `get_product_parameters`), `dokument` (`write_draft`) och `bestand` (`estimate_parameter_change_impact`) är monterade. Körpolicy, profil, dispatcher och skillkatalog stöder skills som är gatewayverktyg: samma omslag `{data, reason}`, ingen nivå i tjänstelagret, och gatewayens säkerhetsnej blir nekat. **Parametermandat** (`ParameterChangeMandate`, `RunRequest.parameter_change_ref`): beståndsinsikten är dold utan godkänt förslag och nekas för andra värden, giltighetsdagar eller horisonter än det godkända – horisonten binds också. **Resultatscheman** (`src/agents/results.py`): `InterpretationProposal` och `PortfolioImpactResult` tvingas av AI-lagret och prövas mot körningen. Angivna källor ska vara lästa och utkast skrivna, och beräkningen läggs till oförändrad ur verktygets svar; annars `needs_human`. **Uppdragsmallar** (`src/agents/assignments.py`): `request_for_interpretation`, `mandate_from_interpretation`, `request_for_impact` och `run_assignment`. 37 nya tester (`tests/test_agents_teams.py`) mot FakeProvider och demobeståndet. **Kvar till 3c-V:** databasroll för aktuarien och röktest mot riktig modell
- [x] **3c-V (historik): Verifiering av försöket med det fasta parameterändringsflödet** – röktest mot riktig modell i lokal demo och `svc_test`, sedan Lakebase efter backup, roll `agent_aktuarie` och OK. Verifiera även relevanta avvikelsefall och skilj scenariobundet teststöd från återanvändbara funktioner. Visningsmanus planeras separat när verksamhetsförmågorna finns; en godkänd visning bevisar inte fullständig regeländringshantering
  - *2026-10-26, förberedelse utan Lakebase:* rättigheterna för `agent_aktuarie` (`AKTUARIE` i `src/utils/agent_roles.py`: `SELECT` på fem tabeller, `INSERT` på händelseloggen, inga förslag), anslutningen `AGENT_AKTUARIE_DATABASE_URL` och teamets eget tjänstelager i flödesmotorn (`AgentRuntime.team_services`). 22 rollprov mot isolerad Postgres (`tests/test_agents_postgres_aktuarie.py`). Röktestet `scripts/diagnostics/smoke_test_flow.py` kör flödet med riktiga modeller i demo eller `svc_test` (aktuarien med begränsad testroll), skiljer verksamhetskontroller från scenariofacit och tolkar med `--avvikelser` två fiktiva testkällor ur `tests/data/regelverk_avvikelser/`
  - *Utfall 2026-10-26:* avvikelsefallen gick igenom med `claude-opus-5` – källan utan parameter gav 0 ändringar och källan med två satser gav 2, med rätt nuvarande värden, och grind 1 vägrade båda (1,50 USD totalt inklusive huvudscenariot). **Huvudscenariot K-SIM-ITP-2027 nådde inte grind 1:** med Opus klipptes tolkningen vid utdatataket 4 000 tokens, med `gpt-6-astra` i `svc_test` nåddes verktygstaket 24 anrop efter brett läsande (0,74 USD). AI-lagret och loopen säger nu uttryckligen när ett svar klipps vid utdatataket
  - *Om-körning 2026-10-26 efter operatörens beslut:* utdatataket höjt till 12 000 tokens globalt och för compliance och aktuarie, compliance-teamets verktygstak till 30, kostnadstaken oförändrade (`harness.md` §6.3), och compliance-instruktionen säger att läsa riktat. Huvudscenariot gick sedan igenom hela vägen till verifierad parameter med `--regeldatum 2026-11-01` hos båda leverantörerna, 11 av 11 kontroller: `claude-opus-5` i demo (0,88 USD) och `gpt-6-astra` i `svc_test` med aktuariens begränsade testroll (1,16 USD). Båda tolkade 66 → 67 från 2027-01-01 med rätt nuvarande värde och såg följden för PR-ITP1-016; beräkningen gav samma tal (första år 2027, 302 extra premiemånader). **Kvar:** körning mot Lakebase från 2026-11-01, när agentförslaget kan läggas skarpt; den äldre kohorten i Lakebase (val K, backup och OK) om ändringen ska ge berörda inom tio år
  - *2026-10-26, flödestabellerna i Lakebase efter operatörens OK:* backup `backups/20261026T200423Z` (17 206 rader), torrkörning och `migrate_flows.py --apply` – `flows`, `flow_steps` och `flow_gate_decisions` skapade tomma med villkor, index och nycklar, ägda av `app_backend`; övriga radantal oförändrade (bl.a. 501 försäkrade, 15 097 premietransaktioner); en andra körning gjorde ingenting. Ingen agentroll når tabellerna (provat med alla tre rollernas anslutningar)
  - *2026-10-26, compliance-roll:* operatören valde en egen roll för compliance-teamet. `agent_compliance` (`COMPLIANCE`: `SELECT` på `product_parameters` och `base_amounts`, `INSERT` på händelseloggen), `AGENT_COMPLIANCE_DATABASE_URL` och 20 rollprov mot isolerad Postgres; röktestet kör båda teamens roller i `svc_test`. Operatören har skapat `agent_aktuarie` och `agent_compliance` i Lakebase; förkontrollen (`grant_agent_role.py`, torrkörning) godkände båda
  - *2026-10-26, rättigheter i Lakebase efter operatörens OK:* `grant_agent_role.py --apply` för `aktuarie` och `compliance`. Verifierat med rollernas egna anslutningar: läser sina tabeller (aktuarien 501 försäkrade, 499 försäkringar), nekas övriga tabeller, kön, loggens innehåll, ändringar och radlås; beståndsinsikten, parameterläsningen och förhandsberäkningen (2 025 kr) fungerar genom teamens tjänstelager. Utan den äldre kohorten i Lakebase berör 66 → 67 ingen inom tio år, som väntat (`flaggskeppsflöde.md` §8). Ingen data ändrad. Rollproven går nu mot de riktiga rollerna i `svc_test` (65 gröna), och röktestet med `claude-opus-5` i `svc_test` med båda teamens riktiga roller gick igenom till verifiering, 11 av 11 kontroller (1,08 USD)
- [ ] **3c-1: Delegering mellan team** – `delegate_to_team` med strukturerat uppdrag, `parent_run_id`, djup- och kostnadstak (§6.1)
  - *2026-10-27, designstopp:* [beslutsförslaget](02_system/delegering_beslutsforslag.md) godkänt med valen A0 och A–K och loggat som **B-039**. Beslutet är att börja med paret compliance → aktuarie, utan personuppgifter, mandatöverföring eller väntan på godkännande. Forsakring → compliance öppnas senare
  - *2026-10-27, byggt:* `src/agents/delegation.py` och podden `delegering` med `delegate_to_team`, påslagen för compliance → aktuarie. Verktyget visas bara när uppdraget anger `delegation_targets`. Barnet kör med aktuariens profil, tjänstelager och modellroll inom rotbudgeten; samma beställning ger samma svar; barnets väntan, behov av människa eller avstämning stoppar föräldern. Fyra nya journalhändelser. Aktuariens mandat och båda agentinstruktionerna uppdaterade (val K). 22 tester (`tests/test_agents_delegation.py`) mot FakeProvider. **Röktest 2026-10-27** med `scripts/diagnostics/smoke_test_delegation.py --run` mot demobeståndet, billigaste modellen per leverantör: 8 av 8 kontroller hos båda. `claude-haiku-4-5`: föräldern 3 modellsteg, barnet 6 steg och 8 verktygsanrop (en premieberäkning med ogiltigt argument rättades), roten 0,090 USD. `gpt-6-luna`: föräldern 4 steg, barnet 3 steg och 12 verktygsanrop, roten 0,006 USD. Barnens tid pausade förälderns aktiva tid, inga förslag och inga personnummer i journalerna. Haikus barn skrev ett utlåtande som utkast fast compliance bett om att inget utkast skulle skrivas; utkast stannar i körningens arbetsyta. **Kvar:** röktest med deep-modellerna vid behov, OC-3:s användning, paret forsakring → compliance (efter F5-6) och fortsättning genom kedjan
- [ ] **Bakgrundsarbetare för agentkörningar** *(B-036)* – kör agentuppdrag utan att ett klick väntar, så att agenter kan arbeta självständigt (F5-7). Kö av uppdrag, en körning per uppdrag, idempotens och avstämning efter krasch (`harness.md` §10.4), status i UI:t i stället för synkront svar. Verksamhetsbehov och beroenden styr prioriteten enligt B-037. **2026-10-31:** en särskild ärendearbetare med varaktig kö är byggd lokalt; tabellerna är införda i Lakebase efter backup och OK. Generell körning av flödessteg och aktivering återstår. Se [ärendedialog och automation](02_system/arendedialog_och_automation.md)
- [x] **2026-10-25** **3c-2 (historik): Flödesmotor** – tabellerna `flows`, `flow_steps` och `flow_gate_decisions` (`databasschema.md` §9i, `src/models/flow.py`) och motorn i `src/agents/flows/`.
  - **Definitioner** som kod med agent-, grind-, manuella och systemsteg.
  - **Låsning:** villkorlig UPDATE på flödets version, så att två klick ger en körning och en konflikt.
  - **Grindar** binder hashen av underlaget operatören såg. Godkända grindar räknas om innan nästa steg, och ändrat underlag stoppar flödet. Avslag ger `rejected`.
  - **Manuella steg** valideras mot stegets modell, t.ex. en commit-referens.
  - **Systemsteg** kan vänta på ett förslag i godkännandekön utan att ersätta det godkännandet.
  - **Avbrott:** ett oväntat avbrott eller en omstart ger `reconciliation_required`, och operatören avgör om steget körs igen.
  - **Spårbarhet:** agentsteg körs med `run_assignment` och får `flow_id` och `flow_step_id` i uppdraget och körjournalen. Körjournalen ligger kvar i `logs/agent_runs/` (val J).
  - **Migrationen** `migrate_flows.py` är verifierad mot isolerad Postgres och körd mot Lakebase 2026-10-26 (3c-V).
  - **Tester:** 27 nya: 24 med ett testflöde i flaggskeppets form mot FakeProvider (`tests/test_agents_flows.py`, testgruppen `orchestration`) och 3 för migrationen (`tests/test_migration_flows.py`).
- [x] **2026-10-25** **3c-3 (historik): Första flödet** – flödet `rule_change_parameter` och UI:t `/floden` (`flaggskeppsflöde.md` §6–7, `handläggar-ui.md` §4).
  - **Definitionen** (`src/agents/flows/definitions/`): tolkning (compliance), G1, insikt (aktuarie, mandat ur den godkända tolkningen), G2, regeltext (commit-referens), aktivering och verifiering.
  - **Grindarna:** G1 kräver exakt en parameterändring. G2 bär regelns version, giltighet och valfritt B-nummer, och giltigheten måste vara tolkningens. Motorn har fått `decision_model` och `check` för grindar.
  - **Aktiveringen** lägger `schedule_product_parameter_change` i kön under `compliance_agent`, länkad till tolkningens körning (val C).
  - **Ändrat enligt B-037 på operatörens uppdrag:** skriptad demomodell borttagen från verksamhetskoden och ingen automatisk webbkoppling i någon datakälla. `FlowConsole.build` kräver en uttrycklig AI-klient; den väljer ingen källa eller framtida regelstatus. FakeProvider injiceras enbart av testerna. Återanvändbar motor, parameterfunktioner och UI-kod finns kvar
  - **Verifieringen** ger `ReleaseEvidence` i definition v2: parameterversionerna före och efter giltighetsdagen, avstämda mot det godkända beslutet. Den tidigare syntetiska profilen och demonstrationsbeloppet är borttagna. Äldre flödesversioner stoppas från fortsatt körning med v2
  - **UI:t** når motorn genom adaptern `src/agents/flows/console.py`. Formulären bär version och `seen_hash`. *Kör nästa steg* körs synkront. Sidorna har avstämning, avbrott, utkast och körjournal. Menyn visas bara med ansluten konsol; utan den förklarar direktåtkomst att förmågan inte är tillgänglig
  - **Kvar:** verifierad anslutning med riktiga modeller, teamroller och flödestabeller. Inga Lakebase-ändringar eller riktiga modellanrop ingick i borttagningen. Scenarioförklaringen i `flaggskeppsflöde.md` finns kvar som möjligt senare visningsfall
  - **Framtida hem:** operatörscentralen i OC-7, med återanvändbara verksamhetsfunktioner enligt B-037
  - **Rättat i motorn (3c-2):** kön lästes inom flödets transaktion och väntade då på flödets eget skrivlås i demodatabasens SQLite-fil.
  - **Tidigare verifiering före B-037:** i webbläsaren mot demodatabasen, från källa till verifierad parameter, även på smal skärm. Det körbara visningsscenariot är nu borttaget; aktuella regressionstester injicerar testunderlag uttryckligen
  - **Tester:** 39 nya: 23 i `tests/test_agents_flow_rule_change.py` och 16 i `tests/test_web_flows.py`.

**Senare:** MCP-exponering av poddar (§9), anropsloggen i databasen, kostnadsindikatorer per team. *(Lakebase-rollen för PII-poddar är flyttad till före aktivering av `kunddata`, se operatörspunkten under 3b-3.)*

---

## 🔴 Fas 5 – Handläggaragent och ärenden (B-026, B-028)

Fas 3b är klar (3b-1–3b-8). Nästa steg är ärendet som agentens arbetsenhet och mandat.

- [x] **2026-10-24** **F5-0: Designstopp** – beslutsförslag `projekt/01_ärendehantering/ARENDEN_BESLUTSFORSLAG.md` (2026-10-24): tabellen `cases`, ärendeoperationer, resursmandat ur ärendet (`scope_for_case`) och första flödet *nytt löneunderlag* med UI-sidorna `/arenden`. Godkänt 2026-10-24 med valen A–H enligt rekommendationerna och loggat som **B-033**; byggstegen F5-1–F5-6 står i förslagets §7
- [x] **2026-10-24** **F5-1: Tabellen `cases`** – `databasschema.md` §9g, modellen `src/models/case.py` och migrationen `scripts/migrations/migrate_cases.py` (bara `cases`, torrkörning som standard). Databasens villkor provade i SQLite (`tests/test_models_cases.py`), migrationen mot isolerad Postgres (`tests/test_migration_cases.py`). Skapad i Lakebase i F5-5
- [x] **2026-10-24** **F5-2: Ärendeoperationer** – `create_case`, `list_cases`, `update_case_status`, `close_case` (`HUMAN_ONLY`) och `get_case` (`AGENT`) med åtkomstrader och tester; operationsförteckningen genereras om. *Klart: `src/services/operations/cases.py`, stödda och blockerade fall i `tjänstelager.md` §9.3. Tjänstelagret sätter nu `case_id` ur indatans `case_number` (och för `create_case` ur resultatet), så ärendets historik är händelserna med dess nummer; kontext och indata som anger olika ärenden stoppas. `close_case` blockeras medan förslag i ärendet väntar, och `approved` kräver en genomförd ändring i ärendet. 18 tester (`tests/test_services_cases.py`). `get_case` är omappad i körpolicyn tills F5-3*
- [x] **2026-10-24** **F5-3: Harness** – `scope_for_case`, `case_number` i resurskontrollen, uppdragsmall per ärendetyp, `get_case` i podden `kunddata`, status efter körning. *Klart: `src/agents/case_runs.py` (`run_case`, `request_for_case`, `record_run_status`) och `scope_for_case`/`case_and_scope` i `src/agents/scope.py`. Mandatet = ärendets försäkrade med alla försäkringar, ärendets och personens arbetsgivare, 24 månader till och med ärendets månad; stängt ärende eller ärende utan försäkrad ger inget mandat. Resurskontrollen prövar `case_number`/`case_id` mot körningens ärende (i indata och resultat). Uppdragsmallen för `salary_report` innehåller ärendenumret men inga personuppgifter. Efter körningen skriver harness `waiting_approval` eller `in_progress` och `last_run_id` som systemaktör. `agent_forsakring` får `SELECT` på `cases` i `agent_roles.py` (verkställs i Lakebase i F5-5). 9 nya tester, varav ett mot Postgres med den riktiga rollen*
- [x] **2026-10-24** **F5-4: UI** – `/arenden`, registrering, detalj med *Starta agent*, resultat, kostnad och journal. *Klart: `src/web/routes/cases.py`, `src/web/agent.py` och mallarna `cases.html`, `form_case.html`, `case.html`; beskrivning i `handläggar-ui.md` §4. Agenten körs synkront, en åt gången, med simulerad roll i demo/`svc_test` och riktig roll mot Lakebase. Handläggarens egen registrering av löneunderlaget bär ärendenumret. `list_approval_requests` och `get_operation_events` fick urval på ärende; godkännandekön säger *förslag* i stället för *ärende*. Demo- och testdatabasen får nya tabeller vid start. 12 nya UI-tester mot FakeProvider; sidorna verifierade i webbläsaren mot demodatabasen (utan riktig agentkörning)*
- [x] **2026-11-02** **F5-5: Lakebase** – migration och rättigheter för `agent_forsakring` på `cases` efter backup och operatörens OK (AGENTS.md §4.5); skarp verifiering. *2026-10-24, efter operatörens OK: backup `backups/20261024T191154Z` (17 164 rader), torrkörning, `migrate_cases.py --apply` (tabellen `cases` med villkor, nycklar och index; övriga radantal oförändrade, bl.a. 501 försäkrade och 15 097 premietransaktioner) och `grant_agent_role.py --apply` (dagens rättigheter plus `SELECT` på `cases`). Verifierat med rollens egen anslutning: läser `cases` och beståndet, nekas UPDATE, DELETE, INSERT och radlås på `cases`; `get_case` genom agentens tjänstelager når tabellen.* *2026-11-02, skarp verifiering via UI:t mot Lakebase* efter backup `backups/20261102T183441Z` (22 tabeller, 17 244 rader) och operatörens OK, med bekräftelse att ingen annan agent körde mot databasen. Operatören satte först den lokala lösenfrasen och loggade in i ärendepanelen. Det märkta verifieringsärendet **CASE-000001** gäller Vera Verifiering (AL-000499, BilFöretaget AB #15 från S6): rättelse av löneunderlaget 2026-10 från 39 500 till 40 000 kr, referens `VERIF-F5-5-UI-2026-11-02`. Ärendet lämnades över till handläggaragenten (`claude-sonnet-5`, riktig roll `agent_forsakring`), som läste ärendet och lade förslaget `register_salary_report` för 0,0445 USD. Handläggaren `karl` godkände i `/godkannanden`; löneunderlaget v2 registrerades utan premie och betrodd kod (`case_worker`) stängde ärendet som godkänt enligt ärendepolicyn. Körjournalen saknar personnummer. Tillbakaläsning: se F5-6
- [x] **2026-11-02** **F5-6: Röktest av hela flödet** – ärende → agent → förslag → godkännande → stängt. *Klart: `scripts/diagnostics/smoke_test_case_flow.py` kör flödet genom ärendepanelens adapter (`CaseWorkspace`) med överlämnat ärende och riktig modell (`claude-sonnet-5`); `--avslag` prövar även avslag i ett andra ärende. Kontrollerna gäller ärende, körning, ärendestatus, `get_case` i journalen, journal utan personnummer, ett förslag från körningen med indata exakt enligt ärendet, ingen registrering före beslut, version och lön efter godkännande, automatiskt avslut som godkänt, uppdraget till handläggaren och stängning som avslaget efter avslag, samt radantal i alla tabeller. Resultat, 28 av 28 i varje körning: demo 0,081 USD; `svc_test` med begränsad testroll 0,078 USD; Lakebase med riktig roll, efter samma backup och OK, 0,096 USD. I Lakebase godkändes CASE-000002 (rättelse till 40 500 kr, v3) och stängdes automatiskt; CASE-000003 (41 000 kr) avslogs utan registrering och stängdes som avslaget. Tillbakaläst skrivskyddat mot backupen efter F5-5 och F5-6: `cases` 0→3, `case_work` 0→3, `case_messages` 0→9, `case_work_days` 0→1, `approval_requests` 0→3, `operation_events` 55→131 och `salary_reports` 1→3 (Veras v2 och v3). Övriga 15 tabeller är oförändrade, bl.a. 501 försäkrade, 499 försäkringar och 15 097 premietransaktioner; inga premier skapades. Modellkostnad för F5-5–6 totalt 0,30 USD. Iakttagelse: *Godkänn och utför* bekräftas med en webbläsardialog (`hx-confirm`), som Claudes webbläsarpanel avbryter; godkännandet i F5-5 skickades därför som vanligt formulär, samma väg som utan JavaScript*
- [ ] **F5-7: Självständiga ärendekörningar** *(B-036)* – lokal implementation finns sedan 2026-10-31: ärendepanel, varaktig arbetskö, dagligt urval, budget och versionsbunden granskning. **Återstår:** välja återkommande ärendefall och verifiera/aktivera driften. Tabellerna är införda i Lakebase 2026-10-31 efter backup `backups/20261031T144609Z` och operatörens OK. Mänsklig granskning är standard och schema är avstängt. En särskild betrodd väg stöder senare automatisk slutbehandling av tillåtna standardfall. **Beroende för drift:** F5-6, klart 2026-11-02. *2026-11-02, designstopp:* [beslutsförslaget](projekt/01_ärendehantering/SJALVSTANDIGA_ARENDEN_BESLUTSFORSLAG.md) föreslår dagligt urval för arbetsgivarens nya rapporter och rättelser, inte manuella underlag. Schemat startar 07.00 och väljer högst 5 ärenden per dag, inom 20 försök och 5 USD per dag. `review_required` förblir `true`. Arbetaren körs som `--once` via Windows Schemaläggaren, och ärenden registreras av handläggaren tills intaget designas i paket A. Godkänt av operatören samma dag och loggat som **B-043**. *2026-11-02, steg 2:* policyn `case-work-v2` med urvalsfilter (`kinds`, `sources`), schematak (`max_cases`), tidsstämplad statusrad i arbetaren och listan *Att följa upp* i `/arenden`. Röktestet `scripts/diagnostics/smoke_test_case_schedule.py` kör arbetarens varv med levererad policy: urval, godkännande med automatiskt avslut, avslag med uppföljning, stoppvägar (schematak, dagens försök, policybyte) och automatisk slutbehandling med tillfällig policykopia (ny arbetsgivarrapport stängd av `case_automation`, rättelsen stoppad för granskning). Resultat med `openai:gpt-6.1-sol`, eftersom Anthropic-kontot saknade kredit: demo 33 av 33 (0,040 USD) och `svc_test` med begränsad testroll 33 av 33 (0,040 USD). Ändringsstyrt urval med `--postgres`: 1 672 godkända prov. *2026-11-02, steg 3 i Lakebase:* efter backup `backups/20261102T195723Z` (17 344 rader), operatörens OK och bekräftelse att ingen annan agent körde mot databasen, med `claude-sonnet-5` och den riktiga rollen. Märkta ärenden för Vera Verifiering (AL-000499), 2026-10. Schemat valde arbetsgivarens rättelser men inte de manuella underlagen. CASE-000007 godkändes och stängdes av nästa varv (v4, 41 500 kr), och CASE-000006 avslogs och följdes upp. I CASE-000004 saknade agentens förslag källreferensen; det avslogs i granskningen och ärendet stängdes. Kontroller: 13 av 13 och 18 av 20, där de två felen gällde CASE-000004 (0,14 USD totalt). Tillbakaläst: bara ärendetabellerna, förslagen, händelseloggen och Veras v4 tillkom; övriga 16 tabeller är oförändrade och inga premier skapades. Mergad till main samma dag. *2026-11-03:* uppgiften i Windows Schemaläggaren är skapad (`--once` mot Lakebase vardagar 07.05, logg till `logs/case_worker.log`). *2026-11-07:* de första körningarna gick utan fel med tom kö; se aktiveringspunkten nedan

- [x] **2026-11-03** **Handläggaragentens förslag ska bära ärendets underlag oförändrat** *(tillagt 2026-11-02 på operatörens begäran, iakttagelse från F5-7 steg 3)* – i CASE-000004 i Lakebase saknade agentens förslag `register_salary_report` ärendets källreferens, och granskningen avslog det. *Klart:* steg 4 i arbetssättet i `02_system/agenter/handlaggaragent.md` kräver nu att förslaget bär personnummer, organisationsnummer, månad, mottagningsdag och källreferens exakt som `get_case` visar dem, samt lön, slag, källa och rättad version ur ärendets uppgifter. Verifierat med `claude-sonnet-5`: `smoke_test_case_flow.py --avslag` 28 av 28 i demo och i `svc_test`, `smoke_test_case_schedule.py` 33 av 33 i demo och i `svc_test`; alla åtta förslagen motsvarade ärendet exakt (0,48 USD totalt). Ändringsstyrt urval med `--postgres`: 853 godkända. En enstaka avvikelse visar ingen felfrekvens; granskningen och `guard_case_proposal` står kvar som skydd
- [ ] **Aktivera F5-7:s dagliga drift i Windows Schemaläggaren** *(tillagt 2026-11-02 på operatörens begäran, B-043 val D)* – skapa uppgiften som kör `scripts/agents/run_case_worker.py --db lakebase --once` från huvudkatalogens `.venv` vardagar 07.05, med *kör så snart som möjligt efter missad start*, *starta inte en ny instans om den redan körs* och utdata till `logs/case_worker.log`. Policyn `case-work-v2` är verifierad i Lakebase 2026-11-02; urvalet startar först när uppgiften finns. Skapas av operatören eller med operatörens OK. Kontrollera efter första körningen loggraden, uppgiftens resultat och listan *Att följa upp* i `/arenden`. *2026-11-03:* uppgiften `Artificiellalecta-arendearbetare` skapad av operatören med Claudes skript och kontrollerad skrivskyddat: vardagar 07.05 med första körning 2026-11-04, missad start körs, ingen ny instans, tidsgräns 1 timme och körning bara när operatören är inloggad. Kommandot är `cmd.exe /c` med huvudkatalogens `.venv\Scripts\python.exe -X utf8`. *2026-11-07, kontroll efter första körningarna:* `logs/case_worker.log` har statusrader 2026-11-04 19.08 och 2026-11-07 10.41 (missad start), båda med 0 köposter och ingen uppföljning; inga fel. Körningar saknas 2026-11-05 och 2026-11-06, eftersom uppgiften bara körs när operatören är inloggad. Urvalet har ännu inte mött ett nytt arbetsgivarärende i drift. **Kvar:** kontrollera *Att följa upp* i `/arenden` när första ärendet väljs
- [x] **2026-11-03** **Städa bort mappen `x/` i F5-7-worktreen** *(tillagt 2026-11-02 på operatörens begäran)* – `.claude/worktrees/f5-7-case-worker-decision-d9c343/x/` innehåller fyra körjournaler från en oavsiktlig röktestkörning i demo (inga personnummer). Mappen är inte committad och kan tas bort. *Klart:* hela worktreen togs bort på operatörens begäran; branchen var redan mergad till main

**Uppföljning av Fas 5/F5-7, 2026-10-31:** operatören beställde och lokal kod
har byggts för ärendedialog med fria deluppdrag, överlämning, komplettering
och övertagande, varaktig arbetskö, daglig arbetare och versionsbunden
granskningspolicy. Mänsklig granskning är standard; ärendefallen för dagligt
urval valdes i B-043 2026-11-02, och automatisk slutbehandling är avstängd. F5-5/6:s
datum- och beståndsverifiering är gjord 2026-11-02. Nya tabeller är införda tomma
i Lakebase 2026-10-31 efter backup och operatörens OK, med tidigare radantal
oförändrade. Webbstart och tom arbetarkörning verifierade; operatören satte den lokala
lösenfrasen 2026-11-02 och ärendepanelen användes i F5-5. Teamdelegering från personärenden och extern komplettering
återstår. Se [plan, verifiering och drift](02_system/arendedialog_och_automation.md).

## 🧩 Månadssimulering – byggluckor och samordning

Tillagt **2026-10-25** på operatörens begäran efter kartläggning av löpande verksamhet.
Gemensamt underlag och gap-ID:n: [processöversikten](01_domän/processer_översikt.md).
Detta fångar behov för fortsatt planering; det ändrar inte beslutad fasordning eller
produktscope. Paketen A–C är förslag att avgränsa vid designstart, inga nya fasnummer.

- [x] **Paket A: sammanhängande premie- och betalningsflöde (V-01–03)** – **Byggt 2026-11-29:** steg 1–8 är klara, period 2026-10 är körd i Lakebase och körskripten för period 2026-11 är mergade (`79af2fa`). Filintag och fakturering för period 2026-11 är körda i Lakebase 2026-12-08. Förfallobevakning och bankdel återstår enligt *Paket A steg 8* ovan. *2026-11-07:* [designstoppet P1-PREMIE-001](projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) godkänt med valen PA1–PA10 av Karl samma dag och loggat som **B-046**; byggordningen står i §12. Uppdraget: samordna befintliga punkter om anställningshistorik och premie ur löneunderlag med faktura, kompletteringsinstruktion, bankhändelse, matchning, delbetalning och underlag till kapital/garanti. Fastställ gemensamma kontrakt och verifieringsfall mellan projekt 1, 4, 5 och 6; undvik dubbla motorer
- [x] **Paket B: pensions- och månadsavräkning (V-04–06, V-11)** – **Byggt 2026-11-29:** steg 1–9 är klara och mergade, och migrationerna för steg 4–7 är införda i Lakebase. Novembers stängning och steg 9 punkt 6–7 är bokade i Lakebase 2026-12-06; kvar är decembers stängning från 2027-01-01 (steg 9 punkt 8). *2026-11-14:* [designstoppet P1-PENSION-001](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) med valen PB1–PB13, 38 verifieringsfall och byggordning i §12; alla val godkända av Karl i chatten samma dag (”Godkänn alla”) och loggade som **B-047**, byggstart godkänd med separat OK före varje Lakebase-ingrepp. *2026-11-14:* **steg 1 klart** – uttagsdel och tre förlopp, övergång med rekonstruktionsärende, anpassade läsare och fribrev under pågående pension (fall 38); avvikelserna i designstoppet §4 godkända av Karl och mergat till main (`86c3d6e`). Agentrollernas läsrätt på uttagsdelarna och ärendetypen `payout_reconstruction` loggade som **B-048**. **Infört i Lakebase samma dag** efter backup `backups/20261114T150341Z` och Karls OK: `migrate_payout_parts.py` gav 499 delar nr 1 i `not_started`, inga uttag att flytta, övriga radantal oförändrade; läsrätten satt för `agent_forsakring` och `agent_aktuarie`; skrivskyddad kontroll 16 av 16 (`scripts/simulation/paket_b_steg1/verify.py`). *2026-11-14:* **steg 2 klart** och mergat till main efter Karls OK (”Mergea det”). Det omfattar kapital- och garantijournalen (fyra tabeller), övergången från S-04 per 2026-10-31 (`open_capital_ledger`, `HUMAN_ONLY`), A6-källan `ledger` och paket A:s allokeringar som premiekälla (`preview_ledger_premiums`). Fall 36 och 37 är verifierade lokalt, mot `svc_test` och på en kopia av Lakebase-backupen. Avvikelserna i designstoppet §6 godkända av Karl samma dag. **Infört i Lakebase 2026-11-15** efter backup `backups/20261114T231325Z` och Karls OK för varje steg. `migrate_capital_ledger.py` skapade de fyra tabellerna tomma, utan schemaskillnader eller hinder. `open_ledger.py` bokade sedan det ingående läget per 2026-10-31 efter granskning med nio av nio kontroller: 492 försäkringar, 15 097 garantidelar, C 42 087 223,57 kr och G 119 195,6502916268 kr/mån. Den skrivskyddade kontrollen `verify.py` gav 16 av 16, med fall 36 och 37 i Lakebase. *2026-11-19:* **steg 3 klart** och mergat till main efter Karls OK (”Merge it”, `b6b9ebb`). Det omfattar månadsstängningen för sparandet (PR-ITP1-020 steg 1–4 och 8) med granskning, idempotens och rättelseversion: `prepare_month_close`, `close_policy_month` och `get_month_close`, alla `HUMAN_ONLY`. Karls val S1–S7 godkändes i chatten (”Godkänn alla”), se designstoppet §7.2. Fall 13, 15, 16 och 17 är verifierade lokalt, och migrationen `migrate_month_close.py` och novemberstängningen mot `svc_test`. Körskripten finns i `scripts/simulation/paket_b_steg3/`. Valen loggade som **B-050**. **Migrationen införd i Lakebase 2026-11-19** efter backup `backups/20261119T201517Z` och Karls OK: sex satser på `ledger_batches`, radantalen oförändrade och inga agenträttigheter. Granskningarna av AVK och stängning gick att köra skrivskyddat. **Kvar, tidigast 2026-12-01** efter novembers sista bankfil och var och en efter Karls separata OK: AVK-SIM-2026-02 (`adopt_avk.py`), novembers stängning (`close_month.py`) och kontrollen (`verify.py`). AVK för december står öppen. *2026-11-21:* **steg 4 byggt** på branchen `claude/paket-b-steg-4-pension-cd2841`: begäran, plan, beslut, belopp, standardstart och delning med operationerna `register_payout_request`, `preview_payout_plan`, `decide_payout_plan`, `split_payout_part` och `get_payout_part`, alla `HUMAN_ONLY`. Karls val V1–V11 godkändes i chatten (”Godkänn alla”), se designstoppet §5.4; loggade som **B-051**. Fall 1–12 är verifierade lokalt, och migrationen `migrate_payout_plans.py`, uppskov och delning mot `svc_test`. Körskripten finns i `scripts/simulation/paket_b_steg4/`. **Mergat till main 2026-11-22** efter Karls OK (**B-052**); **inte infört i Lakebase**, migrationen först efter novembers stängning. *2026-11-22:* före migrationen är stängningen nu identisk med steg 3, prövat mot main:s kod på samma databas. *2026-11-22:* **steg 5 byggt** på branchen `claude/paket-b-steg-5-manadsr-e22262`. Det omfattar månadsrätt och skuld, beloppsbeslut, standardstart med sparad plan, paus och förlängning av startade delar, slutavräkning, bolagskonto och bolagsstöd. Operationerna är `register_company_capital` och `list_pension_claims`, båda `HUMAN_ONLY`. Karls val W1–W12 godkändes i chatten (”Godkänn alla”), se designstoppet §5.5; loggade som **B-053**. Fall 1, 5, 6, 14 och 35 är verifierade i stängningen och fall 32–33 som beräkning, lokalt och mot `svc_test`. Stängningen utan steg 5:s tabeller är identisk med main:s. **Mergat till main 2026-11-23** efter Karls OK; **inte infört i Lakebase.** *2026-11-24:* **steg 6 byggt** – skattestatus, konto, bankfil, hashbundet godkännande, bankens kvitton och verifikationen `payout_settlement`, med sex `HUMAN_ONLY`-operationer (val X1–X13, **B-054**). Fall 18–25 och 34 är verifierade lokalt och mot `svc_test`, och stängningen utan steg 6:s tabeller är identisk med main:s. **Mergat till main 2026-11-24** efter Karls OK; **inte infört i Lakebase.** *2026-11-24:* **steg 7 byggt** – dödsfallsbesked, avräkning i stängningens steg 6–7, återföring av anspråk efter dödsmånaden, arvsvinstpoolen med fördelning efter SIM-R och dödsboets betalning, med fem `HUMAN_ONLY`-operationer (val Y1–Y14, **B-055**). Fall 26–31 är verifierade lokalt och migrationen och fall 26 mot `svc_test`; stängningen utan steg 7:s tabeller är identisk med main:s i sju lägen. **Mergat till main 2026-11-25; inte infört i Lakebase.** Nästa: steg 8, handläggarsidan. *2026-11-25:* valen Z1–Z14 för steg 8 godkända av Karl (”Godkänn alla”, designstoppet §10.1) och loggade som **B-056**. **Steg 8 byggt** samma dag: sidan `/pensioner` med översikt, pensionsakt och fem flöden, tre nya `HUMAN_ONLY`-läsningar och simulerad affärsdag för DEMO. Webbkontrollen gav paket C:s facit på öret, och jämförelsen med main är identisk i alla sju lägen. **Mergat till main 2026-11-26**; steg 8 rör inte Lakebase. *2026-11-28–29:* steg 9 (B-057) byggt och mergat; migrationerna för steg 4–7, 35 nya personer, nytt ingående läge och Karin Sjöbergs delning **införda i Lakebase 2026-11-29**. Uppdraget: avgränsa ett bygguppdrag för uttagsdelar, separat premie-/pensions-/betalningsförlopp, historiska garantier, kapitaljournal, månadsrätt/skuld, skatt, bankkvitton, dödsfall och slutavräkning. Följ PR-020:s månadsordning; klargör samordningen mellan projekt 1/6 och kapitalförvaltningen. Kundportalen ska använda samma tjänsteoperationer
- [ ] **Paket C: månadssimulator – design och ansvar** – avgränsa S-01–06 nedan och välj hur befintlig harness och bolagsorkestratören återanvänds (flödesmotorn avvecklades 2026-11-14). Ett första avgränsat premiescenario kan byggas före full pensionsmånad; märk kvarstående led. Projekt 9 dokumenterar, men äger inte därmed en ny runtime
  - [x] **2026-11-24 · Delbetalning till bokat sparande.** Den isolerade kalendern går från A:s två bankallokeringar via handläggarens granskning till B:s novemberstängning den simulerade 1 december. Nettopremie 4 000,00 kr, öppen premiefordran 2 733,13 kr och utgående kapital 34 046,15 kr. [Körväg, facit och källspår](02_system/manadssimulator_designstopp.md#samprova-delbetalningen-med-sparandets-novemberstängning).
  - [x] **2026-11-25 · Decemberpension, bankkvitto och arvsvinst.** Lokalt samprov med syntetisk standardstart i december, utfört bankkvitto den simulerade 4 januari och separat verifiering av en sparares dödsfallsbesked. Nettoutbetalning 1 428,07 kr, preliminär skatt 612,00 kr och fördelad arvsvinst 22 817,23 kr. [Körväg och facit](02_system/manadssimulator_designstopp.md#samprova-decemberpension-dödsfall-och-arvsvinst)
- [ ] **S-01: simuleringsklocka och kalender** – gemensamt affärsdatum, bankdagar, förfallodatum och periodslut; håll verklig loggtid och aktiva körbudgetar åtskilda från simulerad tid, med oförändrade behörighets- och godkännandekrav
- [ ] **S-02: händelsegenerator/scenario** – versionsbundet scenario med seed, ordning, volymer, beroenden och testhändelser för löner, anställningar, kundval och avvikelser
- [ ] **S-03: simulerade motparter** – arbetsgivare/kund/bank och vid behov rapportmottagare med meddelanden, svar, fördröjning, retur och okänt utfall genom definierade kontrakt
- [ ] **S-04: avstämt startbestånd** – pensionsplaner, historiska garantier, kassa/portfölj, fordringar, skulder och eget kapital. Befintlig mockhistorik och B-035:s äldre kohort är delunderlag, inte ett komplett ekonomiskt startläge
- [ ] **S-05: isolerad körning och återställning** – scenario-/köridentitet, startpunkt, återställning och fortsatt körning efter beslut; återanvänd befintlig backup och körjournal där det passar
- [ ] **S-06: facit och månadens acceptanskontroller** – oberoende väntade utfall, avstämningar, inga dubbla ekonomiska effekter, rättigheter/tidsfrister samt kvalitet och agentkostnad. Konkretisera processöversiktens åtta acceptanskriterier med testbelopp
- [ ] **Ekonomi och aktuariella kontroller (V-10–11)** – bryt ned projekt 6:s målbild till bokförings-/avstämningsmodell, månadsbokslut samt garanti-/reserv-/FTA-/ALM- och finansieringskontroller. Premiehistorik, kundkapital och reserv är olika underlag
- [ ] **Rapportkontrakt för simuleringen (V-12)** – välj första interna månadsrapporten och senare externa rapporter; fastställ mottagare, tillämplighet, period, mått, datakällor, granskning och kvitto. Inget generellt månatligt rapportkrav till kollektivavtalsparterna antas
- [ ] **Ärendetyper, intag och kommunikation (V-08–09)** – konkretisera fortsättningen efter `salary_report`: arbetsgivarfil, regelstyrda avvikelser, pensionsbegäranden och klagomål med tidsfrister, samt verifierat sakunderlag, mottagare, godkända besked och leveranskvitton

## 🟡 Medium prioritet – domänkartläggning

- [x] **2026-10-11** Specificera AI-abstraktionslagret i `02_system/ai_abstraktion.md` – LiteLLM, OpenRouter och egen wrapper utvärderade; egen tunn wrapper beslutad (B-025) och byggd i `src/ai/` (Anthropic Messages API + OpenAI Responses API, roller `fast`/`standard`/`deep` med reserv hos andra leverantören, team-nycklar, anropslogg, 81 tester). Agentekosystemet designat i `02_system/agentekosystem.md` (B-026)
- [x] **2026-10-11 Röktesta AI-abstraktionslagret** – båda adaptrarna, strukturerade svar, verktygsloop och korsleverantörsreserv verifierade mot riktiga API:er (B-025). Skriptet finns nu i `scripts/diagnostics/smoke_test_ai.py`. Omverifiering behövs vid relevanta konfigurations-/adapterändringar; detta intygar inte dagens nycklar eller kvarstående ärende-/flödesverifiering
- [ ] **Kartlägga processer** i [`01_domän/processer_översikt.md`](01_domän/processer_översikt.md) – första verksamhets- och gapöversikt dokumenterad 2026-10-25, med byggluckor, samordning och acceptanskriterier för månadssimulering. Detaljerade processkartor och verifierade nulägesflöden återstår i projekt 9
- [x] **2026-07-12** Skriva ut försäkringsvillkor för ITP1 ålderspension i `01_domän/försäkringsvillkor.md` *(gjordes i Fas 1a)*
- [x] **2026-10-12** **Dokumentera aktuariell SIM-grund** – låst SCB-tabell 2025, unisex, förbättring och marginal, oändlig svans, garantidelar, annuiteter, arvsvinst och bolagsfinansiering i `01_domän/aktuariell_grund.md` och `01_domän/parametrar/PARAMETERREGISTER.md`, med räkneexempel i leveranskontrollen. Produktinriktning B-027; införd som del av PR-ITP1 v1.0 genom B-031, gäller från 2026-11-01. Professionell tariffvalidering för verklig verksamhet är en separat aktivitet.
- [x] **2026-05-15 Designa regelförändringsflöde** – roll- och processförslag i `02_system/Agentsystem/regelförändringsflöde.md` och `02_system/agentekosystem.md` §6.2 (B-026). Kräver olika mandat, ett av undantagen från B-008. **Byggt:** endast det avgränsade parameterfallet i 3c-3, ännu inte verksamhetskopplat/verifierat enligt 3c-V. Källbevakning och samordnade kod-, process-, dokument-, rapporterings- och kommunikationsändringar återstår enligt B-037; beskrivningen är inte en färdig generell genomförandekedja
- [ ] **Konkretisera generell regeländringsförmåga (B-037)** – bryt ned källbevakning, tillämplighet, konsekvenser och samordnade godkända åtgärder i berörda verksamhetsprocesser. Definiera ansvar, beroenden, gemensam giltighet och uppföljning även när flera parametrar, kod, processer, villkor, rapportering eller kommunikation behöver ändras tillsammans. Återanvänd bolagsorkestratören; flödesmotorn och enparameterflödet avvecklades 2026-11-14. Byggordningen avgörs av verksamhetsbehoven, utan särskild demoprioritet

## 🟢 Lägre prioritet – när grunden står

- [ ] **Externa tjänster och MCP-anslutningar (köpta verktyg, till exempel Legora)** – mönstret är utkastat i [`02_system/externa_tjanster_monster.md`](02_system/externa_tjanster_monster.md) och ett skelett finns i `src/agents/external_services.py` (kontrakt, simulator, journal, dataklasskontroll, MCP-förteckning; testat, inget nätverk). **Inget beslut är loggat.** Börja här: (1) koppla skelettet till åtkomstregistret och `ecosystem.yaml` med eget mandat per anslutning, (2) avgör var MCP-förteckningens kontrollsumma lagras (förslag: bredvid `ecosystem.yaml`), (3) dataklassstrukturen för vad som får lämna bolaget (idé i `idelista.md`) tas först när en verklig leverantör blir aktuell. En verklig MCP-klient och leverantörsval väntar. Föreslå en beslutspost när mönstret godkänts, logga den inte själv
- [ ] **Generell md→PDF-pipeline för formella dokument** – lokal rapportgenerering med ReportLab finns (`src/reporting/template.py`). Kvar: generell Markdown-konvertering, val av verktyg efter utvärdering och koppling av formella dokumenttyper (kundbrev, styrelseprotokoll m.m.) till designgrunden. Bygg vidare på rapportmallen där den passar
- [ ] **Komplettera mallar för officiella dokument** – rapportmallen har redan sidhuvud/sidfot, sidnummer och metadata. Kvar: fastställ dokument-ID, versionsinfo, signaturplats och övriga krav per dokumenttyp och koppla dem till den generella pipelinen
- [x] **2026-10-24 Bygga första handläggaragenten** – stöd för `salary_report`, ärendemandat, agentkörning och UI finns (F5-1–4, B-033). Lakebase-verifieringen och hela ärendeflödet är klara 2026-11-02 (F5-5–6); självständiga körningar följs i F5-7 ovan
- [ ] **Bygga kommunikationsagent** – äger bred utgående kommunikation (kundutskick, mailbesvarande, standardiserade meddelanden). Separerad från handläggaragenten för att skilja ärendelogik från kommunikationsarbete. Mandat motiveras i BESLUTSLOGG när agenten byggs (avsteg från B-008).
- [ ] **Komplettera de första skillsen** – kunddataläsning finns genom `get_case`, `get_insured_overview`, `get_salary_reports` och `get_premium_history` i podden `kunddata`. Kvar: avgränsa eventuella ytterligare kunddatabehov samt bygga `skriv-kundmail` och `tolka-itp1-fråga`. Källäsning i podden `regelverk` är en grund för det senare; se skillkatalogen
- [ ] **Skill: complianceöversyn** (på compliance-agenten) – proaktiv genomgång av regelverkskartan mot styrdokument och processer. Rapporterar gap och misstänkta diskrepanser. Triggas manuellt eller schemalagt. Skapas som `03_skills/regelverk/complianceöversyn.md` + `src/skills/regulatory/compliance_review.py`. *2026-12-06:* skillen och skriptet `scripts/compliance/compliance_review.py` är byggda och testade lokalt ([skillbeskrivning](03_skills/regelverk/complianceöversyn.md)); första körningen gav 0 fel och 18 informationsfynd. **Kvar:** koppla som läsverktyg för compliance-agenten (ändrar körpolicyn, kräver beslut om mandat), schemaläggning och ev. kontroll av processer
- [ ] **Sätta upp koppling Cowork ↔ Gmail** (MCP)
- [ ] **Modellagnostiska styrfiler ("en källa + tunna pekare")** *(tillagt 2026-12-06)* – samla alla gemensamma utvecklings- och arkitekturregler i en leverantörsneutral huvudfil (`AGENTS.md`, utan koppling till enskilda verktyg som Codex/Claude), inklusive en checklista för hur nya tjänster (`@operation`, `rules=[...]`, `access_register.yaml`, `list_operations.py`) och produktregler (`01_domän/produktregler/`) ska byggas. Låt verktygsspecifika startfiler (`CLAUDE.md`, ev. `GEMINI.md` m.fl.) vara tunna pekare till `AGENTS.md` så att samma regler gäller oavsett AI-verktyg eller modell
- [x] **Bygga `ClaudeCli`-adaptern och valet licens/API-nycklar i projekt 11** *(tillagt 2026-12-06, B-060; byggt 2026-12-13 inom B-065 AP9, verifierande körning gjord 2026-12-14)*. Byggordning i [CLAUDECLI_BESLUTSFORSLAG.md](projekt/11_utveckling_och_andringshantering/CLAUDECLI_BESLUTSFORSLAG.md) §6: verifiera Claude-CLI:ts flaggor och utdata med en kort riktig körning (kräver operatörens godkännande, syntetiskt underlag), `development_claude.py`, fabrik för kodare och miljö, koppling till demoskriptet (som i dag alltid kör `ScriptedCoder`), journalföring och visning på ärendet. Utvecklaragentens bredare mandat (nivåtrappan) är en idé i `02_system/idelista.md`, inte beslutad
- [x] **2026-07-12** **Generera testdata** – fiktiva kunder, policys, transaktioner. Arbetsgivare och försäkrade 2026-05-16, försäkringar och premiehistorik 2023–2026 i Fas 1d; återskapat i nya Lakebase-projektet 2026-10-11

## 🔵 Operatörscentral på VD-nivå – projekt 10

**Preciserat på Karls uppdrag 2026-10-25.** Den tidigare utredningen om en
admin-flik med inbyggd Claude utvecklas till en modelloberoende ledningsyta:
bolagsläge, team/agentkostnader, frågor mot data och inriktningsbeslut.
Handläggarärenden och deras godkännanden stannar i specialiserade gränssnitt.
Det tidigare förslaget om fria fil-/CRUD-verktyg ersätts av harnessens behöriga
verktyg och domängateways; FastAPI/Jinja2/HTMX återanvänds.

Gemensam plan och beroenden: [Projekt 10](projekt/10_operatörscentral/PROJEKTPLAN.md).
Tekniska gränser: [operatörscentralen](02_system/operatörscentral.md).
Byggpaketen nedan ändrar inte B-028:s fasordning eller prioriteten på pågående arbete.

- [x] **2026-10-25 Plan och första skiss** – VD-avgränsning, ansvar mot projekt 2/8 och harness, OC-0–6 samt interaktiv designreferens med syntetiska exempel; ingen produktionsfunktion aktiverad
- [x] **2026-10-26 OC-0: Design och kontrakt** – [rekommendationerna A–X](02_system/operatörscentral_beslutsforslag.md) godkända genom **B-038**: mått- och händelsekontrakt, ledningseskaleringar, teamrouting, autentisering och en auktoritativ modell-/budgetkälla gemensam med 3b-9. Klar som design- och dokumentleverans; implementation sker i OC-1–8 och 3b-9, inga runtimeändringar
- [x] **2026-10-26 OC-1: Läsbar VD-översikt** – lokalt byggd/testad på `/central`: bolagsläge, team, kostnadsvy och måttunderlag med period, miljö och källreferenser. Saknade ekonomiska motorer markeras som ej beräknat och leverans-/kvalitetsmått som ej uppmätt. Integration mot Lakebase/BI återstår; [drift och begränsningar](02_system/operatörscentral_drift.md)
- [ ] **OC-2: Agentekonomi** – **smal lokal leverans byggd/testad 2026-10-26:** manifest, idempotent metadataindex och fördelning per team/modell/hashat uppdrag, okänd kostnad och loggtäckning utan dubblering av ackumulerade rot-/barn-/fortsättningsbelopp. Full försöks-/prisavstämning, loggrotation och leverans-/kvalitetsproducenter återstår; se driftbeskrivningen
- [ ] **OC-3: Fråga bolaget** – första avgränsade kedjan (OC-3a, B-041) byggs nu; nästa steg står i raden *Närmast* i prioriteringstabellen ovan. Kedjan gäller ett team, aktuarien, med definierat beståndsunderlag, mandat/budget och återfinnbar granskad rapport. Aktivering följer planens beroenden. Delegering compliance → aktuarie finns genom 3c-1; det ger ingen generell routing för denna frågeingång. *2026-10-27:* [designstoppet](02_system/fragekedja_beslutsforslag.md) godkänt (**B-041**); harness- och tjänstedelen byggd och testad lokalt (`get_company_metrics` som `AGENT` för aktuarien, flödet `company_question`, leveranslagring och adapter). Operatörsinloggningen (val H) är också klar. Kvar: rendering och vyer (Codex) och röktest mot riktig modell; kolumnrätterna är satta i Lakebase sedan 2026-10-31
- [ ] **OC-4: Ledningsunderlag** – sammanfattade inriktningsfrågor med alternativ, konsekvenser och uppföljning; inga rutinärenden eller generell handläggarkö
- [ ] **OC-5: Modellpolicy och budget** – global OpenAI-/Anthropic-/blandad policy, uttrycklig reservpolicy och teamundantag; förhandsgranskning, autentisering, versionssatt aktivering och ändringslogg. Återanvänd 3b-9 för körgränser; bygg ingen parallell budgetkälla
- [ ] **OC-6: Ekonomisk fördjupning och VD-scenario** – konsolidering/kapital/FTA/likviditet när projekt 2/5/6 levererar verifierade grunder, samt acceptans enligt projektplanen
- [ ] **OC-7: Flöden och produktparametrar** *(B-036)* – bolagsflöden startas och drivs från centralen. Flytta `/parametrar` från handläggar-UI:t hit, där den hör hemma som bolagsbeslut. *Rättat 2026-12-01:* `/floden` och adaptern `FlowConsole` avvecklades 2026-11-14; regeländringar beställs i Fråga bolaget. Samma operatörsidentitet och formulärskydd som i dag; styrvägens autentisering (OC-5) behövs inte för flödena. Kön ägs fortfarande av tjänstelagret, och förslag som gäller bolagsbeslut visas här
- [ ] **OC-8: Plattform och teamområden** *(B-036)* – en gemensam webbplattform med centralen som startsida och ett område per team. Handläggar-UI:t blir försäkringsteamets område. Compliance och aktuarie får egna områden med uppdrag, körningar, utkast och resultat, och senare team får sina när de byggs. Ett område exponerar bara teamets egen agent, och ett test vaktar gränsen. Centralen länkar till varje område och visar dess läge

**Första byggleveransen enligt B-038 är lokalt byggd:** OC-1 med en smal OC-2, därefter
frågor till ett team åt gången. Styrskrivningar och teamöverskridande uppdrag
öppnas först med respektive verifierat beroende. Inga nya externa konton skapas
inom planen. B-029:s BI-inriktning består.

---

## 💭 Att utreda / oklart

- [ ] **Öppna uppdrag och teamens egna ingångar** (2026-12-19). Följ upp
  [roller, vykontext, sammansättning av verktyg och varierade regeländringsprov](02_system/oppna_bolagsuppdrag.md)
  i projekt 12 och B-037. Samordna dokumentationsgenomgången enligt kort J.
- [ ] **Modellval och lärande** (2026-12-19). Utred [lokal behandling efter informationsklass](02_system/idelista.md#modellval-efter-informationsklass-och-uppgift)
  och [återkommande arbete som förslag till förbättring](02_system/idelista.md#från-upprepat-arbete-till-förbättringsförslag).
  Inga nya driftkrav eller mandat är beslutade.

- [x] **2026-10-11** **Git branch-strategi** – en namngiven branch per uppgift och AI-verktyg, merge till main efter operatörens OK (B-023, `AGENTS.md` §4)
- [ ] Hur ska godkännandeflöden fungera (mail till kund ska godkännas innan utskick)? *(ramverk beslutat i B-026: sidoeffektsklasser, `02_system/agentekosystem.md` §5.3. Godkännandekön och flaggan* endast handläggare *finns i tjänstelagret sedan Fas 1f T3 – tabellen `approval_requests`, `02_system/tjänstelager.md` §4 och §6, B-028. Gränssnittet för kön finns i handläggar-UI:t sedan Fas 4 (`/godkannanden`). Kvar: externa handlingar som utskick)*
- [ ] **Kvarvarande logglagring och sammanhängande spårbarhet** – AI-anropslogg och lokal körjournal i `logs/agent_runs/` är byggda (Fas 3/3b, B-025/B-026). Tjänstelagrets händelselogg finns i Lakebase (`operation_events`); ärende- och flödeskoppling finns i harness. Kvar: besluta Lakebase-lagring för körjournalen samt retention, åtkomst och avstämning mellan körningar, förslag och verksamhetshändelser. Befintlig lokal journal ersätts inte innan en verifierad lagringsväg finns
- [ ] Backup-strategi för databas och dokument *(aktualiserad 2026-10-11: Lakebase-projektet försvann. Genererad data återskapas med skripten, men data som skapas av handläggare och agenter via tjänstelagret – händelselogg, godkännanden, ändringar – går inte att återskapa. Delvis löst samma dag: `scripts/maintenance/backup_database.py` och `restore_database.py`, backup togs före T3. Kvar: schemalagd körning. Dokumenten versioneras i git. *2026-12-06:* [förslaget](02_system/backup_beslutsforslag.md) och verktygen är byggda och testade lokalt: kontrollsummor, `verify_backup.py` med provåterställning, `scheduled_backup.py` med kopia och ersättning av den förra schemalagda backupen (högst en gång i månaden, Karl 2026-12-06). Väntar på Karls val av kopieringsplats, första körningen mot Lakebase (OK) och skapandet av schemat. Känd lucka: tabeller utan modell återställs inte)*

---

## ✅ Klart

- [x] **2026-05-14** Skriva MASTER_CONTEXT.md
- [x] **2026-05-14** Skapa beslutslogg
- [x] **2026-05-14** Skapa att-göra-lista (detta dokument)
- [x] **2026-05-14** Ta emot regelverkskarta som grund för `04_regulatoriskt/`
- [x] **2026-05-14** Koppla Cowork till GitHub-repot Artificiellalecta via connector
- [x] **2026-05-14** Lägga upp grunddokumenten i repot (MASTER_CONTEXT, BESLUTSLOGG, ATT_GORA, regelverkskarta) som första commit
- [x] **2026-05-14** Skriva `.gitignore` – exkludera API-nycklar, `.env`, databasfiler, cache, virtuella miljöer m.m.
- [x] **2026-05-14** Beslut om databas – PostgreSQL via Supabase (B-014)
- [x] **2026-05-16** Databasschema, SQLAlchemy-modeller (`employers`, `insured_persons`), mockdatagenerator och seed-script

---

## 🗄️ Arkiv

### Äldre adminutredning – arkiverad 2026-10-25

**Historiskt underlag, ersatt av projekt 10 ovan.** Följ operatörscentralens plan och dagens harnessgränser; de äldre teknikförslagen nedan är inte aktiv bygginstruktion.

- **Designa och bygg admin-UI med inbyggd Claude-agent** *(kopplat till B-017)*

  Målet är en admin-flik i bolagets webbgränssnitt där operatören kan chatta
  med Claude direkt i bolagskontext – utan att behöva öppna Cowork separat
  eller ange sökvägar manuellt.

  **Hur mappåtkomst fungerar:**
  Bolagsmappens sökväg konfigureras en gång i serverns miljövariabler (`.env`).
  Varje ny konversation får automatiskt tillgång till mappstrukturen via
  förkonfigurerade fil-verktyg – samma princip som Cowork, men utan manuellt
  mappval. Operatören pekar ut bolagsmappen en gång vid installation; därefter
  är det transparent.

  **Tekniska komponenter att bygga:**

  1. **Python-backend (FastAPI)** – tar emot meddelanden från admin-UI:n,
     anropar modellen via AI-lagret (`src/ai/`, B-009 – inte direkt mot
     Claude API) med systemprompt + verktyg, returnerar svar.
     Sessionshistorik sparas per konversation (troligen i Lakebase, B-018).

  2. **Systemprompt (förkonfigurerad)** – laddas automatiskt vid varje
     konversation. Innehåller: bolagskontext (vad Artificiellalecta är),
     sökväg till bolagsmappen, aktiva regler och vilka verktyg som finns.
     Operatören behöver inte skriva något i första prompten.

  3. **Fil-verktyg** – Claude kan lista, läsa och skriva filer i bolagsmappen
     och dess undermappar. Definieras server-side med rot-sökväg från `.env`.
     Scopat till bolagsmappen – Claude kan inte nå filer utanför.

  4. **Lakebase-verktyg** *(B-018)* – CRUD-operationer mot databasen (hämta kunder,
     lägg till kund, uppdatera policy etc.). Definieras som Claude-tools i
     backenden med Lakebase-anslutningen från `.env`.

  5. **Frontend-chatyta** – enkel React- eller HTML-komponent inbyggd i
     admin-fliken. Skickar meddelanden till Python-backenden, visar svar.
     Inga Claude API-nycklar exponeras i frontenden.

  6. **Tabell-vyer** – enkla datavyer i admin-UI:n för att bläddra i
     databasens tabeller (kunder, policys, transaktioner etc.). Hämtas
     via Python-backenden, visas som filtrerbara tabeller i frontenden.
     Databricks-webbgränssnittet används som debuggingverktyg under utveckling;
     tabell-vyerna i admin-UI:n är den långsiktiga lösningen.

  **Läget 2026-10-12:** Komponent 1 (FastAPI-backend) och 6 (vyer) finns i handläggar-UI v1 (Fas 4), byggda ovanpå tjänstelagret i stället för direkta tabellvyer. Autentisering: v1 är bara lokalt utan inloggning. Delad backend: människor och agenter använder samma tjänstelager. Chatten (komponent 1–5 med modellanrop) byggs efter harness.

  **Utestående designfrågor att besluta:**
  - Ska sessionshistorik sparas (och i så fall var – Lakebase?)?
  - Vilka fil-operationer ska vara tillåtna (enbart läsa, eller även skriva)?
  - Autentisering till admin-fliken – enkel lösenordsskydd räcker för sandbox?
  - Ska samma backend användas av både agenter och mänsklig operatör,
    eller separata ingångar?

  **Beroenden:** Databricks Lakebase-instans måste vara uppsatt (se hög-prioritet).
  Bolagsmappens slutliga sökväg måste vara bestämd.

### Guide: Skapa Supabase-projekt *(arkiverad 2026-07-08 – databasval ersatt av B-018/Databricks Lakebase)*

1. Gå till **supabase.com** och klicka på *Start your project* (eller *Sign in* om du redan har konto)
2. Logga in – enklast via GitHub-kontot du redan har (då hänger projekten ihop) eller via e-post
3. Klicka på *New project*. Välj vilken organisation det ska tillhöra (din egen personliga räcker)
4. Fyll i:
   - **Project name:** `Artificiellalecta` (eller liknande)
   - **Database password:** Generera ett starkt lösenord. **Spara det säkert** (lösenordshanterare) – det går inte att se igen efteråt
   - **Region:** Välj `Europe (Stockholm)` eller `Europe (Frankfurt)` – närmast = snabbast
   - **Pricing plan:** Free
5. Vänta ~2 minuter medan projektet sätts upp
6. När det är klart, gå till **Project Settings → API**. Spara följande (men lägg dem ALDRIG i Git):
   - **Project URL** (ser ut som `https://xxxxx.supabase.co`)
   - **anon public key** (för läsåtkomst)
   - **service_role key** (för full åtkomst – behandlas som lösenord)
7. Gå till **Project Settings → Database** och spara **connection string** (för SQLAlchemy)

**Tips:** Logga in i projektet minst en gång i veckan så pausas det inte. Eller acceptera att det pausas – det räcker att klicka *Restore project* om så händer.

### Byt DATABASE_URL till Supabase Connection Pooler *(arkiverad 2026-07-08 – ersatt av Lakebase-uppgiften under Hög prioritet)*

Direktanslutningen `db.<projref>.supabase.co:5432` var IPv6-only på free-tier och föll på vanliga svenska hemnät. Lösningen hade varit att byta till Connection Pooler-URI:n (`aws-0-<region>.pooler.supabase.com:6543`) via Transaction-fliken i Supabase. Blev inaktuell när B-018 ersatte Supabase med Databricks Lakebase innan uppgiften hanns slutföras.
