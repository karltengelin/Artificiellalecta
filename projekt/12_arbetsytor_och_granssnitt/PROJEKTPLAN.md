# Projekt 12 – Arbetsytor och gränssnitt

> Planeringsuppdrag från Karl i chatten 2026-12-06. **Status:** 🟡 Bygget pågår. Steg 1 (roller och skal) är mergat 2026-12-07. Steg 2 (operatörens dialogyta), steg 3 (förmågorna bakom dialogen) och steg 4 (aktuariens yta) är mergade 2026-12-07; nästa steg är handläggarens yta (G9, G12), efter ett separat beslut om handläggaragentens mandat (B-033).
> Projektet är inrättat och OC-8 flyttat hit från projekt 10 genom **B-061** (2026-12-06),
> efter [beslutsförslaget](BESLUTSFORSLAG.md). Inventeringen (F1) och intervjun (F2) är klara. Designstoppet (F4) är godkänt som B-062. Bygget (F5) steg 1, roller och skal, är byggt 2026-12-06 och mergat 2026-12-07 (main 96b5560).
> **Bygger på:** B-017, B-034 (Digital klarhet), B-036 (en plattform med teamområden),
> B-037 (inga demoknappar) och B-038 (operatörscentralen).

## Syfte

Ge bolagets webb ett sammanhållet, rent och snyggt gränssnitt där varje roll ser just det
den arbetar med. Operatören möter en dialogyta och pratar direkt med bolaget, på samma sätt
som i ChatGPT, Claude eller Legora men i Digital klarhet och med Certas ikon. Människor och
agenter arbetar sida vid sida i teamens arbetsytor.

Projekt 12 äger hur bolaget ser ut och känns att arbeta i. Vad bolaget kan svara på och göra
ägs av projekt 10, harness och respektive domänprojekt.

## Utgångsläge 2026-12-06

- **En webbapp:** FastAPI, Jinja2 och HTMX i `src/web/`, med cirka 55 sidmallar. Digital
  klarhet har använts sedan 2026-10-24 och Certa-inloggningen på `/`
  ([inloggningen](../../02_system/operator_inloggning.md)).
- **Två roller:** operatör och handläggare (`src/web/portal.py`). Handläggaren når sök,
  försäkrade, försäkringar, arbetsgivare, ärenden, premier, pensioner, godkännanden,
  beräkning och miljö. Allt annat ger en ren textsida med 403. Om menyer och länkar döljer
  det rollen inte får öppna är inte genomgånget. Det finns inga roller för aktuarie,
  kapitalförvaltning eller compliance.
- **Centralen** (`/central`) visar bolagsläge, team, kostnader och en lista över arbetsytor.
  *Fråga bolaget* (`/central/fragor`) och uppdragsarkivet är byggda som beställningar,
  uppdragslistor och körspår ([piloten](../../02_system/bolagsorkestrator_pilot.md)).
- **Rapporter och presentationer:** mallarna finns i `src/reporting/`. De gemensamma
  förmågorna `create_documentation` och `create_presentation` är bara planerade
  ([ATT_GORA, designsystemet](../../ATT_GORA.md#-grafisk-identitet-och-designsystem--hög-prioritet)).
  Det saknas en förmåga att rita flödesbilder.

## Riktning från Karl (2026-12-06)

1. **Dialogen först.** Operatörens startsida är en ren dialogyta. Operatören pratar med
   bolagsorkestratören. Den skickar frågor vidare till teamen och kommer tillbaka med svaret.
2. **Fråga bolaget bakom kulisserna.** Beställningar, uppdrag, körspår och granskningar finns
   kvar som underlag som går att öppna från ett svar. De är inte det operatören möter först.
3. **Ordinarie ingång, inte en demoknapp.** Chatten är så operatören ska följa och styra bolaget
   även efter en visning (B-037). Frågan ”hur går det med X?” ska gå att besvara för bolagets
   områden.
4. **Svaren i bolagets form.** Ber operatören om en rapport, en bild eller en presentation
   används bolagets gemensamma förmåga med den grafiska profilen automatiskt, utan att
   operatören väljer verktyg. Exempel:
   - *Hur fungerar premiesättningsflödet?*
   - *Skapa en bild som visar hur vi fakturerar företag och hur det spåras tillbaka till den
     försäkrades kapital, och ge mig en rapport på det.*
5. **Man ser bara det man får använda.** Det rollen saknar behörighet till syns inte i meny,
   sökning, länkar eller knappar. Servern nekar fortfarande direktlänkar, men användaren får en
   vänlig sida eller skickas till sin startsida, aldrig en ren felkod.
6. **Huvudanvändaren ser allt.** Operatören når alla arbetsytor, vyer och dashboards även
   utanför chatten. Handläggaren ser bara handläggningen, och fler roller får sina egna ytor.
7. **Människor och agenter sida vid sida.** Handläggare, aktuarier och andra arbetar i sitt teams
   yta tillsammans med teamets agent, inom B-036:s gräns att bara teamets egen agent nås där.
8. **Mindre rörigt och snyggare.** Alla ytor ses över, inte bara centralen.

## Avgränsning

| Projekt 12 äger | Ägs någon annanstans |
|---|---|
| Rollmodellen i webben: vilka roller som finns och vad varje roll ser och får göra | Domänoperationernas behörighet och godkännanden (tjänstelagret, B-028) |
| Skalet: sidhuvud, meny, startsida per roll, sökning och nekande sidor | Digital klarhet som designspråk (B-034); projektet tillämpar det och föreslår tillägg |
| Dialogytan som operatörens startsida | Bolagsorkestratörens förmågor och vad den kan svara på (projekt 10, OC-3/4/6, och harness) |
| Utformningen av varje arbetsyta | Måtten och BI-underlaget (projekt 2, B-029) |
| OC-8, plattform och teamområden (flyttad från projekt 10 genom B-061) | Domänlogik och motorer (projekt 1, 4, 5 och 6) |

Den gemensamma förmågan för rapporter, presentationer och bilder är ett beroende för
dialogytan. Den byggs som gemensam skill i podden `dokument` enligt
[agentekosystemet §5.5](../../02_system/agentekosystem.md). Projekt 12 driver bygget eftersom
dialogytan kräver den, men den ägs centralt och kan användas av alla team.

Kapitalförvaltningens ytor (`/team/kapital` med bevakning och order) hör till projekt 5, som
drivs av Codex. De anpassas efter samordning med Codex enligt AGENTS.md (se backloggen).

## Arbetsgång

| Fas | Leverans | Klart när |
|---|---|---|
| F0 Ram och beslut | Denna plan och [beslutsförslaget](BESLUTSFORSLAG.md) | Klart 2026-12-06: loggat som B-061 |
| F1 Inventering | [`INVENTERING.md`](INVENTERING.md), klar 2026-12-06: varje sida med route, mall, syfte, roll som behöver den, åtgärder och var den länkas ifrån, med förslag om att behålla, slå ihop eller ta bort. Dessutom hur dagens rollskydd och menyer beter sig, och vad orkestratorn kan svara på i dag per område (källa finns eller saknas) | Alla sidor och områden är med |
| F2 Intervju | Frågor i några rundor. Svaren sammanfattas i `INTERVJU.md` och Karl bekräftar sammanfattningen | Karl har bekräftat |
| F3 Designkoncept | Klickbara skisser med syntetiska data i Digital klarhet och med Certas ikon. Först skalet och dialogytan, sedan handläggarens och aktuariens ytor | Karl har valt och justerat |
| F4 Designstopp | Numrerade val (G1–Gn) för rollmodell, skal, dialogyta och byggordning, enligt samma mönster som tidigare designstopp | Valen är godkända och loggade |
| F5 Bygge | Stegen nedan, ett i taget, på egen branch med merge efter Karls OK | Varje steg har verifierats i webbläsaren |

**Intervjuns teman (F2):**

- Roller och personer: vilka som ska logga in, vad var och en ska se först och vad den får göra.
- Operatörens dialog: vilka frågor och uppdrag som är vanligast, hur svar, underlag, beslut och
  godkännanden ska visas i samtalet och vad som ska finnas runt chatten (historik, sidomeny,
  genvägar till vyer).
- ”Hur går det med X”: vilka områden operatören vill kunna fråga om och vad ett bra svar
  innehåller.
- Sida vid sida: hur handläggaren och aktuarien arbetar med sitt teams agent, vem som tar vad
  och hur övertagande och granskning syns.
- Vyer och dashboards: vad operatören vill nå utanför chatten och hur det ska nås.
- Visning: vad som ska fungera och se bra ut före en visning.

**Byggsteg (F5), preliminär ordning:**

1. **Rollmodell och skal.** Roller som konfiguration och inte som kod per sida. Navigeringen
   byggs från rollens behörigheter, och en vänlig nekande sida ersätter textsidan med 403.
   Prov ska vakta att menyn bara visar tillåtna sidor och att servern nekar direktlänkar.
2. **Dialogytan ovanpå bolagsorkestratorn.** Samtal och historik, svar med källor och länkar
   till underlaget (uppdrag, körspår, rapport). Beslut som kräver människa visas i samtalet
   eller i godkännandekön.
3. **Förmågorna bakom.** Rapporter och presentationer i bolagets profil, bilder och flödesbilder
   och läsverktyg för statusfrågor per område. Samordnas med projekt 10, projekt 2 och
   domänprojekten.
4. **Arbetsytorna en i taget:** handläggning, aktuarie, utveckling, compliance när den finns
   och kapitalförvaltning efter samordning med Codex.
5. **Visuell kontroll:** smal skärm, tangentbord och att färger, enheter och status betyder
   samma sak i alla ytor.

## Acceptans ur Karls perspektiv

1. Operatören loggar in och möter dialogytan. *Hur fungerar premiesättningsflödet?* ger ett svar
   i samtalet med källhänvisning.
2. Bild- och rapportfrågan i riktningen ovan ger en rapport i Digital klarhet med en flödesbild,
   utan att operatören väljer verktyg. Underlag och körspår går att öppna från svaret.
3. *Hur går det med X?* ger svar för områden som har underlag. För områden utan underlag säger
   svaret tydligt att det saknas, och ingenting gissas.
4. Handläggaren loggar in och ser bara handläggningen. Inga länkar leder till centralen eller
   andra teams ytor, och en direktlänk ger en vänlig sida.
5. Operatören når alla arbetsytor, vyer och dashboards från skalet.
6. I en teamyta kan människa och teamets agent arbeta i samma ärende, och det syns vem som gör vad.
7. Ingen demoknapp. Ytorna fungerar likadant i Demo och mot Lakebase.
8. Alla sidor fungerar med tangentbord och på smal skärm.

## Beroenden och risker

- **Chatten är bara så bra som källorna.** Områden utan läsbart underlag, till exempel
  konsolidering och compliance-läge, visas som luckor tills respektive projekt fyller dem.
- **Bolagsorkestratören** är verifierad för parameterfallet i SQLite-demo. Bredare verifiering
  av modellval, lagringskontrakt och miljö återstår i projekt 10.
- **Kostnad per samtal.** Varje fråga kör modeller. Kostnaden ska synas i agentekonomin (OC-2).
- **Konton och sessioner.** Sessionerna ligger i serverns minne och kontona i `.env`. Fler
  roller kan kräva varaktig kontolagring, vilket avgörs i designstoppet.
- **Personuppgifter.** Dialogytan och rapporterna följer harnessens regler för PII
  ([harness §5.2](../../02_system/harness.md)).
- **Parallellt arbete.** Webbens mallar berörs av flera projekt och verktyg. Samordna enligt
  AGENTS.md §4.

## Backlogg

- [x] **F0:** beslutsförslaget godkänt och loggat som B-061 (2026-12-06).
- [x] **F1:** inventeringen av sidor, roller och orkestratorns källor, klar 2026-12-06 ([INVENTERING.md](INVENTERING.md)).
- [x] **F2:** intervjun och Karls bekräftade sammanfattning, klar 2026-12-06 ([INTERVJU.md](INTERVJU.md)).
- [x] **F3:** skisser av skalet och dialogytan, därefter handläggarens och aktuariens ytor. Godkänd av Karl 2026-12-06 ([SKISSER.md](SKISSER.md), [skisser/index.html](skisser/index.html), exempelrapport).
- [x] **F4:** designstoppet med valen G1–G14 ([DESIGNSTOPP.md](DESIGNSTOPP.md)), godkänt och loggat som B-062 (2026-12-06).
- [ ] **F5 steg 1–6** enligt designstoppets byggordning ([DESIGNSTOPP.md §3](DESIGNSTOPP.md#3-byggordning)).
  - [x] Steg 1, roller och skal (G1–G8): `src/web/roles.yaml`, sidomenyn med Certa, den nekande sidan, miljönotisen och konton för de sex rollerna. Byggt 2026-12-06, verifierat i webbläsaren, mergat 2026-12-07 (main 96b5560).
  - [x] Steg 2, operatörens dialogyta (G9–G11): startsidan **Samtal** (`/samtal`) med förslag och väntande beslut, samtalen som bolagsuppdrag med Senaste samtal i menyn, körning i bakgrunden med uppdatering var tredje sekund och beslutskort som anropar uppdragets granskning. Bolagsläget (`/central`) ligger kvar som vy i menyn. Byggt 2026-12-07, verifierat i webbläsaren med skriptad modell, mergat 2026-12-07 (main be20683).
  - [x] Steg 3, förmågorna bakom dialogen (G13–G14): processöversikten och systembeskrivningarna i dokumentgatewayen, bolagets aggregat för orkestratorn (mått, bestånd, premieflöden, kapitalbuffert, ärenden, fordringar och uttagsflödet) med talkontroll mot det lästa, en öppen fråga till aktuarien och rapporter, presentationer och flödesbilder i Digital klarhet som visas i samtalet. Byggt 2026-12-07, verifierat i webbläsaren med skriptad modell, mergat 2026-12-07 (main ee6962b).
  - [x] Steg 4, aktuariens yta (G9, G12): samtalet med aktuarien som aktuariens startsida i dialogytans form, med diagram och rapporter i svaren; en sidochatt i översikten, värderingarna, antagandena och kapitalbufferten där vyns kontext följer med frågan som etiketter som går att ta bort (byggd på servern ur vyns nyckel, bara ur operationer agenten får läsa); och en läsvy för kapitalbufferten E_min på `/team/aktuarie/kapitalbuffert`. Byggt 2026-12-07, verifierat i webbläsaren med skriptad modell, mergat 2026-12-07 (main c8a6a69).
  - [x] Steg 5, handläggarens yta (G9, G12): mandatet beslutat 2026-12-08 som **B-063** ([beslutsförslaget](HANDLAGGARMANDAT_BESLUTSFORSLAG.md)). Byggt samma dag på branchen `claude/gracious-moser-594164`: samtalet med handläggaragenten som handläggarens startsida (`/forsakring/samtal`) med arbetslistor, regler, lässcope för vald person och ärendeuppdrag på begäran; sidochattar i översikten, ärendelistan, beståndet och premierna; ärendevyns sidochatt med etiketter, beslutskort och stickprov; avslut utan godkännande enligt H9 i policyn `case-work-v3` med `review_required: true` tills vidare; den gemensamma samtalsmodellen. Verifierat i webbläsaren med skriptad modell. Mergat till main 2026-12-09 (`7ff8eff`). Migrationen av samtalstabellerna infördes i Lakebase samma dag efter backup `backups/20261209T052212Z` och Karls OK. Läsrätten för arbetslistorna sattes 2026-12-10 efter backup `backups/20261210T200656Z` och Karls OK. Policybytet för H9 (`review_required: false`) gjordes 2026-12-11 efter Karls OK ([handlaggare_dialog.md](../../02_system/handlaggare_dialog.md#start-och-införande)).
- [x] **Kapitalförvaltningens ytor i lokal Demo.** Efter samordning med projekt 12
  öppnar projekt 5 [samtalet med portföljförvaltningsagenten och sidochattarna](../05_kapitalförvaltning/KAPITALPAKET_STEG_5.md#samtal-med-portföljförvaltningsagenten).
  Samtalet är rollens startsida och använder den gemensamma samtalsmodellen.
  Rapportanalysen, morgonbevakningen och ordervyn förser sidochatten med avmarkerbar
  vykontext inom kapitalteamets läsmandat.
- [ ] **Företagsöversikten** (projekt 8) tar med projekt 12 vid nästa ögonblicksbild.
