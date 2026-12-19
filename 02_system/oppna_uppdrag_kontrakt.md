# Öppna uppdrag till teamen: kontrakt och talkontroll (arbetskort D1)

Byggt 2026-12-19 på `claude/bolagsorkestrator-generell-assistent-349c1e`, utgånget från main
`9e7afeb`. Underlag: [öppna bolagsuppdrag](oppna_bolagsuppdrag.md), arbetskort B och D.
**Kontraktet är isolerat och inte aktiverat.** Orkestratorn kan ännu inte beställa ett öppet uppdrag:
`coordinate_company_work`, `CompanyMissions`, teamkatalogen och orkestratorns instruktion är
oförändrade. Inga mandat, tabeller eller lagringskod har ändrats, ingen körning mot Lakebase har gjorts och
inget betalt modellanrop har skett.

## Vad som byggts

| Del | Fil | Innehåll |
|---|---|---|
| Beställning | [`company_open_tasks.py`](../src/agents/company_open_tasks.py) | `OpenBrief`: mål, källhandtag, avgränsningar, önskat resultat, `replaces`, `depends_on`. Inga fält för mandat, verktyg, schema eller effekter. |
| Mottagare | samma | `OPEN_INTAKE`: aktuarie och compliance, med en rad om vad teamet tar emot. Verktyg och behörighet räknas fram ur profilen. |
| Svar | [`results.py`](../src/agents/results.py) | `TeamAnswer`: `answered`, `declined`, `needs_information`, `needs_human`, med `suggest_teams`. |
| Prövning | `company_open_tasks.open_inputs` | Prövar beställningen mot åtkomst, uppdragstillhörighet och underlag. Ger `(inputs, förmåga, schema)` i samma form som övriga grenar i `Coordination.order`. |
| Körning | `company_open_tasks.open_request` | Bygger körningsbeställningen. Mandat, verktyg, effekter och tak sätts av betrodd kod. |
| Inaktuella resultat | `company_open_tasks.stale_reasons` | Läser vilka resultat som blivit inaktuella. Ändrar inget. |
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

**Förslag för D3.** Inget av detta är gjort:

1. `order` sparar posten som `answer_open_task` och markerar vid `replaces` det gamla deluppdraget som
   `superseded` (statusen finns redan i `follow_up`). Ett köat ersatt uppdrag avbryts. Det är fortfarande
   modellen och operatören som väljer att ersätta; ingenting beställs automatiskt.
2. `Coordination.status` lägger `stale` med skäl på varje deluppdrag via `stale_reasons`, inklusive källkontrollen mot
   registret.
3. `verify()` avvisar ett orkestratorsvar som hänvisar till ett inaktuellt deluppdrag, och ett `answered`
   som utelämnar ett aktuellt, utfört öppet deluppdrag utan att det är ersatt.
4. Samtalssidan visar inaktuella resultat med skäl, så att ett tidigare svar inte står kvar som färdigt.
5. Ändras ett typat resultat som något öppet svar bygger på (ny kontrollsumma) blir svaret inaktuellt. Det täcks
   redan av `depends_on`-kontrollen.
6. Hur innehåll i ett beroende når nästa team beskrivs i designförslaget för D3 nedan.
7. Alla fält bor i uppdragsdokumentets JSON. Ingen schemaändring och ingen påverkan på Codex Postgres-arbete (C1).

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

Byggt på grenen `claude/d3-team-results`, ännu inte mergat och inte aktiverat. Beslut och motivering:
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
Verktyget är inte kopplat till `CompanyMissions`: `TeamResults` binds per deluppdrag först vid aktivering i E.
Kapitalförvaltningen ansluts genom ett separat beslut. Att ett tal står i underlaget men används för fel mått, period
eller enhet fångas fortfarande inte (se strukturerade fakta ovan).

## E1: öppna uppdrag i uppdragsflödet, bakom en avstängd flagga

Byggt på grenen `claude/e1-oppna-uppdrag`, ännu inte mergat. Funktionen är **avstängd som standard** och aktiveras inte i drift.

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

**Nekas i E1 (ännu inte säkert).** `replaces` (finns inte i verktygskontraktet), beroenden på typade eller ofärdiga uppdrag,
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
- Verktygsschemat för `coordinate_company_work` är ett enda statiskt schema, så `order_open` och de öppna fälten syns för
  modellen även när funktionen är avstängd (nekas först vid anrop; katalogen anger att den inte är på). Schemat blev större,
  vilket kan närma sig leverantörens gräns för strikta verktygsscheman (*compiled grammar is too large*, känt från aktuarien
  2026-11-02). Det prövas först i ett betalt modellprov, som inte ingår här.
- Ett säkerhetsnekande i `read_team_result` (del utanför `allowed_parts`) blockerar hela körningen och uppdraget går till
  `needs_human`, som för andra säkerhetsnekanden. Det är avsiktligt strängt.
- `answer_actuarial_question` och öppna uppdrag till aktuarie överlappar. Förslag: samla dem i E2/E3 när öppna uppdrag är
  aktiva.
- Aktualitet kontrolleras vid läsning (D3) men ännu inte när orkestratorn bygger sitt slutsvar eller visar status.

**Förslag till E2.** (1) `replaces` i verktygskontraktet med markering av det ersatta uppdraget, historik som visas och
spärr för beslutsbundna underlag (`_check_replaced` finns). (2) Aktualitet i `status`-vyn och i orkestratorns talkontroll: ett
slutsvar som hänvisar till ett inaktuellt eller ersatt resultat nekas. (3) Kontroll av beroenden före körning och efter
omstart: ett uppdrag vars beroenden blivit inaktuella går till `needs_information` i stället för att köras. (4) Versionsbindning
av källor och policy vid återupptagning. (5) Negativa prov för cykler, främmande uppdrag och samtidiga ändringar. (6)
Beslut om att låta `answer_actuarial_question` gå upp i öppna uppdrag. Ett litet betalt prov av verktygsschemats storlek
behöver ett eget beslut och hör till AP4.

## Ändrat utanför de nya filerna

- `results.py`: `TeamAnswer`, konstanter och den skärpta talkontrollen (D1 och D2).
- `profile.py`: fältet `team_ids` på den effektiva profilen, så att rekommenderade team kan kontrolleras mot
  körpolicyn. Ingen behörighetslogik berörs.
- `tests/suites.toml`: provet registrerat i `orchestration`.

Orörda, enligt avgränsningen: `company_store.py`, databasen, `company_missions.py`, `company_coordination.py`,
`company_tools.py`, teamkatalogen, `ecosystem.yaml`, orkestratorns instruktion och alla verksamhetsmandat.

## Nästa byggsteg (D3, därefter aktivering i E)

Ansluter kontraktet och kräver därför ett eget OK: en gren i `Coordination.order` och en i `_run` (den senare
rör `company_missions.py`, som Codex C1 kan röra), `CoordinationInput` med de nya fälten, katalogens läge per
team med `unserved` härlett av betrodd kod, `CoordinationAnswer` med motsvarande evidens, orkestratorns instruktion,
hanteringen ovan av inaktuella resultat (D3) och därefter ett modellprov med riktig modell på nya exempel. Kapital
saknar öppet intag tills Codex delprojekt 5 tillhandahåller ett.
