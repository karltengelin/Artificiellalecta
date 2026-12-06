# Paket D steg 4 – kapitalteamets agentberedning

## Operatörens arbetsväg

Öppna **Kapitalförvaltning** i Demo, starta från rapporten eller med en
bolagsfråga och välj **Ge uppdraget till kapitalteamet**. Beställningen låser
källversion, kunskapstid och kursdag. Portföljledaren beställer analysen av
aktieanalytikern. Specialisten jämför rapporterna och lämnar ett versionsbundet
tesutkast när källrätten medger det. Portföljledaren bedömer exponering,
likviditet, risk och uppföljning. Ett eventuellt orderutkast gäller den
separata syntetiska orderportföljen.

Öppna analysen och spara ställningstagandet för granskning i kapitalytan.
Vid godkänt ställningstagande kan operatören öppna det länkade orderprovet.
Det beräknar villkor och risk på nytt och använder steg 3:s separata
ordergranskning och kvittenser. Operatörens verifierade session bär både
granskningsbeslutet och ett eventuellt orderbeslut.

Välj **Ta över uppdraget** för att fortsätta när beredningen väntar eller har
avbrutits. Uppdragets källversion, sparade utkast och journaler kan öppnas
igen. Vid ny källversion krävs en ny beräkning på den aktuella versionen
före nytt ställningstagande. Om en process stängs mitt i en körning visar
historiken när arbetet senast reserverades och om journalen öppnades.
Övertagandet spärrar vidare skrivning från den gamla körningen.

## Källrätt och körning

Atlas Copcos rapportnoteringar i originalpaketet har lokal mänsklig källrätt.
Med originalpaketet kan specialisten beräkna de syntetiska kursmåtten med
samma kod som operatören. Operatören tar över rapporttolkningen. Hela
agentvägen provas med en separat låst, syntetisk version i testmiljön.
En källansvarig använder den befintliga källimporten för ett nytt källpaket
med verifierad modellrätt.

`portfolio_manager_agent` och `equity_analyst_agent` körs i den gemensamma
harnessen. Kapitalteamets beställare och delegerare binder barnets egna
poddar till uppdraget. Båda körningarna delar en rotbudget med tak på
0,65 USD och 180 sekunder. Körspåret visar rot- och barnkörningarnas
verktyg, status och samlade kostnad. Arbetsjournalen ligger i det befintliga
lokala kapitalarkivet, och körjournalerna ligger i `logs/<kapitalarkivets
namn>.agent_runs/` bredvid arkivet. [Steg 5](KAPITALPAKET_STEG_5.md) beskriver Fråga bolaget och engångsbevakningen.

[Skillkontrakt](../../03_skills/data/kapitalanalys.md) ·
[Källpaketet](KAPITALPAKET_STEG_0_1.md) · [Orderprovet](KAPITALPAKET_STEG_3.md)

## Verifiering

| Prov | Kontrollerat utfall |
| --- | --- |
| Samma beräkning | Identisk versionsreferens, resultat- och kassaflödesförändring, P/E 30,33 respektive 36,40, nettoavkastning och jämförelseavkastning på den syntetiska versionen. De tillåtna kursmåtten matchar även för originalpaketet. |
| Portfölj och order | Orderutkastets villkor och före-/eftervärden matchar när operatören bereder motsvarande order i domänen. Orderjournalen förblir tom tills operatören lämnar förslaget. |
| Mandat och delegering | Barnet ser sina egna tre verktyg. Resursbyte, direkt specialistbeställning, och full rapportläsning från teamledaren avvisas. En upprepad beställning återanvänder barnets kvittens och räknar barnets kostnad en gång. |
| Väntan och övertagande | Paus efter sparad tes, specialistens budgetstopp och omstart efter avbrott bevarar historiken. Operatören kan ta över utan att ändra äldre händelser eller körjournal. Originalkällornas rapportnoteringar kommer aldrig in i det skriptade modellanropet. |
| Webb | Certa-session och direktlänk prövades i webbprovet. Chrome visade vänteläget vid 390 pixlars bredd utan horisontell rullning. Övertagandeknappen nåddes med Tab och aktiverades med Enter. |

Kapitalgruppen kördes med `scripts/testing/run_tests.py --suite capital --run`
och gav 157 godkända prov. Det riktade urvalet för delegering, gateway,
skillkatalog och kapitaluppdrag gav 78 godkända prov, med 463 bortvalda
i samma urval. Helprovet (`--all --run`) efter synk med `d455d53` gav
2 131 godkända prov och 148 bortvalda Postgres-prov. Nästa synk, med
`4444c0f`, tog in dokumentation och ett körskript för E_min.
Körverktygens grupp gav 149 godkända prov efter den synken.
Agentproven använder skriptad modell i lokal SQLite-demo. Ett separat prov
mot riktig modell på rapportkällorna kräver ett källpaket med verifierade
modellrättigheter.
