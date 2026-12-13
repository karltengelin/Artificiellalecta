# SD-KAP-SIM-001 – Mandat för aktiv simulerad kapitalförvaltning

**Version:** 0.1. **Status:** beslutsunderlag och provpolicy i Certa Test.

**Portfölj:** `CERTA-SIM-AKTIV-01` i Lakebase `svc_test`.

**Beslutsunderlag:** Operatören godkände startfördelningen och beställde testbokningen i Codex-chatten den 13 december 2026.

Provpolicyn kompletterar [placeringsriktlinjen SD-KAP-001](placeringsriktlinje.md) för det fristående testscenariot. Syftet är att prova hur en kapitalförvaltare bereder en aktieaffär, hur operatören fattar beslut och hur avslut och likvid påverkar journalen. Testet använder syntetiska kurser, innehavsprofiler, kassaramar och affärer.

## Startfördelning

| Tillgång | ISIN | Kr | Andel av NAV |
| --- | --- | ---: | ---: |
| AMF Räntefond Lång | SE0000739187 | 500 000 | 50,0 % |
| AMF Aktiefond Global | SE0000862278 | 225 000 | 22,5 % |
| AMF Aktiefond Sverige | SE0000739195 | 25 000 | 2,5 % |
| Atlas Copco B | SE0017486897 | 25 000 | 2,5 % |
| Volvo B | SE0000115446 | 25 000 | 2,5 % |
| SEB A | SE0000148884 | 25 000 | 2,5 % |
| Swedish Orphan Biovitrum (Sobi) | SE0000872095 | 25 000 | 2,5 % |
| Fri kassa | | 150 000 | 15,0 % |
| **NAV** | | **1 000 000** | **100,0 %** |

[Bokat öppningsunderlag](../../data/examples/capital_active_portfolio.json). De syntetiska aktiekurserna är 100 kr och öppningen innehåller 250 hela aktier per serie. De daterade fondrapporterna i bolagsvyn används för historisk genomlysning. Orderprovet har egna syntetiska fondprofiler för att kontrollera emittentöverlagring och stress utan att behandla historiska fondrader som aktuella.

## Beslutsrätt och orderflöde

1. Kapitalförvaltaren väljer en av de fyra serierna, köp eller sälj, helt antal, beslutsdag och en motivering. Certa räknar på kassa, kostnad, koncentration, stress, affärsdag och likviddag samt låser orderversionen med en kontrollsumma.
2. En separat operatör granskar förslaget i **Kapital → Köp och sälj**, anger skäl och väljer godkänn eller avslå. Godkännande reserverar köputrymme. En godkänd order kan återkallas.
3. Operatören bokar därefter ett separat simulerat avslut. Samma orderversion och riskkontroller prövas igen. Olika beslut, aktörer, kursunderlag, status och likviddag journalförs. Kapitalförvaltaren och agenten har ingen väg för operatörsåtgärder.
4. Nästa bankdag är modellerad affärsdag och avvecklingsmodellen är två bankdagar senare. Oavvecklade försäljningar får inte finansiera köp. Det första provet har högst en utestående order i taget.

## Riskram för provet

- Fri kassa efter högsta köpreservation ska vara minst 100 000 kr.
- Direktägda svenska aktier får uppgå till högst 12,5 % av NAV, med högst 3 % per aktieserie. Svenska aktiefonder och direktaktier ingår i den svenska aktiedelen.
- Allokeringsintervallen från SD-KAP-001 används i provmotorn. Emittentgränsen är 5 % och gruppgränsen 10 %, med direkt och indirekt exponering summerad. Därutöver kontrolleras fondandel, valuta, likviditet, räntedel och stress. Simulerat courtage är 0,10 %.
- Den låsta provkalendern löper 11 december 2026 till 29 januari 2027. Provdagens kurser är syntetiska och kända vid respektive simulerad beslutstid och avslutstid. Order stoppas när beslutsunderlaget eller en obligatorisk kontroll saknas eller när en limit överskrids.
- Ett senare antagande för ordinarie simulerad förvaltning behöver ta ställning till SD-KAP-001, giltighetsdag, godkänd instrumentlista, aktuella källor och rättigheter, investeringsprövning och ägarstyrning.

## Införande i test

Öppningen ligger i det egna schemat `certa_aktiv_v1` i `svc_test`. Körskriptet verifierar testdatabasen och backupen före en atomär bokning. Starta Certa från en worktree med `scripts/preview/start_preview.py`, `KAPITAL_ORDERPROV=true` och testanslutningen `SERVICES_TEST_POSTGRES_URL`. AP9 förseglar processen och läser den ordinarie kopian i `forhandsmiljo`. Kapitalets orderflöde läser och skriver i sitt eget testschema `certa_aktiv_v1`. Operatörens och kapitalförvaltarens separata Certa-konton används. Vyn **Köp och sälj** visar löpande positioner och orderjournal. Översikt och Innehav utgår från den avstämda öppningsbilden tills ett godkänt periodunderlag publiceras.
