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

## Designförslag för D3: kontrollerad åtkomst till andra teams resultat

Beslutsförslag för podd och mandat: [oppna_uppdrag_d3_beslutsforslag.md](oppna_uppdrag_d3_beslutsforslag.md).

Inriktning: ett team ska kunna få relevanta delar av andra teams verifierade resultat via referenser. Behörighet,
version, aktualitet och ursprung kontrolleras av betrodd kod. Ingen konversation skickas vidare.

1. **Referens.** `depends_on` får formen `{id, part}`. `part` är ett namn ur en fast lista per resultattyp:
   för ett öppet svar `summary`, `limitations`, `readings`, `sources`; för en tolkning
   `parameter_changes` och `effective_on`. Utkast, körjournal, modellens text och frågor ingår aldrig.
2. **Hämtning vid användning.** Ett nytt skrivskyddat gatewayverktyg, `read_team_result`, returnerar den
   begärda delen. Dispatchern kontrollerar vid varje anrop (inte bara vid beställning) att
   referensen står i uppdragets `depends_on`, att deluppdraget hör till samma uppdrag och operatör och
   aktuell beställningsversion, att resultatets kontrollsumma fortfarande stämmer med den sparade, att resultatet
   inte är inaktuellt enligt `stale_reasons`, att mottagarteamet får ta emot just den delen och att
   delen ryms i storleksgränsen (till exempel 1 500 tecken per referens och högst fyra referenser).
3. **Ursprung i svaret.** Utdraget bär producerande team, deluppdrag, körning, version, kontrollsumma och tidpunkt. Mottagarens
   evidens listar de utdrag som lästs, så att varje tal går att följa till det ursprungliga resultatet.
4. **Talkontroll utan ny regel.** Eftersom utdraget läses med ett verktyg är det en läsning i körningen och räknas som
   underlag med samma kontroller som andra läsningar. `verify()` behöver inget undantag, och en tolkning
   eller fri text kommer med bara om dess del står i listan i punkt 1.
5. **Mandat.** Verktyget är `read` utan personuppgifter och kräver en podd i `ecosystem.yaml` monterad på de två
   teamen. Det är en ändring av körpolicyn och därmed ett beslut för operatören före D3. Utan beslut kan förslaget
   inte aktiveras. Typade åtgärder får inte byggas på ett utdrag: de bygger kvar på sina egna hashbundna underlag.
6. **Aktualitet över tid.** Ett resultat som byggts på ett utdrag får `depends_on` med utdragets kontrollsumma, så att
   `stale_reasons` fångar att källan ändrats. Slutsvar som hänvisar till ett inaktuellt resultat nekas (D3).
7. **Prov.** Främmande uppdrag, annan operatör, gammal beställningsversion, ändrad kontrollsumma, ersatt resultat,
   ej listad del, för stort utdrag och team utan rätt ska nekas. Ett utdrag ska ge stöd åt ett tal i mottagarens svar
   men inte åt ett tal i en fråga eller i fri text.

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
