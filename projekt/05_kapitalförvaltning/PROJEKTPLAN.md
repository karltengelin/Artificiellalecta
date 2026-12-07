# Projekt 5: Kapitalförvaltning

> Del av programmet "AI-native tjänstepensionsbolag" (MASTER_CONTEXT §4b, B-024).

## Scope

Paper trading-portfölj för placering av premiereserver (B-019), samt ett gränssnitt för att
analysera innehav/bolag och justera allokeringen – dvs. hantera portföljen, inte bara simulera den
regelstyrt. Kapitaldata ska lagras så BI (projekt 2) kan ta ut insikter ur den.

## Status

🟡 Fas 2a och 2b:s dokumentleveranser klara som beslutsutkast 2026-10-24:
minimal styrdokumentshierarki (SD-STYR-001 v0.1) och placeringsriktlinje
(SD-KAP-001 v0.1). Antagande och giltighetsdag återstår. Fas 2c:s datamodell
är byggd och verifierad. Portföljtabellerna infördes tomma i Lakebase 2026-12-07.
Fas 2d/2e har två fristående demoprov med samma portföljmotor. Oktober 2026
körs med syntetiska kurser och oktober 2025 återspelas med historiska
fondkurser i SEK. Den historiska korgen är diagnostisk. En godkänd
instrumentlista, källor för löpande handel, fullständig limitkontroll,
och införande av beståndskopplingen återstår.

[Designstoppet för återstart](KAPITALFORVALTNING_DESIGNSTOPP.md) samlar
förslaget för en egen handelssimulering, kapitalteamets morgonbevakning och
arbetsyta samt byggordningen fram till en avstämd försäkringsmånad.

[Paket D, föreslaget designstopp](KAPITALPAKET_DESIGNSTOPP.md), bryter ned
det återstående arbetet i byggsteg med beslut, ansvar, gränssnitt för
analytiker, agentmandat och verifieringsfall.

[Paket D steg 6](KAPITALPAKET_STEG_6.md) stämde av kapitalportföljen mot
premie- och pensionskällorna för syntetisk november 2026 i isolerad demo.
Avkastningsunderlaget går att spela upp och provades genom aktuariens
befintliga AVK- och stängningsprocess.

[Paket D steg 7](KAPITALPAKET_STEG_7.md) förbereder första manuella
läsperioden med isolerad schema- och backupövning, rollmatris och driftplan.
Driftrollens läsprov på statusvyn är godkänt. Första manuella läsperioden
planeras för december 2026 efter ordinarie stängning. Granskning av
periodunderlaget och godkännande före första verksamhetsskrivning återstår.

**Fas 2c, steg 1 och 2 klara 2026-10-24:** [Modellval A–F](DATAMODELL_BESLUTSFORSLAG.md)
har tillämpats inom operatörens mandat att välja modell och fortsätta efter
designstoppet. `Portfolio`, `PortfolioHolding` och `Trade` finns i `src/models/`,
dokumenterade i databasschemat §§9d–9f. Separat startkassa, härledda saldon
(beräkningskod senare), kompletta affärskvittenser och bevarade prisunderlag.
Lokala SQLite-tester samt kompilering av Postgres-DDL utan anslutning;
ingen gateway, extern handelsplattform, seed eller Lakebase-körning ingår.
Modellerna registreras automatiskt för befintligt `create_tables.py`, som inte körts.

## Paket D steg 0–1 – rapport från Atlas Copco

Atlas Copco B är arbetsfallet för kapitalets lokala källarkiv och domäningång.
[Arbetsfall, rättigheter, kontrollfall och körväg](KAPITALPAKET_STEG_0_1.md).
I [steg 2](KAPITALPAKET_STEG_2.md) kan en operatör gå från rapport till sparad
analys och granska ett portföljställningstagande i den lokala demoarbetsytan.
[Steg 3](KAPITALPAKET_STEG_3.md) lägger till beständiga diagnostiska orderförslag,
riskprövning, simulerade avslut och avveckling.
[Steg 4](KAPITALPAKET_STEG_4.md) kopplar kapitalteamets ledare och
aktieanalytiker till samma arbetsyta, med agentutkast, körspår och mänskligt
övertagande. [Steg 5](KAPITALPAKET_STEG_5.md) ansluter Fråga bolaget och
provar manuell morgonbevakning med källtäckning och uppföljning.

## Kör den fristående portföljmånaden

Från reporoten med projektets Pythonmiljö:

```powershell
python scripts/simulation/run_paper_portfolio_month.py
python scripts/simulation/run_paper_portfolio_month.py --approve <kontrollsumman-i-proposal> --operator <operatörs-id>
```

Granska ordergruppen, prisvillkoren och portföljen före affär i första körningen.
Godkännandet jämförs med den återskapade ordergruppens kontrollsumma.
Rapporten visar sedan dagligt nettotillgångsvärde, referensavkastning,
reserverade belopp, kassafordringar, skulder och avslutskvittenser. Varje
körning använder en ny SQLite-minnesdatabas. Operatörs-id i kommandot är
kvittenstext för det lokala provet.

Oktober 2026 spelas upp med deklarerade SEK-kurser för tre syntetiska
instrument och 100 000 kr i syntetisk startfinansiering. I provet används
en prisgräns på ±2 %, en handelskostnad på 0,10 % och två svenska bankdagar
till avveckling. Förslagsdagen är vald för kontrollfallet. Fördelningen
55/25/10/10 och kassagolvet på 5 % är simuleringsparametrar här.
Provet saknar externa kassaflöden och beräknar nettoavkastning från
start- och slutvärde. Fullständiga instrumentlimiter, stresstest och
gränssnittet mot försäkringsjournalen hör till senare byggsteg.

## Spela upp oktober 2025 med historiska fondkurser

Kör från reporoten med projektets Pythonmiljö. Granska prisunderlaget,
policyversionen, kassan och ordervillkoren i första körningens JSON.
Ange sedan `proposal.checksum` från det granskade förslaget och ditt
operatörs-id. Samma underlag och beslut ger samma JSON-rapport vid omkörning.

```powershell
$kurser = 'data/examples/paper_nav_2025_10.json'
python scripts/simulation/run_paper_portfolio_month.py --locked-prices $kurser
$godkannande = Read-Host 'Ange proposal.checksum för ordergruppen du granskat'
$operator = Read-Host 'Ange ditt operatörs-id för demokvittensen'
python scripts/simulation/run_paper_portfolio_month.py --locked-prices $kurser --approve $godkannande --operator $operator
```

### Kurskälla och import

Det [låsta kursunderlaget](../../data/examples/paper_nav_2025_10.json) innehåller
72 observationer för de tre andelsklasserna, från 30 september till 31 oktober
2025. Det är bearbetad statistik från Pensionsmyndighetens webbplats. En rad
är ett ojusterat fondandelsvärde (NAV) i SEK per ISIN och kursdatum. I de valda
raderna är köp- och säljkursen lika och båda växelkurserna 1. Användningsvillkoren
medger kopiering och spridning av statistiken med källangivelse och anger hur
bearbetningar ska märkas. Det versionshanterade utdraget anger ursprung, villkor,
årsfilens SHA-256 och utdragets egen kontrollsumma. [Historiska fondkurser](https://www.pensionsmyndigheten.se/statistik-och-rapporter/statistik/statistik-for-premiepension#fonddata) · [Statistikens användningsvillkor](https://www.pensionsmyndigheten.se/statistik-och-rapporter/statistik/anvandningsvillkor)

För egen import, ladda ned **Fondandelskurser 2025**. Hämta datum och fondnummer
från flikarna `Kvartal 3` (30 september) och `Kvartal 4` (oktober) enligt
tabellen nedan. Kontrollera att kolumnerna E och F båda är 1 och att G–J
överensstämmer på varje rad. Använd kolumn I, `Fondkurs i SEK köp`. Skapa
en kommaseparerad UTF-8-fil med rubriken `instrument,date,currency,price`.
Ange ISIN, datum `ÅÅÅÅ-MM-DD`, `SEK` och decimalpunkt i priset.
Importen skapar en ny fil när alla obligatoriska rader har validerats.
Körningen stoppar vid saknad kurs, fel valuta, dubbla eller motsägande
observationer och fel kontrollsumma.

```powershell
$kallhash = (Get-FileHash -Algorithm SHA256 'tmp/Fondandelskurser-2025.xlsx').Hash
python scripts/simulation/run_paper_portfolio_month.py --freeze-prices tmp/kapital-nav-2025-10.csv --output tmp/kapital-nav-2025-10.json --workbook-sha256 $kallhash
```

### Instrumentprövning mot SD-KAP-001 v0.1

| Diagnostisk del | Instrument och andelsklass i SEK | Bedömning mot utkastets §§4–5 |
| --- | --- | --- |
| 55 % räntor | AMF Räntefond Lång, `SE0000739187`, fondnummer `574293` | Värdepappersfond med daglig NAV. Villkoren tillåter företags- och kommunobligationer, derivat, repor och värdepapperslån. Duration 2–10 år enligt fondbestämmelserna. Kraven på minst 50 % svenska staten, tillåtna säkerställda obligationer och modifierad duration 2–8 år är inte verifierade. |
| 25 % globala aktier | AMF Aktiefond Global, `SE0000862278`, fondnummer `908277` | Bred global exponering men aktiv förvaltning. Fondbestämmelserna medger derivat. SEK-priset säger inget om underliggande valutaexponering. |
| 10 % svenska aktier | AMF Aktiefond Sverige, `SE0000739195`, fondnummer `681783` | Bred svensk exponering men aktiv förvaltning. Fondbestämmelserna medger bland annat derivat och värdepapperslån. |
| 10 % kassa | Simulerad kassa i SEK | Noll ränta och ingen kredit. Ingen avstämning mot pensionsbetalningar. |

Korgen är ett **fristående diagnostiskt portföljtest**. Operatörens godkännande
avser ordergruppen i provet. Placeringsriktlinjen är ett beslutsutkast och
korgen uppfyller inte instrumentkraven. Provets limiter gäller allokering
och fri kassa. Genomlysning av exempelvis emittent- och grupptak,
valutaexponering, kreditbetyg och ALM ingår inte i provet. [Identiteter hos AMF](https://www.amf.se/spara-hos-amf/valj-amf/eget-fondsparande/starta-fondsparande-via-amf/inbetalningar/) · [Fondbestämmelser för räntedelen](https://www.amf.se/globalassets/pdf/rapporter/fonder/senaste-rapport/rantefond-lang/fondbestammelser.pdf) · [Fondbestämmelser för globaldelen](https://www.amf.se/globalassets/pdf/rapporter/fonder/senaste-rapport/global/fondbestammelser.pdf) · [Fondbestämmelser för Sverigedelen](https://www.amf.se/globalassets/pdf/rapporter/fonder/senaste-rapport/sverige/fondbestammelser.pdf)

### Tidsregler, kostnader och facit

- Startvärdet är 100 000 kr i simulerad finansiering. Det deklarerade,
  avvecklade ingångsinventariet per 30 september har vikterna 49/25/10/16 %
  före avrundning. Avvikelsen från målvikten är vald för att arbetsprovet
  ska kunna pröva både köp och försäljning. Ingången är ingen affärssignal.
- Årsfilen har kursdatum men saknar publicerings- och revisionshistorik per
  rad. Pensionsmyndigheten anger normalt en till två dagars eftersläpning
  för verifierade kurser. Provet stämplar fondvärderingen kl. 18.00 på
  kursdagen och räknar kursen som tillgänglig kl. 08.00 tredje svenska
  bankdagen därefter, i `Europe/Stockholm`. Tiderna är simulerade. Antagandet
  håller senare kurser ute ur beslutet och täcker inte eventuella historiska
  rättelser. Förslagstid är 15 oktober kl. 09.00 med senast tillgängliga kurs
  från 10 oktober. [Pensionsmyndighetens statistik och kursdefinitioner](https://www.pensionsmyndigheten.se/statistik-och-rapporter/statistik/statistik-for-premiepension)
- Simulerat godkännande sker 16 oktober kl. 10.00. Den godkända gruppen
  prövas mot NAV för den dagens affär. Prisvillkoret ±2 % är simulatorns
  spärr och AMF:s fondorder kan inte limiteras. Avslutet får affärsdag
  16 oktober och kvitteras när kursen blir känd 21 oktober kl. 08.00.
  Likviddagen är 21 oktober enligt provets T+3-regel. Dagsraderna visar
  ekonomisk värderingsdag och när kurserna får användas. Före likviddagen
  ingår försäljningsfordran och köpskuld i NAV. Kassa för köpet reserveras
  eller binds av köpskulden, och säljlikviden blir disponibel först vid
  avveckling. [Fondbestämmelsernas villkor för order och inlösen](https://www.amf.se/globalassets/pdf/rapporter/fonder/senaste-rapport/global/fondbestammelser.pdf)
- Fondbestämmelsernas §12 anger att alla tre fonderna är icke-utdelande.
  Utdelningar och kuponger i fondens innehav påverkar NAV och bokas aldrig
  en andra gång i portföljen. Fondens egna kostnader ligger i NAV. Enda
  separata kostnaden i provet är 0,10 % per simulerat avslut. Kontroll mot
  årsberättelsen och årets källrader gav ingen split eller fusion som
  behöver bokas i perioden. Underlaget låser antagandet om ett tomt
  händelseförlopp på andelsnivå. Ett fynd av utdelning, split eller fusion
  kräver ny granskning och tillämpning av en händelsemodell för den perioden.
  [AMF Fonders årsberättelse 2025, s. 12–15, 25–27, 53–55 och 67](https://www.amf.se/globalassets/pdf/rapporter/fonder/senaste-rapport/arsberattelse_amf_fonder.pdf)

Arbetsprovet 2026-11-29 gav slutvärdet **101 531,35 kr**, efter tre avslut
med sammanlagt 7,08 kr i simulerade handelskostnader. Portföljens
nettoavkastning var **+1,53135 %**. Jämförelsekorgens **+1,58141 %** avser
värdeutvecklingen från 30 september till 31 oktober med startvikter
55/25/10/10 %, samma fondkurser och utan ombalansering eller separata
handelskostnader. Inga externa kassaflöden ingår. Källspår, besluts- och
avslutskurser, data- och policykontrollsummor samt beslutskvittenser finns
i körningens rapport. Resultatet är ett diagnostiskt demoutfall och saknar
mandat som AVK-underlag.

## Beroenden

- Placeringsriktlinjen finns som beslutsutkast; före tillämpning krävs antagna
  styrdokument, godkänd instrumentlista, dokumenterat scenario och fungerande kontroller
- Beståndskoppling kräver dessutom avstämd finansiering och ALM-underlag enligt riktlinjens §§2/7
- Premieinflödet (Fas 1) kopplas som insättningar till portföljen
- För månadssimuleringen samordnas V-07 och paketen A/B i
  [processöversikten](../../01_domän/processer_översikt.md): avstämda faktiska kassaflöden
  från premier och till pensionsbetalningar, kurs-/värderingsversioner, likviditet och
  avkastningsunderlag till kapitaljournalen. Stäm även av ingående portfölj/kassa mot
  startbeståndets finansiering (S-04). Kundkapital eller garantier får inte kopieras som
  en extra insättning i portföljen

## Befintlig grund i repot

- B-019 (paper trading, inget riktigt kapital)
- B-003 (sandbox – gäller kapital generellt)
- [Minimal styrdokumentshierarki](../../05_styrdokument/styrdokumentshierarki.md) – Fas 2a, beslutsutkast
- [Placeringsriktlinje](../../05_styrdokument/03_riktlinjer/placeringsriktlinje.md) – Fas 2b, beslutsutkast
- Fas 2a–2e i `ATT_GORA.md`

## Öppna designfrågor

- Karl beskriver sig som osäker på kapitalförvaltningsdomänen – förslaget är att börja med en
  enkel, regelstyrd standardlösning (redan beslutat i B-019) och vidareutveckla analysgränssnittet
  i en senare iteration, snarare än att designa allt på en gång
- Hur utformas kapitalförvaltningsteamets analys- och arbetsvyer inom den gemensamma plattformen (B-036, projekt 10 OC-8)? Centralen ger överblick och länkar till detaljarbetet i teamområdet; mått och BI-fördjupning samordnas med projekt 2. En separat applikation är inte det aktuella vägvalet.
