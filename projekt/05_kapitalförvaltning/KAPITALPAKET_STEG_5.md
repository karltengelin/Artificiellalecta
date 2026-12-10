# Paket D steg 5 – Fråga bolaget och manuell morgonbevakning

## Beställning och uppföljning i Demo

Öppna **Fråga bolaget** med bolagsorkestratören aktiverad. Fråga exempelvis
vad Atlas Copco B:s rapport för tredje kvartalet 2026 ändrar i synen på
portföljens exponering och vad kapitalteamet bör bevaka. Kör först
orkestratörens segment och sedan kapitalteamets segment. Centralen visar
uppdragsstatus, källversion, kursdag, beräkningar och eventuellt utkast med
kvittens. Länken **Öppna kapitaluppdraget** leder till arbetsjournalen och den
mänskliga arbetsvägen i Kapitalförvaltning. Kapitalytan har också en direkt
beställningsväg.

Centralens beställning låser rapportfallets källversion, kunskapstid och
kursdag. Beställningsnyckeln binds till uppdragsversionen. Portföljledaren
kan anlita aktieanalytikern inom samma rotbudget. Specialistprofilen och
dess källor är avgränsade till det tilldelade kapitalmandatet. Kapitalets
ledare använder sitt vanliga verktygsurval. Centralen summerar kapitalets
segmentkostnad inklusive specialistens förbrukning en gång.

Originalpaketets rapportnoteringar får läsas av människor lokalt. Modellen får
enbart det steg 4:s källmandat medger. Vid väntan står beredningen kvar i
kapitalytan för övertagande. Vid ett oklart körutfall öppnar operatören
körspåret och stämmer av kapitaluppdraget före fortsatt arbete. När
källversionen ändras krävs en ny beställning och en ny granskning.

## Manuell engångskörning av morgonbevakningen

Kör från reporoten med projektets Pythonmiljö och peka på den lokala
Demo-databas vars kapitalarkiv ska ta emot resultatet. Första provet nedan
använder ett eget arkiv. Vid ett nytt prov behövs en tom provdatabas eller
en ny körningsnyckel för en ny källbild. Vid omförsök med samma källbild
återger samma nyckel det sparade kvittot.

```powershell
python scripts/simulation/run_capital_watch.py --demo-db tmp/bevakningsprov.db --operator karl --input data/examples/capital_watch_demo.json --snapshot first --run-id 50000000-0000-4000-8000-000000000001
```

Byt källbild och körningsnyckel i ordning till `outage`, `gap`, `catchup` och
`empty` för avvikelseproven. Läs resultatet i webben med en lokal Demo-kopia
på samma sökväg som `--demo-db`. Starta den med
`python scripts/web/start_ui.py --db demo --demo-fil tmp/bevakningsprov.db`
och öppna **Kapitalförvaltning → Morgonbevakning** med kontot som angavs
i körningen. För att prova vyn som kapitalförvaltare, ange det kontots
inloggningsnamn med skriptets `--operator` och logga in som kapitalförvaltare.
Båda rollerna kan läsa täckning per källa för sitt konto och öppna bolagsakten.
Operatören kan också markera bevakningspunkter som uppföljda och pausa eller
återuppta engångskörningarna. Centralen länkar till operatörens täckning när den finns.

Körningen sparar kontrollsumma för käll- och instrumentlistan, källbildernas
kontrollsummor, publicerings- och hämtningstid samt täckning per källa. Vid
avbrott i en källa står dess senast täckta datum kvar. Nästa källbild måste
täcka den första olästa dagen för att flytta datumet. Händelser, källtäckning
och kvitto sparas i samma lokala transaktion. Schemaläggning förutsätter en
verifierad löpande källa och ett separat beslut. Lakebase-införandet hör till
steg 7.

## Samtal med portföljförvaltningsagenten

I lokal Demo öppnar kapitalförvaltaren `/team/kapital/samtal` vid inloggning.
Öppna **Fråga portföljförvaltningsagenten om vyn** i rapportanalysen,
morgonbevakningen eller ordervyn för att ställa en fråga med vyns etikett.
Etiketten går att avmarkera innan frågan skickas. Även sidochattarna sparas
under **Senaste samtal** för det inloggade kontot.

Dialogen läser rapportfallets källtäckning enligt modellrättigheterna,
antal bevakningshändelser och deras täckningsstatus för kontot samt den
simulerade portföljens värde, kassa, risk och orderstatus. Egna analystexter,
orderanteckningar och originalrapporter för mänsklig läsning ligger i
respektive vy. Samtalet använder den ordinarie modellkonfigurationen och
kapitalteamets körbudget. Orderförslag och godkännanden hanteras i ordervyn.

## Utförda arbetsprov

| Designprov | Resultat |
| --- | --- |
| 12 och 23 · samma beräkning | Centralen och den direkta beställningen i kapitalytan visar samma beräkningsreferens, resultat- och kassaflödesförändring på 20 Mkr vardera, P/E 30,33 respektive 36,40, nettoavkastning 2,53 % och jämförelseavkastning 1,00 % på den låsta syntetiska versionen. Centralens länk öppnade det egna kapitaluppdraget. |
| 13 och 25 · väntan, avbrott och källversion | Skriptat okänt utfall gav avstämningsstatus och spärrade omkörning. Kapitalets övertagande syntes i centralen. Samma beställningsnyckel gav en sparad beställning. Byte av källversion före körning stoppade agentstart och en precisering med ny nyckel låste den nya versionen. |
| 14 · morgonbevakning | Fem manuella engångskörningar i ett isolerat lokalt arkiv gav en rapport från två källor, otillgänglig börskälla den 23 oktober, visad lucka den 24 oktober, en återhämtad händelse från det missade dygnet och full täckning utan nya händelser den 25 oktober. Webbprovet kontrollerade paus, återupptagning, varaktig uppföljning och återläsning av samma körningskvitto. |
| 24 · specialist och källrätt | Centralen nekade direkt specialistbeställning. Specialistens journal bar portföljledaren som förälder och bolagsuppdragets rot. Samlad budgetförbrukning stämde mot kapitalets körjournal. Originalkällornas rapportnoteringar stannade i den mänskliga arbetsytan. |

Arbetsbranchen utgår från publicerade steg 4 på `392bcab`. Vid byggstart
låg `main` på `770c955`. Även den senare kontrollen av `main` på `bed2274`
visade att steg 4 behöver integreras före steg 5. Modellproven använde skriptade
modeller. Källorna för morgonbevakningen är syntetiska.

Edge-provet kördes med 390 pixlars vybredd. Centralen, kapitaluppdraget och
bevakningen höll sig inom vybredden. Oinloggad åtkomst ledde till inloggning
och ett okänt kapitaluppdrag gav 404. Länken från centralen, övertagandet och
markeringen av uppföljning gick att aktivera med Tab och Enter.

## Testkörningar

Ändringsurvalet jämförde med `origin/codex/paket-d-steg-4`. Eftersom
testkatalogens ändringsregler uppdaterades valde verktyget hela den lokala
sviten, inklusive kapital, agentsystem, orkestrering, webb och körverktyg.

```powershell
python scripts/testing/run_tests.py --changed --base origin/codex/paket-d-steg-4 --run
```

Hela det lokala urvalet gav **2 139 godkända prov**, **148 bortvalda
Postgres-prov** och **0 fel eller överhoppade prov**. De sex nya
regressionsproven passerade också i det riktade kapitalurvalet.
Helprovet använde en temporärkatalog utanför repot för att provet av
Postgres-konfiguration skulle pröva sin egen isolerade miljö.

## Integration till main

Helprovet på Paket D steg 4 och 5 sammanslagna med `main` på `e5d25eb`
gav **2 141 godkända prov**, **148 bortvalda Postgres-prov** och **0 fel eller
överhoppade prov** med `scripts/testing/run_tests.py --changed --base origin/main --run`.

Under testningen tillkom två backupcommits på `main`. Den slutliga mergen
`3fce013` bygger på `daa9b2f`. Skillnaden mot det helprovade kodläget ligger i
backupkoden, backupskripten och deras tester. Körningen
`scripts/testing/run_tests.py --suite data --suite tooling --dependents --run`
på den slutliga mergen gav **360 godkända prov** och **55 bortvalda Postgres-prov**.
Ett riktat kapitalurval verifierade också de sex nya regressionsproven
på den slutliga mergen, med **6 godkända** och **157 bortvalda prov** i urvalet.
