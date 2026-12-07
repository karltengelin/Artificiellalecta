# Öppningsunderlag för decembers simulerade placeringsportfölj

**2026-12-07 · Projekt 5 · Paket D steg 7 · Det lokala öppningsprovet är godkänt och genomfört**

## Godkänd avgränsning

Operatören godkände **1 000 000,00 kr i separat simulerad testfinansiering**
för den fristående portföljen `d7-sim-2026-12`. Öppningsbilden är fryst i
SEK per **2026-11-30**. Öppningsallokeringen är
**58 % räntor, 21 % globala aktier, 6 % svenska aktier och 15 % kassa**.

Beståndets betalningsprofil används för att dimensionera och stresstesta
portföljens kassa. En koppling av kund- eller bolagstillgångar till portföljen
kräver ett eget underlag om vilka placeringstillgångar som tilldelas den och
hur betalningsflöden, garantier och bolagsbuffert påverkas.
[Datamodellens finansieringsval](DATAMODELL_BESLUTSFORSLAG.md) ·
[Placeringsriktlinjen, utkast](../../05_styrdokument/03_riktlinjer/placeringsriktlinje.md).

## Verifierade uppgifter från Lakebase

Skrivskyddad kontroll 2026-12-07. Underlaget visar aggregerade belopp.

| Underlag | Verifierat värde | Användning i provet |
| --- | ---: | --- |
| Kundkapital per 2026-11-30 | 74 132 633,70 kr | Journalens avstämningsreferens för ingående december. |
| Bolagskonto för december | 10 520 000,00 kr | Spåras separat enligt PR-ITP1-028. |
| Granskat `E_min` per 2026-11-30, version 2 | 3 071 077,66 kr | Referens för bolagsbufferten. |
| Fem gällande pensionsplaner från december | 21 664,63 kr/mån brutto | Dimensioneringsgrund för den preliminära kassareserven. |
| Öppna pensionsärenden | 7 | Känslighetsprov för större framtida utbetalningar. |
| Bokad pensionsskuld i journalens decembersaldo vid kontrollen | 0,00 kr | Avläst saldo före ordinarie decemberstängning. |
| Registrerade portföljer i Lakebase | 0 | Öppningsläget är ett förslag som behöver egen kvittens. |

Novembers journalverifikation bär SHA-256
`2d79ad0da2746768eb858c0e12b10cfff57035e91b649d0f31ae9320960b0cf4`.
Buffertkontrollens SHA-256 är
`3a138d48071c669e489da41d555d222d2d562484a361acd524f1caeb6f6cb243`.
[Periodplanen](KAPITALPAKET_STEG_7.md#första-manuella-läsperioden--december-2026) ·
[Pensionsplanerna](../../scripts/simulation/paket_b_steg9/RAPPORT.md) ·
[PR-ITP1-028](../../01_domän/produktregler/PR-ITP1-028-garantifinansiering.md).

## Föreslagen öppningsbild

| Tillgång | Instrument i provet | Vikt | Målbelopp | Andelar vid syntetisk öppningskurs 100,00 kr |
| --- | --- | ---: | ---: | ---: |
| Svenska räntor | `TEST-RANTA` | 58 % | 580 000,00 kr | 5 800 |
| Breda globala aktier | `TEST-GLOBAL` | 21 % | 210 000,00 kr | 2 100 |
| Breda svenska aktier | `TEST-SVERIGE` | 6 % | 60 000,00 kr | 600 |
| Disponibel SEK-kassa | Kassa | 15 % | 150 000,00 kr | |
| **Summa** | | **100 %** | **1 000 000,00 kr** | |

Andelarna är beräknade med en normaliserad syntetisk kurs och noll
öppningskostnad. Öppningskvittot ska ange källa, scenario-id, SEK-belopp,
simulerat datum, beslutsreferens och kontrollsumma. Avstämningen ska visa
**1 000 000,00 kr** i startfinansiering, **850 000,00 kr** i fullgjorda
syntetiska öppningsköp och **150 000,00 kr** i fri kassa. Lås även
öppningsköpens kvittenser samt avveckling och eventuella kostnader. Om
källversionen ger andra kurser eller kostnader räknas andelar, kassa och
kontrollsumma om före godkännande.
[Portföljmotorns öppningsfall](../../src/simulation/paper_portfolio_month.py).

## Likviditet och risk

Tre lika stora bruttomånadsbelopp ger **64 993,89 kr**. I känslighetsprovet
fördubblas beloppet till **129 987,78 kr**, med noll premieinbetalningar,
noll intäkter från fondförsäljningar och utan reserverade öppningsköp.
Bruttobeloppet bär pensionsnetto och innehållen skatt en gång. Övriga
skatteförfall, kostnader och tillkommande betalningar behöver tas in i en
daterad prognos när uppgifterna finns. Fördubblingen är ett valt
provantagande och anger inget utfall för de sju öppna ärendena.

| Start-NAV | Fri kassa vid 15 % | Marginal mot tre kända månadsbelopp | Marginal i känslighetsprovet |
| ---: | ---: | ---: | ---: |
| 500 000,00 kr | 75 000,00 kr | 10 006,11 kr | −54 987,78 kr |
| 750 000,00 kr | 112 500,00 kr | 47 506,11 kr | −17 487,78 kr |
| **1 000 000,00 kr** | **150 000,00 kr** | **85 006,11 kr** | **20 012,22 kr** |

Vid 15 % fri kassa kräver känslighetsprovet minst **866 585,20 kr** i
start-NAV. Därför föreslås ett jämnt testbelopp på 1 miljon kr. Ingen
fondlikvid räknas som tillgänglig i provet, vilket även prövar betalning
med egen kassa om fondlikviden fördröjs. Om den daterade prognosen eller
köpreservationer gör att fri kassa hamnar under det högsta av 5 % av NAV
och tremånadersbehovet ska öppningsbilden omprövas.

I den befintliga syntetiska riskmodellen gav förslaget **14,2815 %**
kombinerad marknadsförlust och inga limitbrott. Referensportföljen
55/25/10/10 gav **17,3275 %**, över utkastets varningsgräns på 15 %.
Räntedelen har fyra års modifierad duration i modellen. Utfallet gäller
modellens syntetiska ränte-, kredit- och valutaunderlag. Beståndets
åtagandeflöden och nettoräntekänslighet återstår att analysera inför en
beståndskopplad portfölj.
[Projektets stressmodell](../../src/capital/order_risk.py) ·
[Likviditetskrav och stress i riktlinjeutkastet](../../05_styrdokument/03_riktlinjer/placeringsriktlinje.md#7-likviditet-alm-och-stress).

## Beslut och nästa leverans

1. **Operatören** har godkänt startfinansieringen och allokeringen för
   det fristående provet. Finansieringskvittot anger scenario-id och
   beslutsreferens.
2. **Kapitalförvaltningen** låser simulerade öppningskurser, kvittenser och
   kassabrygga. Riskfunktionen granskar prognos och stresstest. Aktuarien
   bedömer vilket beståndsunderlag som krävs för en framtida koppling.
3. **Första manuella läsperioden** genomförs enligt decemberplanen när
   källorna har täckning till och med 2026-12-31 och underlaget är godkänt.
   En första verksamhetsskrivning i Lakebase beslutas separat.

## Utfört öppningsprov 2026-12-07

Efter operatörens godkännande öppnades det fristående scenariot
`d7-sim-2026-12` i en isolerad SQLite-databas. Finansieringskvittot binder
den syntetiska miljonen till scenariot. Tre deklarerade syntetiska
öppningsköp på sammanlagt **850 000,00 kr** avvecklades på simulerad
likviddag **2026-11-30**. Före likviddagen visade portföljboken
**850 000,00 kr** i köp att betala och **150 000,00 kr** i fri kassa.

En ny skrivskyddad öppning av provdatabasen verifierade **1 000 000,00 kr**
i NAV, **150 000,00 kr** i fri kassa och noll oavvecklade köp. Den
kombinerade syntetiska marknadsstressen var **14,2815 %**. Marginalen
vid dubbla kända pensionsbelopp i tre månader var **20 012,22 kr**.

Det lokala öppningskvittot sparades i körning `20261207T184017Z`.
Underlagets SHA-256 är
`16f0317b6c34225b1cec85642d69cc1ec1bd678b2507a27671ef36a6b95f4418`.
