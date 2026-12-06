# Paket D steg 6 – första avstämda beståndsmånaden

## Avstämning för november 2026

Den godkända provperioden kördes i en isolerad SQLite-demo med fyra syntetiska
försäkringar. Ekonomins öppningsöverföring stämdes mot oktober månads
kapitaljournal. Provets frysta källbild omfattar godkända överföringar och
verkställda kvittenser med likviddag senast 30 november. Premieexponeringen i
kundjournalen börjar månaden efter mottagningen enligt PR-ITP1-020/021.
Morgonbevakningen var avstängd. Lakebase-införandet ligger i steg 7.

| Portföljbrygga | SEK |
| --- | ---: |
| Ingående NAV | 47 089,49 |
| Godkända premieöverföringar | +6 275,00 |
| Verkställd nettopension | −700,00 |
| Separat simulerad betalning av innehållen pensionsskatt | −300,00 |
| Värdeförändring före direkt placeringskostnad, inklusive instrumentavrundning | +422,80 |
| Direkt placeringskostnad | −0,10 |
| **Utgående NAV** | **52 787,19** |
| Oförklarad differens | 0,00 |

Tidsviktad avkastning i SEK var **+0,80720486 %** efter direkta
placeringskostnader, före produktavgift och avkastningsskatt. Varje värdering
mäter utvecklingen fram till dagens likvidrörelser. Dagens externa flöden
läggs på efter värderingen och nästa delperiod börjar från det nya NAV:et.
Delperiodernas faktorer multipliceras. I detta prov var ren priseffekt
422,8052 kr, avrundning −0,0052 kr och avvikelse mellan utförande- och
värderingskurs 0,00 kr.

Försäkringskapitalet finansierade portföljen med en egen kvittens. Bolagets
50 000 kr, ingående pensionsskuld på 1 000 kr, avstämningskontot och
arvsvinstpoolen redovisas med egna källspår. Paket A:s dubbellästa
premieallokering gav en överföring. Paket B höll 4 708,13 kr för den redan
utbetalande delen utanför kundkapitalet. Ytterligare 175 kr låg på
avstämningskontot och 250 kr hade bankdag efter stoppunkten.

Försäljningen den 3 november på 100 kr gav en fordran på 99,90 kr efter
kostnad. Den frigjordes på likviddagen den 5 november. Lägsta fria kassa
vid månadens provade värderingstillfällen var 4 108,87 kr. Separat
räntekontroll gav duration 4 år för `TEST-RANTA` enligt den
[befintliga syntetiska riskprofilen](../../src/capital/order_risk.py).
Pensionen följde Paket B:s bankfil, godkännande och verkställda kvitto.
Bolagets simulerade skattekvitto den 24 november är ett separat underlag
för portföljens likvidrörelse. Paket B bokför avdraget på skatteskulden vid
pensionsbetalningen. Provets skattekvitto används för portföljavstämningen.

## Aktuariell granskning och kundutfall

Den låsta versionen innehåller källor, affärskvittenser, finansiering,
värderingar, kassa, NAV-brygga och avkastningsdefinition. Kapitalförvaltningen
stämmer kurser, avslut och NAV mot depåunderlagen. Ekonomi stämmer
startfinansiering och banklikvider. Aktuarien granskar kontrollsumman och
fördelningsbasen. Därefter använder operatören befintliga
`propose_valuation_basis` och `adopt_valuation_basis` med beslutsreferens.
Det sparade förslaget i underlaget bär källversionen. AVK-antagandet och
kundstängningen i provet utfördes av en simulerad operatör i SQLite.
En rättelse av kapitalunderlaget går tillbaka till aktuarien för granskning.
Om perioden redan har en antagen AVK behöver aktuarien pröva rättelsen
innan kundjournalen kan korrigeras.

I provet gav `AVK-SIM-2026-96` 380,11 kr i avkastning på öppningsbasen
47 089,49 kr. Skillnaden på 42,59 kr mot portföljresultatet 422,70 kr
förklaras av flödenas tidpunkt i portföljbasen och öresavrundning i
kundfördelningen. Kundjournalen bokade 7,84 kr i produktavgift,
13,90 kr i avkastningsskattebelastning, 6 275,00 kr i premier efter
avkastningsfördelningen och 1 000,00 kr för novembers pensionsrätt.
Utgående kundkapital blev 52 722,86 kr. Portföljens novemberlikvid avsåg
oktobers pensionsskuld. Novemberrätten bokas i kundjournalen vid
stängningen och har betalningsdag i december.

För att ta fram oktobers ingående pensionsskuld i provet rekonstruerades
beståndet från september, SIM-B och SIM-R gavs syntetisk giltighet från
oktober och månadsbeloppet för en del sattes till 1 000 kr. Oktobers
stängning och novembers kvitto använde ordinarie tjänsteoperationer.

## Återspelning och verifiering

[Låst granskningsunderlag](../../data/examples/capital_month_2026_11.json).
Kapitaldelens SHA-256 är
`889ae31f78978a513668d17e5ddfbcb3d02a658c79b393c814b3f79e22da056f`.

```powershell
python scripts/simulation/replay_capital_month.py data/examples/capital_month_2026_11.json
python scripts/testing/run_tests.py --changed --base origin/main --run
```

Återspelningen kontrollerar låsningen och återskapar öppning, avslut, flöden,
NAV-brygga och TWR från filen. Provsviten skapar en ny isolerad SQLite-databas
med syntetiska källor och verifierar hela vägen från Paket A/B till
kundjournalen. En ny provdatabas får egna journalidentifierare och checksummor.
Den lokala SQLite-kopian från leveransprovet sparades separat som
`tmp/paket-d-steg-6-november.db` i huvudkatalogen. Dess SHA-256 är
`e83d30410a8e1b132d512082cdae7088008646c7b5c335b37f7e6327d0dcf2a1`.

| Designprov | Verifiering |
| --- | --- |
| 15 | Öppning mot journal och depå, separat finansieringsspår och dubbelläsning av samma premieallokering. |
| 16 | Avstämning på öret, tidsviktad avkastning, handels- och likviddag, ränte- och likviditetskontroll. |
| 17 | Hashbundet AVK-underlag, befintligt mänskligt antagande och stängning i demo samt premier utanför fördelningsbasen. |
| 18 | Fullständig nollavkastning godtas. Saknad källtäckning, saknad kurs och en oförklarad differens på ett öre stoppar. En rättelse får ny checksumma, versionsnummer och länk till föregående version. Båda versionerna går att återspela. |

Det riktade provet gav 2 godkända och 163 bortvalda prov. Ändringsurvalet
mot `origin/main` på `2d5799f` körde därefter hela den lokala sviten,
eftersom testkatalogens regler kompletterades för återspelningsskriptet
och det låsta underlaget. Helkörningen gav **2 160 godkända prov**,
**148 bortvalda Postgres-prov** och **0 fel eller överhoppade prov**.

## Integration till main

Efter synk med `origin/main` på `388183e` kördes samma ändringsurval på
det sammanslagna kodläget `70c249f`. Helkörningen gav **2 181 godkända
prov**, **148 bortvalda Postgres-prov** och **0 fel eller överhoppade prov**.
Det låsta novemberunderlaget återspelades med samma kontrollsumma och NAV.
