# Beslutsunderlag för motpartskalendern

**2026-12-19 · AP3, K3 och B-064/B-065.** Karl har godkänt alternativ B för implementation, isolerade prov och merge till `main`. Ändringen från `codex/motpartskalender-b` vid `a335f23` ingår i denna källkod. Driftinförande och skarp aktivering återstår.

## Vad som skiljer sig

- Kalendern på `main` före B hade en arbetsgivare, `salary_day: 25`, `period_lag_months: 1` och `first_period: 2026-12-01`. Kommentaren hänvisade till Paket C. Dess frysta prov använder fakturadagen 2026-11-25 för oktoberperioden och arbetsgivaren i `premium_opening.py`. Inget beslut om den 25:e som generell leveransdag i drift har hittats.
- Förskjutningen en månad följer att filen avser föregående månads löner. Koden väljer föregående månad när leveransdagen har nåtts. Ett uteblivet varv över ett månadsskifte ger ingen automatisk upphämtning av äldre månadsfiler.
- Driftplanen räknar med cirka 8 januari för decemberperioden och cirka 8 februari för januariperioden. Tidigare operativa intag och fakturering skedde 8 november respektive 8 december. Datumen i driftplanen är förenliga med det mönstret. Något separat beslut om den 8:e som återkommande leveransdag har inte hittats.
- Enligt Lakebase-avläsningen 19 december saknades den konfigurerade provägarens arbetsgivare i beståndet. Leveransfunktionen hoppar då över arbetsgivaren. Med oförändrad konfiguration uteblir filerna. Om arbetsgivaren funnes skulle 25:e-regeln tidigast ge decemberperioden 25 januari och januariperioden 25 februari, efter kontrollpunkten 8 februari.

## Arbetsgivare och omfattning

De operativa perioderna 2026-10 och 2026-11 använde samma två syntetiska arbetsgivare, SvenskIndustries och TeknikNorden, enligt B-046 och periodrapporterna. Novemberperiodens intag gav 29 löneunderlag. De 35 med fribrev från Paket B ingick inte i det intaget. Det äldre designunderlaget beskriver ett större bestånd med 20 arbetsgivare. Aktuell behörig population behöver fastställas för varje period innan fler arbetsgivare tas med.

Paket C:s arbetsgivare hör till ett fryst provbestånd. Använd de två tidigare operativa arbetsgivarna för de första skarpa standardperioderna, förutsatt att Karl godkänner urvalet. Utöka därefter med uttryckligen valda arbetsgivare med premiebetalande bestånd. Urvalet ska följa periodens giltiga försäkringstillstånd och utesluta fribrev där reglerna kräver det.

## Alternativ

| Alternativ | Följd |
|---|---|
| A. Behåll 25:e och provarbetsgivaren | Ingen konfigurationsändring. Leveranserna saknar stöd i det avlästa driftbeståndet och K3 får inga belägg. |
| B. Välj de två operativa arbetsgivarna, 8:e och en månads eftersläpning | Följer driftplanens fönster. Kräver godkänd ändring och provning. Ger ett avgränsat första underlag för K3. |
| C. Välj bredare bestånd och individuella kalendrar direkt | Mer variation och längre förberedelsetid. Kräver urvalsregler, avstämning av betalningsmönster och fler prov före aktivering. |

**Beslutad inriktning.** B är godkänt för implementation och isolerade prov. Bygg vidare mot C med uttryckliga regler per arbetsgivare. Behåll historiska perioder och facit. Besluta separat om nya arbetsgivare, avvikelsescenarier och införande av kalendern.

## Förberedd implementation

- Kalendern anger båda operativa arbetsgivarna, leveransdag 8, en månads eftersläpning och första period 2026-12. Normalfallet använder fem dagar till betalning.
- `first_period` avgränsar även bankfiler. Äldre perioders öppna fakturor lämnas till avstämning enligt tidigare hantering. Ingen historisk bankfil genereras för dem av den nya kalendern.
- Lokala prov binder simulatorversion 1, kalenderschema 1 och seed 64 till filreferenser och fasta kontrollsummor för december och januari. Facit från Paket C är oförändrat. Proven omfattar dubbelleverans, äldre perioders bankfiler samt fakturans förfall och betalning i två månader.
- Ändringsstyrt lokalt urval på kodläget före C2-mergen gav 1 888 godkända och 161 bortvalda prov. Postgres-proven kördes inte.
- Proven använder syntetiska fixturer. Bestånd, faktiska belopp och körkvitton i drift behöver följas upp vid införandet. Källkoden integreras separat från driftaktiveringen.

## Beräkningar och facit

Fakturadagen sätts vid faktisk fakturering. Förfallodagen är 30 kalenderdagar senare, flyttad till nästa svenska bankdag. Bankens normala betalningsdag räknas från fakturadagen med vald fördröjning, högst till förfallodagen, och flyttas till bankdag. Med nuvarande femdagarsmönster skulle fakturering 8 januari ge betalning 13 januari och förfall 8 februari. Fakturering 8 februari skulle ge betalning 15 februari och förfall 10 mars.

Premieformlerna ändras inte av leveransdagen. Tidigare fakturering kan ändra betalningsdag, förfall och vilken månadsstängning som tar emot en betalning. Betalningarna måste importeras för att bokas enligt mottagningsdag. En ändrad arbetsgivare eller ett ändrat scenario ändrar möjliga premier, fakturor, ärenden och kontrollsummor. De historiska proven och deras facit ska bevaras med sin ursprungliga version. Nya periodprov behöver egna versionsbundna förväntningar.

## Återanvändning

1. Beskriv arbetsgivare, första period, leveransdag, periodförskjutning och betalningsbeteende per arbetsgivare. Ange även kalenderns version och fast seed. Kontrollera att arbetsgivaren finns och har relevant bestånd.
2. Skilj normal leverans från uttryckliga scenarier per period och arbetsgivare. Använd befintliga möjligheter för saknade, nollade och okända rader samt sena, partiella eller felmatchade betalningar. Rättelser kräver egen granskning av versionskedjan.
3. Ange hur helger, bankdagar, uteblivna varv och äldre öppna fakturor hanteras. I den förberedda ändringen avgränsar `first_period` både löne- och bankfiler. En utebliven leverans över månadsskiftet behöver följas upp manuellt.
4. Prova flera arbetsgivare, normalfall, avvikelser, dublettleverans, utebliven leverans och månadsskifte i isolerad miljö. Kontrollera belopp, fakturadatum, förfall, bankdag, allokering, månadsstängning och ärenden. Spara versionerat facit och kontrollsummor utanför inkorgen.

## Förhållande till SF10

Verifiera det avsedda arbetsgivarurvalet och godkänn införandet före den representativa SF10-veckan. En tidig torrkörning av oförändrad konfiguration kan användas för teknisk orientering. Den visar ingen leverans för de två avsedda arbetsgivarna. Om kalendern ändras under veckan behöver Karl bedöma vilka varv som fortfarande är representativa och om veckan ska kompletteras eller göras om. Isolerad kalenderprovning kan ske parallellt med övriga förberedelser. Inga nya Lakebase-körningar omfattas av detta underlag.

## Källor

- [Motpartskalender](../src/simulation/counterparty_calendar.yaml) och [leveranslogik](../src/simulation/counterparty_calendar.py)
- [Motpartssimulator](../src/simulation/counterparties.py) och [bankkalender](../src/utils/bank_calendar.py)
- [Paket C:s kalender](../src/simulation/premium_calendar.py) och [fryst provbestånd](../src/simulation/premium_opening.py)
- [Premieflödets design](../projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) och [novemberperiodens rapport](../scripts/simulation/period_2026_11/RAPPORT.md)
- [Driftplanen](driftstart_beslutsforslag.md), [programstatus](programstatus.md) och föregående driftavstämning i chatten 2026-12-19
