# Öppna uppdrag till teamen: kontrakt, talkontroll och omplanering (arbetskort D1–E2)

Byggt 2026-12-19 på `claude/bolagsorkestrator-generell-assistent-349c1e`, utgånget från main
`9e7afeb`. Underlag: [öppna bolagsuppdrag](oppna_bolagsuppdrag.md), arbetskort B och D.
D1–D3 byggde kontraktet isolerat. [E1](#e1-öppna-uppdrag-i-uppdragsflödet-bakom-en-avstängd-flagga) kopplade
in det bakom en avstängd spärr och [E2](#e2-omplanering-beroenden-och-återupptagning) lade till ersättning, aktualitet
och återupptagning. **Funktionen är inte aktiverad.** Inga mandat, tabeller eller lagringsscheman har ändrats,
ingen körning mot Lakebase har gjorts och inget betalt modellanrop har skett.

## Vad som byggts

| Del | Fil | Innehåll |
|---|---|---|
| Beställning | [`company_open_tasks.py`](../src/agents/company_open_tasks.py) | `OpenBrief`: mål, källhandtag, avgränsningar, önskat resultat, `replaces`, `depends_on`. Inga fält för mandat, verktyg, schema eller effekter. |
| Mottagare | samma | `OPEN_INTAKE`: aktuarie och compliance, med en rad om vad teamet tar emot. Verktyg och behörighet räknas fram ur profilen. |
| Svar | [`results.py`](../src/agents/results.py) | `TeamAnswer`: `answered`, `declined`, `needs_information`, `needs_human`, med `suggest_teams`. |
| Prövning | `company_open_tasks.open_inputs` | Prövar beställningen mot åtkomst, uppdragstillhörighet och underlag. Ger `(inputs, förmåga, schema)` i samma form som övriga grenar i `Coordination.order`. |
| Körning | `company_open_tasks.open_request` | Bygger körningsbeställningen. Mandat, verktyg, effekter och tak sätts av betrodd kod. |
| Inaktuella resultat | `company_open_tasks.stale_reasons` | Läser vilka resultat som blivit inaktuella. Ändrar inget. Utvidgad i [E2](#e2-omplanering-beroenden-och-återupptagning). |
| Talkontroll | `results.verify` | Se nedan. |
| Prov | [`test_company_open_tasks.py`](../tests/test_company_open_tasks.py) | 42 prov i gruppen `orchestration`. |

En ny fråga till aktuarie eller compliance kräver ingen ny uppdragstyp: förmågan är alltid `answer_open_task`
och schemat alltid `TeamAnswer`. Typade åtgärder (tolkning, premieeffekt, granskning, aktivering, utvecklingsärende)
har kvar sina egna kontrakt. Ett öppet svar kan aldrig bli underlag för dem eftersom `interpretation_for` kräver
tolkningsförmågan.

## Behörighet utan ett andra register

`OPEN_INTAKE` anger bara vilka team som tar emot öppna uppdrag. Verktygen är de som teamledarens profil
redan öppnar efter körpolicyn ([ecosystem.yaml](../src/agents/ecosystem.yaml)), tjänstelagrets åtkomstregister och
uppdragets skärpningar, och som dessutom är `read` eller `compute`, utan personuppgifter, utan mandatkrav, utan
delegering och utan godkännandekrav (`open_skills`). Därmed räknas bort bland annat `write_draft`,
`create_documentation`, arbetsbänken, `estimate_parameter_change_impact` (kräver parametermandat) och alla verktyg
med personuppgifter. Provet `test_intaget_har_bara_aktuarie_och_compliance...` kompilerar den faktiska profilen
och visar att inget mandat, scope eller delegeringsmål följer med. Ändras en pod eller ett nej i körpolicyn
ändras de öppna uppdragens verktyg automatiskt, och ett nej vinner som förut.

## Referenser

En referens är ett källhandtag och prövas, utöver formatet, i tre steg:

1. **Verklig åtkomst och underlag.** Handtaget ska finnas i regelregistret och gå att läsa genom gatewayen. Källans
   kontrollsumma och version sparas i uppdraget.
2. **Mottagarens egen läsrätt.** Teamet ska själv ha `read_regulatory_document` i sin profil. Annars nekas
   beställningen.
3. **Uppdragstillhörighet.** `replaces` och `depends_on` pekar på deluppdrag-id i operatörens eget, aktuella
   uppdrag. Ett id som skickas som källhandtag hittas inte i registret och nekas.

Texterna prövas dessutom mot personnummer och exekverbart innehåll. Innehåll från referenserna är underlag, aldrig
instruktion.

## Beroenden och inaktuella resultat

`replaces` (ett deluppdrag ersätter ett tidigare öppet svar från samma team) och `depends_on` (resultat som
beställningen bygger på, bundna med resultatets kontrollsumma) sparas i uppdragsposten. Ett beslut eller en
granskning som bygger på ett deluppdrag förhindrar att det ersätts.

`stale_reasons(state, regulatory=None)` pekar ut inaktuella resultat: ersatta, sådana vars källa ändrats (om
registret ges), sådana vars beroende ändrats, saknas eller är inaktuellt, även i kedjor.

Hur ersättning och aktualitet används i uppdragsflödet står i
[E2](#e2-omplanering-beroenden-och-återupptagning).

## Luckan i talkontrollen

**Fynd (arbetskort B).** I `verify()` kontrollerades talen i ett orkestratorsvar bara om svaret hänvisade till
inga deluppdrag eller bara till öppna aktuariefrågor, och bara när statusen var `answered`. Ett svar som byggde på
en tolkning från Compliance, eller på svar från flera team, kontrollerades inte alls. Ett påhittat tal kunde därför
stå kvar. En ny förmåga hade hamnat utanför kontrollen på samma sätt.

**Åtgärd.** Varje tal i orkestratorns svar ska nu stå i en läsning, ett läst källutdrag eller texten i ett läst
delsvar, oavsett status och oavsett hur många team som bidragit. Alla textfält och tal i delsvaret räknas, även i
tolkningar (`_answer_texts`). Premie- och kapitalanalyser behåller sitt strängare undantag: de beskrivs i ord med
hänvisning till den sparade beräkningen. Ett öppet teamsvar kontrolleras mot allt teamet läste eller räknade fram
och mot de källtexter det läste, och dokumenttext räknas bara som exakta tal.

**Verifiering.**

- Tre negativa prov (påhittat tal i svar från aktuarie och compliance, i svar som bara bygger på en tolkning, och i
  ett svar med status `needs_information`) **fallerar mot koden före åtgärden och går igenom efter den**.
- Kontrollprovet med tal ur båda teamens svar godtas före och efter.
- Negativa prov för `TeamAnswer`: påhittat tal, svar utan läst underlag, avstående utan skäl, fråga utan fråga,
  okänt eller eget team som rekommendation.
- Skrivförsök med `write_draft` i ett öppet uppdrag blir inget godkänt resultat, och ett öppet svar kan inte vara
  `basis` för granskning eller aktivering.
- Hela gruppen `orchestration` (14 befintliga prov) går igenom oförändrad.

**Risk.** Kontrollen är strängare än förut för tolkningar. En riktig modell kan behöva ett rättningsvarv oftare när
den omformulerar tal i en tolkning (till exempel 5 procent för 0,05). Det mäts i det senare modellprovet, inte här.

## D2: resultatkontrollen slutförd

Genomfört på samma gren i en separat commit. Granskningen efter D1 visade fyra svagheter, alla åtgärdade
med negativa prov:

1. **Obekräftad text räknades som stöd.** `_answer_texts` läste alla textfält i ett delsvar, även frågor,
   osäkerheter och en tolkningens fria text. Nu räknas bara det som redan kontrollerats: `summary` och
   `limitations` i team- och aktuariesvar (talen i dem prövas mot teamets läsningar) och en tolkningens
   strukturerade fält (`key`, `current_value`, `new_value`, `valid_from`, `rule_id`, `effective_on`). Ett tal som
   bara står i en fråga, en motivering, kundpåverkan eller osäkerhet kan inte användas av orkestratorn.
   Ett obekräftat tal i ett avstående, en osäkerhet eller en komplettering nekas redan i teamsvaret.
2. **Delsträngsmatchning.** Matchningen var en textsökning: 169 000 godtogs som del av 1 169 000, och 0,05 matchade
   inte 0.05. Nu jämförs hela tal med samma värde. Decimalkomma och decimalpunkt är samma tecken och mellanrum i
   grupperade tal ignoreras, men 45 matchar inte 0,045, 169 000 inte 1 169 000 och 5 inte 0,05.
3. **Undantag som släppte igenom belopp.** Strukturella tal (1, 9, 10, 11, 12), de fasta talen per svarstyp och
   siffror som ingår i ett datum godtogs var de än stod, så "12 kr" eller "100 försäkrade" kunde passera. Ett
   tal som följs av ett mått (kr, procent, miljoner, antal försäkrade, arbetsgivare, ärenden, personer och liknande) kan nu
   bara stödjas av ett värde ur en läsning.
4. **Strängare regler bevarade.** Svar som hänvisar till en premieeffekt eller kapitalanalys får fortfarande
   inte innehålla något tal, inte ens ett som står i tolkningen. Provet visar det, och måttregeln gäller även där.

**Ingen omvandling.** Procent och decimaler räknas inte om utan verifierad enhet: "5 procent" godtas inte
för 0,05 och tvärtom. Orkestratorn får återge talet som det står.

Rapporter från flera team har ett eget prov: talen i en rapport kontrolleras mot båda teamens svar, och ett
påhittat tal i rapporten nekas.

**Äldre kod.** Den gamla matchningen godtog 169 000 som del av 1 169 000, 12 kr utan stöd och nekade 0,05 mot 0.05
(kontrollerat mot koden före D2).

## Kvarstående begränsning

Ett tal kan finnas i ett underlag men användas för fel **mått, period eller enhet**. Kontrollen jämför värden och
datum, inte vad talet betyder. Exempel: antalet försäkrade i oktober återges som antalet i november, eller ett
belopp i kronor som tusen kronor. Måttregeln ovan fångar bara att ett belopp eller antal inte får stå utan ett
verkligt värde.

**Förslag, ej byggt: strukturerade faktauppgifter.** Låt en läsning, och senare ett teams verifierade svar, bära
uppgifter av formen `{mått, värde, enhet, period, källa}`, till exempel
`{"insured_count", 1234, "antal", "2026-10", "get_company_metrics#<kontrollsumma>"}`. Ett svar får då ange vilka
uppgifter det bygger på (`facts: [id]`), och trusted code kontrollerar att talet i texten är värdet i uppgiften,
att perioden i texten är uppgiftens och att enheten stämmer. Ett värde utan verifierad enhet kan då inte omräknas.
Börja avgränsat med läsningarna som redan har fasta fält (`get_company_metrics`, `get_premium_flows`) och bygg
ingen allmän faktamodell förrän den prövats där.

## D3: kontrollerad åtkomst till andra teams resultat (B-066)

För integrationsläge se [programstatus](programstatus.md#arbetskort). Beslut och motivering:
[B-066](../BESLUTSLOGG.md) och [beslutsförslaget](oppna_uppdrag_d3_beslutsforslag.md). Koden:
[`team_result_contract.py`](../src/agents/team_result_contract.py) (gränser och kontrakt),
[`team_results.py`](../src/agents/team_results.py) (betrodd kontroll vid varje läsning),
podden `team_results` i [`ecosystem.yaml`](../src/agents/ecosystem.yaml) och talkontrollen i
[`results.py`](../src/agents/results.py). Proven: `tests/test_team_results.py`.

**Fem slags innehåll hålls isär.** Det ersätter den tidigare listan `summary`, `limitations`, `readings`, `sources`, som
blandade fakta och text, och förtydligar vad beslutsförslaget menar med att modelltext inte ingår: agentens text kan
läsas, men den är aldrig verifierat faktum.

| Del (`part`) | Art (`kind`) | Vad det är | Styrker tal i mottagarens svar? |
|---|---|---|---|
| `facts` | `verified_facts` | Läsningar och beräkningar som producentens körning gjorde, med kontrollsumma | **Ja**, och bara i ett teamsvar |
| `sources` | `source_references` | Handtag, slag, titel, version och kontrollsumma. Ingen text | Nej. Mottagaren läser källan själv |
| `analysis` | `agent_analysis` | Producentens slutsats (`summary`) | Nej |
| `limitations` | `agent_limitations` | Producentens begränsningar | Nej |
| `questions` | `agent_questions` | Producentens frågor | Nej |

Ett agentsvar blir därför aldrig ett verifierat faktum genom att föras över: ett tal i `analysis` är hos producenten
kontrollerat mot producentens läsningar, men hos mottagaren är det text. Vill mottagaren använda talet läser den
`facts`. Mottagarens egna `evidence.facts` innehåller inte vidareförda läsningar (märkta `relayed`), så fakta förs
inte vidare i led.

**Talkontrollen.** Verktygssvaret i sin helhet räknas aldrig som läsning. Bara innehållet i `facts` läggs till som
läsningar, med en strängare tolkning än för teamets egna: tekniska nycklar (`sha256`, `version`, `run`, `id`, `handle`
m.fl.) räknas inte, och siffror plockas inte ur fri text. Ursprung (team, deluppdrag, körning, kontrollsumma), versioner
och kontrollsummor ger därmed aldrig stöd för ett verksamhetspåstående. Prov: positivt (facts styrker talet),
negativt (analysis, limitations, questions, ursprung, version, kontrollsumma och identifierare i fakta styrker inget).

**Kontroll vid varje läsning** (betrodd kod, `TeamResults.read`): anropet kommer från det läsande deluppdragets pågående
körning och rätt team; uppdraget finns för operatören i den här miljön och det här datasetet; `ref` är ett uttryckligt,
direkt beroende; beroendet är ett färdigt, besvarat, öppet teamsvar i aktuell beställningsversion med oförändrad
kontrollsumma; det är inte ersatt eller inaktuellt (även indirekt, och inte genom ändrad källa); kedjan är högst
tre led; inga personnummer; utdraget ryms i gränsen. Ett för stort utdrag nekas med besked och kortas aldrig; `index`
läser en enskild läsning ur `facts`.

**Tillåtna delar per beroende (`allowed_parts`).** Ett direkt beroende kan begränsas till vissa delar:

```yaml
depends_on:
  - id: <deluppdragets id>
    allowed_parts: [facts, sources]
```

Tekniskt är det `DependencyRef` i `team_result_contract.py`; `OpenBrief.depends_on` tar även ett enkelt id, som då får
minsta mängden `DEFAULT_PARTS` (`facts`, `sources`). Beställaren anger delarna, `open_inputs` sparar dem i uppdragsposten
tillsammans med resultatets kontrollsumma, och `TeamResults` läser listan därifrån vid varje läsning: en del utanför
listan nekas som säkerhetsbrott med besked om vilka delar som är tillåtna. Verktygets indata (`ReadTeamResultInput`) har
inget fält för delar och nekar okända fält, och innehåll i ett teamsvar läses aldrig som behörighet, så en modell kan
inte utöka listan. Samma verktyg `read_team_result` används. En tillåten del som inte är `facts` ger fortfarande inget
stöd åt verksamhetstal. Mottagarens bakgrund visar vilka delar som får läsas.

**Personuppgifter.** Skyddet bygger på tre lager. (1) Vad uppdragen kan läsa: bara verktyg utan `pii`, ingen arbetslista eller
ärendedata, och tjänstelagrets aggregat (`open_skills` räknar fram verktygen ur profilen). (2) Innehållskontroll i
`agents/personal_data.py`, vid beställning och vid varje läsning: personnummer och samordningsnummer, e-post, svenska
telefonnummer, IBAN, ärendenummer (`CASE-…`) och fält vars namn anger en person (personnummer, för- och efternamn, telefon,
adress, kontonummer, person-, försäkrad-, kund- eller medlems-id, födelsedatum). Hela resultatet prövas, inte bara den
begärda delen: ett resultat med personuppgifter delas inte alls. (3) Delningen är skrivskyddad och skriver aldrig tillbaka.
**Kvarstående begränsning:** ett namn, en adress eller en uppgift i löpande text utan känt mönster eller fältnamn kan inte
hittas av mönster. Det som egentligen hindrar det är att öppna uppdrag saknar personkällor (lager 1); lager 2 är ett skydd mot
slarv och ersätter inte det. En framtida läsning som returnerar personnära text måste därför markeras `pii` i registret.

**Gränser.** `LIMITS` i `team_result_contract.py` är enda platsen: 1 500 tecken, fyra referenser, tre led (B-066).
`OpenBrief`, beställningskontrollen och läsningen använder samma värden. En ändring är en granskad kodändring med nytt
beslut och ändrat prov, inte en körningsinställning.

**Underlag, aldrig instruktion.** Utdraget lämnas som data i verktygssvaret med noten att det inte är instruktioner.
Verktyg, mandat, åtkomst och tillåtna referenser räknas ut ur körpolicyn före körningen och ändras aldrig av innehållet.
Verktyget visas bara i uppdrag med uttryckliga beroenden (`open_request`).

**Ersatta och inaktuella resultat.** `stale_reasons` följer redan kedjan (indirekta beroenden, ersatta resultat,
ändrade källor). Läsning av ett inaktuellt resultat nekas med koden `stale` och skälet. Det finns ingen undantagsväg:
resultatet måste omprövas och verifieras på nytt (ett nytt uppdrag som `replaces` det gamla) före fortsatt användning.

**Begränsningar kvar.** Bara öppna teamsvar (`answer_open_task`) kan läsas; tolkningar och aktuariefrågor ingår inte.
D3 innehåller ingen koppling till `CompanyMissions`. E1 binder `TeamResults` per deluppdrag bakom en
avstängd spärr. Webb och lagring provas tillsammans först i E3 efter C3, E2 och AP1:s rollprov.
Kapitalförvaltningen ansluts genom ett separat beslut. Att ett tal står i underlaget men används för fel mått, period
eller enhet fångas fortfarande inte (se strukturerade fakta ovan).

## E1: öppna uppdrag i uppdragsflödet, bakom en avstängd flagga

Funktionen är **avstängd som standard**. Följ integration och aktivering i [programstatus](programstatus.md#arbetskort).

**Vad som kopplats.**
- `coordinate_company_work` har action `order_open` (fälten `references`, `constraints`, `expected_output`, `depends_on`).
  `Coordination.order` anropar `order_open` → `open_inputs`: samma kontroller som i D1 (profilen avgör verktygen, källor
  måste finnas, inga personuppgifter, beroenden och delar enligt B-066). Inga uppdragsspecifika förgreningar: orkestratorn
  formulerar uppdraget, och teamet väljer själv verktyg inom sin körprofil (`open_request`).
- `CompanyMissions._run` kör ett sparat `answer_open_task` med `open_request` och binder `TeamResults` till just det
  deluppdragets körning. `read_team_result` syns bara när uppdraget har uttryckliga beroenden (D3). Resultatet verifieras
  som `TeamAnswer`; orkestratorns slutsvar prövas av D2:s talkontroll.

**Avstängd.** `CompanyMissions(open_tasks=False)` är standard. Värdet sätts bara av den som bygger objektet i kod; det
finns ingen inställning, miljövariabel, webbparameter eller uppdragsfält som läses. Avstängt: `order_open` nekas som
säkerhetsbrott före all lagring, katalogen nämner inte funktionen, och ett öppet uppdrag som ändå finns i lagringen körs inte
(`_run` nekar). Slås funktionen på ingår den i policyns kontrollsumma, så uppdrag som startats under en annan inställning
kräver avstämning.

**Nekas (ännu inte säkert).** Beroenden på typade eller ofärdiga uppdrag, `replaces` på annat än öppna uppdrag,
andra team än aktuarie och compliance, `source`/`basis` i öppna beställningar, och de öppna fälten i en vanlig `order`.

**Delade kontrakt med C3 (webb, identitet, anslutningar).** Ändringarna rör inte webbidentitet, databasroller eller
anslutningar. Gemensamma ytor att samordna:
1. `CompanyMissions.__init__` får parametern `open_tasks`. C3:s injicerbara byggfunktion (`build_company_missions` i
   `web/database.py`) bör inte passera den vidare; den ska förbli `False` tills aktivering beslutats.
2. `TeamResults` använder `MissionStore.get(ident, actor)`, `.environment` och `.dataset`. En Postgres-lagring i C3 måste
   behålla dem med samma ägar-, miljö- och datasetfilter.
3. `team_services` i `CompanyMissions.__init__` (teamets tjänstelager och `agent_<team>`-roll) används oförändrat av `_run`.
4. Två etiketter för `answer_open_task` lades i `web/routes/company_dialogue.py` och `web/templates/company_mission.html`.
   Det är de enda webbfilerna som rörts.

**Arkitekturfynd.**
- Verktygsschemat för `coordinate_company_work` var i E1 ett enda statiskt schema, så `order_open` och de öppna fälten syntes
  även med spärren av. Numera [byggs det efter konfigurationen](#verktygsschemat-efter-konfigurationen). Med spärren på är
  schemat stort, vilket kan närma sig leverantörens gräns för strikta verktygsscheman (*compiled grammar is too large*, känt
  från aktuarien 2026-11-02). Det prövas först i ett betalt modellprov, som inte ingår här.
- Ett säkerhetsnekande i `read_team_result` (del utanför `allowed_parts`) blockerar hela körningen och uppdraget går till
  `needs_human`, som för andra säkerhetsnekanden. Det är avsiktligt strängt.
- `answer_actuarial_question` och öppna uppdrag till aktuarie överlappar. Se
  [förslagen efter E2](#förslag-efter-e2).

## E2: omplanering, beroenden och återupptagning

Orkestratorn väljer hur planen ändras. Betrodd kod avgör vad som fortfarande gäller och vad som är tillåtet.
Ingen regel i koden säger att ett visst team ska följa efter ett annat, och ingenting beställs automatiskt.
Allt sparas i uppdragets versionshanterade JSON; inget databasschema har ändrats. Proven finns i
[`test_company_replanning.py`](../tests/test_company_replanning.py).

**När något är inaktuellt** (`company_open_tasks.stale_reasons`, räknas fram vid varje läsning och sparas inte):

- det har ersatts,
- en källa det bygger på har ändrats eller tagits bort, även en källa som teamet läste utan att citera,
- det sparade resultatet stämmer inte med sin kontrollsumma,
- ett underlag (`depends_on`, eller tolkningen under en premieeffekt) har ändrats, saknas eller är inaktuellt,
  i hela kedjan,
- kedjan är cirkulär eller för lång,
- en kapitalrapport har fått en ny källversion.

Kontrollen gäller även de typade uppdragen. Indirekta underlag påverkar aktualiteten men ger ingen läsrätt.

**Var betrodd kod kontrollerar:**

| Tillfälle | Vad som händer |
|---|---|
| Status | Varje deluppdrag visar `stale` med skäl, `replaces`, `superseded_by` och `depends_on`. Innehållet i ett inaktuellt resultat lämnas inte ut; beställningen visas så att orkestratorn kan planera om. |
| Beställning | Ett beroende på ett inaktuellt resultat nekas. |
| Före körning | Ett köat öppet uppdrag med inaktuellt underlag går till `needs_information` utan modellanrop. |
| Läsning | `read_team_result` nekar med koden `stale`. |
| Slutsvar | Ett svar som hänvisar till ett inaktuellt eller ersatt deluppdrag nekas. Ett `answered` måste redovisa allt utfört arbete som fortfarande gäller. |
| När svaret sparas | Samma kontroll görs i sparningens transaktion. Har underlaget ändrats går uppdraget till `needs_human`. Inaktuellt arbete som inte använts noteras i `evidence.excluded`. |

Slutsvarets text får vara kort. Vad svaret bygger på bärs av `assignment_refs` och beläggen (deluppdrag, team, körning,
kontrollsummor, källor, beroenden och `excluded`), inte av att texten återger det.

**Ersättning.** `order_open` tar `replaces`. Det ersatta deluppdraget får statusen `superseded` och behåller
resultat, källor och körning som historik. Ersättningen nekas om det ersatta tillhör ett annat team eller en
annan beställningsversion, körs eller har avbrutits, redan är ersatt, bär ett beslut eller en granskning, eller
om den nya beställningen bygger på det ersatta. Ett köat ersatt uppdrag körs inte. Samma nyckel med samma
innehåll ger det befintliga deluppdraget. Nya beställningar nekas som förut under granskning och extern åtgärd.
En komplettering är en ny beställning med `depends_on` på det tidigare svaret; då gäller båda.

**Omplanering.** Orkestratorn kan beställa en ny analys, ersätta, komplettera, ta in ett annat team, fråga
operatören, återanvända det som fortfarande gäller eller låta bli att göra om inaktuellt arbete och säga det
(`excluded`). Status bär beställningen, skälet och id:n, så att ett nytt segment inte behöver hela samtalet.

**Återupptagning.** Ett sparat uppdrag behåller resultat och körningar; färdigt arbete körs inte igen och
läsgränserna (`allowed_parts`) läses ur uppdraget vid varje anrop. Med öppna uppdrag på ingår även
`TeamAnswer`, `CoordinationAnswer`, läsverktygets indata, `CoordinationInput`, verktygsbeskrivningarna, intaget,
de fasta villkoren och gränserna i policyns kontrollsumma. Instruktioner, körpolicy och åtkomstregister ingick
redan. Ändras något av det kräver uppdraget manuell avstämning. Med spärren av är kontrollsumman oförändrad.
En avbruten agentkörning körs inte om utan kräver övertagande.

**Ändrat beteende i det typade flödet.** Ett `answered` som utelämnar utfört, gällande arbete nekas nu även när
öppna uppdrag är av. Två befintliga prov har fått redovisa alla deluppdrag.

**Begränsningar.**

- `replaces` gäller bara öppna uppdrag. En typad tolkning kan inte ersättas; en ny tolkning under en ny nyckel
  lämnar den gamla gällande och båda måste redovisas.
- Resultat från en tidigare beställningsversion (efter en uppföljning) kan inte återanvändas.
- Ändrade databasvärden gör inte en tidigare läsning inaktuell. Bara källor, sparade resultat och beroenden följs.
- Ett öppet uppdrag kan inte köra `estimate_parameter_change_impact` (parametermandat). En premieeffekt kräver
  fortfarande den typade tolkningen.
- Ersatta deluppdrag räknas mot taket på åtta per uppdrag.
- Ett redan lämnat svar märks inte som inaktuellt på samtalssidan om en källa ändras efteråt.

### Verktygsschemat efter konfigurationen

Modellen ser bara de val som spärren tillåter.

- `TypedCoordinationInput` i [`company_tools.py`](../src/agents/company_tools.py) är det modellen ser som standard.
  `CoordinationInput` ärver det och lägger till `order_open` och de öppna fälten. Nya öppna val läggs i den senare.
- Varje anrop prövas fortfarande mot hela kontraktet. `order_open` med spärren av nekas därför av
  `Coordination.invoke` som säkerhetsbrott, och öppna fält i en vanlig `order` nekas som förut.
- `CompanyMissions` väljer det fulla schemat (`SkillRegistry.with_full_contract`) bara med `open_tasks=True`. Andra vägar
  som bygger registret får det snäva. Med spärren på är schemat oförändrat.
- Indataschemat är 1 047 tecken som JSON med spärren av och 2 851 med den på. Hela verktygsschemat som skickas är 1 155
  respektive 2 876 tecken; [provet](../tests/test_company_open_integration.py) sätter taken 1 200 och 2 900.
- **Policyns kontrollsumma är oförändrad i båda lägena.** Med spärren av ingår verktygsschemat inte, så sparade uppdrag
  återupptas utan avstämning och får det snävare schemat i nästa körning. Det som försvinner hade ändå nekats. Med spärren
  på ingår hela kontraktet som förut.
- Undantag: det isolerade provet med Claude Managed Agents sparar ett fingeravtryck av verktygsschemat. En provkatalog som
  skapats före ändringen kan inte återupptas; starta en ny.

### Förslag efter E2

Inget av detta är byggt. Varje punkt behöver ett eget uppdrag.

1. **Håll verktygsschemat litet.** Nya val bör ligga i katalogsvaret eller statusen. Leverantörens gräns kan bara prövas
   i ett betalt modellprov (AP4).
2. **Låt `answer_actuarial_question` gå upp i öppna uppdrag** när de aktiveras, efter ett eget beslut.
3. **Kostnad.** Mät antal körningar och tokens per omplanering i C5 innan mer optimeras.
4. **Före aktivering.** Visa aktualitet på samtalssidan (E3), prova lagringen och `TeamResults` i Postgres med
   roller (E3) och bygg `CompanyMissions` utan `open_tasks` tills aktivering beslutats.

## Historisk avgränsning för D1–D2

- `results.py`: `TeamAnswer`, konstanter och den skärpta talkontrollen (D1 och D2).
- `profile.py`: fältet `team_ids` på den effektiva profilen, så att rekommenderade team kan kontrolleras mot
  körpolicyn. Ingen behörighetslogik berörs.
- `tests/suites.toml`: provet registrerat i `orchestration`.

Orörda, enligt avgränsningen: `company_store.py`, databasen, `company_missions.py`, `company_coordination.py`,
`company_tools.py`, teamkatalogen, `ecosystem.yaml`, orkestratorns instruktion och alla verksamhetsmandat.

## Integration efter D3

Följ [arbetskorten E1–E4](oppna_bolagsuppdrag.md#integration) för ordning och prov.
Samordna `CoordinationInput`, `CoordinationAnswer`, orkestratorns instruktion och katalogens stöd per team.
Betrodd kod härleder `unserved`. Öppet intag för kapital kräver ett separat beslut.
Verkligt modellprov med nya exempel hör till C5 inom beslutad budget.
