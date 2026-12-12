# Tjänstelagret

> **Status:** 🟡 Beslutat (**B-028**), byggs i Fas 1f – **T1, T2 och T4 klara**. **T3 klart** för den överenskomna omfattningen: transaktionsgräns, `register_salary_report`, `set_policy_paid_up` och `correct_premium_transaction`, medan `terminate_policy` är uppskjuten (§9.1). Verifierat mot isolerad Postgres och migrerat i Lakebase 2026-10-11. **Fas 4 (handläggar-UI:t):** läsoperationer för godkännandekön och händelseloggen, samt anslutning, stamdata och arbetsgivare (§9.2). Kod: `src/services/`, register: `src/services/access_register.yaml`, förteckning: [tjänstelager_operationer.md](tjänstelager_operationer.md).
> **Bygger på:** B-017 (människa som fullständig operatör), B-020 (backend för två klienter), B-022 (försäkringsmodellen), B-026 (agentekosystem). Operationer: B-030 (T3), B-032 (anslutning och stamdata, Fas 4)
> **Relaterat:** `02_system/agentekosystem.md` (harness, skill-poddar), `01_domän/produktregler/` (reglerna operationerna implementerar), `02_system/databasschema.md`

---

## 1. Syfte

Alla operationer mot försäkringssystemet – att läsa och ändra försäkrade, försäkringar, förmåner, lägen och premier – går genom **ett gemensamt tjänstelager**. Samma operation används av:

- **handläggaren** via handläggar-UI:t (Fas 4),
- **agenter** via harness, där operationen blir ett verktyg i en skill-pod,
- **skript och batchkörningar** som operatören startar.

Det ger fyra saker på en gång:

1. **En implementation per affärsregel** – samma validering oavsett vem som anropar.
2. **Samma spår för människor och agenter** – varje ändring loggas med vem som gjorde den och varför (B-017).
3. **En plats att sätta gränser för agenter** – inklusive flaggan *endast handläggare* (§4).
4. **Data för BI** – händelseloggen blir historik att analysera (delprojekt 2).

---

## 2. Placering i arkitekturen

```
 Handläggar-UI (Fas 4)      Agenter (harness)        Skript / batch
        │ FastAPI                │ skill-poddar           │
        └───────────────┬────────┴────────────────────────┘
                        ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ Tjänstelagret  src/services/                                  │
 │   operationskontrakt · aktörskontroll · agentåtkomst ·        │
 │   godkännandekö · händelselogg                                │
 └──────────────┬───────────────────────────────┬───────────────┘
                ▼                               ▼
 Beräkningar (rena funktioner)          Databas (Lakebase via
 src/skills/calculation/ m.fl.          SQLAlchemy, src/models/)
 ← produktregler i 01_domän/produktregler/
```

**Regel:** ingenting utom tjänstelagret skriver till försäkringstabellerna. Befintliga engångsskript för schema, seed och genererad historik får fortsätta under uppbyggnaden och flyttas över efter hand.

Beräkningar som premiemotorn förblir rena funktioner utan databasåtkomst; tjänstelagret anropar dem. Agentverktyg byggs ovanpå tjänstelagrets operationer – inte direkt på beräkningarna eller databasen.

---

## 3. Operationskontrakt

Varje operation deklarerar:

| Fält | Innehåll |
|------|----------|
| `name` | Engelska `snake_case`, t.ex. `register_salary_report`. Blir verktygsnamnet för agenter |
| `description` | Vad operationen gör och när den används (svenska) |
| `input` / `output` | Pydantic-modeller – indatamodellen blir direkt verktygsdefinitionen för agenter (`ToolSpec.from_model`) |
| `kind` | `read` / `compute` / `write` / `external` – samma klasser som sidoeffektsklasserna i B-026 |
| `rules` | Produktregler som operationen implementerar, t.ex. `["PR-ITP1-001"]` – spårbarhet regel → kod |
| `pii` | Om operationen läser eller exponerar personuppgifter |

Vad agenter får göra med operationen står **inte** i operationen utan i registret (§4) – så att gränserna kan ändras på ett ställe.

Skiss:

```python
@operation(
    name="register_salary_report",
    description="Registrerar pensionsmedförande lön för en utbetalningsmånad (ny rapport eller rättelse).",
    kind="write",
    rules=["PR-ITP1-013", "PR-ITP1-014", "PR-ITP1-017"],
    pii=True,
)
def register_salary_report(ctx: OperationContext, data: SalaryReportInput) -> SalaryReportResult:
    ...
```

---

## 4. Agentåtkomst – registret och flaggan *endast handläggare*

Vad agenter får göra bestäms i **registret** `src/services/access_register.yaml` – en fil med en rad per operation. Vill du ändra vad agenter får göra ändrar du nivån på raden; ändringen går via commit och merge som allt annat. Handläggare får utföra alla operationer (B-017); registret kan senare utökas med handläggarroller om bolaget får fler personer.

```yaml
operations:
  get_insured_overview: AGENT
  register_salary_report: APPROVAL
  correct_premium_transaction: HUMAN_ONLY
```

Varje operation har en av tre nivåer:

| Nivå | Kod | Vad en agent kan göra | Exempel |
|------|-----|------------------------|---------|
| **Agent** | `AGENT` | Utföra direkt – om operationen ingår i agentens skill-poddar | Läsa försäkringsöversikt, förhandsberäkna premie |
| **Agent med godkännande** | `APPROVAL` | Förbereda. Operationen utförs först när en handläggare har godkänt (§6) | Registrera lönändring, sätta försäkring i fribrev |
| **Endast handläggare** | `HUMAN_ONLY` | Ingenting. Operationen syns inte som verktyg; agenten kan bara lämna över ärendet till en handläggare | Avsluta försäkring, rätta historiska premietransaktioner, ändra identitetsuppgifter |

**Effektiv nivå** är den strängaste av registrets nivå och tre golv:

| Golv | Effekt |
|------|--------|
| Operationen saknas i registret | `HUMAN_ONLY` – agentåtkomst måste öppnas uttryckligen |
| Operationen är `external` (påverkar omvärlden, §3.5) | Minst `APPROVAL` |
| Operationen är `write`/`external` och någon av dess produktregler har inte granskningsstatus `godkänd` (eller saknar regel) | `HUMAN_ONLY` – agenter rör bara det som vilar på en godkänd produktregel |

Registret kan alltså öppna för agenter, men aldrig förbi ett golv. Statusen läses ur `01_domän/produktregler/` (`services/rules.py`). Regelpaketet PR-ITP1 v1.0 antas **som helhet** genom ett samlat införandebeslut; utan det har varje regel status *specificerad* och räknas som ej godkänd. Paketet infördes genom **B-031** med giltighet från 2026-11-01, så reglerna är *kommande* till dess. Paketet räknas som infört när paketets `README.md` har raden `**Införandebeslut:** B-nnn` (överenskommelse med delprojekt 4). Står där också `**Gäller från:** ÅÅÅÅ-MM-DD` och dagen inte har kommit är reglerna *kommande* och räknas fortfarande som ej godkända – agenter rör inte framtida produktregler. En regel märkt *ersatt* är alltid ej godkänd, och det äldre formatet `**Granskningsstatus:** utkast/godkänd/ersatt` stöds fortfarande. Allt som inte går att läsa räknas som ej godkänt. En registerrad för en operation som inte finns ger fel vid start, så att stavfel inte tyst lämnar en operation stängd.

Tre saker hålls isär: **godkänd specifikation** (regelstatus och införandebeslut), **giltighet för en händelse** (`Gäller från`, och för beräkningar periodens parametrar – t.ex. premiemånadens inkomstbasbelopp) och **teknisk implementation** (vilka operationer som anger regeln, se förteckningen). Ett B-nummer i README bevisar bara det första. Varje utförd ändring loggar därför regelstatus och filversion vid verkställigheten i händelseloggens `detail`, t.ex. *Regelstatus: PR-ITP1-014 v1.0 kommande, gäller från 2026-11-01; paket PR-ITP1 v1.0 infört B-031, gäller från 2026-11-01*. Handläggare kan utföra operationerna före giltighetsdagen (B-017); loggen visar då att regeln inte gällde än.

**Regler:**

1. **Strängast som standard.** Saknas operationen i registret blir den `HUMAN_ONLY`.
2. **Kan bara skärpas förbi golven.** Team och poddar kan neka ytterligare operationer men aldrig öppna en `HUMAN_ONLY`.
3. **Verkställs i två lager:**
   - **Tjänstelagret** kontrollerar aktören vid varje anrop. En agent som anropar en `HUMAN_ONLY`-operation får ett fel – oavsett hur anropet kom dit. Det här är det egentliga skyddet.
   - **Harness** visar aldrig `HUMAN_ONLY`-operationer som verktyg, så agenten försöker inte ens.
4. **Bara en människa kan godkänna** ett agentförslag, och godkännandet loggas med både förslagsställare och godkännare.
5. **Registret är versionerat.** Varje ändring syns i en diff och godkänns vid merge. Den genererade förteckningen **[tjänstelager_operationer.md](tjänstelager_operationer.md)** (T4) visar för varje operation typ, produktregler och deras status, PII, registrets nivå, effektiv nivå och varför – t.ex. *APPROVAL i registret men HUMAN_ONLY eftersom PR-ITP1-014 är specificerad*. Den skapas med `python scripts/documentation/list_operations.py` (utan databas och utan modellanrop) och hämtar effektiv nivå från `ServiceLayer.decision()`; ett test fallerar om filen inte stämmer med koden, registret och regelstatusen. Samma nivåer per människans roll och agentteam – vad agenten gör själv, vad den föreslår och vad bara en människa får göra – står i den genererade **[beslutsratt_per_roll.md](beslutsratt_per_roll.md)** (B-065 K11, `python scripts/documentation/list_decision_rights.py`, läsvy på `/central/beslutsratt`). Att skydden håller prövas med `python scripts/operations/check_guardrails.py` (K2); var varje skydd sitter står i [guardrailkarta.md](guardrailkarta.md).

---

## 5. Aktörer och kontext

Varje anrop bär ett `OperationContext`:

| Fält | Innehåll |
|------|----------|
| `actor` | Vem som anropar: `human` (handläggare, t.ex. operatören), `agent` (agent-id + team) eller `system` (skript/batch som operatören startar) |
| `reason` | Motivering – obligatorisk för `write` och `external` |
| `run_id` | Agentkörningen (för agenter) – kopplar till körjournal och AI-lagrets anropslogg |
| `case_id` | Ärendet operationen hör till (`CASE-NNNNNN`, §9.3). Sätts av tjänstelagret ur indatans `case_number` om anroparen inte anger det |

`system` behandlas som handläggare i åtkomstkontrollen – i v1 är det alltid operatören som startar skripten – men loggas separat.

---

## 6. Godkännande

1. En agent anropar en `APPROVAL`-operation.
2. Tjänstelagret validerar indata och regler – förslaget ska vara giltigt redan när det läggs. En `write`-operation **provkörs** mot aktuellt databasläge och rullas tillbaka; ett förslag som inte går att genomföra (saknat underlag, fel läge, dubblett) avvisas direkt i stället för att hamna i kön. `external` provkörs aldrig.
3. Ett **godkännandeärende** sparas (operation, indata, motivering, föreslagen av, `run_id`) med status `pending`, och agenten får svaret *väntar på godkännande* med ärende-id.
4. Handläggaren ser kön i handläggar-UI:t (`/godkannanden`, [handläggar-ui.md](handläggar-ui.md)), granskar och godkänner eller avslår. Det planerade CLI:t byggdes inte; kön läses med `list_approval_requests`. Bara en människa (`human`) kan godkänna eller avslå – inte en agent och inte ett skript.
5. Vid godkännande körs operationen **på nytt mot aktuellt läge** (data kan ha ändrats), utförd av handläggaren, med agenten angiven som förslagsställare.

Kön ligger i tjänstelagret – inte i harness – så att människor ser alla förslag på ett ställe oavsett vilken agent eller vilket flöde som lade dem. Det justerar B-026, där harness skapade godkännandeärenden; harness tar nu bara emot svaret *väntar på godkännande*.

### 6.1 Transaktionsgräns

Varje anrop till tjänstelagret är **en databastransaktion** (`services/transaction.py`). Det som hör ihop sparas tillsammans eller inte alls:

| Anrop | Sparas i samma transaktion |
|-------|----------------------------|
| Utförd operation | Affärsändringen + loggraden `executed` |
| Agentförslag | Godkännandeärendet + loggraden `proposed` |
| Godkännande | Ärendets status `approved` + affärsändringen + loggraden `executed` (med förslagsställare och godkännande-id) |
| Avslag | Ärendets status `rejected` + loggraden `rejected` |
| Nekat agentförsök | Loggraden `denied` |

Fallerar något steg – operationen, loggraden eller själva commit – rullas allt tillbaka. Ett godkännande som fallerar lämnar alltså ärendet som `pending`; det kan avslås eller godkännas på nytt, och ändringen kan aldrig ha sparats utan sin loggrad eller sin status.

**Samtidiga godkännanden.** Godkännandet börjar med ett atomiskt anspråk på ärendet: `UPDATE approval_requests SET status = 'approved' … WHERE id = … AND status = 'pending'`. I Postgres (Lakebase) tar uppdateringen radlås: ett andra samtidigt godkännande väntar tills det första har gjort commit, prövar sedan villkoret på nytt och får ”redan approved”. Rullas det första tillbaka tar det andra över. Samma ärende kan därför aldrig verkställas två gånger, varken vid upprepade eller samtidiga anrop.

**Operationerna äger inte transaktionen.** De får sessionen via `ctx.session` men får inte göra `commit`, `rollback` eller stänga den – tjänstelagret stoppar en commit och avbryter anropet om transaktionen avslutats. Utan databas (tester) finns ingen rollback; kön i minnet återställer då själv sina ändringar om anropet fallerar.

---

## 7. Händelselogg

Varje utförd `write`- eller `external`-operation ger en rad i en append-only händelselogg:

| Fält | Innehåll |
|------|----------|
| tid, operation, regler | Vad som gjordes, enligt vilka produktregler |
| aktör, förslagsställare, godkännande-id | Vem som utförde, vem som föreslog, vilket godkännande |
| `run_id`, `case_id`, motivering | Koppling till agentkörning och ärende, och varför |
| berörda objekt | Försäkrad, försäkring, förmån – för att kunna visa historik per kund |
| indata, resultat | Enligt operationens PII-policy |

Läsningar av personuppgifter (`pii=True`) loggas också – vem tittade på vem – i linje med GDPR:s krav på spårbar åtkomst.

---

## 8. Relation till harness och skill-poddar

- En skill-pod listar operationer (och vid behov rena beräkningar).
- Harness bygger verktygsdefinitioner ur operationernas indatamodeller och **filtrerar bort `HUMAN_ONLY`**.
- Harness anropar tjänstelagret med agentens aktör och `run_id`. Ett `APPROVAL`-anrop ger *väntar på godkännande*, som agenten rapporterar vidare.
- Skill-kontraktets `side_effect` i B-026 motsvaras av operationens `kind`. Den nya flaggan `agent_access` kompletterar.

---

## 9. Byggordning (Fas 1f)

| Steg | Innehåll |
|------|----------|
| **T1** | Operationskontrakt, operationsregister, åtkomstregistret med golv och regelstatus, aktörer, åtkomstkontroll (§4–5), godkännandemekanism och händelselogg (i minnet/fil – databastabellerna i T3) – med tester som visar att en agent inte kan utföra `HUMAN_ONLY` |
| **T2** | Första läsoperationerna: försäkringsöversikt per försäkrad, premiehistorik, förhandsberäkning av premie (premiemotorn, PR-ITP1-001) |
| **T3** | Godkännandekön och transaktionsgränsen (§6.1) samt de första skrivoperationerna: `register_salary_report` och `set_policy_paid_up` (`APPROVAL`), `correct_premium_transaction` (`HUMAN_ONLY`). `terminate_policy` är uppskjuten (§9.1). Planerades som `register_salary_change` – namn och betydelse ändrades när modellen stämdes av (§9.1) |
| **T4** | Genererad förteckning över alla operationer med registrets nivå, effektiv nivå och skäl, typ, regler och PII |

Regelspecifika operationer (uttag, paus, återupptagande, garanti, pensionsbelopp) byggs på produktreglerna från delprojekt 4, antagna genom B-031 (gäller från 2026-11-01), tillsammans med pensions- och betalningsmotorn. Handläggar-UI:t (Fas 4) är byggt ovanpå tjänstelagret (v1 2026-10-12, [handläggar-ui.md](handläggar-ui.md)); sist kommer agentlagret (harness, Fas 3b, och handläggaragenten, Fas 5).

**Tabellerna** `operation_events` och `approval_requests` (`databasschema.md` §9b–9c) används automatiskt när tjänstelagret har en databasanslutning: händelsen skrivs i samma transaktion som ändringen, och godkännandekön överlever omstarter. Utan databas hamnar loggen i fil och kön i minnet.

**Tester:** tjänstelagret testas mot en SQLite-databas i minnet med samma modeller som Lakebase (`tests/conftest.py`, fixturen `insurance_db`). Modellerna är portabla utan att Postgres-DDL:en ändrats (`databasschema.md` §12). I produktion används `services.db.database_session_factory()` mot Lakebase via `DATABASE_URL`. Transaktionsgränsen och samtidiga godkännanden testas i `tests/test_services_transactions.py`; samtidigheten mot en SQLite-fil (`insurance_file_db`) där databasen köar transaktionerna. Det bevisar inte Postgres radlås – samma scenarier, samtidiga anrop till skrivoperationerna och T3-migrationen finns i `tests/test_services_postgres.py` och körs när `SERVICES_TEST_POSTGRES_URL` pekar på en **isolerad** Postgres (aldrig Lakebase-beståndet; `DATABASE_URL` vägras) och proven valts aktivt (`run_tests.py --postgres` eller `RUN_POSTGRES_TESTS=1`, `teststrategi.md`). Verifierat 2026-10-11 mot databasen `svc_test` i Lakebase-projektet (Postgres 17, READ COMMITTED): alla 7 passerar. Varje test skapar och tar bort ett eget schema.

**Byggda operationer** – med registrets nivå. Effektiv nivå och skäl (t.ex. att skrivningarna är `HUMAN_ONLY` för agenter till 2026-11-01, då PR-ITP1 v1.0 börjar gälla) står i den genererade förteckningen [tjänstelager_operationer.md](tjänstelager_operationer.md).

| Operation | Typ | Produktregler | PII | Register |
|-----------|-----|---------------|-----|----------|
| `get_insured_overview` | `read` | – | Ja | `AGENT` |
| `list_insured_persons` | `read` | – | Ja | `AGENT` (B-063 H5: bara handläggarens arbetslistmandat) |
| `get_premium_history` | `read` | – | Ja | `AGENT` |
| `get_salary_reports` | `read` | – | Ja | `AGENT` |
| `calculate_premium_preview` | `compute` | PR-ITP1-001 | Nej | `AGENT` |
| `register_salary_report` | `write` | PR-ITP1-013, -014, -017 | Ja | `APPROVAL` |
| `set_policy_paid_up` | `write` | PR-ITP1-013 | Ja | `APPROVAL` |
| `correct_premium_transaction` | `write` | PR-ITP1-001, -014, -017, -019, -032 | Ja | `HUMAN_ONLY` |
| `list_approval_requests` | `read` | – | Ja | `HUMAN_ONLY` |
| `count_approval_requests` | `read` | – | Nej | `HUMAN_ONLY` |
| `get_operation_events` | `read` | – | Ja | `HUMAN_ONLY` |

| `enroll_insured_person` | `write` | PR-ITP1-012, -013 | Ja | `APPROVAL` |
| `update_current_salary` | `write` | – | Ja | `HUMAN_ONLY` |
| `update_contact_details` | `write` | PR-ITP1-031 | Ja | `HUMAN_ONLY` |
| `register_employer` | `write` | PR-ITP1-012 | Ja | `HUMAN_ONLY` |
| `list_employers` | `read` | – | Nej | `AGENT` |

`list_approval_requests`, `count_approval_requests` och `get_operation_events` byggdes för handläggar-UI:t (Fas 4). De läser godkännandekön och händelseloggen som operationer, så att även läsningen av dem loggas. De är `HUMAN_ONLY`: kön och loggen är handläggarens kontrollyta, och agenter ska inte se andras ärenden (B-006). Händelseloggen per försäkrad väljs på indata och resultat (personnummer, försäkringsnummer, premieradens id), eftersom loggen saknar en egen kolumn för berörda objekt (§7).

**Beståndsurval:** `list_insured_persons` är handläggarens paginerade personlista och är
`HUMAN_ONLY`. Den söker bokstavliga delar av namn (alla namndelar i valfri ordning, även ÅÄÖ),
personnummer och försäkringsnummer samt filtrerar på nuvarande arbetsgivare och försäkringsläge.
Läge avser öppen period (`valid_to IS NULL`); personer med flera matchande försäkringar räknas
en gång. `no_policy` väljer personer utan försäkring. Resultatet innehåller namn, personnummer,
personstatus, arbetsgivare och försäkringsnummer med nuvarande läge, aldrig lön, kontakt eller
kapital. Högst 100 personer hämtas per sida. Loggen sparar urvalet, utan resultatlistan.

### 9.1 Skrivoperationerna i T3 – vad som stöds och vad som blockeras

Modellbehov och avgränsning stämdes av med operatören 2026-10-11 (**B-030**). En operation stöder bara de fall som står här. Övriga fall ger `BlockedError` med skäl och regel (manuell prövning) eller `ConflictError` vid dubblett eller inaktuellt läge, och ändrar ingenting. Alla tre låser berörda rader (`SELECT … FOR UPDATE` på person, försäkring eller premierad) så att samtidiga anrop prövas i tur och ordning; databasens unikhetsregler är sista skyddet (krock → `ConflictError`).

**`register_salary_report`** (ny tabell `salary_reports`, `databasschema.md` §8b) – pensionsmedförande lön (PR-ITP1-014) per person, arbetsgivare och utbetalningsmånad. Skiljs från aktuell lön på personen och från premien.
- *Stöds:* ny rapport (`kind="new"`, version 1) och rättelse (`kind="correction"`, ny version som pekar på den gällande; `corrects_version` måste vara den gällande). Uttrycklig noll; en månad utan rad saknar rapport. Ursprung (`employer`/`manual`), avsändarens referens och mottagningsdag sparas. Rapporten skapar ingen premie och räknar inte om gamla premier – en rättelse av en månad med premie redovisar premien, som rättas med `correct_premium_transaction`.
- *Skydd:* en dubblett för samma månad ersätter inte den gällande rapporten (PR-ITP1-017); samma avsändarreferens registreras inte två gånger; en rättelse som inte ändrar lönen eller utgår från en inaktuell version avvisas.
- *Blockeras:* annan arbetsgivare än den försäkrades nuvarande (anställningshistorik saknas i modellen), månad före ITP1-tillhörighet eller anställning, månad efter anställningens slut (slutlön/bonus prövas manuellt, PR-ITP1-013), framtida månad, mottagningsdag i framtiden eller före månaden, avliden försäkrad, och ny rapport för en månad som redan har premie från premiehistoriken.

**`set_policy_paid_up`** (befintlig `policy_states`) – arbetsgivarens avanmälan: anställningens sista dag registreras på den försäkrade (status `terminated`) och försäkringen går över i fribrev dagen efter (PR-ITP1-013).
- *Stöds:* försäkring med öppet `premium_paying`; slutdagen senast i går (fribrev från senast i dag). Premieperioden stängs, `paid_up` öppnas och hela tidslinjen valideras (ett öppet läge, inga överlapp). Sedan paket B steg 1 (§9.14) bär `policy_states` bara premieförloppet, så fribrevet registreras även när en uttagsdel betalas ut eller är pausad (fall 38). Uttagsdelarnas pensionsläge ändras inte och redovisas oförändrat i resultatet (`payout_parts`); ändras det ändå avbryts operationen.
- *Blockeras:* ett gammalt uttagsläge (`in_payout`, `payout_paused`, `terminated`) i premieförloppet – övergången till uttagsdelar ska köras först (§9.14), framtidsdatering (läsningen tolkar den öppna raden som dagens läge), fler premiebetalande försäkringar för personen, premie eller löneunderlag för månader efter slutdagen, avliden eller pensionerad person, och fribrev av andra skäl än avslutad anställning (t.ex. 66 år, där frivillig fortsättning enligt PR-ITP1-016 inte kan prövas). Ett redan registrerat annat slutdatum är en konflikt.

**`correct_premium_transaction`** (ny kolumn `premium_transactions.corrects_transaction_id`, `databasschema.md` §8) – lönerättelse av en premierad (PR-ITP1-019 p.1–2). Ursprungsraden ändras aldrig; en länkad `adjustment`-rad med differensen och fullt underlag skapas med status `pending`.
- *Stöds:* ej mottagen premie (`pending`/`invoiced`) – kredit eller tillägg på fordran; mottagen premie där rättad premie är minst det mottagna – tilläggspremie som ny fordran (kapital och garanti först när den tas emot, PR-ITP1-018). Omräkning med premiemånadens IBB (PR-ITP1-032) och trappan (PR-ITP1-001). Upprepade rättelser bygger på varandra; samma rättelse två gånger avvisas (differens noll).
- *Blockeras:* minskning av redan mottagen premie – återtag kräver spårad kapitalandel och historisk garantidel (PR-ITP1-019 p.3, PR-ITP1-020) som modellen saknar, så ingen andel av dagens kapital gissas; flera premierader samma månad (fördelning, PR-ITP1-015); andra radtyper än `premium`; makulerade rader; rader utan beräkningsunderlag eller som inte går att räkna fram igen; IBB som avviker från radens underlag; månad med justeringar utan länk; avliden försäkrad (PR-ITP1-010); rättad lön som inte stämmer med registrerat löneunderlag för månaden.
- `HUMAN_ONLY`: negativa rättighetsändringar och återkrav avgörs av människa (PR-ITP1-031).

**`terminate_policy` – uppskjuten.** Varken slutavräkning efter sista månadsrätten (PR-ITP1-027) eller dödsfallsavräkning (PR-ITP1-010) kan genomföras korrekt: båda kräver uttagsdelar, månadsanspråk, betalningsskuld och kapitaljournal. Ett avslut genom en lägesändring skulle kunna dölja kapital och anspråk, så det finns ingen operation och ingen registerrad.

### 9.2 Anslutning, stamdata och arbetsgivare (Fas 4, S5) – vad som stöds och vad som blockeras

Modellval och avgränsning stämdes av med operatören 2026-10-12 (**B-032**, underlag i `projekt/01_ärendehantering/OPERATIONER_BESLUTSFORSLAG.md`). Ingen schemaändring.

**`enroll_insured_person`** (PR-ITP1-012/013) skapar i en transaktion:

- den försäkrade (status `active`),
- en försäkring (nästa `AL-NNNNNN`),
- förmånen `retirement_dc`,
- läget `premium_paying` från den dokumenterade ITP1-tillhörigheten.

`signed_date` = `start_date` = tillhörighetsdagen. Databasen kräver start ≥ tecknad, så registreringsdagen och anmälans referens står i stället i händelseloggen och i lägets `note`. Anslutningen skapar ingen premie och skickar inget försäkringsbesked (villkor §14), och resultatet anger att beskedet inte är skickat.

- *Stöds:*
  - ny person hos en aktiv ITP-arbetsgivare;
  - tillhörighet senast i dag, inte före anställningen och inte före arbetsgivarens ITP-anslutning;
  - retroaktiv anslutning;
  - person under premieåldern, med `premium_paying`. Åldersgränserna läses ur samma versionerade produktparametrar som premieberäkningen, för tillhörighetens startmånad (PR-ITP1-013). `premium_from_month` anger beräknad premiestart enligt den månadens gräns; senare regeländringar kan påverka den faktiska premiestarten. Startvärdena är 25/66 år och ändras inte av denna koppling.
- *Blockeras:*
  - VD, ägare, utlandsanställd eller avstående, som kräver uttryckligt beslut (PR-ITP1-012);
  - tillhörighet i framtiden;
  - uppnådd slutålder för ordinarie premie vid start, enligt startmånadens parametrar; frivillig premie kräver separat prövning (PR-ITP1-016);
  - arbetsgivare som inte är aktiv eller har annat avtal än ITP (B-002);
  - befintligt personnummer med avslutad anställning. Återanställning och arbetsgivarbyte kräver anställningshistorik som modellen saknar.
- *Konflikt:* personen finns redan som aktiv. Två samtidiga anslutningar som räknar fram samma försäkringsnummer stoppas av unikhetsregeln (verifierat mot Postgres).

**`update_current_salary`** ändrar aktuell månadslön och tjänstgöringsgrad på personen. Det är stamdata, inte pensionsmedförande lön: PR-ITP1-014 tillåter inte avtalad lön som underlag. Ändringen skapar därför varken löneunderlag eller premie. Tidigare och nytt värde står i händelseloggen.

- *Blockeras:* anställningen har upphört, eller personen är pensionerad eller avliden.
- *Konflikt:* oförändrat värde.
- Operationen har ingen produktregel, så golvet (*write utan regel*) håller den `HUMAN_ONLY` för agenter.

**`update_contact_details`** ändrar e-post och telefon. Båda anges som de ska vara efter ändringen, och ett tomt fält tar bort uppgiften. Motiveringen anger hur rätt person verifierades (PR-ITP1-031). Namn och personnummer ändras inte.

- *Blockeras:* avliden försäkrad.
- *Konflikt:* oförändrade uppgifter.
- Operationen är `HUMAN_ONLY`, eftersom ett byte av e-post är en väg till kontokapning.

**`register_employer`** registrerar en ny försäkringstagare med ITP som kollektivavtal och organisationsnummer med kontrollsiffra.

- *Blockeras:* anslutningsdag i framtiden.
- *Konflikt:* organisationsnumret finns redan.
- Status, organisationsnummer och anslutningsdag ändras inte här, eftersom en arbetsgivares avslut berör alla dess försäkrade.

**`list_employers`** visar organisationsnummer, namn, status, anslutningsdag och antal aktiva försäkrade, utan kontaktpersoner. Listan läser inga personuppgifter och loggas inte.

**Regelversioner i de byggda fallen.** Premieberäkningar använder premiemånadens IBB och versionerade produktparametrar. Parameterversionerna följer med i `calculation_basis.parameters`; anslutning prövar åldersgränserna för tillhörighetens startmånad. En rättelse stoppas om ursprungspremien inte kan reproduceras ur sitt underlag. Regelstatus och filversion vid verkställigheten skrivs i händelseloggen (§4). Parameterändringsflödet har `ReleaseEvidence` som kontrollerar lagrade versioner före/efter giltighetsdagen. Detta är inte en allmän versionslåst releasekedja för samtliga verksamhetshändelser, regeltexter, system- och processändringar; den bredare spårbarheten återstår enligt B-037. Före 2026-11-01 (B-031) är operationerna handläggarstöd enligt kommande regler.

---

### 9.3 Ärenden (Fas 5, F5-2) – vad som stöds och vad som blockeras

Beslutat av operatören 2026-10-24 (**B-033**, underlag i `projekt/01_ärendehantering/ARENDEN_BESLUTSFORSLAG.md`). Tabellen `cases` (`databasschema.md` §9g). Kod: `src/services/operations/cases.py`.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `create_case` | `write` | Ja | `HUMAN_ONLY` | Registrerar ett ärende med nästa `CASE-NNNNNN` och status `open` |
| `get_case` | `read` | Ja | `AGENT` | Ärendet med försäkrad, arbetsgivare, månad, mottagning, status och inrapporterade uppgifter |
| `list_cases` | `read` | Ja | `AGENT` (B-063 H5) | Handläggarens lista: aktiva (standard), en status, stängda eller alla; urval på typ, handläggare och försäkrad |
| `update_case_status` | `write` | Nej | `HUMAN_ONLY` | Byter status bland de öppna och vid behov handläggare och senaste agentkörning |
| `close_case` | `write` | Nej | `HUMAN_ONLY` | Stänger med utfall och anteckning |

Skrivningarna saknar produktregel och är därmed `HUMAN_ONLY` för agenter även genom golvet. Harness skriver status efter en agentkörning som systemaktör (F5-3). Agenten kan bara läsa ärenden; harness begränsar `get_case` till körningens ärende.

**Ärendet i händelseloggen.** Tjänstelagret sätter `case_id` för varje anrop som gäller ett ärende: kontextens `case_id`, annars indatans `case_number`, och för `create_case` resultatets nummer. Anger både kontext och indata ett ärende måste de vara samma, annars stoppas anropet. Ärendets historik är därmed händelserna med dess `case_id` (B-033 val A), och ett agentförslag i ärendet får `case_id` i godkännandekön.

**`create_case`** – ärendetyp `salary_report`, kanal `manual` (v1). Uppgifterna (`details`) valideras som löneunderlag: lön ≥ 0, `new` eller `correction` (med `corrects_version` vid rättelse och bara då) och källa. Periodmånaden rundas till månadsförsta.

- *Stöds:* befintlig försäkrad och arbetsgivare; valfri försäkring som hör till personen; mottagningsdag senast i dag; valfri tidsfrist och handläggare.
- *Saknas:* personen, arbetsgivaren eller försäkringen (eller försäkringen hör till någon annan).
- *Blockeras:* mottagningsdag i framtiden.
- *Konflikt:* samma typ, arbetsgivare och avsändarreferens är redan ett ärende. Två samtidiga registreringar som räknar fram samma nummer stoppas av unikhetsregeln.

**`update_case_status`** byter mellan `open`, `in_progress`, `waiting_approval` och `waiting_info`. Ett stängt ärende ändras inte (konflikt). Stängning görs bara med `close_case`.

**`close_case`** – utfall `approved`, `rejected`, `supplement_requested`, `manual_review` eller `no_action`.

- *Kräver motivering:* `rejected` och `manual_review` (PR-ITP1-031).
- *Blockeras:* förslag i ärendet väntar i godkännandekön – de avgörs först; `approved` utan genomförd ändring i ärendet, alltså varken ett godkänt agentförslag eller en utförd skrivning med ärendets `case_id`.
- *Konflikt:* ärendet är redan stängt.

### 9.4 Produktparametrar (Fas 3c, 3c-P1) – vad som stöds och vad som blockeras

Beslutat av operatören 2026-10-25 (**B-035**, underlag i `02_system/flaggskeppsflöde.md`). Tabellen `product_parameters` (`databasschema.md` §9h). Kod: `src/services/parameters.py` (uppslag) och `src/services/operations/product_parameters.py`.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `get_product_parameters` | `read` | Nej | `AGENT` | Värdena som gäller en dag (standard i dag) och alla versioner med giltighet, tillstånd (gällande, kommande, upphörd, återkallad), produktregel, källa och beslut. Sedan A5 även kapitalavgift och skattebelastning per år |
| `schedule_product_parameter_change` | `write` | Nej | `APPROVAL` | Ny version från en framtida månadsförsta; den föregående avslutas dagen före (3c-P2) |
| `withdraw_product_parameter_change` | `write` | Nej | `HUMAN_ONLY` | Drar tillbaka en version som inte börjat gälla; den föregående gäller igen tills vidare (3c-P2). En årssats för skattebelastningen kan också dras tillbaka; föregående år förlängs då inte |
| `schedule_customer_tax_rate` | `write` | Nej | `APPROVAL` | Kundbelastningen för avkastningsskatt för ett kalenderår, räknad ur SLR året före (PR-ITP1-023) |

**Premieberäkningen följer parametrarna för premiemånaden.** `calculate_premium_preview` och `correct_premium_transaction` slår upp premieålder, satser och brytpunkter i `product_parameters` och skickar dem till premiemotorn. Versionerna står i `calculation_basis` (`parameters`, `age_window`).

- *Stoppas:* en parameter saknas för månaden (`NotFoundError`), två giltiga versioner av samma parameter samma månad, eller en premieålder som inte är hela år (`BlockedError`). Ingen tyst reserv.
- *Undantag:* finns tabellen inte (Lakebase före migrationen) används paketets värden PR-ITP1 v1.0 i koden, märkt i `calculation_basis`.
- *Inkomstbasbelopp som inte är fastställt:* `calculate_premium_preview` stoppas om premiemånadens IBB saknas. Med `latest_base_amount` räknar den i stället med det senast fastställda och anger året i `base_amount_assumed_from`. Det är ett antagande, som i beståndsinsikten, och flödets verifiering använder det (3c-3).

Skrivoperationerna bär produktreglerna PR-ITP1-001, -013 och -032 (respektive -032) och är därför `HUMAN_ONLY` för agenter till 2026-11-01. Därefter får en agent föreslå en ny version, men aldrig dra tillbaka en.

**`schedule_product_parameter_change`** – parameter, nytt värde, giltighetsdag (månadsförsta), regelns nya version, källa och beslut. Regeln följer parametern (åldrar PR-ITP1-013, satser och brytpunkter PR-ITP1-001). Versionen sparas med aktören som verkställde den; vid ett godkänt agentförslag står förslagsställaren i kön och händelseloggen.

- *Stöds:* en ny version från tidigast nästa månad; den gällande versionen avslutas dagen före.
- *Blockeras:* giltighet i innevarande eller passerad månad (ingen retroaktivitet, PR-ITP1-032); premieålder som inte är hela år mellan 16 och 80; premiesats utanför 0–1 (andel); brytpunkt som inte är positiv; parametrar som inte hänger ihop dagen ändringen börjar gälla (premieåldern från ska vara lägre än till, brytpunkten lägre än lönetaket).
- *Konflikt:* det finns redan en senare version (dra tillbaka den först – en kommande version per parameter i taget); en version, även återkallad, finns redan från samma dag; värdet är detsamma som det gällande.

**`withdraw_product_parameter_change`** – parameter och giltighetsdag.

- *Stöds:* en version som inte börjat gälla; den föregående får tillbaka `valid_to = NULL`.
- *Blockeras:* versionen har redan börjat gälla – då ändras värdet bara med en ny version.
- *Konflikt:* en senare version finns. *Saknas:* ingen giltig version från dagen.

En återkallad version ligger kvar som historik. Samma giltighetsdag kan inte återanvändas för parametern (unik nyckel och dag); välj en annan månad.

**`schedule_customer_tax_rate`** – år, genomsnittlig SLR året före (andel), regelns version, källa och beslut. Satsen räknas i operationen, `0,15 × max(SLR, 0,005)` med sex decimaler, och gäller 1 januari–31 december det året. Den bär PR-ITP1-023 och -032 och är `APPROVAL`: en agent får föreslå, en människa godkänner. Den monteras inte i någon podd.

- *Stöds:* nästa år, och innevarande år i efterhand. SLR för ett år publiceras först efter årsskiftet. Inget kan ha räknats på det nya året utan satsen, eftersom en saknad sats stoppar kapitalavräkningen (PR-ITP1-023).
- *Blockeras:* andra år än innevarande och nästa; ett glapp, alltså att föregående år saknar sats; innevarande år när det redan finns sparade datautdrag från årets början.
- *Konflikt:* året har redan en sats, även en återkallad (unik nyckel och dag); den rättas manuellt.
- *Inte här:* kapitalavgiften (PR-ITP1-022). En ändring kräver PR-ITP1-030:s ändrings- och informationsprövning, inte bara ett nytt tal.

### 9.5 Beståndsinsikt för en parameterändring (Fas 3c, 3c-B) – vad som stöds och vad som spärras

Beslutat i **B-035** (`02_system/flaggskeppsflöde.md` §5 *bestand*, val I och K). Kod: `src/services/operations/portfolio_impact.py` (operationen) och `src/analytics/parameter_impact.py` (den rena beräkningen och undertryckningen). Ingen schemaändring.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `estimate_parameter_change_impact` | `read` | Nej | `AGENT` | Baslinje mot scenario för de aktiva försäkrade år för år: berörda, extra premiemånader och extra premievolym, första berörda år, antaganden och dolda celler. Ändrar ingenting |

**Indata:** parameter (`key`, samma sex som i §9.4), nytt värde, giltighetsdag (månadsförsta) och `horizon_years` (1–45 år, standard 10).

**Beräkningen sker i betrodd kod.** Operationen läser de aktiva försäkrade (status `active` med en öppen försäkring i läget `premium_paying`) internt: födelsedatum ur personnumret, aktuell månadslön och ett känt slutdatum för anställningen. Identiteten lämnar aldrig operationen. För varje person och månad räknar premiemotorn premien två gånger:

- *Baslinjen* är de parametrar som gäller månaden enligt `product_parameters`, med samma uppslag som premieberäkningen (`services/parameters.py`, en fråga för hela perioden). Schemalagda versioner ingår.
- *Scenariot* är samma parametrar med det nya värdet från giltighetsdagen.

En person är berörd ett år om premien skiljer sig någon månad det året. Extra premiemånader är månaderna i premieåldern i scenariot minus i baslinjen, och kan bli negativa (lägre premieålder). Extra premievolym är scenario minus baslinje.

**Antagandena står i svaret:** dagens aktiva, inga nyanställda, inga avgångar och ingen dödlighet; dagens lön utan lönetillväxt; inkomstbasbeloppet för året och för år utan fastställt belopp det senast fastställda, utan uppräkning; ingen avkastning, ränta eller avgift. Volymen är summan av premier, inte kapital eller pension.

**Skydd mot röjande (`harness.md` §5.1):**

- *Inga individuppgifter i utdata:* inga personnummer, namn, födelsedatum, löner eller försäkringsnummer. Utdatamodellen har bara aggregat.
- *Små celler döljs:* ett år med 1–9 berörda visas som `dold`, och berörda, extra premiemånader, extra volym och scenariovolym blir `None`. Baslinjens volym döljs om 1–9 betalar premie det året. Samma gäller totalen, antalet aktiva och antalet som inte gick att beräkna. Noll visas som noll.
- *Kompletterande döljning:* de dolda åren ska tillsammans omfatta minst 10 berörda. Annars döljs också det minsta synliga året med berörda, så att en dold cell inte kan räknas fram som totalen minus de synliga.
- *Avrundning:* belopp i hela tusental kronor, grövre än en enskild månadspremie.
- *Ej beräknat är aldrig noll:* en månad utan parametrar (saknad version, två giltiga versioner eller parametrar som inte hänger ihop med det nya värdet) gör året `ej beräknad` med skälet. Totalen blir då också ej beräknad.

**Spärras:**

- *Blockeras:* giltighetsdag i innevarande eller passerad månad (tidigast nästa månad, som för schemaläggningen); värde utanför parameterns gränser eller som inte hänger ihop med övriga parametrar (samma kontroll som `schedule_product_parameter_change`, §9.4); tabellen `product_parameters` saknas.
- *Konflikt:* en senare schemalagd version av samma parameter finns efter giltighetsdagen. Då blir scenariot tvetydigt.
- *Ogiltig indata:* giltighetsdag som inte är en månadsförsta, okänd parameter, horisont utanför 1–45 år.

**Skydd mellan anrop (3c-T).** Operationen skyddar varje enskilt svar, men inte mot differenser mellan upprepade anrop med olika horisont, giltighetsdag eller värde. Därför är den monterad i podden `bestand` med parametermandat: dispatchern binder aktuarieagentens anrop till den parameterändring som grind 1 godkänt (`key`, `value`, `valid_from` och `horizon_years`, `ParameterChangeMandate`). Utan godkänt förslag i uppdraget är verktyget dolt. Före verifiering i Lakebase behövs databasrollen `agent_aktuarie` med `SELECT` på `insured_persons`, `policies`, `policy_states`, `base_amounts` och `product_parameters`, och rätt att skriva loggrader (val I, 3c-V). Rättigheterna är definierade i `src/utils/agent_roles.py`, provade mot isolerad Postgres och satta i Lakebase 2026-10-26 (`harness.md` §5.1).

### 9.6 Produktrapportens bestånd och premieflöden (A2, B-042) – vad som stöds och vad som spärras

Beslutat i **B-042** (`projekt/06_avdelningsfunktioner/AKTUARIETEAM_PLAN.md` §4.2 och §7). Kod: `src/services/operations/product_report_data.py` (operationerna) och `src/analytics/portfolio_snapshot.py` (döljning, födelseår och kohorter). Ingen schemaändring och ingen ny databasrätt: operationerna läser bara de tabeller och kolumner som `agent_aktuarie` redan har.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `get_portfolio_snapshot` | `read` | Nej | `AGENT` | Försäkringar per läge vid läsdagen och, för ej avslutade, per födelsedecennium. Dessutom personer i beståndet och årets nya försäkringar och fribrev. Ändrar ingenting |
| `get_premium_flows` | `read` | Nej | `AGENT` | Betalmarkerade premier och personer per avslutad månad under ett år, med årstotal. Samma definition som ledningsmåttet `get_company_metrics` |

**Indata:** `year` från 2023 till innevarande år. Inga andra fält: urvalet går inte att bredda eller smalna av till arbetsgivare eller personer.

**Definitioner:**
- Ett läge är det som gäller läsdagen. En försäkring utan läge den dagen redovisas som *läge saknas*.
- Födelseåret läses ur personnumret i betrodd kod; samordningsnummer räknas om.
- Premieflödet omfattar ordinarie premier och justeringar med status `paid`, efter betaldag. Innevarande månad ingår inte.
- En betalmarkering utan giltig betaldag gör hela året `failed`, som i ledningsmåttet.
- Flytt in eller ut redovisas som ej tillämpligt, eftersom produkten inte stöder flytt.

**Skydd mot röjande (`harness.md` §5.1):**
- Celler med 1–9 försäkringar eller personer döljs. Noll visas som noll.
- Läge och kohort är var sin grupp med känd total. Där döljs fler celler tills de dolda omfattar minst 10 försäkringar.
- Månaderna döljs så att de dolda tillsammans omfattar minst 10 olika personer. Annars kunde årstotalen röja en dold månad.
- Årets nya försäkringar och fribrev har ingen total att räknas fram ur och döljs bara primärt.
- Upprepade anrop med olika år ändrar inte läges- eller kohortcellerna. Rörelserna och månaderna tillhör var sitt år, så differenser mellan anrop röjer inga dolda celler. Därför behövs inget mandat.

**Spärras:** år före 2023 eller efter innevarande år (ogiltig indata), och okända fält.

### 9.7 Antagandebiblioteket (A4, B-042) – vad som stöds och vad som spärras

Beslutat i **B-042** (val C och I) och värderingskontraktet A1 §4. Kod: `src/services/operations/valuation_bases.py` (operationerna) och `src/services/valuation_bases.py` (scheman, kontrollsumma och startgrunder). Tabell: `valuation_bases` (`databasschema.md` §9j).

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `list_valuation_bases` | `read` | Nej | `AGENT` | Grunder, kurvor och avkastningsserier (`AVK-SIM`, sedan A5) med status, giltighet, beslut och kontrollsumma, och den gällande grunden per familj en viss dag |
| `get_valuation_basis` | `read` | Nej | `AGENT` | En grund med alla antaganden. Ett innehåll som inte stämmer med kontrollsumman stoppar läsningen |
| `propose_valuation_basis` | `write` | Nej | `APPROVAL` | Ny grund som förslag. Innehållet prövas mot ändamålets schema. Förslaget gäller inte |
| `adopt_valuation_basis` | `write` | Nej | `HUMAN_ONLY` | Antar ett förslag med giltighetsdag och beslutsreferens. Den gällande grunden i familjen avslutas dagen före |
| `reject_valuation_basis` | `write` | Nej | `HUMAN_ONLY` | Avslår ett förslag med en anteckning; förslaget finns kvar som historik |

**Produktregel för förslaget:** `propose_valuation_basis` bär PR-ITP1-031. Regeln säger att en språkmodell får föreslå beslut, att aktuariella beräkningar sker deterministiskt enligt låst grund och att människans godkännande loggas före materiell verkställighet. Utan regel skulle golvet göra operationen `HUMAN_ONLY` (§4). Före 2026-11-01 är den `HUMAN_ONLY` för agenter, eftersom paketet då ännu inte gäller.

**Aktuarieagentens förslagsväg (sedan 2026-11-02, B-045):** operationen monteras inte som eget verktyg i podden `antaganden`. Aktuarieagenten lägger i stället förslag genom arbetsbänkens `propose_basis` (podden `analys`, `actuarial_workbench`, [aktuarie_dialog.md](aktuarie_dialog.md)). Arbetsbänken kräver ett beräknat analysunderlag och anropar `propose_valuation_basis` i betrodd kod med aktuarieagenten som aktör. Tjänstelagret prövar då agentens nivå som vid alla anrop, så förslaget hamnar i godkännandekön (`APPROVAL`) och gäller inte förrän en människa har godkänt det och sedan antagit grunden med `adopt_valuation_basis` (`HUMAN_ONLY`). Rollen `agent_aktuarie` har fortfarande bara `SELECT` på `valuation_bases` och inga rättigheter på godkännandekön; skrivningen görs av serveranslutningen.

**Spärras:**
- *Blockeras:* antagande av något annat än ett förslag, och ändrat innehåll (kontrollsumman). En garantigrund (`guarantee`) kan inte antas med giltighet före nästa månadsförsta (B-027).
- *Konflikt:* en befintlig kod, eller en antagen grund i familjen som redan gäller från samma dag eller senare.
- *Ogiltig indata:* okänd familj eller kod, ett innehåll som inte följer schemat, och ett förslag som ska ersätta en grund i en annan familj.

### 9.8 Värderingsmotorn (A6, B-042) – vad som stöds och vad som spärras

Beslutat i **B-042** (val I och L) och värderingskontraktet A1 §2–7. Kod: `src/services/operations/valuations.py` (operationerna), `src/services/valuation.py` (körningen i betrodd kod) och `src/skills/calculation/fta_valuation.py` (beräkningen, [skill](../03_skills/beräkning/fta-vardering.md)). Tabeller: `valuation_extracts`, `valuation_runs` och `valuation_results` (`databasschema.md` §9k).

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `run_valuation` | `write` | Nej | `APPROVAL` | Bygger datautdraget – S-04 eller, med `source = ledger`, den operativa journalen (§9.15) – värderar varje försäkring och sparar körningen som utkast med kontrollsummor för utdrag, grund, kurva och resultat, kodversion, totaler, segment och kontroller |
| `list_valuation_runs` | `read` | Nej | `AGENT` | Körningarna med datum, ändamål, version, status, grund och kurva samt FTA, VÅ och U i kronor |
| `get_valuation_run` | `read` | Nej | `AGENT` | En körning som aggregat: indata med kontrollsummor, totaler, segment per läge och födelsedecennium med småcellsskydd, ej beräknade fall per orsak, kontrollerna och vad varje belopp är |
| `lock_valuation` | `write` | Nej | `HUMAN_ONLY` | Fastställer en basvärdering. Prövar kontrollerna och kontrollsummorna igen; en tidigare låst körning för datumet blir `superseded` |

**Systemsteg, inte agentverktyg:** `run_valuation` körs i betrodd kod före kvartalsbokslutet (§9.8b, A8) eller av människa, och monteras inte i någon podd. Nivån `APPROVAL` betyder att en agent bara kan föreslå en körning. Operationen bär PR-ITP1-028 (underskottet bärs av bolagets kapital) och PR-ITP1-031 (deterministisk beräkning på låst grund); utan regel skulle golvet göra den `HUMAN_ONLY` (§4). Aktuarieagenten har bara läsverktygen i podden `aktuariell`, och rollen `agent_aktuarie` har `SELECT` på körningar och resultat men inte på utdragen.

**Bas och scenario:** en basvärdering görs per kvartalsslut med den SIM-V och den kurva som gäller datumet. Ett scenario får ha vilket månadsslut som helst och en uttryckligen angiven grund och kurva (kontraktet §2). Det märks och kan aldrig låsas, varken i operationen eller i databasen.

**Granskningsbundet fastställande (2026-10-31):** `get_valuation_run` ger
`review_checksum` och `current_locked_run_id`. Läsprojektionens belopp, kontroller,
begränsningar, källhashar, versioner och den bas som skulle ersättas ingår i
granskningssumman. `lock_valuation` kräver nu `{run_id, reviewed_checksum}`, där
`reviewed_checksum` hämtas från den granskade läsningen; äldre anrop med bara id
måste uppdateras. Skillnaden prövas i låsningens transaktion och ger konflikt om
underlaget eller periodens bas ändrats. Postgres serialiserar besluten per datum
med ett transaktionsbundet advisory-lås även när ingen bas ännu finns, därefter
tas befintliga radlås. Endast en människa kan fastställa, även systemaktör nekas.
Inga nya tabeller eller rättigheter behövs. Läsning fortsätter utan åtkomst till
individutdragen. När totalsummor undertrycks döljs även kontrollernas detaljtexter.

Människans arbetsväg finns på `/team/aktuarie/varderingar`, se
[teamytans värderingssidor](aktuarie_varderingar.md). Kvartalsbokslutet på en
basvärdering ur journalen beskrivs i §9.8b.

**Spärras:**
- *Blockeras:* ett datum som inte är ett månadsslut, en basvärdering som inte är per kvartalsslut eller saknar gällande grund eller kurva, ett underkänt datautdrag (§5.3), saknad skattesats eller ett s_y under grundens golv, och ändrade grunder. Låset blockeras för scenarier, för körningar som inte är utkast, för underkända kontroller och när utdragets eller grundernas kontrollsummor inte stämmer.
- *Ogiltig indata:* en basvärdering med uttryckligt angiven grund eller kurva.

### 9.8a Kapitalbufferten E_min (A8 steg b, B-059) – vad som stöds och vad som blockeras

Tre operationer (`services/operations/capital_buffer.py`, logiken i `services/capital_buffer.py`, tabellen i
databasschema §9m):

- `run_capital_buffer_check` (`write`, `APPROVAL` i registret; agenter nekas i operationen) räknar E_min per ett
  stängt månadsslut t ur journalen, efter stängningen och månadens planbeslut: Σ max(0, V_stress − C) per
  uttagsdel plus 12 × ΣM för delar med en rätt i t+1 (PR-ITP1-028). Kontrollen sparas som utkast med
  kontrollsummor och aggregat. Samma resultat ger ingen ny rad. Ett bolagskonto under E_min öppnar eller fyller
  på ärendet `capital_buffer` utan person; inga operationer stoppas i v1 (A8-5).
- `get_capital_buffer_check` (`read`, `AGENT`) visar en kontroll som aggregat med småcellsskydd och
  granskningssumman. Inga individrader.
- `review_capital_buffer_check` (`write`, `HUMAN_ONLY`) är aktuariens granskning G1. Underlaget räknas om och
  måste ge samma kontrollsumma; annars körs kontrollen igen. En senare granskning för samma period ersätter den
  förra.

Den senast granskade kontrollen före en månad ersätter texten om stressgapet i månadens stängning och i
bolagskontots vy. Utan tabellen (före migrationen) blockeras operationerna, och stängningen och bolagskontot
visar stressgapet som förut. Flödesmotorn som P6-A8-001 A8-6 nämner avvecklades 2026-11-14; granskningen är
domänens egen beslutsväg, som `lock_valuation`.

**Spärras:**
- *Blockeras:* ett datum som inte är ett månadsslut eller saknar journalens stängda läge, tabellen saknas, en
  granskning av en kontroll som inte är utkast eller har underkända kontroller.
- *Konflikt:* fel granskningssumma, eller ett underlag som ändrats sedan kontrollen räknades (journal, planer,
  grunder eller bolagskonto).
- *Nekas:* agenter vid körning och granskning, och systemaktören vid granskning.

### 9.8b Kvartalsbokslutet på en basvärdering (A8 steg c, B-059 med tillägg 2026-12-01) – vad som stöds och vad som blockeras

Ordningen enligt P6-A8-001 A8-8, med grindarna som domänens egna människooperationer (tillägget i B-059):
`run_valuation` (bas ur journalen per kvartalsslut) → `prepare_valuation_close` → agentens rapport i
arbetsbänken → **G1** `lock_valuation` → **G2** `approve_valuation_close`. Logiken ligger i
`services/valuation_close.py`, tabellen i databasschema §9n.

- `prepare_valuation_close` (`write`, `APPROVAL` i registret; agenter nekas i operationen) återskapar basen ur
  det sparade utdraget och grunderna och räknar känsligheterna enligt kontraktet A1 §8 – räntekurvan ±50 och
  ±100 bp, dödsrisken −10 % och −20 %, driftkostnaderna +10 % – som ΔFTA, ΔVÅ och ΔU per kohort med
  småcellsskydd. Avkastningschocken på C är *ej beräknad* tills tillgångssidan finns. Samma steg tar fram
  avsättningsunderlaget: FTA, villkorad återbäring och underskott utan konton, som ingående balanser för den
  första basen och annars med IB och förändring. Samma underlag ger ingen ny rad.
- `get_valuation_close` (`read`, `AGENT`, podden `aktuariell`) visar underlaget som aggregat med
  granskningssumman. Aktuarieagenten läser det i arbetsbänken och skriver sin kommentar som rapport.
- `approve_valuation_close` (`write`, `HUMAN_ONLY`) är grinden G2. Basen ska vara låst (G1). Underlaget räknas
  om och måste ge samma kontrollsumma. En bifogad rapport ur arbetsbänken binds med id och kontrollsumma, och
  den ska bygga på en läsning av just detta underlag. Ett senare godkännande för samma datum ersätter det förra.

Inget bokförs: underlaget saknar konton, och rapportunderlaget till compliance väntar på M6 (A8-9).

**Spärras:**
- *Blockeras:* ett scenario, en bas som inte är ur journalen eller per kvartalsslut, en ersatt eller underkänd
  körning, G2 innan basen är låst, en rapport som inte bygger på underlaget, tabellen saknas.
- *Konflikt:* fel granskningssumma, eller ett underlag som ändrats sedan det förbereddes (bas, IB, grunder
  eller metod).
- *Nekas:* agenter vid förberedelse och godkännande, och systemaktören vid godkännande.

### 9.9 Premieunderlag ur löneunderlag (paket A steg 1, B-046) – vad som stöds och vad som blockeras

Beslutat i **B-046** och [P1-PREMIE-001](../projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) §4.3. Kod: `src/services/operations/premium_basis.py`. Ingen schemaändring: kopplingen till löneunderlaget (id, version, källa och källreferens) står i `calculation_basis.salary_report`. Lakebase-steget (steg 8) inför inga kolumner i `premium_transactions`; designstoppets kolumner (§5) utgår, godkänt av Karl 2026-11-08, och premieflödets tabeller och villkor förs in med `migrate_premium_flow.py` ([databasschema §12](databasschema.md#12-migrationer-och-versionering)).

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `create_premium_from_salary_report` | `write` | Ja | `HUMAN_ONLY` | Beräknar ordinarie premie ur den gällande versionen av löneunderlaget för person, arbetsgivare och månad och sparar en `premium`-rad med status `pending`. Rättat underlag ger en länkad `adjustment`-rad med differensen |

**Beräkning:** premiemånadens IBB och produktparametrar, noll utanför åldersfönstret (PR-ITP1-001, -013). Mottagare är personens enda uttagsdel som inte har startat under någon del av månaden (PR-ITP1-015, -025; sedan paket B steg 1, §9.14). Resultatet och `calculation_basis.recipient` anger delens nummer; vikten är 1. `calculation_basis` bär löneunderlagets id, version, källa och källreferens, arbetsgivaren, PR-paketet och parameterversionerna. Noll premie sparas men markeras som inte fakturerbar. Raden är en kommande fordran, inte kapital.

**Rättelse:** högre version av underlaget räknas om för samma månad. Differensen mot premieraden och dess länkade rättelser blir en ny `pending`-rad, märkt `unreceived_claim` eller `additional_premium`. Samma premie efter rättelsen ger ingen ny rad (`unchanged`). Hur rättelsen faktureras står i §9.11.

**Spärras:**
- *Blockeras:* premieperiod före 2026-10 (startluckan, PA1), avliden försäkrad, ingen ej startad uttagsdel (utbetalningen har startat), flera ej startade uttagsdelar – på flera försäkringar eller efter en delning – eftersom ingen fördelningsinstruktion finns (PR-ITP1-015), en månad vars premie inte bygger på registrerat löneunderlag, justeringar utan länk och en rättelse som skulle minska redan mottagen premie.
- *Finns inte:* inget registrerat löneunderlag för månaden; en saknad rapport ger ingen premie (PR-ITP1-017).
- *Konflikt:* premien bygger redan på den gällande versionen.

Bankdagskalendern för fakturans förfallodag finns i `src/utils/bank_calendar.py` och används av `create_invoice` (§9.11).

### 9.10 Löneunderlagsfil: intag, granskning och godkännande (paket A steg 2, B-046) – vad som stöds och vad som blockeras

Beslutat i **B-046** och [P1-PREMIE-001](../projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) §4.1–4.2. Kod: `src/services/operations/salary_files.py`, tabell `salary_files` ([databasschema §8c](databasschema.md#8c-tabell-salary_files--löneunderlagsfiler)).

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `import_salary_file` | `write` | Ja | `HUMAN_ONLY` | Tar emot en fil per arbetsgivare och period, kontrollerar kontrollsumman och validerar varje rad. Sparar fil och valideringsresultat; registrerar inga löner eller premier |
| `get_salary_file` | `read` | Ja | `HUMAN_ONLY` | Sammanställning, varje rads utfall och saknade rader. En fil som väntar valideras om mot dagens bestånd och får en aktuell granskningssumma |
| `approve_salary_file` | `write` | Ja | `HUMAN_ONLY` | Godkänner med granskningssumman och en valfri beslutsanteckning (`decision_note`; standardflödet anger policyn där, B-064). I en transaktion: giltiga rader registreras med `register_salary_report`, premieunderlag skapas med `create_premium_from_salary_report` och avvikande eller saknade rader blir ärenden |
| `reject_salary_file` | `write` | Nej | `HUMAN_ONLY` | Avslår med motivering. Registrerar ingenting och skapar ett uppföljningsärende |
| `list_salary_files` | `read` | Nej | `HUMAN_ONLY` | Filerna med status, sparad sammanställning, antal ärenden och beslut, utan individrader (steg 7). Saknas premieflödets tabeller returneras en tom lista med `missing_tables` i stället för ett fel |

**Filformat:** arbetsgivarens organisationsnummer, period, referens, mottagningsdag, kontrollsumma och rader med personnummer, utbetalningsmånad, pensionsmedförande lön, `kind` och ev. `corrects_version`. Kontrollsumman är SHA-256 över det kanoniska innehållet (`file_checksum`); avsändaren räknar likadant.

**Radernas utfall:** en giltig rad hör till en ansluten person hos arbetsgivaren, ligger inom anställningen (avslutsmånaden ingår), har lön noll eller större och en korrekt versionsrelation. Avvikelser har en skälkod:
- `duplicate_in_file`, `unknown_person`, `other_employer`, `negative_salary`, `invalid_version_relation`;
- `start_gap` (före 2026-10), `after_file_period`, `outside_employment` (samma kontroll som `register_salary_report`);
- `already_reported`, `correction_without_base`, `stale_correction`, `correction_unchanged`, `premium_exists`.

*Saknade rader* är premiebetalande personer hos arbetsgivaren utan rad för perioden och utan registrerat underlag. En uttrycklig nolla är en giltig rad. En giltig rad får en förhandsberäknad premie med samma motor som premieunderlaget, eller ett skäl till att premie inte kan skapas.

**Ärenden vid godkännande**, skapade av betrodd kod som `salary_file_intake` med kanalen `employer_file`:
- `salary_report` för `already_reported`, `correction_without_base` och `stale_correction` hos en känd person. Ärendearbetaren kan förbereda dem; varje förslag granskas (§8 i designstoppet).
- `salary_file_deviation` för övriga avvikelser, saknade rader (`missing_report`), premie som inte kunde skapas (`premium_blocked`, löneunderlaget är då registrerat) och avslagen fil (`file_rejected`). Typen finns inte i ärendepolicyn och kan inte lämnas till agenten.

**Spärras:**
- *Blockeras:* fel kontrollsumma, period före 2026-10 eller i framtiden, mottagningsdag i framtiden eller före perioden.
- *Konflikt:* samma referens med ändrat innehåll; granskningssumman stämmer inte längre (beståndet eller registreringarna har ändrats – granska igen); filen är redan godkänd eller avslagen.
- *Samma fil igen* ger samma kvitto (`already_received`) och inga nya poster.

Ingen faktura skapas i detta steg (steg 3). Ingen extern sändning till arbetsgivaren.

### 9.11 Faktura och förfallobevakning (paket A steg 3, B-046) – vad som stöds och vad som blockeras

Beslutat i **B-046** och [P1-PREMIE-001](../projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) §4.4–4.5. Kod: `src/services/operations/invoices.py`, OCR i `src/utils/ocr.py`, tabeller `invoices` och `invoice_lines` ([databasschema §8d](databasschema.md#8d-tabeller-invoices-och-invoice_lines--fakturor)).

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `create_invoice` | `write` | Nej | `HUMAN_ONLY` | Fakturerar arbetsgivarens öppna premieunderlag för en premieperiod: debetfaktura och vid behov kreditfakturor. Premieraderna får status `invoiced` |
| `get_invoice` | `read` | Nej | `HUMAN_ONLY` | Fakturan med rader per förmån, OCR, förfallodag, kreditering och öppet belopp |
| `list_invoices` | `read` | Nej | `AGENT` (B-063 H5) | Fakturor per arbetsgivare och period; `open_only` visar debetfakturor med öppet belopp |
| `check_overdue_invoices` | `write` | Nej | `HUMAN_ONLY` | Daglig bevakning: ärende `payment_overdue` dagen efter förfallodagen, eskalerat till operatören efter 30 dagar |

**Premiekedjan:** den ordinarie premieraden och dess länkade rättelser faktureras efter sitt läge:
- *Inte fakturerad:* en ordinarie rad (`ordinary`) med kedjans belopp. Rättelser före faktureringen ingår (fall 8). Noll premie ger ingen rad och förblir `pending` (fall 3).
- *Fakturerad men inte betald:* den fakturerade raden krediteras i sin helhet på en kreditfaktura mot ursprungsfakturan, och det rättade beloppet debiteras på nytt (`rebill`, fall 9). Rättat till noll ger bara krediten.
- *Betald:* rättelsen uppåt blir en tilläggsrad (`additional`, fall 10). Rättelse nedåt av mottagen premie stoppas redan i premieunderlaget (fall 11).

**Fakturan:** fakturadatum är dagen den skapas och förfallodagen 30 dagar senare, flyttad till nästa bankdag (fall 16). Fakturanumret är `INV-NNNNNN`. OCR-referensen har längdsiffra och kontrollsiffra enligt modulus 10. Kontrollsumman är SHA-256 över fakturans innehåll. Förmån och försäkring identifierar personen; personnumret står inte på fakturan. En faktura ändras aldrig. Öppet belopp är debetfakturans summa plus kreditfakturor mot den, minus mottagna belopp (§9.12).

**Bevakningen** körs för dagens datum. Ärendet skapas av betrodd kod som `invoice_monitor`, med kanalen `system`, och ett ärende per faktura. Vid 30 dagars dröjsmål sätts `assigned_to = operator` och `escalated` i ärendets uppgifter (fall 17). Ingen påminnelseavgift, ingen ränta, ingen uppsägning och inget pensionsstopp; garantin ändras inte. Bevakningen startas manuellt. Röktestet för premiekedjan (steg 5) kör den för kedjans affärsdatum. Om den ska köras i ärendearbetarens `--once` eller som eget systemsteg är fortfarande öppet (designstoppet §13).

**Spärras:**
- *Blockeras:* premieperiod före 2026-10.
- *Faktureras inte:* negativt belopp före fakturering och rättelse nedåt av mottagen premie; de redovisas i `skipped`.
- *Manuell prövning:* en delbetald premie som rättas faktureras inte om automatiskt; den redovisas i `skipped`.

### 9.12 Inbetalning, matchning och avstämningskonto (paket A steg 4, B-046) – vad som stöds och vad som blockeras

Beslutat i **B-046** och [P1-PREMIE-001](../projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) §4.6–4.7. Kod: `src/services/operations/payments.py`, tabeller `bank_events` och `payment_allocations` ([databasschema §8e](databasschema.md#8e-tabeller-bank_events-och-payment_allocations--inbetalningar)).

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `import_bank_file` | `write` | Nej | `HUMAN_ONLY` | Läser en bankfil och matchar varje ny inbetalning på OCR och betalare i samma transaktion. Rest och omatchat går till avstämningskontot med ett ärende |
| `allocate_unmatched_payment` | `write` | Nej | `HUMAN_ONLY` | Fördelar en oallokerad post till en debetfaktura när betalaren är verifierad. Idempotent per `request_key` |
| `get_receivables` | `read` | Nej | `AGENT` (B-063 H5) | Öppna fordringar per faktura och avstämningen mellan inbetalningar, fördelat och avstämningskonto |
| `list_bank_events` | `read` | Nej | `HUMAN_ONLY` | Inbetalningar med matchning, fördelat och saldo på avstämningskontot; `unallocated_only` visar avstämningskontots poster (steg 7). Saknade tabeller ger `missing_tables` som `list_salary_files` |

**Bankfilen:** källsystem, filreferens, kontrollsumma (`bank_file_checksum`) och händelser med bankens händelse-ID, mottagningsdag, belopp, betalarens organisationsnummer och angiven referens. Varje händelse sparas en gång per källsystem och händelse-ID. Samma händelse i en ny fil ger samma kvitto (fall 15). Samma ID med ändrat innehåll stoppar hela filen.

**Matchningen** (PR-ITP1-018):
1. OCR-referensen pekar ut en debetfaktura och betalaren ska vara fakturans arbetsgivare.
2. Nettot fördelas med befintliga `allocate_receipt` på fakturans återstående rader: proportionellt, med största bråkrest och stabil radordning (`line-NNNN`). Krediterade och redan betalda delar räknas som allokerade (fall 12).
3. Överskott (`overpayment`, fall 13), okänd referens (`unknown_reference`) och fel betalare (`wrong_payer`, fall 14) blir en post på avstämningskontot och ett ärende `payment_unmatched`. Ärendet skapas av betrodd kod som `payment_matching` med kanalen `system`. Kommer pengarna från en okänd betalare har ärendet varken försäkrad eller arbetsgivare.
4. Brutto = netto och externt avdrag = 0; intern simulering har ingen valcentral.

**Betalstatus (PA6):** allokeringarna är sanningskällan. När en fakturarad är fullt betald får dess premierader `status='paid'` och `paid_date` = sista mottagningsdagen. En delbetald rad behåller `invoiced`. Fakturans öppna belopp och förfallobevakningen räknar med mottagna belopp.

**Manuell fördelning:** en negativ avstämningspost (`manual_release`) och nya radallokeringar (`manual`) – allokeringar ändras aldrig. Det som inte ryms på fakturan blir kvar på kontot. Ingen återbetalning.

**Avstämning (§7):** `get_receivables` visar att inbetalningar = fördelat + avstämningskonto och att fakturerat − fördelat = öppna fordringar (`balanced`). Mottagen premie skapar ingen garanti och ändrar inget kapital här; det gör månadsjournalen (PA7, steg 6).

**Spärras:**
- *Blockeras:* fel kontrollsumma, samma händelse-ID två gånger i filen, mottagningsdag i framtiden, manuell fördelning utan oallokerat belopp eller till en faktura utan öppet belopp.
- *Konflikt:* samma händelse med ändrat innehåll; idempotensnyckeln redan använd för en annan faktura.

**Simulerade motparter (steg 5, PA8):** `simulation.counterparties` skapar arbetsgivarens löneunderlagsfil och bankens fil ur beståndet, med seed och uttryckliga avvikelser: saknad rad, nolla, okänd person, rättelse, delbetalning, sen betalning, fel referens, fel betalare, dubbelbetalning eller ingen betalning. Filerna har samma format och kontrollsumma som riktiga filer och lämnas till `import_salary_file` och `import_bank_file`. Simulatorn skriver aldrig i databasen. Filreferensen och märkningen bär version och seed, och facit hålls skilt från filen. Händelse-ID:t bär fakturans öppna belopp, så att samma fil igen blir samma händelse (fall 15) medan en senare restbetalning blir en ny. Hela kedjan provas med `scripts/diagnostics/smoke_test_premium_chain.py`.

### 9.13 Överlämning till månadsjournalen (paket A steg 6, B-046) – vad som stöds och vad som blockeras

Beslutat i **B-046** och [P1-PREMIE-001](../projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) §4.7 (PA6, PA7). Gränsen och formatet står i [P6-MANAD-001 §4.1](../projekt/06_avdelningsfunktioner/AVSTAMD_FTA_MANAD_DESIGNSTOPP.md#41-gräns-mot-paket-a). Kod: `src/services/premium_month_export.py` och `src/services/operations/premium_export.py`. Inga nya tabeller.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `export_premium_month` | `read` | Ja | `HUMAN_ONLY` | Gör premieperiodens mottagna premier till källpaketet (`MonthInputs`) för `open_premium_month` och `receive_premium_payment`. Prövar att journalen fördelar exakt som paket A. Skriver ingenting |

Indata är `{period_month, scenario_id, expected_opening_checksum}`. Svaret innehåller `inputs_json`, paketets `checksum` och en sammanställning. Handläggaren granskar kontrollsumman och öppnar journalen med den, som för det syntetiska försöket ([avstamd_fta_manad.md](avstamd_fta_manad.md)). Agenter nekas även i operationen; ingen ny skrivoperation och ingen agentbefogenhet tillkommer.

**Källpaketet:** samma IB per 2026-10-31, grunder och parametrar som det syntetiska försöket (`premium_month_preparation.opening` och `assemble`). När kapitaljournalens ingående läge finns (paket B steg 2, §9.15) är IB ledger-utdraget, och ursprungsspåren läses ur journalen; scenariot skriver aldrig tillbaka. Fakturor och kvitton kommer från paket A:s tabeller:
- *Fakturor:* debetfakturor för premieperioden som har mottagna belopp i journalmånaden, som `InvoiceInput`. Raden heter `line-NNNN` som i matchningen. Premieunderlaget bär radtyp, fakturerade premierader och deras beräkningsgrund. En krediterad rad är ingen fordran och följer inte med; kredit och ny debet syns som den nya debetraden.
- *Kvitton:* ett `ReceiptInput` per bankhändelse och faktura. Beloppet är summan av händelsens allokeringar på fakturans rader (PA6). Original-ID:t är bankhändelsens id och fakturanumret; källan är bankens händelse med dess innehållshash. Brutto = netto, externt avdrag = 0.
- *Avstämningskontot följer inte med:* överskott, okänd referens och fel betalare står kvar i paket A utan kapital- eller garantieffekt. Sammanställningen visar journalmånadens saldo på periodens fakturor och utan faktura.
- *Stoppunkt:* journalmånaden november 2026. Mottagningar efter månadsslutet hör till en senare journal och redovisas som utanför paketet.

**Kontroll före export:** journalens `allocate_receipt` körs i journalens egen datum- och originalordning. Varje kvitto ska ge exakt paket A:s allokeringar i ören, annars stoppas exporten. Samma tabelläge ger samma paket och kontrollsumma. En ny export ger därför ingen ny effekt: journalen och kvittona återanvänds (fall 20).

**Ändring i källkontraktet:** `MonthInputs` godtog bara en fakturarad per förmån och period. Ett tillägg på mottagen premie (`invoice_line_type = additional`) räknas nu som egen premiepost. Ordinarie premie och ny debet får fortfarande bara faktureras en gång per förmån och period.

**Spärras:**
- *Blockeras:* annan premieperiod än 2026-10, mottagning före november 2026 och allokering på en krediterad rad eller kreditfaktura. Exporten stoppas också när journalen skulle fördela annorlunda än paket A, till exempel när flera inbetalningar på samma faktura har fördelats i en annan ordning än mottagningsordningen.
- *Utanför journalens första försök (P6-MANAD-001):* exporten stoppas om IB har ej beräknade försäkringar (påbörjat uttag) eller referensplaner som startar senast 2026-11-30. Den stoppas också om en fakturerad försäkring saknas i IB-populationen, till exempel en nyansluten utan tidigare mottagen premie.
- *Konflikt i journalen:* samma `scenario_id` med ändrat innehåll. En senare export med nya mottagningar kräver ett nytt `scenario_id`.

**Röktest:** `smoke_test_premium_chain.py` slutar i journalen: export, `open_premium_month`, mottagning i journalens ordning, jämförelse med paket A:s allokeringar och en andra export utan ny effekt. Demobeståndet byggs där med `born_from=1961`, utan David Dahl (pågående utbetalning) och kohortens födda 1959–1960 (planstart 2026-11), eftersom journalens första försök inte tar emot dem. Valet gäller bara röktestet.

### 9.14 Uttagsdelar och tre förlopp (paket B steg 1, B-047) – vad som stöds och vad som blockeras

Beslutat i **B-047** punkt 2 och [P1-PENSION-001](../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) §4 (PB2). Kod: `src/models/payout_part.py`, `src/services/payout_parts.py` och `src/services/payout_transition.py`. Tabellerna `payout_parts` och `payout_part_states` och migrationen står i [databasschema §7b och §12](databasschema.md#7b-tabeller-payout_parts-och-payout_part_states--uttagsdelar-och-pensionsförloppet). **Inga nya operationer och inga nya agentbefogenheter.** Plan, garantidelar, månadsrätter, journal och utbetalning byggs i senare steg.

En försäkring har tre förlopp: **premieförloppet** i `policy_states` (`premium_paying`, `paid_up`), **pensionsförloppet** per uttagsdel (`not_started`, `in_payout`, `paused`, `ended` med orsak `final_settlement` eller `death`) och betalningsförloppet (månadsrätter, steg 5). En framtida plan är inget läge.

**Läsningar som tidigare tolkade `in_payout` på försäkringen:**

| Operation | Förändring |
|---|---|
| `get_insured_overview` | `current_state` är premieförloppet. Nytt fält `payout_parts` per försäkring: delens nummer, andel, läge i dag, orsak och giltighetsdag |
| `list_insured_persons` | `policy_state` filtrerar på premieförloppet (`premium_paying`, `paid_up`, `no_policy`). Nytt filter `payout_state` (`not_started`, `in_payout`, `paused`, `ended`); varje försäkring i listan har `payout_state` sammanfattat över delarna – en del i utbetalning före pausad, före ej startad, före avslutad |
| `get_portfolio_snapshot` | `in_payout`, `payout_paused` och `terminated` i `by_state` räknas ur delarnas läge i dag. Nytt fält `payout_states_read` |
| S-04-utdraget (`services/valuation_extract.py`) | En försäkring med en startad eller avslutad del vid värderingsdagen redovisas som ej beräknad med samma skäl som förut; övriga försäkringar och utdragets kontrollsumma ändras inte |
| `set_policy_paid_up` | Tillåts under pågående eller pausad pension (fall 38, §9.1) |
| `create_premium_from_salary_report` | Väljer mottagare bland uttagsdelar som inte startat (§9.9) |
| `enroll_insured_person` | Ger den nya förmånen uttagsdel 1 i läget `not_started` från förmånens start |

**Agentroller:** `agent_forsakring` och `agent_aktuarie` har SELECT på båda tabellerna (**B-048**), så försäkringsagenten ser delarna i översikten och aktuarieagenten får uttagslägena i beståndet. En roll utan rätten – i dag `agent_compliance` – läser inte delarna: `get_insured_overview` ger då `payout_parts = None` med förklaring i `payout_parts_note`, och `get_portfolio_snapshot` räknar försäkringarna efter premieförloppet och redovisar de tre pensionscellerna som ej lästa (`payout_states_read = false`). Kontrollen är datadriven (`payout_readable`, ur `utils/agent_roles.py`) och gäller både agentaktörens teamroll och den roll sessionen ansluter som – även en system- eller människoaktör på agentens anslutning, som när harness bygger mandatet. `list_insured_persons` och `set_policy_paid_up` provkörs med den betrodda anslutningen och påverkas inte.

**Övergången** (`plan_transition`, `apply_transition`) ger varje ålderspensionsförmån del 1 i `not_started` utan ekonomisk effekt, flyttar gamla `in_payout`- och `payout_paused`-rader till delen och öppnar ett ärende `payout_reconstruction` per flyttat uttag, skapat av systemaktören `system:payout_transition`. Ärendet anger flyttade lägen, delens lägen, premieförloppet och vad som saknas (plan, garantidelar, månadsrätter och betalningsskuld, utbetalningar); ingen historik konstrueras. Den används av migrationen och av demo- och testdatabaserna. I demon gäller det David Dahl: premiebetalande till anställningens slut 2024-04-30, fribrev från 2024-05-01 och del 1 i utbetalning från samma dag.

**Spärras:**
- *Blockeras i övergången:* `terminated` (avslut sker bara genom slutavräkning eller dödsfall, PB10), uttagslägen som inte ligger sist i tidslinjen eller har glapp, försäkringar med fler än en ålderspensionsförmån och premieförlopp som inte slutar dagen före uttaget. Allt stoppar utan att något skrivs.
- *Finns inte i steg 1:* start, paus, återupptagande, delning och avslut av en uttagsdel. De byggs i steg 4 och 6, och nya skrivande operationer blir `HUMAN_ONLY`.


### 9.15 Kapital- och garantijournalen (paket B steg 2, B-047) – vad som stöds och vad som blockeras

Beslutat i **B-047** punkt 4 och [P1-PENSION-001](../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) §6 (PB4).
- **Kod:** `src/services/capital_ledger.py` (övergången, verifikationen och läsningarna), `src/services/ledger_extract.py` (A6-källan `ledger`), `src/services/ledger_premiums.py` (månadens premier ur paket A) och `src/services/operations/capital_ledger.py` (operationerna).
- **Tabeller och migration:** se [databasschema §7c och §12](databasschema.md#7c-tabeller-ledger_batches-ledger_guarantee_parts-ledger_capital_entries-och-ledger_controls--kapital--och-garantijournalen).
- **Befogenheter:** tre nya operationer, alla `HUMAN_ONLY`, och inga nya agentbefogenheter.
- **Avgränsning:** månadsstängningen finns i steg 3 (§9.16); plan och utbetalning byggs senare.
- **Nytt ingående läge under byggfasen (B-057 Q4, steg 9):** `src/services/ledger_reopening.py` ersätter det ingående läget så länge journalen inte har någon annan verifikation. Befintliga försäkringar ska ha exakt samma C och G, och läget får bara tillföra försäkringar. Det är ingen operation: ersättningen körs bara med `scripts/simulation/paket_b_steg9/reopen_ledger.py`, med backup och Karls OK.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `preview_ledger_opening` | `read` | Nej | `HUMAN_ONLY` | Granskar övergången från S-04 per 2026-10-31. Bygger utdraget, spelar upp ursprungsspåren, visar garantidelar, IB-spår, kontroller och ej överförda försäkringar, och ger `review_checksum`. Är det ingående läget redan bokat visas det i stället. Skriver ingenting |
| `open_capital_ledger` | `write` | Nej | `HUMAN_ONLY` | Bokar det ingående läget med den granskade summan och, valfritt, den väntade utdragshashen. Bara en människa, även systemaktören nekas (PB12) |
| `preview_ledger_premiums` | `read` | Ja | `HUMAN_ONLY` | Visar en månads premier ur paket A som journalens tillskott: en garantidel per allokering på en fakturarad, med uttagsdel, grund, A_g och G_j, summerat per arbetsgivare och grund. Bokar ingenting |

**Övergången (§6.2):**
- **Källa:** S-04 per 2026-10-31. Ursprungsspåren återskapas med `reconstruct_origins`.
- **Rader:** varje premierad i S-04 blir en garantidel och en IB-post (orsaken `opening`) på uttagsdel 1, märkta `reconstructed_s04` och pekande på premieraden.
- **Kontroller:** C per försäkring i ören och G i tio decimaler ska vara exakt S-04:s, liksom summorna. Minsta avvikelse, en annan utdragshash än den väntade eller en premie utan del 1 stoppar.
- **Ingen konstruerad historik:** historiska `premium_transactions` ändras inte.
- **Ej överförda försäkringar:** en försäkring med startad eller avslutad uttagsdel förs inte över och redovisas som ej överförd, som i S-04.
- **Lås och idempotens:** bokningen tar ett transaktionsbundet lås och prövar granskningen igen i samma transaktion. Samma innehåll igen ger ingen ny effekt. Ett ändrat underlag eller annat innehåll ger konflikt.

**A6-källan `ledger`:**
- `run_valuation` tar `source` (`reconstructed_s04` som standard, eller `ledger`).
- Med `ledger` byggs utdraget ur journalens garantidelar och kapitalspår, med födelsedag, premieförlopp och uttagsdelarnas lägen ur beståndet.
- Utdraget har kontrollerna *ingående läge*, *kapitalavstämning* mot det sparade S-04-utdraget och *en källa per premie* (§6.2 p. 5).
- Per 2026-10-31 ger det samma FTA, VÅ och U som S-04 (fall 36).

**Paket A som premiekälla (§6.2 p. 4):**
- `preview_ledger_premiums` läser paket A:s allokeringar på fakturarader för en mottagningsmånad efter det ingående läget, aldrig status `paid`. Därför kommer delbetalningar med.
- **Stoppunkten (steg 3, val S3):** en månad tas fram först när föregående månad är stängd, och aldrig för en stängd månad. Allokeringar som redan är bokade i journalen räknas som tidigare fördelning. En allokering som registrerats sent, med mottagningsdag i en stängd månad, kommer med i nästa öppna månad och redovisas som `late_allocations` och `late_sek`.
- Allokeringarna prövas mot `allocate_receipt` i ören, i mottagningsordning.
- Avstämningskontot och mottagningar efter månadsslutet följer inte med; de redovisas i sammanställningen.
- Uttagsdelen är den premien räknades för (`calculation_basis.payout_part`).
- Garantin räknas på mottagningsmånadens grund (SIM-G), med värdedag vid månadsslutet.
- I Lakebase ger november 2026 51 623,90 kr, varav SvenskIndustries delbetalning 15 362,24 kr. Avstämningskontots 36 261,66 kr ger ingen effekt (fall 37).

**P6-MANAD-001 (§6.3):** när det ingående läget finns är det IB för `export_premium_month` och `open_premium_month`. IB:s kontrollsumma blir ledger-utdragets, och ursprungsspåren läses ur journalen. Scenariot skriver aldrig i den operativa journalen. Utan journalen läses S-04 som förut.

**Spärras:**
- *Blockeras:*
  - journalens operationer innan migrationen är körd;
  - ett andra ingående läge;
  - källan `ledger` för andra datum än det ingående lägets och de stängda månadernas slut (steg 3), och utan ingående läge;
  - månadens premier före det ingående läget, för oktober 2026 och tidigare, för en stängd månad, när föregående månad inte är stängd, för en uttagsdel som har startat (PR-ITP1-025) och för en premie som redan har ett S-04-ursprung;
  - allokeringar som journalens fördelning inte återskapar i ören.
- *Konflikt:* en granskningssumma som inte stämmer, eller ett ingående läge med annat innehåll.
- *Nekas:* agenter i alla tre operationerna. `open_capital_ledger` nekas också för systemaktören.
- *Finns inte i steg 2:* bokning av månadens premier, avkastning, avgift, skatt och rättelser. De bokas av månadsstängningen i steg 3 (§9.16).

### 9.16 Månadsstängningen för sparandet (paket B steg 3, B-047) – vad som stöds och vad som blockeras

Beslutat i **B-047** punkt 3 och [P1-PENSION-001](../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) §7 (PB5), med Karls val S1–S7 2026-11-19 (**B-050**).
- **Kod:** `src/services/month_close.py` (granskning, bokning, rättelse och kontroll), `src/services/operations/month_close.py` (operationerna) och läsningarna av versionskedjan i `src/services/capital_ledger.py`.
- **Tabeller och migration:** verifikationsslagen `month_close` och `month_correction` och kolumnen `supersedes_id` i `ledger_batches`, se [databasschema §7c och §12](databasschema.md#7c-tabeller-ledger_batches-ledger_guarantee_parts-ledger_capital_entries-och-ledger_controls--kapital--och-garantijournalen).
- **Befogenheter:** tre nya operationer, alla `HUMAN_ONLY`, och inga nya agentbefogenheter (S7).
- **Avgränsning:** PR-ITP1-020 steg 1–4 och 8 för sparandet. Månadsrätt, dödsfall och arvsvinst (steg 5–7) byggs senare.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `prepare_month_close` | `read` | Nej | `HUMAN_ONLY` | Räknar månadens stängning för hela kollektivet, eller rättelsen av en stängd månad, utan att skriva. Visar öppningskapital, AVK, parametrar, premierna ur paket A, summor, kontroller och hinder, och ger `review_checksum`. Status `open`, `correction` eller `closed` (oförändrad) |
| `close_policy_month` | `write` | Nej | `HUMAN_ONLY` | Bokar stängningen eller rättelsen med den granskade summan i en transaktion med ett transaktionsbundet lås. Bara en människa, även systemaktören nekas |
| `get_month_close` | `read` | Nej | `HUMAN_ONLY` | Visar en stängd månads gällande version och versionskedja med sammanställning och kontroller, utan individrader |

**Stängningen (§7.1):**
- **Steg 1:** öppningskapitalet är föregående lägets kapitalspår: det ingående läget eller förra månadens stängning. Ägarnas levandestatus och uttagsdelarnas lägen prövas.
- **Steg 2–3:** avkastning enligt den antagna AVK:n för månaden (PR-ITP1-021). Kapitalavgift och skattebelastning tas ut på öppningsbasen med månadens parameterversioner, satsen delad med 12 (PR-ITP1-022, PR-ITP1-023). Beräkningen görs med `close_month` och `roll_origins` per uttagsdel och fördelas på spåren i ören. Belopp som inte kunde tas ut syns bara i sammanställningen.
- **Steg 4:** månadens premier ur paket A (§9.15) blir en garantidel och ett nytt kapitalspår per allokering, med värdedag vid månadsslutet och utan avkastning denna månad.
- **Steg 8:** elva kontrollposter (tolv med steg 4, §9.17, fjorton med steg 5, §9.18, femton med steg 6, §9.19, och sjutton med steg 7, §9.20), bland dem föregående läge, kapital per spår och totalt, garanti, premier och avstämningskontot.
- **Fall 13:** C0 = 100 000,00 kr och r = 1 % ger +1 000,00, −16,67 och −29,50 kr, alltså C1 = 100 953,83 kr.

**Granskning, idempotens och rättelse (§7.2):**
- Granskningssumman är SHA-256 av sammanställningen, och den binder också radernas kontrollsumma. Ändrat underlag mellan granskning och bokning ger konflikt.
- Samma innehåll igen ger ingen ny effekt (fall 16).
- En stängd månad ändras aldrig. Med ändrad AVK eller parameter ger granskningen status `correction`. Rättelsen är en ny verifikation med nettodifferensen per spår och orsak som motposter, och den pekar på versionen den ersätter (S2).
- Bara den senast stängda månaden kan rättas. En ändrad, redan bokad allokering i paket A blockerar och prövas manuellt (S3).

**A6 och P6:**
- Ledger-utdraget (§9.15) täcker varje stängd månads slut. Månadssummorna kommer ur den gällande versionen och flödena ur kapitalposterna. AVK är den sist stängda månadens.
- P6-MANAD-001 läser fortfarande det ingående läget som IB och skriver aldrig i journalen.

**Spärras:**
- *Blockeras:*
  - operationerna innan migrationen är körd;
  - en månad som inte har tagit slut;
  - en månad före eller i det ingående läget;
  - en öppen föregående månad;
  - saknad eller bara föreslagen AVK för månaden (fall 17);
  - saknad parameterversion;
  - en uttagsdel med kapital som har startat, pausats eller avslutats;
  - en ägare registrerad som avliden eller utan födelsedag (S4);
  - en kontroll som inte går ihop.
  - En blockerad månad skriver ingenting.
- *Redovisas utan att blockera:* ej startade delar vars ägare fyllt 66 utan plan. De stängs för sparandet, och startmånaden flyttas inte (kontrollen *standardstart väntar på steg 4*; efter steg 4:s migration *standardstart*, se §9.17).
- *Konflikt:* en granskningssumma som inte stämmer, eller en stängd månad med annat innehåll.
- *Nekas:* agenter i alla tre operationerna. `close_policy_month` nekas också för systemaktören.
- **Lakebase:** körskripten finns i `scripts/simulation/paket_b_steg3/`, med ordningen enligt S6 ([databasschema §12](databasschema.md#12-migrationer-och-versionering)).

### 9.17 Begäran, uttagsplan och delning (paket B steg 4, B-047) – vad som stöds och vad som blockeras

Beslutat i **B-047** punkt 3 och [P1-PENSION-001](../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) §5 (PB3, PB6) och §10 (PB12), med Karls val V1–V11 2026-11-21 (§5.4, **B-051**).
- **Kod:**
  - `src/skills/calculation/payout_plan.py`: kalender, frist, belopp, golv och omräkning, utan databas;
  - `src/services/payout_plans.py`: begäran, förhandsberäkning, beslut, delning och ägarkontrollen;
  - `src/services/operations/payout_plans.py`: operationerna;
  - genomförandet i stängningens steg 1 i `src/services/month_close.py` (§9.16).
- **Tabeller och migration:** `payout_requests`, `payout_plans`, `payout_splits` och `ledger_guarantee_parts.plan_id`, se [databasschema §7d och §12](databasschema.md#7d-tabeller-payout_requests-payout_plans-och-payout_splits--begäran-uttagsplan-och-delning). Införda i Lakebase 2026-11-29.
- **Befogenheter:** fem nya operationer, alla `HUMAN_ONLY`, och inga nya agentbefogenheter.
- **Avgränsning:** besluten kan fattas för alla delar, men bara ej startade delar bokas. Månadsrätt, skuld och den verkliga starten byggs i steg 5. *Efter steg 5:s migration bokas även startade delar och standardplanen (§9.18).*

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `register_payout_request` | `write` | Ja | `HUMAN_ONLY` | Sparar begäran med mottagningsdag, kanal, aktör och innehåll och prövar fristen. Utfallet är `in_time`, `late` (med förslag på nästa möjliga månad), `incomplete`, `stopped` eller `blocked`. Skapar eller uppdaterar ärendet `payout_request`. Samma begäran igen ger samma rad |
| `preview_payout_plan` | `read` | Ja | `HUMAN_ONLY` | Räknar planen eller delningen för en begäran utan att skriva: kalender, förbrukade och kvarvarande rätter, C, varje G_j:s omräkning, B och M med golv, första rätt och betalningsdag. Ger `review_checksum` och om beslutet kan bindas nu |
| `decide_payout_plan` | `write` | Ja | `HUMAN_ONLY` | Sparar planversionen med den granskade summan och stänger ärendet som `approved`. Bokas i ändringsmånadens stängning |
| `split_payout_part` | `write` | Ja | `HUMAN_ONLY` | Beslutar delningen av en ej startad del med den granskade summan ur `preview_payout_plan`: andel, nytt delnummer och premiemottagare (PR-ITP1-015, PR-ITP1-024). Bokas i ändringsmånadens stängning |
| `get_payout_part` | `read` | Ja | `HUMAN_ONLY` | Visar en uttagsdels läge, kapital, garanti, gällande plan och delningar |

**Begäran och frist (§5.1, V8):**
- Fristen är sista kalenderdagen i månaden före ändringsmånaden (UTTAG_GEMENSAMT). En sen begäran får förslag på nästa möjliga månad; kundens bekräftelse registreras som en ny begäran som pekar på den sena (fall 3).
- En ofullständig begäran listar vad som saknas, och ärendet går till `waiting_info`. Okänd identitet, avliden ägare eller ett ombud utan verifierad behörighet stoppar begäran.
- Uttag före 66 blockeras med ärende (fall 8, PB1).

**Plan och belopp (§5.2–5.3, V2, V7, V10):**
- Värderingen görs vid föregående månadsslut. Beslutet kan bindas när det månadsslutet är täckt, av det ingående läget eller en stängd månad, och ändringsmånaden är öppen; annars är förhandsberäkningen indikativ.
- M = max(round_half_up(max(G, B)), ceil_öre(ΣG_j), golv) med B = C / A_b på SIM-B (fall 9–11). Golvet för en livsvarig del under de första 60 rätterna är senast beslutade M.
- En ändrad plan räknar om varje G_j värdebevarande på sin historiska grund (fall 12). En ny premie på en del med beslutad plan får G_j direkt på planen (`ledger_premiums`).
- Uppskov och ändrad framtida start bokas fullt ut (fall 2). Tidsbegränsad plan kräver minst 60 rätter (fall 4).

**Standardstart vid 66 (§5.2, V4–V6):** i 66-månadens stängning (§9.16):
- en verifierad ägare utan plan får standardplanen livsvarig från 66-månaden i granskningen, och månaden blockeras till steg 5 (fall 1);
- overifierat underlag (V5) ger ett ärende `payout_review`, och sparandet stängs;
- en person som passerat 66 utan plan får ett ärende `payout_review` en gång (V6).

**Delning (PR-ITP1-024, V9):** C delas i ören med största bråkrest och varje G_j proportionellt, i ändringsmånadens stängning. Andelen ska vara 10–90 %, och en försäkring har högst tre delar, väntande delningar inräknade (fall 7). Premieunderlaget går till den primära premiemottagaren.

**Spärras:**
- *Blockeras:*
  - operationerna innan migrationen är körd;
  - ett beslut när föregående månadsslut inte är täckt eller ändringsmånaden är stängd;
  - en stängning där en del har rätt enligt plan eller får standardstart (till steg 5, V3);
  - delning av en startad del eller en del med planbaserad garanti, och plan och delning på samma del i samma månad.
- *Konflikt:* en granskningssumma som inte stämmer, eller ett beslut som redan är fattat med annat innehåll.
- *Nekas:* agenter i alla fem operationerna, och systemaktören i de skrivande.
- **Lakebase:** körskripten finns i `scripts/simulation/paket_b_steg4/` och migrationen är körd 2026-11-29, före novembers stängning (B-057 Q5, [databasschema §12](databasschema.md#12-migrationer-och-versionering)).

### 9.18 Månadsrätt, skuld och bolagskonto (paket B steg 5, B-047) – vad som stöds och vad som blockeras

Beslutat i **B-047** punkt 4 och 6 och [P1-PENSION-001](../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) §5.5, §7.1 steg 5 och §9 (PB6, PB11), med Karls val W1–W12 2026-11-22 (**B-053**).
- **Kod:**
  - `src/skills/calculation/pension_claim.py`: finansiering, debitering per spår och slutavräkning, utan databas;
  - `src/services/pension_claims.py`: beloppsbeslut, bolagskonto, anspråk och läsningar;
  - `src/services/operations/pension_claims.py`: operationerna;
  - bokningen i stängningens steg 1 och 5 i `src/services/month_close.py` (§9.16).
- **Tabeller och migration:** `payout_amounts`, `pension_claims` och `pension_claim_fundings`, se [databasschema §7e och §12](databasschema.md#7e-tabeller-payout_amounts-pension_claims-och-pension_claim_fundings--beloppsbeslut-månadsrätt-och-bolagsstöd). Mergade till main 2026-11-23; införda i Lakebase 2026-11-29.
- **Befogenheter:** två nya operationer, båda `HUMAN_ONLY`, och inga nya agentbefogenheter.
- **Avgränsning:** anspråket skuldförs i stängningen. Skatt, bankuppdrag och kvitton finns i steg 6 (§9.19), och dödsfall och arvsvinst i steg 7 (§9.20).

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `register_company_capital` | `write` | Nej | `HUMAN_ONLY` | Bokar ägarens dokumenterade insättning på bolagskontot. Den blir en egen verifikation `company_capital` i första öppna månaden, med belopp, beslutsdag, dokumentreferens och en valfri hänvisning till aktuariens E_min (PR-ITP1-028). Samma insättning igen ger ingen ny effekt. E_min räknas inte här (projekt 6, A8) |
| `list_pension_claims` | `read` | Ja | `HUMAN_ONLY` | Visar månadsrätterna för en månad eller alla. För varje rätt: brutto, del ur kundkapitalet, bolagsstöd, ej finansierat, senare finansiering, kvarstående och betalningsdag. Visar också bolagskontots saldo, insättningar och betalningsskulden |

**Månadsrätten i stängningen (§7.1 steg 5, W1–W6):**
- Varje uttagsdel med rätt under månaden får ett beloppsbeslut när ett nytt belopp gäller: start, även efter uppskov, återstart efter paus, planändring och januari. Beslutet räknas på föregående månadsslut.
- Delen får också ett bruttoanspråk, en gång per del och månad.
- Debiteringen ur kundkapitalet är min(M, C efter kostnader), fördelad på delens spår i ören. Bristen tas från bolagskontot. Hela beloppet blir betalningsskuld med betalningsdag den första bankdagen efter månaden (fall 14).
- Standardstarten vid 66 sparar planen med ursprung `standard_start` och bokar första rätten i samma transaktion (fall 1).
- Paus, återstart och förlängning av startade delar bokas (fall 5 och 6). Lägena `in_payout`, `paused` och `ended` skrivs av stängningen.
- Den tidsbegränsade delens sista rätt slutavräknas med max(M, C) (fall 32 och 33).

**Bolagskontot (PB11, W7–W8):**
- Den första stängningen med en rätt kräver en registrerad insättning.
- Räcker bolagskontot inte stängs månaden ändå, och rätten bevaras (fall 35):
  - skulden bokas bara för den finansierade delen;
  - verifikationen märks `economic_block`;
  - ett ärende `company_capital` öppnas eller fylls på och eskaleras till operatören.
- Efter en ny insättning finansierar nästa stängning de äldsta ej finansierade anspråken först.
- Granskningen visar likviditetsdelen 12 × ΣM. Stressgapet hänvisar till den senast granskade E_min före månaden (§9.8a); utan en granskad kontroll står det som ej beräknat.

**Premier efter start (W9):** en premie på en del som startar eller har startat hålls utanför journalen. Granskningen redovisar den som innehållen, och delen får ett ärende `payout_review` (`premium_after_start`) en gång.

**Spärras:**
- *Blockeras:*
  - operationerna innan migrationen är körd;
  - en stängning med en rätt utan registrerad insättning (PB11);
  - registrerat dödsfall utan verifierat besked (med steg 7 avräknas ett verifierat dödsfall, §9.20);
  - en rättelse som ändrar ett anspråks brutto eller del ur kundkapitalet (W10).
- *Nekas:* agenter i båda operationerna och systemaktören i insättningen.
- **Lakebase:** körskripten finns i `scripts/simulation/paket_b_steg5/`. De körs efter steg 4:s migration (W12, [databasschema §12](databasschema.md#12-migrationer-och-versionering)).

### 9.19 Skatt, konto, bankuppdrag och kvitton (paket B steg 6, B-047) – vad som stöds och vad som blockeras

Beslutat i **B-047** punkt 6 och [P1-PENSION-001](../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) §8 (PB7, PB8), med Karls val X1–X13 2026-11-24 (**B-054**).
- **Kod:**
  - `src/skills/calculation/payout_tax.py`: preliminärskatten per uppdrag, utan databas;
  - `src/services/payout_orders.py`: skattestatus, konto, bankfil, godkännande, kvitton, verifikationen `payout_settlement` och läsningar;
  - `src/services/operations/payout_orders.py`: operationerna;
  - `src/simulation/counterparties.py`: bankens kvittofil (`payout_receipt_file`, källan `bank-sim-payout`, X11);
  - kontrollen *utbetalningar* i stängningens steg 8 i `src/services/month_close.py` (§9.16).
- **Tabeller och migration:** `tax_statuses`, `payout_accounts`, `payout_files`, `payout_orders`, `payout_order_lines` och `payout_receipts`, se [databasschema §7f och §12](databasschema.md#7f-tabeller-tax_statuses-payout_accounts-payout_files-payout_orders-payout_order_lines-och-payout_receipts--skatt-konto-bankuppdrag-och-kvitton). Mergade till main 2026-11-24; införda i Lakebase 2026-11-29.
- **Befogenheter:** sex nya operationer, alla `HUMAN_ONLY`, och inga nya agentbefogenheter (X12).
- **Avgränsning:** anspråket från steg 5 ändras aldrig. Skattetabellen för huvudinkomst, dröjsmålsränta, dödsbo, KU och AGI, skatteinbetalning och handläggarsidan ligger utanför steg 6.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `register_tax_status` | `write` | Ja | `HUMAN_ONLY` | Ny version av personens skattestatus för ett år: sidoinkomst (minst 30 % i hela procent; frivilligt högre gäller från mottagandet + 14 dagar), huvudinkomst med tabell och pensionskolumn, individuellt beslut eller SINK med beslutsreferens. Samma uppgift igen ger ingen ny version; ett öppet `tax_status`-ärende för året stängs |
| `register_payout_account` | `write` | Ja | `HUMAN_ONLY` | Ny version av utbetalningskontot med verifieringssätt och referens. Ett verifierat konto stänger öppna `payout_hindrance`-ärenden. Kontonumret visas maskerat |
| `create_payout_orders` | `write` | Ja | `HUMAN_ONLY` | Bankfilen för en betalningsdag: helt finansierade anspråk utan öppen eller betald rad, ett uppdrag per person med skatten på summan (X2, X3). Blockerade personer får ärende, och skulden står kvar. En ej godkänd fil ersätts när underlaget ändrats; samma underlag ger samma fil (X7) |
| `approve_payout_order` | `external` | Ja | `HUMAN_ONLY` | Godkänner bankfilen med dess kontrollsumma och lämnar den till banken – den externa handlingen. Ändrat underlag eller ändrad utförandedag sedan filen skapades ger konflikt |
| `import_payout_receipts` | `write` | Ja | `HUMAN_ONLY` | Bankens kvittofil, idempotent per källsystem och kvitto-id. Utfört och återkommet bokas som verifikationen `payout_settlement`; avvisat och återkommet ger ärende om nytt konto (X8, X9) |
| `list_payout_orders` | `read` | Ja | `HUMAN_ONLY` | Bankfilerna med uppdrag, skatt, maskerade konton och bankens utfall, och varje anspråks betalningsläge och försök |

**Skatten (X3–X5, fall 18–20):**
- Räknas per uppdrag på summan av personens rader, med utbetalningsdagens år och den skattestatusversion som gäller på utförandedagen.
- Procentavdrag i hela kronor, öretalet bortfaller; nettot blir aldrig negativt.
- Inget A-skatteavdrag när uppdraget understiger 100 kr eller den förväntade årssumman 1 000 kr. Årssumman är det som verkställts i året, obetalda rätter med betalningsdag i året och återstående rätter i året enligt planerna och M, över personens alla delar. Gränserna gäller inte SINK.
- Huvudinkomst blockeras med ärendet `tax_status` (`table_missing`) tills skattetabellen byggts (X4, fall 21).

**Bankfilen och kvittona (X6–X9, fall 21–25 och 34):**
- Utförandedagen är den senare av betalningsdagen och närmaste bankdag från i dag; en försening redovisas.
- Saknat eller overifierat konto, saknad skattestatus och avliden person blockerar personens uppdrag. Avliden utan besked ger inget ärende; med steg 7 gäller beskedet och dödsboet (§9.20).
- Kvittots övergångar: skickat eller okänt → utfört, avvisat eller okänt; utfört → återkommet. Allt annat ger konflikt för hela filen.
- Efter avvisning eller retur blockeras nästa försök tills ett nytt verifierat konto registrerats. Försöket är en ny rad med samma anspråk.
- Verifikationen `payout_settlement` bokas i första öppna månaden: skulden −brutto per del (`payout`) och skatteskulden +skatt (`withholding`); retur ger exakta motposter (`payout_returned`).

**Stängningen (X10):** med steg 6:s tabeller räknar steg 8 in månadens verifikationer i skuldens utgående saldo och lägger kontrollen *utbetalningar*. Utan tabellerna är stängningen identisk med steg 5, prövat mot main:s kod med `scripts/simulation/paket_b_steg6/compare_main.py` (B-052).

**Spärras:**
- *Blockeras:* operationerna innan migrationen är körd; kvittofil med fel kontrollsumma, dubbla kvitto-id eller bankdag i framtiden.
- *Konflikt:* fel eller ersatt kontrollsumma vid godkännande, ändrat underlag sedan filen skapades, kvitto-id med ändrat innehåll, okänt eller ej godkänt uppdrag och otillåten övergång.
- *Nekas:* agenter i alla sex operationerna och systemaktören i de skrivande.
- **Lakebase:** migrationen körs efter steg 5:s, med backup, torrkörning och Karls separata OK (X13, [databasschema §12](databasschema.md#12-migrationer-och-versionering)).

### 9.20 Dödsfall, avräkning, arvsvinst och dödsbo (paket B steg 7, B-047) – vad som stöds och vad som blockeras

Beslutat i **B-047** punkt 7 och [P1-PENSION-001](../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) §9.1 (PB9, PB10), med Karls val Y1–Y14 2026-11-24 (**B-055**).
- **Kod:**
  - `src/services/death_reports.py`: besked, folkbokföringens avisering, dödsboet och läsningarna för stängningen och bankfilen;
  - `src/services/operations/death_reports.py`: operationerna;
  - stängningens steg 6–7 i `src/services/month_close.py`: avräkning, återföring, poolen och arvsvinsten (§9.16);
  - dödsboets uppdrag och stoppet vid misstänkt dödsfall i `src/services/payout_orders.py` (§9.19);
  - `src/simulation/counterparties.py`: folkbokföringens avisering (`death_notice_file`, källan `population-register-sim`, Y14).
- **Tabeller och migration:** `death_reports`, `death_settlements`, `pension_claim_reversals` och `estate_authorities`, se [databasschema §7g och §12](databasschema.md#7g-tabeller-death_reports-death_settlements-pension_claim_reversals-och-estate_authorities--dödsfall-avräkning-och-dödsbo). Mergade till main 2026-11-25; införda i Lakebase 2026-11-29.
- **Befogenheter:** fem nya operationer, alla `HUMAN_ONLY`, och inga nya agentbefogenheter (Y11).
- **Avgränsning:** en ändrad dödsdag eller ett tillbakadraget besked efter avräkningen, verkställt återkrav, dröjsmålsränta, KU och AGI och handläggarsidan ligger utanför steg 7.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `register_death_report` | `write` | Ja | `HUMAN_ONLY` | Registrerar ett besked som misstänkt eller direkt som verifierat med dödsdag, verifieringssätt och dokumentreferens. Verifierat sätter personens status till avliden. Öppnar eller fyller på ärendet `death_report`. Samma besked igen ger ingen ny version, och ett verifierat besked nedgraderas inte |
| `verify_death_report` | `write` | Ja | `HUMAN_ONLY` | Verifierar ett misstänkt besked, ändrar dödsdagen eller drar tillbaka beskedet med anteckning – som en ny version och bara före avräkningen. Tillbakadraget återställer personens tidigare status |
| `import_death_notices` | `write` | Ja | `HUMAN_ONLY` | Folkbokföringens avisering: varje besked registreras som misstänkt med kanalen `system` och verifieras av handläggaren. Samma besked igen ger ingen effekt, samma besked-id med annat innehåll ger konflikt för hela filen, och okända personnummer redovisas |
| `register_estate_authority` | `write` | Ja | `HUMAN_ONLY` | Dödsboets företrädare med roll, behörighetshandling, prövning och konto – en kontoversion på den avlidnes person, registrerad efter dödsdagen. Kräver ett verifierat besked |
| `get_death_settlement` | `read` | Ja | `HUMAN_ONLY` | Personens besked i alla versioner, avräkningen per del, anspråken med återföringar, återkravsärendena och dödsboet med maskerat konto. Systemaktören får läsa, agenter nekas |

**Avräkningen (Y4–Y6, fall 26–28 och 31):**
- Görs i första stängningen vars månadsslut ligger på eller efter dödsdagen, för varje del vars ägare har ett gällande verifierat besked.
- Dödsmånadens rätt står kvar om delen var i utbetalning den månaden, också vid död på startdagen; en pausad del får ingen rätt. Ingen rätt bokas efter dödsmånaden, och en standardstart görs inte för en del vars ägare dog före 66-månaden.
- Anspråk efter dödsmånaden: ej betalda återförs exakt (`death_reversal`) – kapitaldelen till spåren, bolagsstödet till bolagskontot och det ej finansierade stryks. Skickade och okända väntar på kvittot. Utförda ger ärendet `death_recovery` en gång per anspråk, utan kvittning.
- Delens återstående kapital förs till poolen spår för spår (`pool_in`), garantin sätts till G = 0 (orsaken `death`) och delen blir `ended` (`death`) från månaden efter dödsmånaden, eller från avräkningsmånaden när dödsmånaden redan är stängd.
- Premien på en avliden del hålls utanför journalen som i W9 och redovisas i ärendet `death_report` för manuell avräkning.

**Arvsvinsten (Y7, fall 26 och 29):** hela poolen fördelas samma månad efter `E = C_öppning × q/(1 − q)` ur SIM-R, i ören med största rest och inom delen efter spårens öppningskapital (`pool_out`). Mottagare är delar med öppningskapital vars ägare inte är avlidna och som inte är avräknade, slutavräknade eller avslutade. Arvsvinsten ökar C, aldrig G. Utan mottagare, med ΣE = 0 eller utan antagen SIM-R står poolen kvar med ärendet `inheritance_pool`.

**Stängningen (Y9):** steg 8 får kontrollerna *dödsfall* och *arvsvinstpool*, och *kapital totalt* räknar in återföringen, poolens inflöde och arvsvinsten – sjutton kontrollposter med steg 7. Utan tabellerna är stängningen identisk med steg 6, prövat mot main:s kod i sju lägen med `scripts/simulation/paket_b_steg7/compare_main.py` och låst i `tests/test_death_reports.py` (B-052, Y13).

**Bankfilen (Y3, Y10, fall 27 och 30):**
- Ett misstänkt besked blockerar personens uppdrag (`death_suspected`) utan hinderärende; en förberedd fil ger konflikt vid godkännandet.
- Efter ett verifierat besked betalas bara anspråk med rätt senast dödsmånaden, till dödsboets verifierade konto när personens delar är avräknade (annars `estate_missing`). Skatten är personens skattestatus utan gränserna för 100 och 1 000 kr, och uppdraget märks som dödsbo.

**Spärras:**
- *Blockeras:* operationerna innan migrationen är körd; verifiering utan dödsdag, sätt eller handling; dödsdag efter rapportdagen; ändring efter avräkningen; dödsbo utan verifierat besked eller med konto från före dödsdagen; avisering med fel kontrollsumma; rättelse av en månad med avräkning eller poolens rörelse (Y8).
- *Konflikt:* samma besked-id från folkbokföringen med annat innehåll.
- *Nekas:* agenter i alla fem operationerna och systemaktören i de fyra skrivande.
- **Lakebase:** migrationen körs efter steg 6:s, med backup, torrkörning och Karls separata OK; `scripts/simulation/paket_b_steg7/survey.py` räknar först personer med status `deceased` (Y12, [databasschema §12](databasschema.md#12-migrationer-och-versionering)).

### 9.21 Läsningarna för handläggarsidan Pensioner och utbetalningar (paket B steg 8, B-056)

Beslutat i [P1-PENSION-001](../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) §10.1 med Karls val Z1–Z14 2026-11-25 (**B-056**). Sidan beskrivs i [handläggar-UI §4](handläggar-ui.md#4-sidor).
- **Kod:** `src/services/pension_desk.py` (läget per steg, översikten, listan och personvyn) och `src/services/operations/pension_desk.py` (operationerna).
- **Tabeller:** inga nya. Läsningarna kontrollerar vilka av steg 1–7:s tabeller som finns och visar ett steg som infört, delvis infört eller inte infört.
- **Befogenheter:** tre nya läsningar, alla `HUMAN_ONLY`, och inga nya agentbefogenheter (Z14). Agenter nekas också inne i operationerna.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `get_pension_status` | `read` | Nej | `HUMAN_ONLY` | Stegen 1–7 i vald databas med saknade tabeller, senast stängda och nästa öppna månad, delarna per läge, antal som fyller 66 inom tolv månader, öppna ärenden per paket B-typ och ärenden utan person, och saldona för betalningsskuld, skatteskuld, bolagskonto och arvsvinstpool. Ett steg som saknas ger `null` i stället för ett fel |
| `list_payout_parts` | `read` | Ja | `HUMAN_ONLY` | Uttagsdelarna med urval på läge, 66-månad, ärendetyp, försäkringsnummer eller namn, och sidindelning. Raden har försäkring, ägarens namn, 66-månad, läge, plan och öppna ärenden – aldrig personnummer |
| `get_payout_person` | `read` | Ja | `HUMAN_ONLY` | Personen bakom ett försäkringsnummer eller personnummer: delarna, skattestatusarna och kontona med maskerat kontonummer, utan verifieringsreferensen eftersom den kan bära kontonumret. Okänd försäkring eller person ger `not_found` |

### 9.22 Bolagets läge som aggregat för bolagsorkestratorn (projekt 12 steg 3, B-062 G13b)

Designstoppet för [projekt 12](../projekt/12_arbetsytor_och_granssnitt/DESIGNSTOPP.md) G13b ger orkestratorn läsverktyg för aggregat utan personuppgifter. PB12 i B-047 låter agenter läsa aggregat. Handläggarnas läsning `get_pension_status` är oförändrat `HUMAN_ONLY`. `list_cases`, `list_insured_persons`, `list_invoices` och `get_receivables` är sedan B-063 H5 `AGENT`, men monteras bara för försäkringsteamet i podden `arbetslistor` och kräver handläggarens arbetslistmandat ([harness.md](harness.md)).
- **Kod:** `src/services/operations/company_overview.py`. Operationerna bygger på samma underlag som handläggarnas läsningar men visar bara totaler och antal.
- **Småcellsskydd:** antal 1–9 döljs, och en kompletterande cell döljs när de dolda annars går att räkna fram ur totalen (`analytics.portfolio_snapshot.suppress_counts`).
- **Montering:** podden `bolagslage` ägs av centralen och kan bara monteras av `operator_central`.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `get_case_overview` | `read` | Nej | `AGENT` | Öppna ärenden per typ och status och antal stängda, utan ärendenummer |
| `get_receivables_overview` | `read` | Nej | `AGENT` | Fakturerat, inbetalt, fördelat, avstämningskontot, öppna fordringar, antal öppna och förfallna fakturor och om avstämningen går ihop. Inga fakturarader eller arbetsgivare |
| `get_pension_overview` | `read` | Nej | `AGENT` | Införda steg, senast stängda och nästa öppna månad, uttagsdelar per läge, antal som fyller 66 inom tolv månader, öppna pensionsärenden per typ och saldona för betalningsskulden, bolagskontot, skatteskulden och arvsvinstpoolen. Inga ärendenummer |

### 9.23 Standardflödet på schema (B-064) – vad som körs och var det stannar

Beslutat i **B-064** efter [beslutsförslaget](../projekt/01_ärendehantering/STANDARDFLODEN_BESLUTSFORSLAG.md). Paket A:s kedja och en förberedd månadsstängning körs av betrodd kod, och bara undantag blir ärenden. Kod: `src/services/standard_flow.py` (varvet), `src/services/standard_flow_policy.yaml` (policyn), `src/services/operations/standard_flow.py` (stoppärendena) och `scripts/operations/run_standard_flow.py` (körskriptet). Ingen modell anropas och inga agentbefogenheter ändras.

- **Stegen** i policyns ordning, som systemaktören `standard_flow:<steg>` med motiveringen "Standardflöde enligt B-064, policy `<id>@<hash>`": lönefiler ur inkorgen (`import_salary_file`), filgodkännande (`approve_salary_file` som `standard_flow:salary_file`, med beslutsanteckning), fakturering (`create_invoice` för godkända filers premieperiod med öppet underlag), bankfiler ur inkorgen (`import_bank_file`), bevakningen (`check_overdue_invoices`), stängning av betalda påminnelser (`close_case`, ingen åtgärd) och månadsstängningens förberedelse (`prepare_month_close`). Själva stängningen (`close_policy_month`) är mänsklig och nekar systemaktören.
- **Filgodkännandet** kräver inga avvikande eller saknade rader, inga rättelser och inga rader utan premie; lika många personer i filen som premiebetalande hos arbetsgivaren; varje lön inom ±20 % av personens förra registrerade månad; lönesumman inom ±20 % av arbetsgivarens förra godkända fil; ingen annan väntande fil och inget öppet ärende för arbetsgivaren och perioden. Den första och därefter var tionde automatiskt godkända fil får ett stickprovsärende.
- **Stopp.** Ett affärsstopp (`BlockedError`, `ConflictError`, `NotFoundError`, `InvalidInputError`) gäller objektet och blir ett ärende genom `record_flow_case`; ett tekniskt fel stoppar varvet med slutkod 1.
- **Torrkörning och lås.** Varje varv börjar med en torrkörning i en yttre transaktion som rullas tillbaka (varje anrop en savepoint), och utan att flytta filer. Har den effekt i databasen tas backup innan det skarpa varvet. Hela varvet håller sessionslåset `pg_try_advisory_lock(6064, 1)`; ett upptaget lås stoppar varvet.

| Operation | Typ | PII | Register | Vad den gör |
|---|---|---|---|---|
| `record_flow_case` | `write` | Nej | `HUMAN_ONLY` | Öppnar eller uppdaterar standardflödets ärende för ett objekt (`source_reference`): `salary_file_deviation` med skälkoden `file_review`, `invoice_skipped` eller `sample`, eller `flow_exception` med `intake_error`, `month_close_ready` eller `month_close_blocked`. Ett öppet ärende uppdateras när underlagets fingeravtryck ändrats; ett stängt ärende med samma fingeravtryck ger inget nytt. Agenter nekas även i operationen |

**Spärras:** ett skarpt varv utan ärendetypen `flow_exception` i databasen (`migrate_flow_exception.py`, databasschema §12) – torrkörningen går och räknar sådana ärenden utan att skriva dem. Spärrfilen `drift/PAUS` i huvudkatalogen stoppar varvet och leveransen utan merge. `--as-of` tillåts bara i SQLite och den isolerade testdatabasen.

**Ärendeuppdrag 2026-10-31:** `amend_salary_case` är en ny `HUMAN_ONLY`-operation
för komplettering av ärendets löneunderlag med hashkontroll och motivering.
Den blockerar stängda ärenden, aktiva körningar och väntande förslag och skapar
ingen lönerapport/premie. För nya ärendeuppdrag kontrollerar godkännandet även
uppdragets giltighet och exakta underlag. En separat betrodd automationsväg
och atomiskt ärendeavslut finns enligt operatörens nya beställning;
åtkomstregistret har ingen generell avstängning av godkännanden.
Se [villkor och spårbarhet](arendedialog_och_automation.md#granskningspolicy-och-automatisk-slutbehandling).

- **Fyraögonprincip** (två olika människor) är inte möjlig med en operatör – framtida option per operation.
- **Hur mycket indata som loggas** för PII-operationer – fullt, maskerat eller som referens.

---

## 11. Hänvisningar

**Tillägg 2026-11-03:** [avstämd syntetisk FTA-månad](avstamd_fta_manad.md)
har fem tjänsteoperationer för fryst underlag, mottagning, stängning, läsning
och mänsklig analysgranskning. APPROVAL gäller mottagningen; ingen ny
handläggaragentmontering. A6 och arbetsbänken återanvänds. De tre
journaltabellerna infördes tomma i Lakebase 2026-11-03 efter separat OK och
backup `backups/20261103T212124Z`
([databasschema](databasschema.md), [Lakebase-gränsen](avstamd_fta_manad.md#tabeller-och-lakebase-gräns));
varje ny databasskrivning kräver fortfarande separat samordnat OK.

- **B-017** – människa som fullständig operatör (samma operationer och samma spår för människor och agenter)
- **B-020** – handläggar-UI före kundportal, backend för två klienter
- **B-022** – försäkringsmodellen (försäkring → förmåner → lägen, premier per förmån)
- **B-026** – agentekosystem (harness, skill-poddar, sidoeffektsklasser)
- **B-028** – byggordning och tjänstelager
- `01_domän/produktregler/`, `02_system/agentekosystem.md`, `02_system/databasschema.md`
