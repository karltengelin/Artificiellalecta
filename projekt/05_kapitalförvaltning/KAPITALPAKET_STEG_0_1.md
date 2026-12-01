# Paket D steg 0–1 – rapportfall och källdata

> 2026-11-30 · Projekt 5 · Fristående diagnostisk paper trading

[Byggordning och kontrollfall](KAPITALPAKET_DESIGNSTOPP.md#7-byggordning-och-leveransgrindar) ·
[Projektplan](PROJEKTPLAN.md) ·
[SD-KAP-001 v0.1](../../05_styrdokument/03_riktlinjer/placeringsriktlinje.md) ·
[B-019](../../BESLUTSLOGG.md#b-019--2026-07-12--kapitalförvaltning-som-paper-trading--inget-riktigt-kapital)

## Steg 0 – valt arbetsfall

**Atlas Copco Q3 2026, B-aktien.** Analytikern prövar hur kvartalet påverkar
tesen och hur förvaltaren ska hantera den svenska fonddelen. Ett användbart
utfall i steg 2 är ett granskat *behåll* med en uttrycklig bevakningspunkt.
Den faktiska bedömningen lämnas till förvaltaren och operatören. Rapporten ger
ett konkret spänningsfält: organiska order ökade 25 % från året före, men låg i
stort sett stilla jämfört med föregående kvartal. Justerad rörelsemarginal låg
kvar på 21,3 % i årsjämförelsen och de kortsiktiga utsikterna upprepades från Q2.
Följ om orderuppgången breddas utanför vakuumutrustning för halvledarindustrin
och om det operativa kassaflödet håller i sig i nästa rapport. [Q3, s. 1–3 och
13](https://www.atlascopcogroup.com/content/dam/brands/atlas-copco-group/cision/20261022-en-Q3_2026.pdf.coredownload.pdf) ·
[Q2, s. 1](https://www.atlascopcogroup.com/content/dam/brands/atlas-copco-group/cision/20260716-en-Q2_2026.pdf)

| Underlag | Verifiering, tillgänglighet och rättigheter |
| --- | --- |
| Emittent och aktieslag | Atlas Copco AB, Nasdaq Stockholm `ATCO B`, ISIN `SE0017486897`, SEK. Den andra andelsserien i bolaget har ett eget ISIN. Diagnosen läser B-aktien. [Emittentens aktieinformation](https://www.atlascopcogroup.com/en/investors/atlas-copco-ab-share/share-information) · [Nasdaq, identifiering och valuta](https://view.news.eu.nasdaq.com/view?id=b109c3318e9108137a7040296d5a5ebb5&lang=en) |
| Primärrapporter | Q3 lämnades för offentliggörande 22 oktober 2026 kl. 12.00 CEST och Q2 den 16 juli kl. 11.00 CEST. Paketet fryser egna faktanoteringar, sidreferenser och länkar. Grundfilerna finns hos emittenten. Användning i provet är lokal mänsklig läsning. Hela dokument och rapportutdrag för maskinell behandling kräver egna verifierade rättigheter. [Q3:s publiceringstid](https://www.atlascopcogroup.com/en/media/press-releases/2026/2026-q3) · [Q2:s publiceringstid](https://www.atlascopcogroup.com/en/media/press-releases/2026/2026-q2) |
| Koppling till fondkorgen | AMF Aktiefond Sverige, `SE0000739195`, redovisar Atlas Copco **B** till **8,81 % av fondförmögenheten per 30 juni 2026**. Det styrker det historiska sambandet med Sverigedelen. Exakt publiceringstid för innehavsraden är ej verifierad. I återspelningen blir raden därför synlig från verifieringsdagen 30 november med dagprecision. Datering och vikt ligger som faktanotering. AMF:s dokument och tabell stannar hos källan. [AMF:s andelsklass](https://www.amf.se/spara-hos-amf/valj-amf/eget-fondsparande/starta-fondsparande-via-amf/inbetalningar/) · [Halvårsredogörelsen, s. 18](https://www.amf.se/globalassets/pdf/rapporter/fonder/halvarsrapporter-2026/amf_fonder_halvarsredogorelse_2026.pdf#page=18) · [AMF:s användarvillkor](https://www.amf.se/om-webbplatsen/anvandarvillkor) |
| Aktie och jämförelse | För verklig jämförelse är SIX Portfolio Return Index (`SIXPRX`, `SE0002205864`) relevant som fondens jämförelseindex. Det återinvesterar utdelningar i SEK. SIX anger licensvillkor för användning och tillgång till begränsade indexdata. Reproducerbart underlag i repot använder deklarerade syntetiska B-aktiekurser och `TEST-SIXPRX-SEK`. Verklig historik kan tillföras lokalt av en behörig källägare. [AMF:s indexval, s. 17](https://www.amf.se/globalassets/pdf/rapporter/fonder/halvarsrapporter-2026/amf_fonder_halvarsredogorelse_2026.pdf#page=17) · [SIX, indexmetod](https://www.six-group.com/dam/download/market-data/indices/nordics/rules-regulations/index-calculation-rulebook-six-portfolio-return-index-sixprx.pdf) · [SIX, datavillkor](https://www.six-group.com/en/market-data/indices/nordics/swedish-equity.html) |
| Portfölj och kurser | `paper-fund-basket` har 100 000 kr simulerat NAV och 10 000 kr fri kassa, fryst per 21 oktober 2026 kl. 18.30 CEST. 55 000 kr räntor, 25 000 kr globala aktier och 10 000 kr svenska aktier följer SD-KAP-001 v0.1 som testreferens. Rapportprovet stämmer av beloppen mot ingångsinventariet från syntetiska oktoberdemon och mappar de tre syntetiska positionerna till korgens andelsklasser. Kurser och portföljvärden för 2026 är syntetiska. [Historiska korgens tre andelsklasser](PROJEKTPLAN.md#instrumentprövning-mot-sd-kap-001-v01) |

Beslutsbilden i provet är 22 oktober kl. 12.01 CEST. Värderingen använder
stängningen 21 oktober och avkastningen perioden 16–21 oktober. Den syntetiska
stängningen den 22 oktober observeras först kl. 17.30 och simulerad fond-NAV
publiceras kl. 20.00. Tidpunkterna beskriver provets kunskapsmodell. Den
syntetiska utdelningen 2,50 kr per aktie har ex-dag 19 oktober, i linje med
emittentens uppgifter om andra delutbetalningen. Händelsen förs in i en
egen syntetisk beräkningsserie. [Emittentens utdelningskalender](https://www.atlascopcogroup.com/en/investors/atlas-copco-ab-share/share-information)

Aktuell emittentexponering i hela korgen är **ej verifierad**. Juniuppgiften
är äldre än tremånadersreferensen i SD-KAP-001 §6 på rapportdagen och
genomlysning av de övriga positionerna saknas för den tidpunkten. Fondvikt och
bolagets historiska vikt i fonden har därför skilda värderingsdagar i underlaget.
Provet ger heller inget observerat marknads-P/E, verklig relativavkastning,
konsensus, verifierad fondrisk eller åtagandetäckning. SD-KAP-001:s
placeringsmandat, instrumentlista och riskkontroller får egna beslut.
Valutagenomlysning, koncentration, likviditetsprognos och ALM återstår.

### Ansvar och överlämningar

| Överlämning | Ägare och kvittens |
| --- | --- |
| Primärkälla och marknadsdata → arkiv | Karl i rollen källansvarig bekräftar källa, tid, användningssätt och eventuellt originalets kontrollsumma. Källansvarig godkänner och importerar rättelser i testmiljön. Källversionen kvitterar aktör, importtid och föregående version. |
| Arkiv → analytiker | Karl i analytikerrollen väljer en kunskapstidpunkt och granskar källtäckning och sidreferenser. Han lämnar rapportens faktamått, tes och antaganden tillsammans med den återspelningsbara analysreferensen till förvaltaren. |
| Analytiker → förvaltare → operatör | Förvaltaren äger bedömningen av fonddelen, kassan och bevakningspunkten. Karl kan pröva varje roll lokalt med uttrycklig rollväxling. Operatören äger granskning och sparat portföljställningstagande i steg 2. Risk och compliance äger senare kontrollbedömningar. Oberoende granskning kräver olika personer. |
| Kapital → andra domäner | Ekonomi äger avstämningen av tilldelade tillgångar. Aktuarien granskar likviditetsunderlag och en framtida AVK-leverans. Operatören antar en eventuell AVK enligt befintlig ordning. Dessa överlämningar tillhör senare steg. |

## Steg 1 – domäningång och kontrollfall

`capital.gateway.CapitalGateway` äger källarkivet i en lokal SQLite-fil.
`publish` fryser manifestets exakta bytes och använder SHA-256 som versions-id.
En rättelse länkar den senaste versionen, har en egen ikrafttid i återspelningen
och lämnar de äldre byteföljderna åtkomliga. Samma import är idempotent.
Två samtidiga rättelser från samma version kan ge en efterträdare. Rapportering
av verklig importtid och importör bevarar skillnaden mot kunskapstidpunkten.

`read` tar `ReadRequest` med fall, scenario, portfölj, kunskapstid, kursdag
och eventuell fast version. Den prövar mandat innan arkivet läses. Rapport,
kurs, fondinnehav och händelser förutsätter tillgänglighet både för källan
och raden. Kursöversikten visar saknad eller inaktuell kurs för den begärda
kursdagen. Lagret är diagnostiskt och dess orderstatus är spärrad även med
fullständig syntetisk täckning. Den befintliga demomotorns
bokningsspärrar gäller i de två fristående månadskörningarna.

Källan anger uttryckligen `human`, `model` och `export`. Läsbehörighet
kräver rätt miljö, team, roll, resurs och användningssätt. Ett anrop som
kräver modell eller export spärras om någon synlig källa saknar den rätten.
Skicka även härledda resultat via samma domänväg och ange avsett
användningssätt. Webbens session och harnessens körprofil ska bindas till
`CapitalAccess` av betrodd kod i respektive framtida adapter. Det lokala
skriptet körs av filägaren med en diagnostisk roll. Filsystemets behörigheter
styr åtkomsten till råarkivet.

| Planens prov | Kontrollerat utfall |
| --- | --- |
| 1. Import och rättelse | Oförändrade bytes kan exporteras från ett helt tillgängligt syntetiskt paket med exporträtt. Atlas-fallet kan läsas lokalt, rättas till 183,00 kr och återspelas med sin äldre kurs 182,00 kr. Versions-id, länk, importtid och aktör bevaras. |
| 2. Ogiltig kurs | Valutafel, fel kurstyp och dubbel eller motsägande rad stoppar importen. Saknad och inaktuell NAV syns per instrument. Pris som finns men ännu ej publicerats räknas som otillgängligt. |
| 3. Kunskapstid och rättigheter | Kl. 11.59 den 22 oktober syns Q2. Kl. 12.00 syns Q3. Dagens stängning kommer senare. Direktläsning med fel mandat och vidareanvändning utanför källrätten spärras. |
| 4. Primärkälla och beräkning | Q3:s rörelseresultat 9 950 Mkr och operativa kassaflöde 8 728 Mkr kan öppnas via sidreferenser. Vid syntetisk kurs 182,00 ger EPS 6,00 i basscenariot P/E 30,33 och EPS 5,00 i nedscenariot P/E 36,40. Ett ändrat basantagande till 6,50 ger P/E 28,00 och en ny återspelningsreferens. |
| 11. Händelser, kostnad och regressionsfacit | Testet för ojusterad stängningskurs räknar split, utdelning och direkt kostnad var för sig. Indexets totalavkastning räknas från indexnivåerna. Månaderna verifieras med hela resultatets kontrollsumma efter simulerat godkännande. Syntetisk oktober 2026 ger 97 112,40 kr och −2,88760 %. Historisk oktober 2025 ger 101 531,35 kr och +1,53135 %. |

Beräkningen kedjar stängning till stängning. På händelsedagen multipliceras
slutkursen med splitkvoten och utdelning läggs till per gammal andel.
Direkt kostnad dras en gång på samma nivå. Utdelning antas återinvesterad
till stängning. Händelsetäckning och stängning samma dag krävs vid en händelse.
Indexet använder samma SEK-period med utdelning i indexdefinitionen.
Fond-NAV läses ojusterat och provet bokar inga separata händelser i fonden.

## Kör från reporoten

Använd projektets Pythonmiljö. Välj ett nytt arkiv för provet eller vid import
av annan rådata. Lokala körreferenser och privata data läggs under ignorerade
`tmp/` och används med egna filrättigheter.

```powershell
$prov = 'scripts/simulation/run_capital_report_case.py'
$db = 'tmp/paket-d-atlas.sqlite'
python $prov --db $db probe
python $prov --db $db inspect --as-of '2026-10-22T11:59:00+02:00'
python $prov --db $db inspect --as-of '2026-10-22T12:01:00+02:00' --price-day 2026-10-22
python $prov --db $db analyze --base-eps 6.00 --downside-eps 5.00 --reason 'Syntetiskt bas- och nedscenario' --receipt tmp/paket-d-atlas-analys.json
python $prov --db $db reopen tmp/paket-d-atlas-analys.json
python scripts/testing/run_tests.py --suite capital --dependents --run
```

`probe` importerar det versionshanterade [manifestet](../../data/examples/capital_atlas_q3_2026.json)
och en ny reproducerbar, syntetisk kursrättelse. Det väntade utfallet har
`snapshot_reconciled` och `original_reopened` satta till `true`,
`corrected_close_sek` 183,00 och Q2 som senaste kvartal före rapportsläppet.
Den första inspektionen visar Q2. Den andra visar Q3 och spärrad kurstäckning
för den ännu ofullbordade 22 oktober. `analyze` sparar en ny referensfil när
`--receipt` anges. Samma fil behövs för `reopen`. Vid en ny analysversion
används ett nytt filnamn.

### Användarägd lokal import

Utgå från manifestets schema och spara en UTF-8-kopia under `tmp/`. Ägaren
för in egna rättighetsprövade aktie-, fond- eller indexrader som en källa av
typen `user_owned`. Ange proveniens, användningsgrund, `artifact_sha256` för
ägarens originalfil, vilka användningar som beviljas och en tidszonsförsedd
tillgänglighet per källa och rad. `Get-FileHash -Algorithm SHA256` ger
originalfilens hash. Ange valutan, prisdefinitionen och jämförbar period.
Ersätt syntetiska händelseantaganden om verklig avkastning ska beräknas.
Importen låser och validerar det normaliserade manifestet. Källägaren
behåller originalfilen och underlaget för importen lokalt.

```powershell
python $prov --db tmp/paket-d-mitt-underlag.sqlite import tmp/mitt-kallmanifest.json
python $prov --db tmp/paket-d-mitt-underlag.sqlite inspect
```

Ett första manifest har tom `supersedes` och `correction_reason` eller
utelämnar båda. För en rättelse sätts `supersedes` till kvitterad SHA-256,
`correction_reason` till en granskningsbar motivering och `effective_at`
till en senare kunskapstidpunkt. Importera rättelsen mot samma arkiv.
Analysen kan ta in en lokalt importerad jämförelseserie med
`--comparison <instrument-id>`. Ursprungliga analyser återöppnas med sina
frysta referenser även efter att senaste versionen har ändrats.

## Överlämning till steg 2

[Steg 2:s manuella arbetsyta](KAPITALPAKET_STEG_2.md) hämtar bolagsakten och kvaliteten med `read`,
låsa arbetsversionen och beräkna scenarier med `capital.analysis.analyze`.
Spara `AnalysisReference` tillsammans med människans utkast och öppna det
med `reopen`. Referensen binder källversion, kunskapstid, kursdag,
antaganden, beräkningsmetod och kontrollsumma. Steg 2 använder den
verifierade operatörssessionen för beställning, motivering, bevakningspunkt
och granskning av ett sparat portföljställningstagande. Källdata för
verklig värdering och aktuell genomlysning behöver finansierade eller
tillåtna datakällor med daterad täckning.
