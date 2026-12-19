# Öppna bolagsuppdrag och teamens egna arbetsytor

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

Kör A och B parallellt i skilda arbetskataloger om ingen redan äger AP1.
De är läsande utredningar med var sin leverans i chatten. Fortsätt
kalenderbundet arbete enligt B-064 och B-065 under tiden.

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

**Gemensam avstämning.** A och B ska peka ut vad som måste sparas för
att efter omstart kunna se vem som beställde vad, gällande mandat, vilken
version som granskades och vilka åtgärder som redan utförts. Om B kräver
ny lagring, lös den frågan före C. En utökad teamkatalog får inte försena
flytten av dagens verifierade funktioner.

### Nästa steg efter avstämning av A och B

**C · Codex · GPT-6 Luna · high · efter A och överenskommen lagringsgräns.**
Bygg första avgränsade Postgres-provet för uppdragslagringen i AP1.
Skapa, läs och uppdatera en revision i isolerad testdatabas. Visa att fel
ägare och gammal revision nekas och att bara en samtidig uppdatering vinner.
Bevara SQLite-proven. Leverera prov och nödvändigt lagringsstöd i en gren.
Webbaktivering, rollinförande i drift och modellval ligger utanför kortet.
Planera egna följdkort för roller, webb, återstart och K1/K15.

**D · Claude Code · Sonnet · medium · efter B och överenskommet kontrakt.**
Skriv ett isolerat kontraktsprov för en fri beställning till två befintliga
team, med skriptade svar. Beställningen bär mål, referenser, avgränsning,
budget och önskat resultat. Svaret bär resultat, belägg, osäkerhet och
eventuellt beslutsbehov. Visa att samma kontrakt klarar ett tidigare okänt
mål och nekar ett otillåtet verkställighetsförsök. Leverera prov och
minsta kontraktskod. Ändra inga lagringstabeller eller teammandat.
Samordna med C före ändring av delat uppdragstillstånd.

**E · Codex · GPT-6 Luna · high · efter C och D samt AP1:s rollprov.**
Anslut en öppen läsbeställning till befintlig samordning och körprofil.
Låt teamet välja verktyg inom sitt mandat. Visa med två omformuleringar
att svaret går att följa till källa, att saknat underlag ger en fråga
och att en otillgänglig mottagare redovisas. Bevara befintliga godkännanden.
Gör ett eget senare kort för varje ny skrivoperation som saknar betrodd tjänst.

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

## Uppföljning

**G · Codex · GPT-6 Luna · high · AP4 före fler betalda jämförelser.**
Kartlägg en körning genom `src/agents/loop.py`, AI-loggen, teamjournalen och
centralen. Leverera en avstämning med ett syntetiskt exempel där ett huvuduppdrag,
två barn och ett omförsök räknas exakt en gång. Visa in- och uttoken,
cache, kostnad, okänt pris och täckning per team, modell, period och uppdrag.
Skilj drift från D10:s gemensamma bygg- och provtak på 50 USD. Markera vilka
CLI-anrop som saknas och skilj uppskattat värde från fakturerad kostnad.
Föreslå en trendgraf och en jämförelse mellan team. Ingen ny datainsamling.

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

Beskriv vem som uppdaterar registret och vilka belägg som krävs för varje
steg från idé via utredning, beslutsförslag, beslutad, under utveckling och
verifierad till i drift. Bevara även parkerade och avvisade idéer med skäl.
Lämna ett registerutkast till K och visa med verkliga exempel hur man hittar
alla idéer om agenternas självförbättring som ännu väntar på beslut.

**Dokumentationsgenomgång.**
Inventera konkurrerande nästa steg i MASTER_CONTEXT, ATT_GORA, agentkartan
och projektplanerna. Redovisa ändringsförslag med källa och rad. Behåll
historiska beslut, prov och arkiv om flödesmotorn. Skilj dem från aktuella
anvisningar. Föreslå en gemensam statusrad per större verksamhetsförlopp
med ansvarig, miljö, version, datum, belägg och nästa lucka. Samordna
redigering av delade dokument enligt AGENTS.md.

**K · Codex · GPT-6 Luna · high · efter J och godkänt val av statuskälla.**

**Idéregister – införande och automatisk kontroll.** Inför J:s överenskomna
register i `02_system/` och länka det från idélistan och ATT_GORA så att
både Claude Code och Codex hittar det. Stäm av att varje inventerad idé
går att följa till sin post, även efter sammanslagning av dubbletter.
Prova unika ID:n, giltiga statusar, kända beroenden och fungerande länkar.
Visa att kontrollen upptäcker ett dubbelt ID, en bruten källänk och saknat
beslutsbelägg för en beslutad idé. En ny idé utan beslut ska godtas.
Kontrollen ska bara rapportera avvikelser. Verifiera även J:s exempelfråga.

**Kontroll av verksamhetsstatus.**
Bygg en liten läsande kontroll för ett enda område, exempelvis teamens
ingångar. Jämför angivna profiler, roller och länkar i vald statuskälla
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
