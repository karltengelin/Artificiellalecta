# Paket D steg 2 – manuellt rapportarbete

> Projekt 5 · Lokal Demo · Diagnostisk paper trading

[Rapportfallet och källrättigheterna](KAPITALPAKET_STEG_0_1.md) ·
[Designstoppets verifieringsfall](KAPITALPAKET_DESIGNSTOPP.md#8-verifieringsfall)

## Kör Atlas Copco-fallet

Starta webbplattformen från reporoten med projektets Pythonmiljö. Logga in i
Certa som kapitalförvaltare eller operatör och välj **Kapitalförvaltning →
Rapportanalys** i sidomenyn. Kapitalförvaltaren landar i samtalet med
portföljförvaltningsagenten och kan även öppna sidochatten i rapportvyn.

```powershell
python scripts/web/start_ui.py --db demo --no-actuary-workspace --no-company-orchestrator
```

Arbetsytan finns på `/team/kapital` i Demo. Kapitalförvaltaren kan starta och
spara egna analyser. Portföljställningstaganden, agentberedning, granskning
och källimport görs med operatörens konto i det befintliga rapportflödet.
Sidomenyn leder även till morgonbevakningen och den gemensamma simulerade
orderjournalen, där kapitalförvaltaren kan lägga orderförslag för operatörens beslut.
Försäkringens demofil avgör var kapitalets separata lokala SQLite-arkiv ligger. Standardfilen
är `data/handlaggare_demo.capital.db`. Med en alternativ `--demo-fil` används
motsvarande syskonfil med ändelsen `.capital.db`. Arkivet innehåller
källversioner och arbetsjournalen. Försäkringens demofils återställning omfattar
försäkringens fil. Välj en egen demofil med tillhörande kapitalarkiv för ett
fristående prov. [Operatörsinloggning](../../02_system/operator_inloggning.md)

1. Starta från Q3-rapporten eller skriv en egen fråga om den. Bolagsakten visar
   Q3 och Q2 med källställe, publiceringstid, rapportton, utsikter, rörelseresultat
   och operativt kassaflöde. Förhandsöversikten fungerar före första sparade
   analysen.
2. Beräkna och spara analysen som analytiker. Dokumentera observation, tes,
   huvudinvändning, vad som skulle ändra bedömningen och varför
   vinstantagandena valts. Analysen visar stängningskursens datum, B-aktiens P/E
   på följande tolv månaders prognostiserade EPS samt totalavkastning jämfört
   med den syntetiska svenska jämförelseserien för samma SEK-period.
   Känslighetstabellen visar hur P/E i båda scenarierna ändras om kursen är
   10 % lägre eller högre. Beräkningen använder den sparade analysens kurs
   och vinstprognoser. Aktieanalytikeragentens beräkningsverktyg ger samma
   tre prisnivåer inom källpaketets modellrättigheter.
3. Öppna **Portfölj och beslut**. Bedöm den syntetiska portföljbilden och den
   fria kassan. Förvaltaren kan föreslå **Behåll** eller **Bevaka** med
   motivering och en daterad bevakningspunkt. Exponeringen mot Atlas Copco
   visas som ej verifierad när beslutsunderlaget saknar aktuell genomlysning.
4. Operatören granskar käll-, analys- och förslagsversionerna och godkänner
   ställningstagandet eller återremitterar det med en anteckning. Samma
   verifierade operatör utför rollerna i denna demo. Journalen anger
   verksamhetsroll vid varje överlämning. Oberoende granskning förutsätter
   separata personer.
5. Återöppna via **Mina uppdrag**. Analysversioner kan öppnas och jämföras i
   **Historik**. Ny tes eller nytt antagande sparas som en ny arbetsversion.
   Ett väntande förslag på äldre källversion behöver ny beredning.
   Genomförda granskningar kan läsas i sitt ursprungliga sammanhang.

Som källansvarig kan operatören ladda upp en rättighetssäkrad JSON-version i
**Källpaket och kurstäckning**. Följ manifestreglerna från steg 1.
Kontrollsumman gäller filens bytes, och rättelsen länkar till den senaste
versionen. Kunskapstid, kursperiod och jämförelseserie kan anges i analysen.
Den historiska fondraden från juni blir synlig från sin dokumenterade
kunskapsdag i november. Analysens standardtid gäller rapportsläppet i
oktober.

## Kontrollvärden

- Rapporten anger 9 950 Mkr i rörelseresultat och 8 728 Mkr i operativt
  kassaflöde. Utsikterna är oförändrade från Q2 trots organisk orderökning
  i årstakt. Q3-fallets frysta föregående prognos är en uttryckligt syntetisk
  EPS på 5,80 kr för oktober 2026–september 2027, daterad före rapportsläppet.
- Vid syntetisk kurs 182,00 kr den 21 oktober ger bas-EPS 6,00 kr P/E 30,33
  och ned-EPS 5,00 kr P/E 36,40. B-aktiens totalavkastning i provet 16–21
  oktober är +2,53 %, jämfört med +1,00 % för den syntetiska indexserien.
  Negativ eller nära noll EPS ger en förklarad markering för P/E.
- Portföljbilden har ett NAV på 100 000 kr, varav 10 000 kr är fri kassa.
  **Behåll** och **Bevaka** är diagnostiska ställningstaganden med
  SD-KAP-001 v0.1 som testreferens. Pris, risk och underliggande exponering
  medger endast bedömning i detta testfall.

## Verifiering och gräns mot nästa steg

Proven för steg 2 täcker källspår och beräkning (4), manuellt arbetsflöde och
paus/omprövning (5–6), behörig direktläsning och skyddade formulär (10),
ton och prognos (20), kursperiod och avkastning (21) samt portföljbild och
daterad bevakningspunkt (22). Split, utdelning, separata kostnader och den
historiska demomånaden använder samma beräknings- och regressionsprov som i
steg 1.

```powershell
python scripts/testing/run_tests.py --changed --base origin/main --run
```

Webbprovet använder en separat SQLite-fil och ett syntetiskt Certa-konto.
Rapport → sparad analys → förslag → granskning är provat med tangentbord i
Chromium vid 390 pixlars vybredd. Diagnostiska orderförslag, risk och likvid finns i [steg 3](KAPITALPAKET_STEG_3.md).
Agentprofiler, bevakning och routing från **Fråga bolaget** har egna byggsteg.
