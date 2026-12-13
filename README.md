# Artificiellalecta

Simulerat tjänstepensionsbolag för utbildnings- och utvecklingsändamål. Bolaget administrerar **ålderspension inom kollektivavtalet ITP1** och drivs som en sandbox för att utforska hur ett tjänstepensionsbolag fungerar – med stöd av AI-agenter och automatiserade processer.

Målet är ett **artificiellt men hypotetiskt fungerande, AI-native tjänstepensionsföretag**.
Verksamhetens behov styr bygget. Regeländringshantering är en generell verksamhetsförmåga;
framtida demonstrationer visar den tillsammans med andra ordinarie förmågor. Företaget
ska inte anpassas till ett bestämt demoscenario eller få en hårdkodad demo-knapp.
Se [visionen och avgränsningen av demonstrationer](MASTER_CONTEXT.md#1-vision-och-syfte).

Människor och AI ska arbeta genom gemensamma verksamhetstjänster och
identifierbara underlag och resultat. Operatörscentralen ska knyta ihop teamens
arbetsytor: initiera och följa uppdrag, hitta dokument, granska leveranser och
fatta beslut. Den första kedjan från beståndsfråga till granskad, återfinnbar
rapport (OC-3a, B-041) är byggd och körd mot Lakebase, även beställd i webben,
enligt [projekt 10](projekt/10_operatörscentral/PROJEKTPLAN.md). Operatörens
granskning av webbeställningen återstår; se [aktuell prioritering](ATT_GORA.md)
och [webbdriften](02_system/fragekedja_webb.md).

**Detta är inte ett riktigt försäkringsbolag.** Inga riktiga kunder, ingen riktig data, inget riktigt kapital.

## Kom igång

Läs dessa dokument i ordning:

1. [`MASTER_CONTEXT.md`](MASTER_CONTEXT.md) – Projektets fundament: vision, scope, designprinciper, arkitektur
2. [`BESLUTSLOGG.md`](BESLUTSLOGG.md) – Alla beslut med motivering
3. [`ATT_GORA.md`](ATT_GORA.md) – Aktuell backlog

## Mappstruktur (sammanfattning)

Se MASTER_CONTEXT §7 för fullständig översikt.

- `01_domän/` – Domänkunskap (ITP1, aktuariell grund, försäkringsvillkor, processer)
- `02_system/` – Systemdokumentation och agentbeskrivningar
- `03_skills/` – Skill-instruktioner (markdown)
- `04_regulatoriskt/` – Regelverkskällor (lager 1)
- `05_styrdokument/` – Interna styrdokument (lager 3)
- [`06_design/`](06_design/README.md) – Digital klarhet: bolagets gemensamma designspråk och visuella referens (B-034)
- `projekt/` – Delprojektens projektplaner (B-024)
- `src/` – Python-kod
- `tests/`, `data/`, `scripts/` – Tester, mockdata och kategoriserade körverktyg

Se [kodbas och skriptkatalog](02_system/skriptkatalog.md) för verktyg, beroenden,
körordning och vilka kommandon som läser eller ändrar data.

## Tester

Testerna kan köras per verksamhetsområde, teknisk del eller efter Git-ändringar med
kända beroenden. Se [teststrategin](02_system/teststrategi.md) för grupper, miljöer och
när hela sviten behövs. Framtida områden utan tester redovisas uttryckligen.

```powershell
python scripts/testing/run_tests.py --list
python scripts/testing/run_tests.py --changed --base origin/main
python scripts/testing/run_tests.py --suite reporting --run
```

## Grafisk design

**Digital klarhet** är bolagets valda grafiska riktning (B-034): indigo, ljusa
ytor, DM Sans och mjukare former. Se [designspecifikationen](06_design/designsprak.md)
och [den visuella referensen](06_design/digital_klarhet.html) för rapport, slide
och handläggarvy. Lokala mallar för [A4-rapport](06_design/rapportmall.md) och
[16:9-presentation](06_design/presentationsmall.md) finns med gemensamma token,
typsnitt och diagramstil. Agenternas genereringsskills och införande i fler
ytor återstår enligt ATT_GORA.

## Teknisk stack

- Python ≥ 3.11
- Databricks Lakebase (serverless Postgres) via SQLAlchemy (B-018)
- Modellagnostisk AI-arkitektur (OpenAI + Anthropic) via eget abstraktionslager i `src/ai/`
- Lokal webbplattform med Certa som entré. FastAPI + Jinja2 + HTMX ovanpå tjänstelagret. Vanlig skrivbordsgenväg använder Lakebase (8765). DEMO-genvägen och `python scripts/web/start_ui.py` använder lokal övningsdata (8767). Förhandsmiljön (8766) är en återställbar kopia av Lakebase i `svc_test` och startas ur en worktree med `scripts/preview/start_preview.py` (B-065). Se [start och miljöval](02_system/handläggar-ui.md#3-starta).
- Markdown som primärt informationsformat
- Git + GitHub för versionskontroll

I handläggargränssnittets sidhuvud kan du välja **Datakälla** och växla mellan Lakebase
(Postgres) och lokal demo (SQLite). Valet öppnar den andra miljöns startsida i samma flik;
databaserna förblir separata. Se [miljövalet](02_system/handläggar-ui.md#byta-datakälla-i-gränssnittet).

Menyvalet **Bestånd** visar försäkrade i vald datakälla. Sök på namn eller nummer, filtrera på
arbetsgivare och nuvarande försäkringsläge och öppna personens översikt från listan. Antal och
sidindelning avser personer; läsningarna loggas via tjänstelagret.

## Operatörscentral

[Projekt 10](projekt/10_operatörscentral/PROJEKTPLAN.md) planerar Karls arbetsyta
på VD-nivå: bolagsläge och konsolidering när underlagen finns, teamens arbete,
agentkostnader, frågor mot data samt inriktningsbeslut om modellpolicy och budget.
Handläggarärenden hanteras fortsatt i specialistgränssnitt. Plan och
[första interaktiva skiss](projekt/10_operatörscentral/SKISS.md) finns;
[OC-0:s beslutsförslag med val A–X](02_system/operatörscentral_beslutsforslag.md)
är godkänt 2026-10-26 genom B-038. OC-0:s designleverans är klar;
OC-1 och en smal OC-2 finns nu som lokal läsvy på `/central`, med bolagsmått,
team, agentkostnader och underlag. Saknade värderingsmotorer och loggkällor
visas uttryckligt som luckor. [Drift och begränsningar](02_system/operatörscentral_drift.md).
Ingen modell-/budgetstyrning eller driftsatt Databricks-integration ingår.

[Certa-inloggningen](02_system/operator_inloggning.md) tar handläggaren till
Försäkring och operatören till Centralen. Den bygger på OC-3a:s befintliga
Argon2id-lösenfraser och serverlagrade sessioner. Arbetsytorna i Centralen visar
vad som är tillgängligt i den valda miljön, bland annat
[Fråga bolaget i Demo](02_system/bolagsorkestrator_pilot.md) och uppdragsarkivet.

[Projekt 12](projekt/12_arbetsytor_och_granssnitt/PROJEKTPLAN.md), planerat 2026-12-06,
ser över alla arbetsytor: rollmodell och navigering, en dialogyta som operatörens startsida
och utformningen av teamens ytor. Projektet inrättades genom B-061 och designstoppet godkändes som B-062. Steg 1, roller och skal med en sidomeny per roll, är mergat 2026-12-07. Steg 2, operatörens dialogyta på `/samtal`, är mergat 2026-12-07. Steg 3, förmågorna bakom dialogen, är mergat 2026-12-07. Steg 4, aktuariens yta med samtalet som startsida och en sidochatt i vyerna, är mergat 2026-12-07. Steg 5, handläggarens yta med samtalet som startsida, sidochattar och avslut utan godkännande enligt B-063, är mergat 2026-12-09.
