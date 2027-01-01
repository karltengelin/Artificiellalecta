# Bevakning, källversion och övergång

> Sammanställning 2026-10-11. PR-032 och [källregistret](../kallregister.md).

Källorna är versionsidentifierade länkar, avsnitt och kontrolldatum.
SCB-tabellen är sparad lokalt; övriga fulltexter påstås inte vara arkiverade.
Kontrollera ändringsregister/giltighetsbestämmelse, inte bara senaste rubrikdatum.

Bolaget väljer följande dokumentrutin:
1. Inför varje årsskifte: fastställ IBB, SLR/avkastningsskattesats, pensions-
   skattetabell/kolumn, SINK och svensk bankkalender för det nya året.
2. Inför ny produkt-/AI-version: kontrollera relevanta avtals- och
   författningsutgåvor och vilka befintliga rättigheter som berörs.
3. Vid identifierad ändring: spara gammal/ny källa, giltighetsdag, egen
   tolkning, berörda PR/villkor/parametrar och ekonomisk konsekvens.
4. Samlat införandebeslut och kundinformation före verkställighet.
   Historiska garantidelar och ekonomiska rättigheter bevaras.
5. Byggsessionen kompletterar med kod-/testkoppling och återställningsplan
   enligt [regelförändringsflödet](../../02_system/Agentsystem/regelförändringsflöde.md).

Ingen ny källversion får tyst flytta dagens regler bakåt till mockhistorik.
Importerad faktiskt äldre rätt kräver sin verkliga grund. Syntetisk
SIM-HIST får användas enbart i uttryckligt omgenererat demo-scenario.

Föreslaget dokumentdemo är en årsväxling av IBB: källa → parameter →
berörd premie och information med oförändrad historisk garanti.
Det kräver inte att vi hittar på en pensionsåldersändring.
Det automatiserade agentflödet byggs i en senare session.

## Årsskiftet 2026/2027

> **Kontrollerat:** 2027-01-01 mot utgivarnas egna sidor. Lakebase är inte läst, så kolumnen *I repot* säger
> inget om vad som är infört där. Att införa ett värde i Lakebase är ett eget steg med backup och Karls OK.

### Parametrarna i punkt 1

| Parameter | Värde 2027 | Källa | I repot | Status och när den behövs |
|---|---|---|---|---|
| Inkomstbasbelopp | 86 600 kr. Brytpunkter 54 125 och 216 500 kr per månad | [SFS 2026:1870](https://svenskforfattningssamling.se/doc/20261870.html) 1 §, publicerad 2026-11-17, i kraft 2027-01-01 | Källregistret, parameterregistret, regelverket och `seed_base_amounts.py` | **Verifierad.** Behövs i Lakebase före första premieperioden 2027. Intaget för januari planeras till 2027-02-08 |
| Genomsnittlig SLR för 2026, som ger `customer_tax_rate` 2027 | Öppen | Skatteverket anger "ännu ej fastställd" ([belopp och procent 2027](https://www.skatteverket.se/privat/skatter/beloppochprocent/2027.4.259bdaed1a2157281e36c1.html)) | Markerad som öppen | **Öppen.** Behövs före januaristängningen. Läggs in med `schedule_customer_tax_rate`, som kräver godkännande. Novemberräntan 2,88 % är ett annat mått och får inte användas |
| Skattetabell för huvudinkomst | SKVFS 2026:19, publicerad | [Skatteverkets skattetabeller](https://www.skatteverket.se/foretag/arbetsgivare/arbetsgivaravgifterochskatteavdrag/skattetabeller.4.96cca41179bad4b1aa8a46.html) | Saknas, liksom tabellen för 2026 | **Publicerad, inte införd.** Behövs när någon pensionär har huvudinkomst. Ingen har det i dag |
| Pensionskolumn | 2 för födda 1959 eller tidigare, annars 6. Samma gräns som 2026 | [Så läser du skattetabellen](https://www.skatteverket.se/privat/skatter/arbeteochinkomst/askattsedelochskattetabeller/salaserdutabellen.4.319dc1451507f2f99e875f.html) | Koden kontrollerar bara kolumnen för 2026 (`payout_orders.py`) | **Verifierad, kontroll för 2027 saknas.** Den tidigare aviserade nya kolumnen infördes inte |
| Sidoinkomst | 30 %. Inget avdrag under 1 000 kr per år | Samma sida | `SIDE_RATE` i `payout_tax.py` | **Verifierad, oförändrad** |
| SINK | 20 % | [Belopp och procent 2027](https://www.skatteverket.se/privat/skatter/beloppochprocent/2027.4.259bdaed1a2157281e36c1.html) | Källregistret och parameterregistret. Koden tar satsen ur mottagarens beslut | **Verifierad.** Inget att införa |
| Bankkalender | 16 helgdagar och aftnar, 8 av dem på vardagar | [Bankföreningens lista 2027](https://www.financesweden.se/for-bankkunder/oevriga-fragor/bankfria-helgdagar-2026-och-2027/) | Räknas fram i `bank_calendar.py` | **Verifierad.** Alla vardagar stämmer med listan. Listans påskafton och pingstafton är lördagar |

### Utanför punkt 1

| Uppgift | Läge 2027 | Följd |
|---|---|---|
| Referensränta första halvåret | 2,00 % ([Riksbanken](https://www.riksbank.se/sv/statistik/rantor-och-valutakurser/referensranta/)), vilket ger 10,00 % dröjsmålsränta enligt räntelagen 6 § | Ingen kod räknar dröjsmålsränta i dag. Kontrolleras på nytt inför 2027-07-01 |
| ITP1:s premiesatser och åldrar | Oförändrade under 2027 | Inget att införa |
| ITP1 från 2028-01-01 | Parterna har [avtalat](https://www.ptk.se/kollektivavtal/pension-och-forsakring/itp-avtalet/) om premier från 24 till 67 år, i stället för 25 till 66. Avtalet antogs senast 2026-11-13 | **Verklig regeländring enligt punkt 3.** Avtalstexten är inte granskad och inget är ändrat. Förväxla den inte med den fiktiva källan K-SIM-ITP-2027 |
| Prisbasbelopp | 59 600 kr enligt Skatteverket | Används inte av ålderspensionspremien |
