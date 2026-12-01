# Paket D steg 3 – order, risk och likvid

> Projekt 5 · Lokal Demo · Diagnostisk paper trading

[Byggordning och verifieringsfall](KAPITALPAKET_DESIGNSTOPP.md#8-verifieringsfall) ·
[Manuell rapportarbetsyta](KAPITALPAKET_STEG_2.md) ·
[Placeringsriktlinjen SD-KAP-001 v0.1](../../05_styrdokument/03_riktlinjer/placeringsriktlinje.md)

## Kör orderprovet

Starta projektets webb i Demo med befintlig Certa-inloggning.

```powershell
python scripts/web/start_ui.py --db demo --no-actuary-workspace --no-company-orchestrator
```

Välj **Kapitalförvaltning → Order och likvid**. Orderjournalen öppnas på
`/team/kapital/order`. Den använder kapitalytans SQLite-arkiv bredvid
försäkringens demofil. Normalfilen är `data/handlaggare_demo.capital.db`.
Använd en egen demofil med tillhörande kapitalarkiv när du vill börja med
en ny orderjournal. Direktlänkar och skrivformulär kräver en verifierad
operatörssession i Demo. Samma operatör kan utföra förvaltarens och
operatörens roller i provet. Journalen anger rollen för varje steg.

1. Välj **Ombalansering**, förslagsdag 26 oktober 2026 och en motivering.
   Vyn visar beslutskurs, andelar, pris- och kassagränser, kostnad samt
   risk och likviditet före och efter den beräknade affären.
2. Godkänn den öppna orderversionen med en motivering. Vyn visar reserverad
   kassa. En granskad rapportanalys kan bifogas via sitt godkända
   ställningstagande på arbetsytan i steg 2.
3. Välj **Pröva och boka simulerat avslut**. UI-steget flyttar provet till
   affärsdagens publicerade kurs. Det öppnar tre avslut med kostnad,
   affärsdag, kurstid, likviddag, förslags- och granskningsreferenser.
4. Öppna **Visa kassan på likviddagen**. Säljfordran och köpskulden är
   noll och fri kassa är 9 692,87 kr i det här provet.
5. För ett rättelseprov, öppna den senaste bokade gruppen. Välj
   **Rätta bokning före likviddag**, ange en dag efter utförandet i
   provets tidsföljd och en motivering. Läs originalkvittensen och
   rättelsen i samma grupp. **Förbered ersättande ordergrupp** binder
   nästa förslag till rättelsen och kräver en ny granskning.

Alla transaktioner gäller tre deklarerade syntetiska fonder och en
fristående portfölj i SEK. Kursunderlaget täcker bankdagar 26 oktober–6
november 2026. Stängnings-NAV observeras kl. 16.30 UTC och blir känt
kl. 17.00 UTC. Godkännandet registreras kl. 12.00 UTC på nästa bankdag och
likviden avvecklas T+2 svenska bankdagar. Affärs- och kunskapstiderna är
simulerade. Journalens registreringstid kommer från serverklockan.
Motorns prisgräns ±2 % och direkta kostnad 0,10 % är provvillkor för
ojusterad NAV. Underlaget deklarerar tom fondhändelsekalender för
provperioden. Rapportfallets riktiga bolagskällor och den syntetiska
orderbokens kurser har varsitt versionsspår.

## Kontrollvärden

| Prov | Väntat utfall |
| --- | --- |
| 7. Omarbetning, avslut och rättelse | Förslag 26 oktober, 3 avslut 27 oktober, likvid 29 oktober. Direkta kostnader 9,63 kr. Kvittensen binder gransknings- och orderversion. Rättelse av senaste bokning före likviddag bevarar originalet och återställer positionen från rättelsetidpunkten. Ett ersättande förslag länkar rättelsen. |
| 8. Avveckling | Köpreservation 5 068,08 kr och fri kassa 4 931,92 kr efter godkännande. Efter avslut är NAV 97 015,37 kr, säljfordran 4 661,58 kr, köpskuld 4 968,71 kr och fri kassa 5 031,29 kr. Vid avveckling är NAV samma och fri kassa 9 692,87 kr. |
| 9. Spärrar och omkörning | Köp som kräver oavvecklad försäljning, pris utanför villkoret, ny eller förvärrad hård riskavvikelse, ändrad policy eller saknad risksammansättning stoppar ordergruppen. Samtidiga avslutsanrop lämnar samma kvittens och en bokning. |
| 10. Behörighet | Verifierad session, rätt miljö, roll och kapitalresurs prövas även vid direktanrop. Granskarens och utförarens identiteter förs från session till journal. |
| 11. Avkastning och händelser | Den syntetiska och historiska portföljmånaden har kvar sina facit. Befintliga kontrollprov för utdelning, split och kostnad kör också på samma ordinarie provväg. |

För att pröva försenad säljlikvid, börja i en ny orderjournal. Sälj 50
andelar i den syntetiska globalfonden med förslagsdag 26 oktober och
simulerat avslut 27 oktober. Säljfordran blir 5 719,27 kr. Försök köpa
70 andelar i den syntetiska räntefonden med förslagsdag 27 eller 28
oktober. Båda förslagen stoppas av fri kassa och kassagolvet. Från
likviddagen 29 oktober kan köpet föreslås på nytt och får affärsdag
30 oktober. För en rättelseövning behöver senaste ordergruppen vara
bokad och övriga väntande grupper avgjorda. Provet stöder reversering
före likviddag.

## Riskpolicy och spår

Kapitaldomänens orderjournal återanvänder portföljmotorns NAV,
allokering, ordergränser och likvidaggregering. Orderförslaget innehåller
kontrollsummor för marknadsunderlag, ordervillkor, riskpolicy och
eventuellt länkat rapportuppdrag. Risk och kostnad i förslaget beräknas
med då kända NAV. Vid utförandet körs samma kontroll mot de publicerade
avslutspriserna. Versionskedja, bokning och rättelse skrivs transaktionellt.
En köpskuld minskar disponibel kassa före avveckling. En säljfordran
ingår i NAV och blir disponibel på likviddagen.

Den syntetiska riskpolicyn kontrollerar allokering, fond-, emittent- och
gruppkoncentration, valuta, statsandel, säkerställd kredit, ränteduration,
fondlikviditet, ett kombinerat stressfall och fri kassa. Kassans krav är
det högsta av 5 % av NAV och ett syntetiskt betalningsbehov på 3 000 kr.
Stress över 15 % ger varning och över 20 % utgör ett hårt limitbrott.
Riskminskning vid befintligt brott prövas för en uttryckligt markerad
manuell order och kräver att minst ett befintligt brott minskar och att
inget brott tillkommer eller förvärras. En ändrad policy eller ett ändrat
länkat analysbeslut kräver omprövning. En väntande godkänd order kan
återkallas med motivering.

SD-KAP-001 v0.1 är en testreferens. Ett formellt placeringsmandat kräver
antagen riktlinje, verifierad instrumentlista och dokumenterade
obligatoriska kontroller. Den här leveransen använder syntetisk
genomlysning och ränteduration. Verklig instrumenttäckning, full
likviditetsstress, ALM, beståndsflöden och Lakebase-införande har egna
beroenden och beslut.

```powershell
python scripts/testing/run_tests.py --changed --base origin/main --run
```
