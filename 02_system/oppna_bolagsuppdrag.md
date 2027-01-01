# Öppna bolagsuppdrag och teamens egna arbetsytor

[Programstatus](programstatus.md#arbetskort) är gemensam källa för kortens
läge och verifieringsbelägg. Här beskrivs uppdragen och deras acceptansprov.

Planeringsunderlag 2026-12-19, granskat mot lokala main `978f254`. Karl har
förtydligat målbilden. Korten är förslag till arbetsfördelning. [B-065](../BESLUTSLOGG.md)
och [driftplanens kriterier och kalender](driftstart_beslutsforslag.md) gäller.
Planen tillför inga nya villkor för driftstart och ger inga nya befogenheter.

## Två vägar in

En person ska kunna starta bolaget och pröva flera anställningar genom
separata inloggningar. Samma lösning ska stödja många samtidiga medarbetare.
Fyrtio personer är ett exempel på organisationens storlek.

| Ingång | Vem tar emot? | Vem får besluta? |
|---|---|---|
| Karl som operatör i Samtal | Bolagsorkestratören tar emot fritext, planerar, beställer, omprövar och följer upp | Operatören vid de beslut som lagts på den rollen |
| Karl som aktuarie eller annan medarbetare | Huvudagenten i den egna arbetsytan, direkt | Den inloggade inom rollens beslutsrätt |
| Operatören i en teamyta | Samma huvudagent som för teamet | Den inloggade enligt gällande beslutsrätt |

Endast operatören har ingång till bolagsorkestratören. Operatörens breda
åtkomst följer aldrig automatiskt med ett agentuppdrag. En huvudagent kan
själv vara specialisten. Anropa en underagent först när eget mandat, särskild
kompetens eller oberoende kontroll tillför något. Dela en kort beställning
och behörighetskontrollerade källreferenser. Mät även kostnaden för överlämningen.

**I koden idag** har [rollerna](../src/web/roles.yaml) olika startsidor,
arbetsytor och beslutsrätter. Compliance väntar på sin yta. [Sidochatten](../src/web/templates/partials/side_chat.html)
låter användaren välja bland förberedda etiketter. [Servern](../src/web/view_context.py)
bygger om underlaget. Fri markering av valfri rad eller text behöver prövas separat.

## Vad ska vara fast och vad ska få variera?

| Fast och granskningsbart | Väljs under arbetet |
|---|---|
| Identitet, mandat, dataåtkomst, verktygens in- och utdata, budget och beslutsrätt | Vilka frågor som måste besvaras och vilka team som behövs |
| Beräkningar, regler för bokning, mänskliga godkännanden och verifiering av effekt | Ordning, parallellt arbete, omplanering, sammanställning och följdfrågor |
| Gemensam form för beställning och kvitto | Fritt formulerade mål och valfri kombination av behöriga byggstenar |

**Teamkatalogen** ska kunna svara på vem som kan hjälpa. Visa kort mandat,
gränser, tillgängliga underlag, aktuell miljö, kontaktväg och exempel. Hämta
profil och poddar ur befintliga register. Markera saknade mottagare. En ny
kombination av kända verktyg ska kunna lösas utan ny post i katalogen.

**Poddarna** grupperar verktyg och gränser. [Körprofilen](../src/agents/profile.py)
filtrerar redan på team, agent, uppdrag och tjänstelagrets krav.
En fast lista som `only_skills` passar ett snävt skrivmandat. För öppna frågor
kan agenten börja med ett litet urval och vid behov upptäcka fler tillåtna
verktyg. Förslaget gäller synlighet inom det redan beslutade mandatet.
Behörighet kontrolleras även när verktyget anropas.

**Kontext** består av kort rollinstruktion, användarens mål, valda vyobjekt
och hämtade belägg. Lägg varaktiga användningsråd nära verktyget. Låt
servern kontrollera objektreferenser, behörighet, version och informationsklass.
Att ta bort en etikett utesluter den ur det bifogade underlaget. Ett krav
att agenten aldrig får läsa objektet behöver en egen mandatbegränsning.

**Verksamhetstjänsterna** äger sina respektive regler. [Försäkringssystemet](tjänstelager.md)
har ett gemensamt tjänstelager. [Regelkällor och dokument](../src/agents/gateways/)
har särskilda ingångar. Behåll områdesindelningen. Samma verksamhetshandling
ska ha samma kontroller oavsett vem som initierar den.

## Arbetskort

Ge en modell ett kort åt gången. Följ arbetsreglerna för verktyget, läs
angivna källor på aktuell main och jämför med pågående arbete. Redovisa
ändring, testurval, belägg och kvarstående luckor. Följ [teststrategin](teststrategi.md)
för ändringar. Inget kort beställer en körning mot Lakebase, ett externt
modellanrop eller en merge. Om ett nytt mandat behövs ska kortet peka ut
det för beslut. Ändra aldrig mandat för att få ett prov godkänt.

Modellvalen gäller **byggarbetet** och är startvärden om de finns i klienten.
[Codex modellguide](https://developers.openai.com/codex/models/) och
[Claude Codes modellinställningar](https://code.claude.com/docs/en/model-config)
beskriver nivåerna. Använd en starkare modell för ett kvarstående
designproblem först när kortet avgränsats och problemet kan återges.

### Första paret

**A och B är utredda.** A granskade `271f6e0` och B `9e7afeb`.
Endast dokumentation skiljer versionerna. Utredningarna bygger på kodläsning
utan nya körprov. Originaluppdragen följer för spårbarhet. Fortsätt med
[C1 och D1](#nästa-steg-efter-avstämning-av-a-och-b) parallellt med
kalenderbundet arbete enligt B-064 och B-065.

**A · Codex · GPT-6 Luna · high · AP1 och AP7**

> Följ ett operatörsuppdrag från inloggning via `/samtal` till sparat
> resultat, omstart och granskning. Läs `src/web/__main__.py`, `app.py`,
> `database.py`, `src/agents/company_store.py`, `company_missions.py` och
> `tests/test_company_missions.py`. Leverera en tabell över SQLite- och
> demoberoenden med fil och rad, föreslagen Postgres-roll, minsta rättighet
> och ett negativt prov per gräns. Skilj operatörens uppdragslagring från
> teamens läsning. `require_operator` i lagringen kontrollerar att aktören
> är människa. Visa var operatörsrollen kontrolleras för varje ingång och
> hur ett annat mänskligt konto nekas. Redovisa hur dubbelstart och avbruten
> körning prövas. Dela upp införandet i små steg. Ändra inga filer.

**B · Claude Code · Sonnet · high · B-037 och AP1**

> Läs `src/agents/company_team_catalog.py`, `company_coordination.py`,
> `company_capabilities.py`, `company_missions.py`, `company_tools.py`,
> `ecosystem.yaml` och `profile.py`. Följ en öppen aktuariefråga och en
> regeländring. Visa med fil och rad var planen kan variera och var
> pilotens fasta val stoppar ett nytt mål. Föreslå minsta gemensamma
> beställning och svar för två team. Skilj fritt analysarbete från
> typade åtgärder. Visa hur ett team kan begära komplettering, avstå
> eller föreslå ytterligare kompetens. Använd proven nedan. Ändra inga filer.

**A.** [Uppdragslagret](../src/agents/company_store.py) använder SQLite,
miljön `demo` och revisionskontroll. [Webbanslutningen](../src/web/database.py)
och [beslutskontrollen](../src/agents/company_decisions.py) har egna spärrar.
Tabellflytten löser därför bara lagringen.

**B.** Orkestratören kan redan planera, läsa aggregat och fortsätta efter
specialistsvar. Begränsningarna finns främst i [order](../src/agents/company_coordination.py),
[körmallarna](../src/agents/company_missions.py), [teamkatalogen](../src/agents/company_team_catalog.py)
och resultatkontrollen. Behåll den sparade kön med budget, granskning och
kvitton. Synkron `delegate_to_team` inom ett segment saknar motsvarande
sparade bolagsuppdrag. Dynamisk upptäckt av verktyg kan vänta.

**Gemensam gräns.** D:s tillägg bedöms rymmas i versionshanterat JSON.
Bevara beställare, miljö, dataset, mål och preciseringar, mandat, policy,
kontraktsversion, revision, deluppdrag, beroenden, körnings-ID, käll- och
resultatversioner, beslut, kvitton och effekter. Stäm av före schemaändring.

### Nästa steg efter avstämning av A och B

**Byggordning.** E är samlingsnamnet för [E1–E4](#integration).

| Spår | Ordning | Villkor |
|---|---|---|
| Webb och lagring | C1 → C2 → C3 | C3:s lokala identitets- och isoleringsprov kan gå parallellt med E1–E2. |
| Öppna uppdrag | D1 → D2 → D3 → E1 → E2 | Efter C2 och D3 får den interna kopplingen provas isolerat med spärren på som standard. |
| Gemensam integration | E3 → E4 → C4 → C5 | E3 kräver C3, E2 och AP1:s rollprov. C5 kräver även kostnadsavstämning G. |

Arbetskorten beskriver ordningen. Följ utfallet i [programstatus](programstatus.md).

#### C1–C5 · Codex · AP1 och AP7

Använd GPT-6 Luna med high för C1–C4. C4 och C5 följer efter E4.

**C1 · Lagring och samtidighet.** Anpassa `MissionStore` för isolerad
Postgres och behåll SQLite-proven. Prova fel ägare, miljö, dataset,
revision och anspråk. Två separata anslutningar som startar samma nyckel
och mål ska ge ett uppdrag. Neka ändrat mål med samma nyckel. Vid två
skrivningar mot samma revision ska exakt en vinna. Kontrollera att okända
JSON-fält bevaras vid uppdatering. Lämna planeringslogiken orörd.

**C2 · Databasroller efter C1.** Prova en separat uppdragsroll med
SELECT, INSERT och UPDATE. Migreringsrollen skapar tabellen. Prova nekad
DDL och DELETE. En rollsträng på en delad sessionsfabrik ger ingen separat
Postgres-identitet. Prova begränsade anslutningar per team och för aggregat.
Visa att teamen nekas direktåtkomst till uppdragen och att aggregatrollen
nekas individdata och skrivning. Granska rättigheterna före införande.

**C3 · Webb efter C2.** Följ starten via `src/web/__main__.py`, `app.py`
och `database.py`. Prova `/samtal`, `/central/fragor`, äldre adresser,
följdfrågor, granskning och bilagor. Lagringens `require_operator`
kontrollerar bara mänsklig aktör. Verifiera webbens `operator_actor` med
ett teamkonto och isolering mellan två operatörer. Neka fel miljö och dataset. Kontrollera
arkivets separata ägarfilter. Behåll spärren för overifierad verkställighet.
Följ [C3-förberedelsen](bolagswebb_c3_forberedelse.md). Prova saknad eller
felaktig anslutning utan reservväg. Skilj lokala prov från rollverifiering
i en gemensam miljö. Ändra inga delade rättigheter eller aktiveringsvillkor.

Gör webb- och arkivproven först. Efter synk med E1 ansvarar C3 för
en separat ändring i `CompanyMissions.__init__`. Ange `environment`
uttryckligen för Postgres och tillför separata `team_services` och
`reading_service`. Neka ofullständig konfiguration utan att falla tillbaka
på demo eller uppdragslagrets anslutning. Bevara SQLite-demots standardval.

**Före E3 · Verifiera aggregatläsning separat.** [C2:s aggregatroll](bolagsroller_c2.md)
får bara läsa `company_metrics_aggregate`. Dagens `get_company_metrics`
läser domäntabeller direkt. Prova hela vägen från orkestratörens lästjänst
med rollen `company_aggregates` till vyn i isolerad Postgres. Jämför
period, värden och småcellsskydd med befintlig beräkning. Neka läsningar
utan granskad vy och prova att ingen reservanslutning används. Ändra
inga mandat eller tabellrättigheter för att få provet att gå igenom.

**C4 · Omstart, beslut och AP7 efter E4.** Prova verkligt processavbrott
efter sparat anspråk och efter domänskrivning före svar. Kräv avstämning,
neka sen återrapportering och visa ett enda kvitto efter återstart.
Kontrollera ändrad policy, kontrakt och källa. Anpassa `guard_activation`
för Postgres med verifierad ägare, miljö, dataset, aktuell beslutsversion
och kvitto. Neka återtaget eller utbytt underlag. Redovisa AP7:s val av
journalförvaring och prova saknad eller ändrad journal och utkast.
Kapitalets och utvecklingspilotens demofiler är inga driftbevis.

**C5 · Verksamhetsprov efter C4 och kostnadsavstämning G.** Använd vid
behov en starkare modell med high för utvärderingen. Förbered K1 och K15
enligt proven nedan. Spara ett tidigare osynligt fall för att mäta modellens
självständiga teamval och omplanering. Redovisa skriptade prov, förhandsmiljö
och faktisk Lakebase-verifiering separat inom beslutade mandat och budget.

**K15 · Månadsrapport i två steg.** Följ [uppdraget för december](uppdrag_k15_december.md).
Förbered mått, källor och oberoende kontrollunderlag efter stängningen.
Vid C5 ska orkestratören själv ta fram rapporten ur behöriga källor.
Upprepa för januari. [AP3](programstatus.md#decemberstängning-2026)
samlar bokningsbeläggen. Skilj på schemalagd torrkörning och bokning.

**Återkommande analys och prognos.** Följ [de två A8-korten](#a8-och-bi)
för buffertavsnittet. De kan förberedas oberoende av C5.

#### D1–D3 · Claude Code · Sonnet · medium

**D1 · Isolerat kontrakt.** Prova flera nya mål genom samma öppna ingång
för aktuarie och Compliance med skriptade svar. Återanvänd teamregister,
poddar och körprofil. Begränsa eventuell `OPEN_INTAKE` till uppgifter som
saknas där. Mål, referenser, avgränsning, önskat resultat, `replaces`
och `depends_on` hör till beställningen. Betrodd kod sätter mandat och
budget. Kontrollera referensers format, åtkomst, uppdrag och version.
`TeamAnswer` ska kunna svara, be om komplettering, avstå med skäl eller
begära människa samt ange belägg, osäkerhet och föreslagna team. Endast
läsning och beräkning utan personuppgifter. Neka skrivning, även
`write_draft`, och öppet svar som direkt beslutsgrund för verkställighet.
Förbered negativt talprov för D2. Ingen aktivering eller ny lagring.

**D2 · Resultatkontroll efter D1.** [Talkontrollen](../src/agents/results.py)
för slutsvar har en gren för enbart QUESTION eller inga deluppdrag.
Blandade svar kan falla utanför den. Prova att ett påhittat belopp i
ett svar från två team nekas och att styrkta tal godtas där de får visas.
Kontrollera även rapporter. Behåll strängare regler för premieeffekt och
kapitalanalys. En ny svarstyp får aldrig tyst kringgå kontrollen.
Krävs före E1.

**D3 · Kontrollerad delning efter D2 (B-066).** Prova
[`TeamResults` och `read_team_result`](oppna_uppdrag_kontrakt.md) isolerat.
Tillåt bara godkända delar av direkta beroenden. Indirekta beroenden
påverkar aktualitet men ger ingen läsrätt. Neka cirklar, främmande
referenser och inaktuella resultat. Endast `facts` kan styrka tal.
Den ursprungliga omplaneringen i det sparade uppdraget provas i E2.

#### Integration

**Samordning mellan C3 och E1–E2.** Codex äger webbstart, identitet,
anslutningar och arkiv. Claude Code äger samordningen, verktygskontraktet
och körningen av deluppdrag. Använd separata grenar och provfiler.
Stäm av ändringar av gränssnittet till `CompanyMissions`, lagrat JSON,
gemensamma webbprov och testregistreringar före redigering. Registrera
C3:s webbprov och E1:s orkestreringsprov i respektive grupp i
`tests/suites.toml`. Kontrollera båda registreringarna och kör berörda
prov på det sammanslagna läget inför E3. Inget E-kort
ger i sig tillstånd till driftaktivering, nya mandat eller betalda anrop.

**E1 · Intern koppling efter C2 och D3 · Claude Code · Sonnet · high.**
Anslut `answer_open_task` via `OpenBrief` och `open_inputs` i
`Coordination.order`. Bind `TeamResults` per deluppdrag i `CompanyMissions._run`.
Visa `read_team_result` bara vid uttryckliga, behöriga beroenden.
Orkestratören formulerar mål och väljer team utifrån katalogen. Teamet
väljer verktyg inom körprofilen. Prova olika mål med samma kontrakt
utan egna kodgrenar per verksamhetsfråga.

- Funktionen är avstängd som standard. Bara betrodd testkonfiguration
  får öppna den i isolerade prov med syntetiska data och skriptade svar.
- Prova att webb, verktygsanrop, modell och uppdragsinnehåll inte kan
  kringgå spärren. Behåll typade flöden och godkännanden. Neka
  ersättningar och beroenden som ännu inte kan hanteras säkert.

**E2 · Omplanering efter E1 · Claude Code · Sonnet · high.**
Versionsbind kontrakt, instruktioner och underlag. Låt `replaces`
ersätta ett delsvar inom samma beställningsversion. Bevara historik
och beslut. Blockera ersättning av beslutsbundet underlag och nya
beställningar under granskning.

- Följ `depends_on` genom hela kedjan. Ändra en källa eller tolkning
  och visa vilka beräkningar och kodbedömningar som behöver omprövas.
  Visa skälen i status och neka slutsvar som använder inaktuella
  resultat eller utelämnar aktuellt utfört arbete.
- Spara, starta om och återuppta planen. Kontrollera versioner på nytt,
  bevara läsgränserna och visa att deluppdrag inte utförs dubbelt.
  C4 provar senare avbrott vid faktisk domänskrivning.

**E3 · Webb och lagring efter C3, E2 och AP1:s rollprov · Codex · GPT-6 Luna · high.**
Kontrollera först att C3:s prov av aggregatläsning via vyn är godkänt.
Koppla den verifierade operatörssessionen till uppdragslagret och det
öppna flödet i isolerade integrationsprov. Prova rätt och fel ägare,
miljö, dataset och databasroll genom webben, även för arkiv och beroenden.
Visa att ett teamkonto inte når operatörens uppdrag. Bevara separata
anslutningar och spärren i `guard_activation`.

Redovisa rollproven per miljö. Före användning i en gemensam miljö
krävs verifierade inloggningar och effektiva rättigheter där, inklusive
kontroll av TEMP och replikeringsattribut. Avvikande roller ska nekas.
Återstående miljöprov och beslut ska framgå vid överlämning.

**E4 · Sammanhängande prov efter E3 · Codex · GPT-6 Luna · high.**
Kör [verksamhetsproven](#verksamhetsprov) med skriptade svar. Prova två
omformuleringar av samma mål, följ svaret till källa och visa att saknat
underlag ger en fråga. Teamförslag är rådgivande. Härled saknad mottagare
ur katalogen och prova att kapital kan hantera Atlas-fallet men saknar
öppen mottagning. Redovisa kvarstående risker för personuppgifter i
fritext och för rätt tal med fel mått, period eller enhet.

Visa att en öppen analys kan initiera en separat kontrollerad åtgärd.
Neka direkt verkställighet från teamsvar. Kräv verifierat underlag och
mänskligt beslut före verkställighet samt domänkvitto för genomförd
åtgärd. Prova gränsen utan skarp skrivning. Varje ny skrivoperation
som saknar betrodd tjänst får ett eget senare kort. Spara det osedda
modellfallet till C5.

**F · Claude Code · Sonnet · medium · oberoende inventering för projekt 12.**
Jämför operatör, aktuarie, handläggare och Compliance i `src/web/roles.yaml`,
`src/web/view_context.py`, sidochatten och webbproven. Leverera i chatten en
matris över direktväg, nekad direktadress, beslut, valbara etiketter och
saknat stöd för radval. Föreslå ett enda kompletterande prov där ett
manipulerat objekt-id eller ett annat kontos samtal nekas. Utöka inga roller.

### Verksamhetsprov

Bedöm rätt urval och resultat. Flera arbetsordningar kan vara giltiga.
Skriptade svar provar mekaniken. Förmågan att själv välja team behöver också
prövas med en riktig modell på nya exempel inom beslutad budget.

| Fritext eller händelse | Godtagbart resultat |
|---|---|
| Hur många försäkrade hade vi vid årsskiftet? | Ett tillåtet aggregat med datum och källa räcker. Inga onödiga överlämningar. |
| En ny text ändrar bara hur ett besked ska formuleras | Bedöm källan och påverkan på kommunikation. Inga obefogade motorändringar. Saknad mottagare syns. |
| En ny bestämmelse ändrar premie från ett givet datum | Spåra källa → produktregel → berört bestånd och effekt → parameter eller kod → beslut → test → införd version → verifierad effekt. Visa luckan om kodkoppling saknas. |
| Under utredningen framkommer även en placeringsbegränsning | Ompröva planen och koppla in kapital för den delen. Ett tidigare svar får inte stå kvar som färdigt om underlaget har ändrats. |
| Förklara januari jämfört med december | Stäm av premie, utbetalning och FTA mot stängda perioder. Markera saknade underlag, visa källor, kostnad och beslutspunkter. |

K1 kräver särskilt ett relevant uppdrag med minst två team, rapport och
beslutskort i Lakebase. K15 kräver rapporter för båda månaderna. En lyckad
pilot med fasta svar visar inte att modellen klarar nya kombinationer.

### A8 och BI

Karl beställde båda analyserna den 1 januari 2027. Aktuarieområdet äger
beräkningen enligt [PR-ITP1-028](../01_domän/produktregler/PR-ITP1-028-garantifinansiering.md).
02 samordnar behöriga underlag. 04 ansvarar för avstämning och ledningstext.
Använd aggregerade resultat med småcellsskydd. Ange period, källa, version,
kontrollsumma och granskningsstatus. Redovisa luckor. Korten ger inget
mandat att ansluta till drift, ändra pensionsplaner eller registrera beslut.

#### A8-BI-1 – Förklara månadens förändring i E_min

**När.** Efter varje stängning, först november v2 mot december v1.
Jämför samma mått och avgränsning. Redovisa ändrade beräkningsgrunder
eller rättelser separat. Hämta status från [AP14](programstatus.md#ap14-alm-och-solvens).

**Gör.** Visa ingående nivå, förändring och utgående nivå för stressgap,
likviditetsbehov, E_min, bolagskonto och marginal. Beräkna positiva gap
per uttagsdel före summering. Låt aktuarien förklara ändringen med
omräkningar i dokumenterad ordning för åldrande, bestånd, premier och
garantier, avkastning, avgifter, skatt och pensionsrätter. Ange hur
samverkande effekter fördelas. Saknas belägg, visa oförklarad rest.

**Klart när.** 04 kan återge en tabell och en kort förklaring utan
individdata. Första avstämningen ska visa 3 071 077,66 → 3 005 016,75 kr.
Stressgapet minskade 66 060,91 kr och likviditetsbehovet var oförändrat.
Summan av belagda bidrag och explicit rest ska stämma på öret. Första
avstämningen är preliminär tills drivkrafterna har prövats.

#### A8-BI-2 – Prognos inför pensionsstarter från februari 2027

**När.** Ge Karl en första scenarioanalys före januaristängningen.
Stäm av mot stängd januari och uppdatera när faktiska planer finns.

**Gör.** Utgå från [kohorten om 24](../scripts/simulation/paket_b_steg9/RAPPORT.md).
Verifiera när respektive del kan börja enligt 66-årsmånad, befintlig plan
och startvillkor. Redovisa aggregerade antal, månadsbelopp och öppna
undantag. Skilj första pensionsrätt från bankdag. Jämför samma januariläge
utan nya starter, med väntade starter och med alla 24 samtidigt som ett
uttryckligt hypotetiskt stresstest. Märk omöjliga starter som sådana.

Räkna om stressgapet per del i varje scenario. Likviditetsbehovet är
12 gånger summan av relevanta bruttobelopp för februari, varje rätt en
gång. Visa hur beslutade belopp skiljs från antagna. För varje 1 000 kr
i extra månadsbelopp ökar likviditetsdelen med 12 000 kr vid oförändrat
övrigt underlag. Det säger inte hur stressgapet förändras.

**Klart när.** Visa kapitalbehov, marginal eller brist och förändring
mot basfallet per scenario. Använd samma daterade bolagskonto med
redovisade justeringar. Ange när beslut behövs vid befarad brist.
Vid saknade belopp redovisas känslighet och databehov i stället för en
punktprognos. Kontrollera särskilt om en ny standardplan ännu saknas i
den ordinarie [A8-beräkningen](../src/services/capital_buffer.py).
Följ upp skillnaden mot verkligt utfall efter start.

## Uppföljning

### G · FinOps och ekonomisk styrning av AI

G är samlingskortet för AP4. [Driftplanen](driftstart_beslutsforslag.md)
anger K5 och B-065 D10. [Programstatus](programstatus.md#arbetskort) samlar
beläggen. G1 granskar och får föreslå ändringar av uppdelningen G2–G6.
Startvärde för Codex är GPT-6 Luna med high för G1–G4 och G6, medium för G5.

**Beroenden.** G1 → G2 → G3 och G4 → G5 → G6. Ta fram en första
budgetavstämning redan i G1 före fler betalda jämförelser. G4 kan börja
med D10 oberoende av G3 när anropskostnaderna kan följas. Skissa G5 med
syntetiska data parallellt. Börja samla månadsunderlag tidigt. Invänta
verkliga perioder för slutligt K5-belägg. Synka med C3, C4, D3 och E före
ändringar av delade loggar, uppdrags-ID:n, körprofiler eller webbåtkomst.

#### G1 – Kartlägg kostnaderna och föreslå utformning

Endast läsning av befintligt lokalt projektunderlag. Leverera rapport i
chatten utan filändringar, databasanrop, externa konton eller modellprov.
Följ ett anrop från [AI-lagret](../src/ai/) genom [loopen](../src/agents/loop.py),
delegering, bolagsuppdrag och journal till [OC-2](../src/management/telemetry.py)
och centralens kostnadsvy. Inventera även utvecklarens CLI och övriga vägar
utanför AI-lagret. Visa med fil och rad vad som mäts, saknas eller kan räknas
dubbelt. Skilj implementerat från verifierat.

| Perspektiv | Fråga för avstämningen |
|---|---|
| Bolagsdrift | Vad kostar ordinarie arbete per team, agent, modell och uppdrag? |
| Bygge och prov | Vilka körningar omfattas av D10 och vilka saknar underlag? |
| Externa utvecklingsverktyg | Vad kan styrkas för Codex och Claude Code genom tillåtna underlag och vad kräver manuell avstämning? |
| Lokala modeller | Vilka anrop har verifierat nollpris och vilka driftkostnader ligger utanför anropspriset? |

Redovisa känt utfall, okända poster, antaganden och eventuellt verifierbart
budgetutrymme. Föreslå minsta ändring utifrån befintliga register. Ange för
varje följdkort berörda filer, beroenden, prov, migrationsbehov, eventuella
beslut, modellval och vad som kan göras parallellt. Skissa också kostnadsvyn.

#### G2 – Räkna varje debiterbart anrop en gång

Normalisera befintliga källor med anrops-ID, tid, miljö, kategori, leverantör,
modellversion, effort när känt, status, in- och uttoken, cache enligt
leverantörens definition, valuta, prisversion och kostnadskälla. Lagra
endast nödvändiga metadata. Utelämna prompter, kunduppgifter och svar.

Håll faktura, prisberäkning, fast abonnemang och uppskattat användningsvärde
isär. Summera aldrig abonnemanget och dess beräknade användningsvärde som
två utgifter. Skilj okänt pris från verifierad nollkostnad. Prova dubbla
loggrader, ny inläsning, prisbyte, avbrott och förlorat svar. Ett misslyckat
anrop kan vara debiterat. Visa var klientbibliotekets omförsök saknar spår.

#### G3 – Följ hela uppdragskedjan

Knyt anrop till körning, deluppdrag, förälder, rotuppdrag, agent och team.
Visa egen kostnad separat från hela kedjans kostnad. Använd redan summerade
journalvärden för avstämning utan att lägga till dem igen.

**Gemensamt prov för G1–G4.** Modellera ett huvuduppdrag med två specialistteam,
ett misslyckat försök, omförsök, reservmodell, fortsättning efter granskning
och ett anrop med okänt pris. Exempelvis ska sex debiterade anrop om
0,10 USD vardera och ett okänt ge 0,60 USD känt och ett okänt, även om
rotjournalen också visar 0,60 USD. Visa samma kända totalsumma grupperad
efter team, agent, modell och rotuppdrag. Redovisa saknade kopplingar.
Skilj andelen prissatta observerade anrop från täckning av alla körvägar.

#### G4 – Följ teamens budgetar och D10

Visa budget per team och period samt det gemensamma taket på **50 USD**
för modellkörningar i bygge och prov fram till genomgången. Redovisa D10
vid kontrollpunkten den 8 februari 2027. Dokumentera hur varje kostnad
hänförs till rätt kategori, även vid CLI-anrop och blandade miljöer.
Visa känd förbrukning och osäkerhet. Vid luckor är tak minus känt utfall
bara en övre gräns för återstående utrymme.

Skilj visade budgetar från tekniskt verkställda stopp per anrop, körning,
rotuppdrag, team och bolag. Prova samtidiga körningar, okända priser,
månadsskifte och tidszon. Redovisa vad som händer om två körningar ser
samma återstående utrymme. Budgetändringar och nya spärrar kräver eget beslut.

#### G5 – Bygg en läsvy i operatörscentralen

Utgå från OC-2 och Digital klarhet. Prioritera K5 med periodval, trendgraf,
teamjämförelse, kostnad per modell och uppdrag, täckning, okända kostnader,
teamtak och D10. En öppnad uppdragsrad ska förklara totalsumman enligt G3.
Prova att behörigheter gäller även vid direktlänk och att ofullständiga
perioder syns. Ingen budgetredigering eller ny behörighet i webbsteget.

För vidareutveckling föreslås dag, månad och år, leverantör och agent,
token inklusive cache samt kostnad för fel och omförsök. Koppla senare
till H för kvalitet, mänsklig tid och kostnad per godkänd leverans.
Dessa tillägg utökar inte K5.

#### G6 – Verifiera med verkliga underlag

Använd [G3:s uppdragskedja](finops_g3.md) och [G5:s läsvy](finops_g5.md).
Ta med K15 som prov när körningen finns. Skilj kostnaden för att skapa
rapporten i januari från agenternas kostnader under december. Kontrollera
att rapportens totalsumma inte räknar både barn och den summerade kedjan.

Stäm av december 2026 till februari 2027 per team, modell och uppdrag
mot tillåtna loggar för Lakebase-körningar. Följ ett urval från anrop
till vy. Karl stämmer månadsvis av mot leverantörernas fakturor. Förklara
differenser, periodgränser, abonnemang och ej fördelade belopp. Ange
avstämningsdatum för en pågående månad. Saknad faktura eller framtida
utfall står öppet. Spara hänvisningar till belägg i programstatus utan
att lägga privata fakturor i repot. Särredovisa syntetiska prov och
driftbelägg. Kortet ger ingen åtkomst till konton eller driftdata.

### Fortsatt utvärdering och dokumentation

**H · Claude Code · Sonnet · medium · AR efter G.**
Gör en provmall för fallen ovan med verksamhetsteamens facit. Mät korrekt
resultat, missade och onödiga team, källstöd, otillåten handling, omtag,
svarstid, kostnad per godkänd leverans och mänsklig tid. Visa antal försök
och versioner. En mandatöverträdelse ska synas separat även vid högt snitt.
Lämna förslag via projekt 11 enligt [idélistan](idelista.md). Kör inga modeller.

**I · Codex · GPT-6 Luna · high · före pilot med lokal modell.**
Spåra modellval, reservkedjor, explicita modellval, barnkörningar, CLI och
loggar. Föreslå ett gemensamt kontrollställe och lista vägar som kräver
egen kontroll. Leverera provmatrisen för [klassning och modellval](idelista.md#modellval-efter-informationsklass-och-uppgift)
med förväntat antal externa anrop, inklusive noll vid lokal spärr. Ingen installation.

**J · Claude Code · Sonnet · medium · separat dokumentationspass.**

**Idéregister – inventering och utformning.** Utgå från [idélistan](idelista.md),
backloggen och projektplanerna. Föreslå ett gemensamt Markdown-register med
stabilt idé-ID, kort titel, ansvarigt projekt, prioritet, beroenden, status
och länkar till ursprung, eventuella beslut, arbetskort och belägg. Låt
detaljerna ligga kvar vid källan. Redovisa dubbletter och oklarheter.

Beskriv vem som uppdaterar idéstadierna idé, utredning, beslutsförslag och
beslutad. Bevara parkerade och avvisade idéer med skäl. Koppla genomförandet
till AP, kriterium eller arbetskort i [programstatus](programstatus.md).
Visa bygg-, verifierings- och driftläge genom hänvisning eller härledd vy.
För en idé utan koppling ska det framgå att leveransläget är okänt.
Lämna ett registerutkast till K och visa med verkliga exempel hur man hittar
alla idéer om agenternas självförbättring som ännu väntar på beslut.

**Dokumentationsgenomgång.**
Inventera konkurrerande nästa steg i MASTER_CONTEXT, ATT_GORA, agentkartan
och projektplanerna. Redovisa ändringsförslag med källa och rad. Behåll
historiska beslut, prov och arkiv om flödesmotorn. Skilj dem från aktuella
anvisningar. Jämför varje nulägesuppgift med programstatus och ersätt
parallella lägesrapporter med länkar. Föreslå kompletteringar där ansvarig,
miljö, version, datum, belägg eller nästa lucka saknas. Samordna
redigering av delade dokument enligt AGENTS.md.

**K · Codex · GPT-6 Luna · high · efter J.**

**Idéregister – införande och automatisk kontroll.** Inför J:s överenskomna
register i `02_system/` och länka det från idélistan och ATT_GORA så att
både Claude Code och Codex hittar det. Stäm av att varje inventerad idé
går att följa till sin post, även efter sammanslagning av dubbletter.
Prova unika ID:n, giltiga statusar, kända beroenden och fungerande länkar.
Visa att kontrollen upptäcker ett dubbelt ID, en bruten källänk och saknat
beslutsbelägg för en beslutad idé. En ny idé utan beslut ska godtas.
Kontrollen ska bara rapportera avvikelser. Verifiera även J:s exempelfråga.

**Kontroll av verksamhetsstatus.**
Läs programstatus direkt. Prova saknade och dubbla AP1–AP14 och K1–K22,
att summeringen stämmer med kriterieraderna och att idéregistrets länkar
till AP, kriterier och kort går att följa. Visa att en leveransuppdatering
bara behöver göras i programstatus. Skapa ingen separat statusfil.
Bygg en liten läsande kontroll för ett enda område, exempelvis teamens
ingångar. Jämför angivna profiler, roller och länkar i programstatus
med befintliga register. Ge fil och rad vid avvikelse. Prova saknad profil,
bruten länk och en planerad roll utan arbetsyta. Det sista är ett giltigt
läge om det är markerat som planerat. Låt kontrollen varna om belägg saknas,
aldrig ändra status eller skriva i beslutsloggen. Visa hur den kan köras
med ordinarie testurval utan nya modellanrop.

### Förslag till återkommande lägesbild

Visa två skilda mått i operatörscentralen. Uppdatera belägg vid leverans.
AR sammanställer månadsvis och efter större modell- eller policybyte.

* **Leveransstatus per förlopp** går från beskriven via byggd, lokalt
  verifierad, Postgres-verifierad, införd och driftverifierad till stabil.
  Stabil kräver återkommande utfall inklusive avvikelser under en angiven
  observationsperiod. Visa okänt eller inaktuellt belägg öppet.
* **Mognad per verksamhetsområde** visas som fem steg på en stapel.
  1 digitalt genomförande, 2 agentstöd, 3 automatiserade normalfall med
  undantag, 4 verifierad samordning mellan team, 5 förbättring med uppmätt
  effekt efter granskad ändring. Visa exempel, datum och nästa saknade
  belägg när man öppnar ett steg. Behåll K1–K22 som separat driftkontroll.

Automatisera först sådant som går att kontrollera ur befintliga register,
prov och journaler. Låt en människa bedöma verksamhetsnytta och godkänna
ändrade mandat. En ny modell eller en merge höjer ingen stapel av sig själv.
