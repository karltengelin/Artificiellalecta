# Projekt 12 – inventering av sidor, roller och orkestratorns källor (F1)

> **Underlag till** intervjun (F2) och designstoppet (F4) i [projekt 12](PROJEKTPLAN.md), enligt B-061.
> **Läge:** main `869911e`, 2026-12-06. Inventeringen bygger på koden (`src/web/`, `src/agents/`)
> och är inte kontrollerad i webbläsaren. Förslagen i §5 är preliminära och avgörs i designstoppet.

## 1. Sammanfattning

- **Webben har 132 adresser:** 68 sidor att visa (GET) och 64 åtgärder (POST), i 56 sidmallar.
  Därtill finns 20 äldre adresser som bara leder vidare eller visar arkivet. Handläggaren når
  32 av de 68 sidorna och operatören alla.
- **Rollstyrningen fungerar redan till största delen så som Karl vill.** Menyn döljer det
  handläggaren inte får använda, och operatörsknapparna på pensionssidorna syns bara för
  operatören. 403 syns i praktiken bara vid direktlänkar, och då som en ren textsida.
- **Rörigheten kommer framför allt från navigeringen.** Det finns tre menynivåer och
  länklistor i centralen som pekar dit menyn redan pekar. Menyn ändras dessutom mellan
  Demo och Lakebase, och vissa ytor är bara halvfärdiga.
- **Orkestratorn kan bara svara på en liten del av "hur går det med X?".** Den läser
  regelverks- och produktdokument och kan beställa fem fasta uppdragstyper. Bestånd,
  premier, värderingar, pensioner, ärenden, kostnader och kapital finns som verktyg hos
  teamen, men orkestratorn når dem inte. Den kan inte heller skapa rapporter eller bilder.
- **Det finns redan en chattyta att utgå från.** Aktuariedialogen (`/team/aktuarie/dialog`)
  är ett riktigt samtal med historik, avbrott och leveranser. *Fråga bolaget* är däremot
  byggd kring beställningar.

## 2. Arbetsytorna i dag

| Yta | Sidor (GET) | Åtgärder (POST) | Roll i dag | Innehåll |
|---|---|---|---|---|
| **Inloggning och miljö** | `/`, `/logga-in`, `/_instance` | logga in och ut, `/miljo` | Alla | Certa-portalen, inloggning och byte av datakälla |
| **Försäkring – bestånd** | `/sok`, `/forsakrade`, en försäkrad med löneunderlag och händelser, en försäkring med premier, formulär för ny försäkrad, lön, kontakt, löneunderlag, fribrev och rättelse | 8 | Handläggare och operatör | Sökning, översikter och ändringar per person och försäkring |
| **Försäkring – arbetsgivare** | `/arbetsgivare`, `/arbetsgivare/ny` | 1 | Handläggare och operatör | Lista och registrering |
| **Försäkring – ärenden** | `/arenden`, `/arenden/ny`, ärende, ärendeåtgärd | 7 | Handläggare och operatör | Ärenden, handläggaragenten, komplettering och stängning |
| **Försäkring – premier och betalningar** | `/premier`, löneunderlagsfil, faktura | 8 | Handläggare och operatör | Filintag, fakturering, bankfil, fördelning och bevakning |
| **Försäkring – pensioner och utbetalningar** | `/pensioner`, försäkring, begäran, bankfiler, månadsrätter, dödsfall, månadsstängning, ärendelänk | 15 | Handläggare och operatör; bankfil, bolagskonto och stängning bara för operatören | Pensionsflödet från begäran till bankfil och stängning |
| **Försäkring – godkännanden** | `/godkannanden`, beslutssida | 2 | Handläggaren beslutar om fyra operationer, operatören om alla | Godkännandekön |
| **Försäkring – beräkning** | (ingen egen sida) | `/berakna/premie` | Handläggare och operatör | Förhandsberäkning av premie i formulären |
| **Centralen** | `/central` med flikarna team, kostnader och underlag | – | Operatör | Bolagsläge, team, agentkostnader och måttens källor |
| **Centralen – premierapporter** | inkorg, rapport, underlag | 2 | Operatör, länkas bara i Demo | Granska och kvittera premiemånadens rapport |
| **Händelselogg och parametrar** | `/handelselogg`, `/parametrar` | 2 | Operatör, men nås från Försäkringens meny *Mer* | Hela händelseloggen och produktparametrarnas versioner |
| **Fråga bolaget** | lista, uppdrag, körspår, utkast | 2 | Operatör; i menyn bara i Demo | Beställningar till bolagsorkestratören |
| **Uppdragsarkivet** | lista, uppdrag, leverans, journal, utkast | – | Operatör | Körningar från den avvecklade flödesmotorn |
| **Utveckling** | board, nytt ärende, ärende | 6 | Operatör, bara Demo | Ändringsärenden i projekt 11 |
| **Aktuarieteamet** | översikt, dialog, värderingar, antaganden | 6 | Operatör | Samtal med aktuarien, värderingar och grunder; fyra kommande vyer visas utgråade |
| **Kapitalförvaltning** | board, bevakning, uppdrag, order | 11 | Operatör, bara Demo | Paper trading i projekt 5, som drivs av Codex |

De 20 äldre adresserna (bland annat `/floden`, `/central/bolagsuppdrag` och
`/team/aktuarie/uppdrag`) leder till uppdragsarkivet eller Fråga bolaget och syns inte i menyn.

## 3. Rollskydd och menyer

**Servern** (`src/web/portal.py`):

- Det finns två roller, `operator` och `handlaggare`. Handläggaren når adresser under
  `/sok`, `/forsakrade`, `/forsakringar`, `/arbetsgivare`, `/arenden`, `/premier`, `/pensioner`,
  `/godkannanden`, `/berakna` och `/miljo`.
- Allt annat ger en textsida med "Sidan kräver operatörens behörighet." och status 403.
- I godkännandekön kan handläggaren besluta om fyra operationer (ny försäkrad, mottagen
  premie, löneunderlag och fribrev). Övriga beslut ger 403 (`src/web/routes/journal.py`).
- Kontona ligger i `.env`: en operatör och högst ett handläggarkonto. Sessionerna finns i
  serverns minne och försvinner vid omstart.
- Utan portalinloggningen (äldre start) gäller ingen rollstyrning, och alla ser allt.

**Menyerna** (`src/web/templates/base.html`):

- Toppmenyn visar *Centralen*, *Försäkring*, *Aktuarieteamet*, *Kapitalförvaltning*,
  *Fråga bolaget* och *Utveckling*. Handläggaren ser bara *Försäkring*.
- Under *Försäkring* finns en andra rad: sök, bestånd, ärenden, premier, pensioner,
  godkännanden och *Mer* (arbetsgivare och, för operatören, händelselogg och parametrar).
- Aktuarieteamet har en egen sidomeny, som tredje nivå.
- På sidorna döljs operatörens knappar för handläggaren (bankfil, bolagskonto, stängning).
  Länken till hela händelseloggen visas bara för operatören. Utöver inloggningssidan (nedan) hittades inga
  synliga länkar från handläggarens sidor till operatörssidor i mallarna.

**Det som avviker från B-061:**

1. En direktlänk ger en ren textsida med 403 i stället för en vänlig sida eller startsidan.
   Webben har redan en formaterad felsida (`error.html`), men behörighetskontrollen svarar
   före den.
2. Inloggningssidan länkar till centralen (märket och *Tillbaka till centralen*) för alla,
   också för den som ska logga in som handläggare.
3. Menyn styrs av miljön och inte bara av rollen. Kapitalförvaltning, Utveckling och (med
   inloggning) Fråga bolaget syns bara i Demo, och premierapporterna länkas bara i Demo.
4. Parametrar och händelselogg är operatörssidor men ligger under Försäkringens *Mer*.
5. Handläggaren kan byta datakälla (`/miljo`). Det bör tas upp i intervjun.
6. Det finns inga roller för aktuarie, kapitalförvaltning eller compliance. Bara operatören
   når deras ytor.

## 4. Vad orkestratorn kan svara på

**Orkestratorns egna verktyg** (`src/agents/ecosystem.yaml`, teamet `operator_central`):

- `list_regulatory_documents` och `read_regulatory_document`. De läser källregister,
  regelverkskarta, regelverk, bevakning, tolkningar, produktregler, parameterregister,
  villkor, aktuariell grund och ITP1-regelverket (`src/agents/gateways/regulatory.py`).
- `coordinate_company_work` med fyra handlingar: läsa teamkatalogen, se status för egna
  uppdrag, beställa och lämna till granskning.
- Gränser per körning: 0,50 USD, 12 verktygsanrop och 120 sekunder.

**Uppdrag den kan beställa** (`src/agents/company_capabilities.py`):

- tolkning av en regel (compliance);
- premieeffekt av en parameterändring (aktuarien);
- ändringsärende i projekt 11 (utveckling);
- analys av en kapitalrapport (kapitalförvaltning, bara Atlas Copco i Demo);
- förberedd parameteraktivering, som lämnas till operatörens granskning.

**Per område:**

| Område och exempelfråga | Underlag i systemet | Når orkestratorn det i dag? | Lucka |
|---|---|---|---|
| Regler, villkor och parametrar. *Vad säger villkoren om uppskjutet uttag?* | Dokumenten i `01_domän/` och `04_regulatoriskt/` | **Ja**, direkt | – |
| Processer. *Hur fungerar premiesättningsflödet?* | Produktregler (till exempel PR-ITP1-018), `01_domän/processer_översikt.md` och designstoppen i `projekt/` och `02_system/` | **Delvis**: bara produktregler och regelverk | Processöversikten och systembeskrivningarna ligger utanför dokumentgatewayen |
| Bestånd och premier i aggregat. *Hur många försäkrade har vi?* | `get_company_metrics`, `get_portfolio_snapshot` och `get_premium_flows` hos aktuarien | **Nej** | Orkestratorn kan bara beställa en premieeffekt, inte en allmän fråga till aktuarien |
| Värdering, FTA och kapitalbuffert. *Hur ser E_min ut?* | Värderingskörningar, buffertkontroll och bokslutsläge hos aktuarien | **Nej** | Samma som ovan |
| Premieflödet i drift. *Vilka fakturor är obetalda?* | Tjänstelagrets operationer bakom premiesidorna | **Nej** | Inget agentverktyg utan personuppgifter för aggregat |
| Pensioner och utbetalningar. *Hur gick decembers utbetalning?* | Tjänstelagrets operationer bakom pensionssidorna | **Nej** | Inga agentverktyg |
| Ärenden. *Hur många ärenden är öppna?* | Ärendetabellen | **Nej** | Inget aggregerat agentverktyg |
| Agentkostnader och team. *Vad har agenterna kostat i månaden?* | Centralens mått och telemetri (`src/management/`) | **Nej** | Måtten visas i centralen men finns inte som verktyg |
| Kapital och portfölj. *Hur ligger portföljen?* | Kapitalteamets verktyg (Demo) | **Delvis**: bara rapportanalysen | Ingen allmän portföljfråga |
| Utveckling. *Vilka ändringsärenden pågår?* | Projekt 11:s ärenden | **Delvis**: bara kvitton för egna beställningar | Ingen överblick |
| Ekonomi, konsolidering och kommunikation | Motorer och agenter saknas | **Nej** | Byggs i respektive projekt |
| Rapporter och bilder. *Ge mig en rapport med en flödesbild.* | Rapportmallen och `render_report` i `src/reporting/` | **Nej** | `create_documentation`, `create_presentation` och en förmåga för flödesbilder saknas, och dokumentpodden är inte monterad hos orkestratorn |

**Slutsats.** Dialogytan kräver mer än ett nytt gränssnitt. Orkestratorn behöver kunna läsa
bolagets läge och ställa öppna frågor till teamen, och den behöver en förmåga för rapporter
och bilder. Det finns två huvudvägar att välja mellan i designstoppet:

- **Läsverktyg direkt hos orkestratorn:** aggregat utan personuppgifter, till exempel
  centralens mått, bestånd och premier, ärenden och pensioner. Det är snabbt och billigt,
  men orkestratorn blir bredare.
- **Öppna frågor till teamen:** orkestratorn delegerar till teamets ledande agent, till
  exempel aktuariedialogen. Det följer B-008 och B-036 och ger rätt expertis, men varje fråga
  blir dyrare och långsammare.

En blandning är troligast. Förmågorna ägs av projekt 10 och domänprojekten (B-061 §2).

## 5. Preliminära förslag

**Skal och navigering:**

- Ett skal med en meny som byggs från rollens behörigheter, utan miljöstyrda menyval.
  Saknas en funktion i miljön visas det på sidan, inte genom att menyn ändras.
- En vänlig nekande sida eller vidarekoppling till startsidan i stället för textsidan med 403.
- Två menynivåer i stället för tre: arbetsytorna och arbetsytans egna sidor.
- Centralens länklistor till arbetsytor tas bort när skalet har en tydlig meny.
- Utgråade "kommande" sidor tas bort ur menyerna.

**Per yta:**

| Yta | Förslag |
|---|---|
| Operatörens startsida | Dialogytan ersätter `/central` som startsida. Bolagsläge, team och kostnader blir en vy som nås från skalet och som svaren kan länka till |
| Fråga bolaget och uppdragsarkivet | Flyttas bakom samtalet. Uppdrag, körspår och utkast öppnas från svaret. Arkivet ligger kvar som historik |
| Aktuariedialogen | Används som förebild för dialogytan |
| Försäkring | Behålls som handläggarens arbetsyta. Raden med sju val och *Mer* ses över i intervjun |
| Händelselogg och parametrar | Flyttas från Försäkringens *Mer* till operatörens del av skalet |
| Premierapporter | Hör till premiemånaden. Var de ska ligga avgörs i intervjun |
| Utveckling och aktuarieteamet | Egna arbetsytor i skalet, med nya roller om intervjun visar att det behövs |
| Kapitalförvaltning | Anpassas efter samordning med Codex (backloggen i projektplanen) |

## 6. Frågor att ta med till intervjun

1. Vilka roller ska kunna logga in: operatör och handläggare, och därtill aktuarie,
   kapitalförvaltare, compliance eller utvecklare?
2. Ska handläggaren kunna byta datakälla, eller ska den bara operatören kunna göra?
3. Vad ska operatören se runt samtalet: historik över tidigare samtal, genvägar till
   arbetsytorna, väntande beslut, bolagets läge?
4. Vilka frågor om bolagets läge är viktigast att dialogen klarar först?
5. Ska besluten (godkännanden) kunna fattas direkt i samtalet, eller bara i kön?
6. Hur ska handläggaren och aktuarien arbeta med sitt teams agent: i ett samtal vid sidan
   av vyn, i ärendet eller båda?
7. Vilka vyer och dashboards vill operatören nå utanför samtalet?
