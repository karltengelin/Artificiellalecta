# K15 · Första interna verksamhetsrapporten för december 2026

**Beställare** Karl. **Ansvar** 00 samordnar, BI förbereder mått och
rapportutkast, 02 styrker driftunderlag. Vid C5 väljer orkestratören själv
relevanta team. [Programstatus](programstatus.md#kriterier) är statuskälla.

## Uppdrag att ge en separat session nu

> Förbered ledningens decemberrapport för Certa. Utgå från den bokförda
> försäkringsmånaden 1–31 december 2026. Förklara varför kundkapitalet
> förändrades, vad som återstår att reglera och vilka beslut ledningen
> behöver fatta i januari. Visa vilka belopp som är bokförda, vilka som är
> prognoser och vad underlaget ännu inte räcker till för att säga.
>
> Läs projektreglerna och [stängningsbelägget](programstatus.md#decemberstängning-2026).
> Arbeta från aktuell main i egen arbetskopia. Använd redan tillgängliga
> aggregerade belägg. Leverera ett kort rapportutkast i Markdown, en
> källtabell och en lista över saknade uppgifter och ansvariga i svaret.
> Ingen ny driftanslutning, kunddataexport, kodändring eller betald
> modellkörning ingår. Be 00 samordna eventuella kompletteringar med 02.

### Frågor som rapporten ska besvara

| Ledningsfråga | Underlag och kontroll |
|---|---|
| Vilka omfattas? | Beståndsbild per 31 december. Ange urval och skilj alla arbetsgivare från dem som deltar i kalender B. Använd inte ett odaterat nuläge som månadsslut. |
| Vad förklarar kapitalförändringen? | Stängningsjournal och AVK-version. Visa ingående kapital, avkastning, avgift, skatt, premier, pensionsdebitering och utgående kapital i en avstämningsbar tabell. Redovisa garantier i kr/mån separat från kapital i kr. |
| Vilka premier hör hit? | Följ december månads mottagna betalningar till kvitton och allokeringar. Ange löneperioderna. Förklara varför den oreglerade överbetalningen inte ingår. |
| Vilka pensioner ska betalas? | Stäm av fem anspråk mot betalningsskulden. Visa [januariplanen](programstatus.md#ap10-standardflödet-etapp-2) separat. Bankkvitto krävs för påstående om genomförd betalning. |
| Hur ser bolagets marginal ut? | Bolagskonto och [A8](programstatus.md#ap14-alm-och-solvens) med värderingsdag, version och granskningsstatus. Särredovisa intern buffert och eventuell solvensanalys. |
| Vad kräver åtgärd? | Ärenden, avstämningskonto och SF10-kvitton. Skilj händelser efter periodens slut från decemberutfall. Ange nästa beslut, ansvarig och tidpunkt. |
| Vad gjorde agenterna och vad kostade det? | Använd behöriga körspår och [FinOps](programstatus.md#ap4-finops). Visa täckning, uppskattningar och faktisk debitering var för sig. Ange okänt vid luckor. |

Följ [A8-BI-1 och A8-BI-2](oppna_bolagsuppdrag.md#a8-och-bi). Visa
förändringen mot november i decemberutfallet. Lägg möjliga pensionsstarter
i en separat framåtblick. Ange vad som återstår att förklara eller verifiera.

Källtabellen ska för varje nyckeltal ange mått, period eller avstämningsdag,
värde, enhet, källa, version eller kvitto, beräkningsregel och osäkerhet.
Hänvisa till underlaget utan personuppgifter. Markera saknade källor och
visa vilka slutsatser de hindrar. Håll rapporten till försäkringsdriften.
En resultat- och balansräkning kräver ytterligare redovisningsunderlag.

## Verksamhetsprov vid C5

Följ [C5:s förutsättningar](oppna_bolagsuppdrag.md#integration), inklusive
verifierade behörigheter, beslutade drift- och modellmandat samt avstämd
budget. Återanvänd [rapportstödet](../src/reporting/report.py) och
[Digital klarhet](../06_design/digital_klarhet.html). Ge bara följande
fråga till bolagsorkestratören i ordinarie arbetsyta, utan facit eller
förvald teamlista.

> Ta fram ledningens månadsrapport för december 2026 ur våra stängda
> underlag. Förklara kapitalförändringen, premieflödet, pensionsskulden,
> bufferten och öppna avvikelser. Visa källor, osäkerheter och vilka
> beslut jag behöver fatta härnäst.

### Oberoende kontroll efter leverans

1. Kontrollera att månad, bokningsversion och granskningssumma matchar
   [decemberkvittot](programstatus.md#decemberstängning-2026). Jämför
   varje post i kapitaltabellen på öret. Förändringen ska vara
   +179 465,60 kr. Kontrollera även tecken, period och enhet.
2. Kontrollera att [70 335,27 kr för november](../scripts/simulation/period_2026_11/RAPPORT.md)
   och [16 754,36 kr i rester från oktober](../scripts/simulation/paket_b_steg9/RAPPORT.md)
   tillsammans förklarar 87 089,63 kr. Varken överbetalningen
   eller decemberlönen får öka beloppet. Dra inte av pensionsskulden igen.
3. Kontrollera att saknade underlag inte blivit nollor, att en plan inte
   beskrivs som betalning och att en sparad kontroll inte framställs som
   granskad utan granskningsbeslut. Återför avvikelser till rätt team.
4. Spara rapportreferens, period, körnings-id, källversioner, kostnad,
   eventuella luckor och Karls granskning i godkänd miljö. Hänvisa från
   programstatus utan att kopiera rådata. Dokumentera saknad läsväg
   om en uppgift inte går att nå inom mandatet.

Upprepa efter januaristängningen med januari som egen period och förklara
skillnaderna mot december. K15 kräver två källbundna rapporter framtagna
genom orkestratören ur Lakebase. Utkast, manuella avstämningar och
förhandsmiljöprov räcker inte för att markera kriteriet uppfyllt.
