# Paket D steg 7 – fristående helprov för december

**2026-12-07 · Verifierat lokalt med syntetiska decemberkällor.**

Öppningsportföljen `d7-sim-2026-12` prövades från verifierad
finansieringskvittens genom avstämning, låst månadsrapport, rättelse och
återställning. Det fristående provet använder en fiktiv miljon i testkassa.
Den vanliga försäkringsfinansieringen följer sitt befintliga kontrakt.
Avkastning från ett fristående prov spärras vid begäran om AVK-förslag.
[Driftplan för steg 7](KAPITALPAKET_STEG_7.md).

## Manuell körning

Använd projektets Pythonmiljö och en lokal kopia av portföljdatabasen.
Källpaketet är en UTF-8-fil med `body` och `checksum`. Kontrollsumman är
projektets kanoniska SHA-256 av `body`. Paketet anger `period` som första
dag i månaden, `scenario`, portföljens oförändrade `funding_receipt`,
depåns `opening` och `closing`, kursmärken i `marks`, kassaflöden i
`flows` samt referenserna `premium`, `pension`, `tax`, `prices` och
`cutoff` i `sources`. Kursmärken, flöden och depåbilder följer samma
format som [det frysta månadsunderlaget från steg 6](../../data/examples/capital_month_2026_11.json).
En tom flödeslista kräver också låsta källreferenser.
Om marknaden är stängd på periodens sista dag anges den kursdag som
källan faktiskt täcker i `price_date` och den låsta kunskapstiden i
`known_at`. Periodens värderingspunkt ligger kvar på stoppdagen.

```powershell
python scripts/simulation/close_standalone_capital_month.py portfolj.sqlite3 kallpaket.json manad-v1.json
python scripts/simulation/replay_capital_month.py manad-v1.json

python scripts/simulation/close_standalone_capital_month.py portfolj.sqlite3 rattat-kallpaket.json manad-v2.json --previous manad-v1.json --correction 'Rättad stängningskurs'
python scripts/simulation/replay_capital_month.py manad-v2.json --previous manad-v1.json
```

Stängningsskriptet öppnar SQLite-kopian skrivskyddat och kräver en ny
sökväg för resultatet. Finansieringskvittot ska matcha värdena i portföljen
och sin egen kontrollsumma. Varje rättelse bevarar kvittot och länkar
till föregående månadsversions kontrollsumma.

Vid paus bevarar köransvarig den senaste låsta källbilden, portföljkopian
och rapporten. Vid återstart verifieras kopiorna och körningen upprepas
till en ny filsökväg. Operatören granskar avvikelsen och godkänner
återstart före fortsatt drift. Om en källa rättas används
rättelsevägen med en ny källversion.

## Provresultat

| Prov | Resultat |
| --- | --- |
| Full körning på syntetiskt decemberunderlag | Ingående NAV 1 000 000,00 kr. Prisförändring +10 900,00 kr och externa nettoflöden +5 000,00 kr gav utgående NAV 1 015 900,00 kr och fri kassa 155 000,00 kr. Oförklarad differens 0,00 kr. Tidsviktad avkastning +1,07916894 %. |
| Avvikelsestopp | Saknad kurs, ett öres kassadifferens och ändrat finansieringskvitto stoppade körningen före utdata. En omkörning med samma filsökväg nekades. |
| Rättelse | En rättad syntetisk slutkurs gav en ny version med utgående NAV 1 018 000,00 kr och länk till version 1. Båda versionerna återspelades. |
| Återställning | Portföljkopian och det låsta källpaketet återställdes i en egen katalog. Omkörningen gav byteidentisk rapport. Den ursprungliga SQLite-filen behöll samma SHA-256. |
| Beroenden | Novemberunderlaget från steg 6 återspelades med sin ursprungliga kontrollsumma. Ett fristående månadsunderlag kan inte skapa ett AVK-förslag. |

Lokalt provkvitto `20261207T185138Z`.
Decemberprovet, version 1, har kontrollsumma
`a403914cdb2b499941193f69619ad28ef27554f66daea8fcc368713c86c6b5fd`.
Version 2 har kontrollsumma
`c6c8f53727c480fe479743f18e5ce26e91407dd8a82ad486902aae817691cd98`.

## Första läsperioden

Verksamhetsavstämningen följer driftplanens stoppunkt **31 december 2026**
och sker tidigast efter ordinarie stängning. Köransvarig använder
godkänd depåbild, slutliga kursversioner och avstämda kvittenser. Operatören
granskar resultatet och paus- och återställningsrutinen. Ett första
verksamhetsskrivsteg i Lakebase har en egen beslutspunkt.
