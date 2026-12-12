# Konceptuell struktureringsplan: Uppbyggnadsfas vs. Live-fas i Artificiellalecta

> **Syfte:** Detta dokument är ett konceptuellt förslag för hur kodbas, skript, tester och dokumentation i `Artificiellalecta` kan struktureras för att behålla projektets starka arkitektur samtidigt som vi löser den växtvärk som uppstått – genom att tydligt skilja på **hur bolaget byggs** och **hur bolaget drivs**.

---

## 1. Sammanfattning och kärntes

Idag har projektet en **ovanligt solid teknisk grund** (ett gemensamt tjänstelager i `src/services/`, ren AI-abstraktion i `src/ai/`, och principen att människa och agent använder samma operationer). Det som ändå gör att vissa delar börjar skava beror i grunden på **ett enda strukturellt fenomen**:

> **Byggarbetsplatsen och själva företaget delar samma utrymme.**

Eftersom vi fortfarande är mitt i uppbyggnaden av det AI-native tjänstepensionsbolaget (enligt visionen i [MASTER_CONTEXT.md](file:///c:/Claude/Artificiellalecta/MASTER_CONTEXT.md), B-024 och B-037) behöver repot idag hantera både:
1. **Programstyrning och etappbyggen** – delprojektplaner, beslutsförslag, etappvisa verifieringsskript (`paket_b_steg1`–`9`), databas-migrationer per byggsteg och utvecklarregler för kodagenter.
2. **Företaget i drift (”Live-fasen”)** – den operativa försäkringsplattformen, agentteamen, operatörscentralen, simulerade motparter, styrdokument, regelverkstolkningar och produktregler.

När dessa två världar blandas i samma mappar uppstår brus:
- Drift-agenter och människor som ska orientera sig i *företaget* möter hundratals spår av *hur företaget byggdes*.
- Platta mappar (`tests/`, `src/agents/`, `scripts/simulation/`, `02_system/`) växer för varje leveranspaket utan naturlig slutpunkt.
- Gränsen mellan engångsverktyg (migrationer, steg-verifiering) och löpande driftverktyg suddas ut.

**Målet med denna plan** är inte en riskabel ”big bang”-omskrivning mitt i pågående leveranser (som novembers månadsstängning), utan en **tydlig målbild i tre zoner** och en **stegvis övergång** som respekterar existerande beslut (framför allt B-015 om en gemensam `src/`-rot, B-028 om tjänstelagret och B-037 om verklig verksamhet framför demospår).

---

## 2. Motivering: Vad som fungerar och vad som skaver

### 2.1 Det som redan är effektivt (och ska bevaras)
- **En gemensam kodrot (`src/`) utan silon per avdelning (B-015):** Att delprojekt 1–11 delar samma importerbara Python-kodbas förhindrar duplicering och gör att försäkringssystem, aktuarie, webb och agenter hänger ihop på riktigt.
- **Gemensamt tjänstelager (`src/services/`) med explicit åtkomstmodell (B-028):** Kontrakt, behörighetsregister ([access_register.yaml](file:///c:/Claude/Artificiellalecta/src/services/access_register.yaml)), godkännandekö och händelselogg gör att agenter och handläggar-UI inte kan kringgå bolagets regler.
- **Tydlig skillnad mellan AI-motor och domänlogik:** `src/ai/` sköter modeller och leverantörer, `src/agents/` sköter harness och mandat, medan `src/models/` och `src/services/` är ren affärslogik.
- **Styrning genom spårbara beslut:** [BESLUTSLOGG.md](file:///c:/Claude/Artificiellalecta/BESLUTSLOGG.md) och [MASTER_CONTEXT.md](file:///c:/Claude/Artificiellalecta/MASTER_CONTEXT.md) gör att man alltid kan ta reda på *varför* en lösning ser ut som den gör.

### 2.2 Konkreta problem som planen löser

| Problemområde | Nuläge i repot | Varför det skaver |
|---|---|---|
| **1. Blandade skript för bygge och drift** | `scripts/simulation/` har 50 filer uppdelade per byggpaket (`paket_b_steg1`–`9` med egna `common.py`, `verify.py`, `RAPPORT.md`), vid sidan av återanvändbara simulatorer som `run_paper_portfolio_month.py`. | Svårt att se vad som är *bolagets löpande körverktyg* vs *historiska verifieringsskript för en viss PR/etapp*. |
| **2. Migrationer inne i `src/utils/`** | 16 stycken `migration_*.py`-filer ligger i `src/utils/` samtidigt som körskripten ligger i `scripts/migrations/`. | `src/utils/` blandas mellan driftnära hjälpmedel (kalender, backup, db) och schemahistorik från uppbyggnaden. |
| **3. Platta mappar med många filer** | `tests/` har 118 Python-filer direkt i roten. `src/agents/` har över 35 filer i roten. | Man tappar visuell överblick över vilka delar som hör ihop funktionellt (t.ex. agent-harness vs VD-koordinering vs utvecklaragent). |
| **4. Otydlig gräns i `src/services/`** | ~35 moduler i `src/services/` och 33 moduler i `src/services/operations/`, ofta med identiska filnamn (`month_close.py`, `payout_orders.py`, `death_reports.py`, `capital_ledger.py`). | Nya utvecklare/agenter behöver lära sig konventionen utantill för att veta om logik ska in i kärnmodulen eller i `operations/`. |
| **5. Enstaka ”tunga” moduler** | [month_close.py](file:///c:/Claude/Artificiellalecta/src/services/month_close.py) är 1 897 rader. Flera andra (`payout_orders.py`, `payout_plans.py`, `salary_files.py`, `pensions.py`) är 740–830 rader. | Långa filer ökar kognitiv belastning och risk för merge-konflikter när flera agenter/utvecklare arbetar parallellt. |
| **6. Blandad dokumentation (spec vs historik)** | `02_system/` rymmer 34 Markdown-filer där aktuella specifikationer blandas med beslutsförslag, designstopp och modellprovsrapporter. `projekt/` lever parallellt med `01_domän/`–`06_design/`. | Hög risk för dokument-drift och att bolagets egna agenter i drift läser inaktuella byggplaner eller etapprapporter i onödan. |

---

## 3. Grundprincipen: Tre zoner för hela bolagets livscykel

För att visionen om ett **självgående (AI-native) tjänstepensionsbolag drivet av en operatör** ska fungera i praktiken behöver strukturen spegla att företaget har tre olika typer av arbete – både nu och när bolaget är ”live”:

```mermaid
flowchart LR
    subgraph Z3["Zon 3: Byggarbetsplatsen (Uppbyggnadsfas)"]
        P["projekt/ (Delprojekt 1-11)"]
        M["Historiska migrationer och etapppaket"]
        B["Byggregler (AGENTS.md, BESLUTSLOGG.md)"]
    end

    subgraph Z2["Zon 2: Bryggan (Kontrollerad förändring)"]
        D11["Ändringshantering & Utvecklaragent (Delprojekt 11)"]
        REL["Regeländring -> Konsekvens -> Test -> Release"]
    end

    subgraph Z1["Zon 1: Företaget i drift (Live-fas)"]
        CORE["Operativ plattform (src/models, services, web, agents, skills)"]
        KNOW["Bolagets kunskapsbas (01_domän, 03_skills, 04_regulatoriskt, 05_styrdokument, 06_design)"]
        OPS["Löpande drift & simulering (månadsstängning, motparter, dagliga körningar)"]
    end

    Z3 -- "Levererar & arkiveras när delprojekt blir klart" --> Z1
    Z2 -- "Tar över löpande förbättring & regeländringar i live-läge" --> Z1
    Z1 -- "Nya behov / lagändringar skapar ärenden" --> Z2
```

### Vad skillnaden betyder i praktiken
1. **Zon 1 – Företaget i drift (”Live-ytan”):**
   - Här bor allt som behövs för att **driva ITP1-bolaget månad efter månad**: försäkringssystem, kapitalförvaltning, aktuariell värdering, kund- och handläggargränssnitt, löpande motpartssimulering, samt de styrdokument och produktregler som *verksamhetsagenterna* arbetar efter.
   - **Viktig princip:** Ingenting i Zon 1 får vara beroende av tillfälliga byggskript eller projektrapporter i Zon 3.
2. **Zon 2 – Bryggan (Delprojekt 11 & regeländringskedjan):**
   - Ett verkligt (och simulerat) pensionsbolag blir aldrig ”färdigkodat” – lagar, skattetabeller, IBB och kollektivavtal ändras. Därför ska kod- och regeländringar *efter* uppbyggnaden inte ske som ad-hoc-byggpaket, utan genom bolagets egen ordinarie funktion för ändringshantering (Delprojekt 11).
3. **Zon 3 – Byggarbetsplatsen (Uppbyggnadsfasen):**
   - Innehåller sådant som bara behövs *medan vi bygger företaget från noll*: delprojektplaner (`projekt/`), etappverifieringar (`paket_b_steg*`), designstopp och engångsmigrationer.
   - När ett delprojekt eller leveranspaket är verifierat och infört i Lakebase ska dess byggspår **inte ligga kvar i den aktiva arbetsytan**, utan tydligt markeras som arkiverat/avslutat.

---

## 4. Konceptuell målbild per del av repot

### 4.1 Dokumentations- och kunskapsstrukturen (”Vem läser vad?”)

En avgörande förbättring i ett AI-native bolag är att skilja på **dokumentation för bolagets verksamhetsagenter (Live)** och **dokumentation för byggare/utvecklaragenter (Uppbyggnad)**.

| Kategori | Roll i Live-fas | Föreslagen struktur och regel |
|---|---|---|
| **Bolagets kunskapsbas** | Läses löpande av verksamhetsagenter (Compliance, Aktuarie, Handläggare) och Operatörscentralen | `01_domän/`, `03_skills/`, `04_regulatoriskt/`, `05_styrdokument/`, `06_design/` förblir **rena och aktuella**. Inga byggplaner eller historiska utkast bland gällande regler. |
| **Systemhandbok (`02_system/`)** | Beskriver hur det *nuvarande* systemet fungerar (arkitektur, databas, tjänstelager, drift) | Rensa upp `02_system/` i två skikt: **(1) Aktuell systemdokumentation** direkt i `02_system/` och **(2) Historiska beslutsunderlag & designstopp** i `02_system/underlag/` (eller arkiv). |
| **Byggstyrning (`projekt/`)** | Behövs under uppbyggnaden av Delprojekt 1–11 | När ett delprojekt nått drift/verifiering flyttas löpande backlog bort från aktivt fokus, och `projekt/` övergår till att vara historik medan löpande ändringar går via Delprojekt 11:s ärendekö. |
| **Styrfiler i roten** | Styrning av mänsklig operatör + AI-utvecklare | Behåll [MASTER_CONTEXT.md](file:///c:/Claude/Artificiellalecta/MASTER_CONTEXT.md), [BESLUTSLOGG.md](file:///c:/Claude/Artificiellalecta/BESLUTSLOGG.md), [ATT_GORA.md](file:///c:/Claude/Artificiellalecta/ATT_GORA.md), [AGENTS.md](file:///c:/Claude/Artificiellalecta/AGENTS.md), [CLAUDE.md](file:///c:/Claude/Artificiellalecta/CLAUDE.md). Låt `ATT_GORA.md` vara kort och framåtblickande genom att flytta avklarade etapper till en separat `historik/`-fil oftare. **Viktig nyans vid övergång till Live:** dagens `AGENTS.md` och `CLAUDE.md` är skrivna för *uppbyggnadsfasen* (delprojekt, parallella worktrees, byggordning) och behöver ställas om till *Live-/förvaltningsregler* (driftskydd mot Lakebase, ändringshantering i Zon 2 samt checklista för nya tjänster och produktregler) – gärna som en modellagnostisk huvudfil (`AGENTS.md`) med tunna pekare i `CLAUDE.md` m.fl. |

**Konkret vinst för AI-agenter:** Agent-gateways i `src/agents/gateways/` (dokument och regelverk) kan ha en stenhård tillåten rotlista som **bara** pekar på bolagets levande kunskapsbas – aldrig på `projekt/`, `scripts/` eller gamla byggunderlag.

---

### 4.2 Kodbasen (`src/`) – En paketrot, tydligare inre ordning

Principen från B-015 (en enda `src/`-rot med engelska modulnamn) är helt rätt och behålls. Förbättringen sker *inuti* tre områden som idag blivit för breda eller tunga:

#### A. Dela upp `src/agents/` i fyra funktionella underpaket
Idag ligger över 35 filer platt i `src/agents/`. En naturlig gruppering speglar de olika rollerna:

- `src/agents/harness/` – Själva motorn: `loop.py`, `dispatcher.py`, `scope.py`, `skills.py`, `profile.py`, `results.py`, `journal.py`, `trace.py`, `continuation.py`, `delegation.py`, `errors.py`, `ecosystem.py`, `ecosystem.yaml`. *(Zon 1: Infrastruktur)*
- `src/agents/company/` – VD-/bolagsnivån: `company_missions.py`, `company_coordination.py`, `company_decisions.py`, `company_capabilities.py`, `company_store.py`, `company_team_catalog.py`, `company_tools.py`, `mission_archive.py`, `deliveries.py`. *(Zon 1: Live-orkestrering)*
- `src/agents/workspaces/` – Domänspecifika teamytor och policys: `case_workspace.py`, `case_runs.py`, `case_policy.py`, `case_policy.yaml`, `actuarial_dialogue.py`, `actuarial_workbench.py`. *(Zon 1: Teamarbete)*
- `src/agents/development/` – Utvecklaragent och sandlåda: `development.py`, `development_codex.py`, `development_sandbox.py`. *(Zon 2: Bryggan / Delprojekt 11)*
- `src/agents/gateways/` och `src/agents/flows/` – Behålls som idag.

*(Genom tunna re-exporter i övergångsfasen behöver inga befintliga importer gå sönder direkt.)*

#### B. Tydliggör kärntjänster vs `operations/` i `src/services/` – och bryt upp jättefiler
1. **Standardisera rollfördelningen mellan `src/services/<domän>.py` och `src/services/operations/<domän>.py`:**
   - **Regel:** `src/services/operations/` är *enbart* det tunna kontrakts- och åtkomstskiktet (Pydantic-in/utdata, `@operation(...)`-dekoratorer, behörighetskontroll, anrop till kärntjänst). Ingen affärslogik får bo där (t.ex. bör tung logik i [salary_files.py](file:///c:/Claude/Artificiellalecta/src/services/operations/salary_files.py) på sikt ligga i en kärntjänst).
   - **Överväg domänmappar för stora block:** När en kärntjänst växer förbi ~600–800 rader bör den bli ett paket i stället för en fil.
2. **Konkret exempel – bryt upp [month_close.py](file:///c:/Claude/Artificiellalecta/src/services/month_close.py) (1 897 rader) till ett paket `src/services/month_close/`:**
   - `__init__.py` – Exporterar nuvarande publika API (`plan_month`, `apply_month` m.fl.) så anropare inte märker någon skillnad.
   - `types.py` – Dataklasser, planer, kontrollsummor och resultatstrukturer.
   - `steps.py` – De rena stegen i PR-ITP1-020 (öppning, avkastning, avgift/skatt, premieintag, utbetalning/dödsfall).
   - `corrections.py` – Logik för `month_correction` och kedjning (`supersedes_id`).
   - `controls.py` – Avstämningar, nollrest-kontroller och blockeringsvillkor.
   - `persistence.py` – Låsning, transaktionsskrivning och läsning av föregående läge.
   - Samma princip kan sedan användas för [payout_orders.py](file:///c:/Claude/Artificiellalecta/src/services/payout_orders.py) (828 rader) och [payout_plans.py](file:///c:/Claude/Artificiellalecta/src/services/payout_plans.py) (743 rader) när de växer vidare.

#### C. Flytta ut migrationslogik ur `src/utils/`
- De 16 modulerna `src/utils/migration_*.py` hör inte till bolagets löpande verktygslåda.
- Flytta dem till `src/migrations/` (eller `scripts/migrations/_modules/` om de bara ska köras av CLI). Då blir `src/utils/` rent: databasanslutning, backup/restore, bankkalender, checksums och OCR.

---

### 4.3 Skriptlagret (`scripts/`) – Skilj på Drift, Simulering och Leveranspaket

Idag ligger löpande driftverktyg, röktester och 50 etappskript från byggpaket B sida vid sida. I målbilden delas `scripts/` upp efter **när och varför något körs**:

```text
scripts/
├── ops/                  ← LIVE: Återkommande drift i bolaget (månadsstängning, daglig ärendearbetare,
│                           start av webb-UI, backup/restore, rollhantering)
├── simulation/           ← LIVE (simulerad omvärld): Löpande motpartssimulering (lönefiler, bankfiler),
│                           portföljmånad, syntetiska marknadsdata
├── analysis/             ← LIVE / ANALYS: Fristående aktuariella/BI-körningar och rapporter
├── documentation/        ← UNDERHÅLL: Generera operationslistor, skillkatalog, presentationer
├── testing/              ← KVALITET: Testväljare (run_tests.py)
├── diagnostics/          ← KVALITET: Hälsokontroller och röktester (AI, DB, kedjeprov)
├── migrations/           ← UPPBYGGNAD & RELEASER: Kontrollerade schemaändringar
├── setup/                ← UPPBYGGNAD / NY MILJÖ: Grundtabeller och seedning (startläge, demo)
└── deliveries/           ← ARKIV / UPPBYGGNAD: Avslutade stegpaket (t.ex. paket_b_steg1..9)
                            som bara behålls för spårbarhet efter verifiering
```

**Varför detta gör stor skillnad:**
När någon öppnar `scripts/` i Live-fasen ser de direkt att `ops/` och `simulation/` är det som driver det simulerade bolaget framåt varje dag/månad, medan `deliveries/` och `migrations/` bara är bygg- och uppgraderingshistorik.

---

### 4.4 Testsviten (`tests/`) – Spegla `src/`

Istället för 118+ filer i en enda lång lista bör `tests/` spegla strukturen i `src/`:

```text
tests/
├── conftest.py
├── agents/          ← test_agent_*, test_case_workspace*, test_company_missions, test_delegation...
├── ai/              ← test_ai_*
├── analytics/       ← test_portfolio_impact, test_fta_valuation...
├── design/          ← test_design_*
├── migrations/      ← test_migration_* (11+ filer)
├── models/          ← test_models_*
├── reporting/       ← test_reporting_*, test_product_report
├── services/        ← test_services_*, test_month_close, test_payout_*, test_death_reports...
├── simulation/      ← test_counterparty_simulation, test_paper_portfolio_month...
├── skills/          ← test_calculation_*
└── web/             ← test_web_* (17+ filer + web_environment_client.cjs)
```

Samtidigt kopplas [selection.py](file:///c:/Claude/Artificiellalecta/src/testing/selection.py) och [run_tests.py](file:///c:/Claude/Artificiellalecta/scripts/testing/run_tests.py) till dessa undermappar, vilket gör ändringsstyrt testurval ännu tydligare och enklare att underhålla.

---

### 4.5 Miljöer och data – Tydlig separation även i databasen

Skiljelinjen mellan *uppbyggnad* och *live* gäller inte bara filer, utan även data:
1. **Miljö separation:**
   - **Lokal / Demo / `svc_test`:** Används under uppbyggnad och av Delprojekt 11 (utvecklaragent + automatiska tester).
   - **Lakebase (”Live-miljön”):** Här ska *endast* bolagets ordinarie operativa operationer, schemalagda arbetare och godkända releaser verka.
2. **Inga engångsskript mot ”live”-databasen efter övergång:**
   - Idag körs t.ex. novemberstängningen med etappskript (`scripts/simulation/paket_b_steg3/close_month.py`) medan webben (`/pensioner`) infördes i steg 8.
   - Målbilden för Live-fasen är att **all ordinarie månadsdrift** (stängning, utbetalning, AVK-antagande, skatteavdrag) sker antingen via handläggar-/operatörsgränssnittet (`src/web/`) eller via generella driftskript i `scripts/ops/` som anropar samma `src/services/operations/` – aldrig via paket-specifika skript.

---

## 5. Stegvis genomförandeplan (utan att störa pågående arbete)

Eftersom projektet är aktivt (bl.a. med novembers stängning i Lakebase och slutförandet av paket B) bör förändringen göras i **fyra lugna faser** på separata brancher enligt `AGENTS.md`:

### Fas 0: Nu direkt – ”Sluta fylla på röran” (Ingen refaktorering krävs)
- **Inför enkla placeringsregler för ny kod:**
  - Nya etapp-verifieringar läggs i `scripts/deliveries/<paket>/`, inte i `scripts/simulation/`.
  - Nya tjänster större än ~600 rader startas som paket med undermoduler från början.
  - Nya tester läggs i domänundermapp under `tests/` (pytest hittar dem automatiskt).
- **Markera status i dokumentationen:** Klargör i `02_system/` vilka filer som är *levande specifikation* och vilka som är *historiska beslutsunderlag*.

### Fas 1: Låg-risk-städning av skript, tester och migrationer (Efter novembers stängning)
1. **Flytta avslutade stegpaket:** När paket B steg 3–9 är verifierade och stängda i Lakebase, flytta `scripts/simulation/paket_b_steg*` till `scripts/deliveries/paket_b/` (och uppdatera hänvisningar i `02_system/skriptkatalog.md` och `ATT_GORA.md`).
2. **Strukturera `tests/`:** Dela upp testfilerna i undermappar (`services/`, `web/`, `migrations/`, `agents/`, osv.) med `git mv` och verifiera `scripts/testing/run_tests.py --run` på hela sviten.
3. **Flytta `src/utils/migration_*.py`:** Skapa `src/migrations/` och lägg migrationsmodulerna där (med tillfälliga re-exporter eller uppdaterade importer i `scripts/migrations/`).

### Fas 2: Modulär uppsnyggning inuti `src/`
1. **Bryt upp `src/services/month_close.py`:** Dela upp i paketet `src/services/month_close/` med bevarat publikt gränssnitt.
2. **Gruppera `src/agents/`:** Inför `harness/`, `company/`, `workspaces/` och `development/` (med bevarade re-exporter under övergången så inget går sönder).
3. **Renodla `src/services/operations/`:** Flytta eventuell kvarvarande tung affärslogik (t.ex. filtolkning i `salary_files.py`) ner till kärntjänstlagret så `operations/` konsekvent bara är tunna API-kontrakt.

### Fas 3: Övergång till ”Live-läge” (När kärndelprojekten sitter)
1. **Rensa aktiv backlog och projektkatalog:** Flytta avslutade delprojektplaner och historiska rader i `ATT_GORA.md` till arkiv så att arbetsytan speglar *bolagets pågående drift*.
2. **Lås agenternas läsytor:** Konfigurera dokument- och regelverksgateways så att bolagets verksamhetsagenter enbart läser Zon 1 (bolagets kunskapsbas + aktuell systemhandbok).
3. **Skifta utvecklingsmodell:** Stäng behovet av manuella `paket_b`-liknande byggpaket. Nya behov och regeländringar drivs därefter via **Zon 2 (Delprojekt 11: Utveckling och ändringshantering)** med ändringsärenden, isolerad sandlåda och granskad release.
4. **Ställ om styrfilerna (`AGENTS.md` / `CLAUDE.md`) till Live- och förvaltningsläge:** Ersätt eller rensa uppbyggnadsspecifika byggregler (delprojekt, etapppaket, `BESLUTSLOGG`-rutiner) med regler för driftskydd mot Lakebase, kontrollerad förändring i Zon 2 samt checklista för nya tjänster (`@operation`, `rules=[...]`, `access_register.yaml`, `list_operations.py`) och produktregler – samlade i en modellagnostisk huvudfil (`AGENTS.md`) med tunna pekare i verktygsspecifika filer (`CLAUDE.md`, ev. `GEMINI.md`).

---

## 6. Öppna beslutspunkter för operatören (Karl)

Innan något av ovanstående påbörjas i kod eller filer bör vi stämma av följande fyra vägval:

1. **Tidpunkt för flytt av `paket_b_steg*`:** Ska vi vänta tills både novembers och decembers planerade stängningar/steg 9-körningar i Lakebase är helt klara innan `scripts/simulation/paket_b_steg*` flyttas till `scripts/deliveries/`? *(Rekommendation: Ja, rör inte sökvägarna i pågående körlistor före nyår/avslutad etapp.)*
2. **Svenska tecken i dokumentmappar (`01_domän/`, `tjänstelager.md`):** Vill du behålla svenska tecken i dokumentnamnen för mänsklig läsbarhet (enligt B-015), eller vill du på sikt normalisera till `a/o` även där för smidigare CLI-/git-hantering på Windows? *(Rekommendation: Behåll enligt B-015 om läsbarheten är viktigare, eftersom Python-koden i `src/` redan är ren ASCII.)*
3. **Uppdelning av `tests/` före eller efter nästa stora byggblock:** Ska vi ta `tests/`-grupperingen som en egen liten städ-branch så snart en lugn lucka finns, eftersom den har låg risk och underlättar alla framtida leveranser?
4. **Vad räknas som ”Live-start” för bolaget?** Vill du definiera ett formellt delmål (t.ex. när ordinarie månadsstängning + utbetalning + operatörscentralen rullar utan etappskript) då bolaget formellt växlar från *Programbygge* till *Löpande drift + Delprojekt 11*?
   *Besvarad 2026-12-12 av B-065: driftstart bedöms med kriterierna K1–K22 i [driftstartsförslaget](02_system/driftstart_beslutsforslag.md) vid en genomgång vecka 8 2027. Fas 1–3 påbörjas i mars 2027.*
