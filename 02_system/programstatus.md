# Programstatus inför driftstart

**Avstämning 1 januari 2027 · main `98f298f` · drift `1201a4d`.**
December är [bokförd och verifierad](#decemberstängning-2026).
Följ upp A8, SF10 under helgen och pensionsunderlaget inför 4 januari.
Förbered [decemberrapporten](uppdrag_k15_december.md) före C5.

**Vecka 8 är tidskritisk.** Bedöm 8 februari om två ordinarie premieperioder
(K3), två stängningar med rapporter (K15) och övriga obligatoriska prov
hinner verifieras. Den andra löneleveransen väntas först på kontrolldagen.
Ett manuellt reservförfarande säkrar inte K3. Kodfrys 15 februari och
genomgång 22–26 februari är mål. Flytta hellre datumet än minska
omfattningen enligt B-065.

[Återstart](#återstart-efter-uppehåll) · [Arbetspaket](#arbetspaket) · [Kriterier](#kriterier) · [Arbetskort](#arbetskort) · [Kalender](#kalender) · [Karl](#karls-beslut-och-kontroller) · [Uppdatering](#uppdatering)

## Återstart efter uppehåll

> **Startmeddelande till Codex eller Claude Code**
>
> Gör en skrivskyddad återstartsavstämning enligt programstatus. Börja med
> verksamhetsdriften. Redovisa vad som har hänt, vad som saknar belägg,
> vilka beslut jag behöver fatta och vilka uppdrag som kan köras parallellt.
> Invänta min avstämning före verksamhetsändringar.

1. **00 · Fastställ nuläget.** Ange dagens affärsdag och senaste verifierade
   revision på `main`. Jämför [arbetskorten](#arbetskort) med grenarna och
   tillgängliga slutrapporter från 01, 02, 03 och Claude. Skilj på pushat,
   mergat och verifierat i drift. Jämför även Windows-uppgiftens lokala
   kod med fjärrens `main`. Uppdatera respektive statusrad vid avstämningen.
2. **02 · Stäm av driften först.** Gå från senaste kvitto till dagens datum
   i [kalendern](#kalender). Kontrollera loggar, schemalagda körningar och
   eventuell `drift/PAUS`. Statusen `Ready` bevisar ingen körning utan inloggning.
   Markera uteblivna eller osäkra steg. Kör inte om gamla steg på antagande.
   Om nya Lakebase-läsningar behövs, stäm av åtkomsten först.
3. **Karl · Prioritera passerade datum.** Utgå från [AP3:s kvitton](#ap3-standardflödet-skarpt).
   Bankdelen för november är klar. Kör inte om den. Håll CASE-000011
   separat. December är stängd. Följ upp A8, utbetalning och löneleverans
   i datumordning. Vid ny affärsdag eller ändrat underlag krävs ny
   granskning inför manuella steg. Följ B-064 för backup, samordnad
   paus och separata godkännanden. Kontrollera SF10-beläggen före
   beslut om stegvis aktivering.
4. **00 · Lägg om planen.** Samla [Karls beslut](#karls-beslut-och-kontroller)
   i prioritetsordning. Bedöm om två premieperioder, stängningar och övriga
   [kritiska beroenden](#kritiska-beroenden) ryms före kontrollpunkten.
   Föreslå vid behov ett nytt datum enligt B-065.

**Fördela kvarvarande arbete efter avstämningen.** Hoppa över redan
verifierade steg. Följ [byggordningen](oppna_bolagsuppdrag.md#integration).

| Ansvarig | Nästa arbete att pröva |
|---|---|
| 01 · AP1/AP7 | Stäm av rättigheter och separata inloggningar inför E3. Fortsätt med E4 och därefter C4–C5 enligt arbetskorten. |
| 02 · AP3 | Kontrollera körkvitton, undantag och årsskiftespunkter i [kalendern](#kalender). |
| Claude Code | Samordna webbvisning av inaktuella svar och kontroll av ändrade underlag med E3–E4. |
| 03 · AP4 | G6. Stäm av kostnadsvyn mot månadsunderlag och verifiera D10 före betalda prov. |
| 00 · Övriga spår | Se [kompletterande uppdrag](#förslag-till-kompletterande-uppdrag). Prioritera register och styrning i AP5/AP6/AP8, två AP9-ärenden, kundidentitet och inkorg samt ALM-metod inför 31 januari. Ta AP10-beslut efter januarikvitton. Följ upp medarbetarvyer i F och dokumentation och idéregister i J–K. |

## Närmast

1. **AP3 först.** Kontrollera SF10-kvittona och förbered separata
   beslut om A8 och pensioner. Se [Karls beslut](#karls-beslut-och-kontroller).
2. **AP4 före fler betalda jämförelser.** Stäm av D10 mot debiteringar
   och reservationer. Återstående utrymme är okänt.
3. **AP1 och AP7.** Pröva roller inför E3 och besluta om journalförvaring.
   Verifiera integrationen innan avbrottsproven i C4.
4. **AP5, AP6 och AP8.** Förbered register och beslutsunderlag samtidigt.
   Boka två verkliga ändringsärenden för AP9 före kodfrys.
5. **AP10–AP14.** Förbered kundidentitet, inkorgens gränssnitt och ALM-metod
   före januaribygget. Behåll beslutet om etapp 2 efter januariutbetalningen.

Avstämningen bygger på den tidigare genomgången av `344fa1e`, integrerade
ändringar och driftkvitton från december. Belägg för lokala prov,
förhandsmiljö och Lakebase redovisas var för sig.

## Arbetspaket

[Driftplanen §4–5](driftstart_beslutsforslag.md) definierar kraven.
K10 gäller det löpande ärendearbetet och K16 tillhör projekt 5.
Status för en del gäller bara den angivna miljön.

### AP1 Orkestratorn i drift

K1, K15 · Uppdragslager, roller, aggregatläsning, riktiga modellprov och månadsrapporter.

**Lokal integration.** C1–C3, E1–E2 och den skyddade aggregatläsningen
ingår i main. E2 integrerades i `4798a77`. Öppna uppdrag är avstängda.
Spärren för verkställighet i Postgres kvarstår.

- **Före E3.** Kontrollera aktuella roller och faktiska klientbehov i
  `svc_test`. [Inventeringen](bolagsroller_c2b_temp_inventering.md) visade
  TEMP via PUBLIC och replikeringsattribut hos tre teamroller. Utred
  ärvda rättigheter och namngivna undantag innan Karl fattar beslut.
  01:s [beslutsunderlag](bolagsroller_e3_beslutsunderlag.md) ingår i
  main sedan `7f3b172`. Inga gemensamma rättigheter ändrades i utredningen.
- **Nästa steg.** Efter separat beslut om roller och provfönster, verifiera
  egna inloggningar, nekad obehörig åtkomst och återgång. Följ E3 → E4
  → C4 → C5. Karl beslutar separat om migrering och driftaktivering.
  Förbered [K15](uppdrag_k15_december.md) från stängd december.
  Båda månadsrapporterna och stängd januari återstår.
- **Underlag.** [C2b](bolagsroller_c2b_beslutsunderlag.md),
  [C3](bolagswebb_c3_forberedelse.md), [lagring](../src/agents/company_store.py),
  [webb](../src/web/database.py), [beslut](../src/agents/company_decisions.py).

### AP2 Guardrails och beslutsrätt

K2, K11 · Kontrollskript, genererad rättighetslista och karta.

**Postgres-verifierad i svc_test.** Den 19 december nekades 16 av 16
försök på `7081b85`. De tre policyfilerna i [belägget](guardrailkontroll_belagg.md)
är oförändrade fram till `bce2a5a`. Detta avser K2 och ersätter inte AP1:s rollprov.

- **Nästa steg.** Upprepa kontrollen vid ändrade mandat eller policyfiler.
  Karl bedömer nya mandat. K11:s mänskliga beslutsgränser har belägg.
- **Underlag.** `guardrailkontroll_belagg.md:5–28`, `guardrailkarta.md:66–72`, `beslutsratt_per_roll.md`, `tests/test_decision_rights.py:24–62`.

### AP3 Standardflödet skarpt

K3, K4, K17 · B-064 etapp 1, migration, torrkörningsvecka, schemaläggning utan inloggning och skarpa steg.

**Byggd, lokalt och Postgres-verifierad** etapp 1 enligt B-064. Novemberintag och bevakningen av INV-000001 är driftverifierade. Den 19 december genomfördes även bevakningen av INV-000003, 1 392,12 kr. CASE-000031 och en händelse i `operation_events` skapades med Codex som utförare. `verify.py --phase overdue` godkändes. Fakturor, fakturarader, bankhändelser, allokeringar, befintliga ärenden och logghändelser var oförändrade. Avstämningskontot var 36 261,66 kr. Granskningssumman var `3577e64e2e6807ddb07aff0dc37fdb88d96206535b7bb969265621517802033c`. Backup `20261219T201518Z` hade verifierat manifest och kontrollsummor för 66 tabeller. Egen PAUS återställdes. Januari är repeterad i `svc_test`.

**Verifierat i Lakebase 30 december enligt 02:s körkvitton**

| Moment | Utfall |
|---|---|
| Bankdelen för november, `b5daebc` | Backup `20261230T081050Z`. Fyra händelser fördelade en gång, totalt 87 089,63 kr. `verify_bank_postgresql.json` visar 36/36. CASE-000030 och CASE-000031 stängdes. CASE-000011 förblev öppet med 36 261,66 kr på avstämningskontot. |
| Migration för `flow_exception` | `ck_cases_type` och `ck_cases_subject` utökades. Övrigt schema och radantal oförändrade. Backup före `20261230T130048Z` och efter `20261230T130516Z`, båda med 66 tabeller och 94 894 rader. Manifest och kontrollsummor verifierades. Villkoren kontrollerades separat eftersom kopiorna saknar PostgreSQL-DDL. Egen PAUS återställd. |
| Tekniskt SF10-prov kl. 14.06 CET | `a98ec08`, `standard-flow-v1@667629ec8ac1`, slutkod 0. Inga filer, fakturor, bankhändelser, påminnelser eller nya ärenden. December pågick. Tomma inkorgsmappar skapades. Ingen schemalagd leverans och ingen belagd provvecka. |

**Windows verifierat 30 december kl. 17.02.** Diagnostiken `d816592` och
[sekvensen](../scripts/operations/run_daily_sequence.py) `1201a4d` är
integrerade. Kombinationen gav 2 603 godkända lokala prov och 177
bortvalda Postgres-prov. Uppgiften `Artificiellalecta-arendearbetare`
är registrerad för måndag–fredag kl. 07.05 utan krav på inloggad användare,
med två timmars gräns och utan parallella instanser. Vid kontrollen var
den `Ready` och PAUS saknades. Resultatet `0xC000013A` kl. 08.18 gäller
den gamla uppgiften. Orsaken till det tidigare stoppet är fortfarande okänd.

**Endast standardflödet är låst till torrkörning.** Simulatorn kan leverera
filer. Ärendearbetaren kan skriva ärenden och ska köras även om varvet
stoppas. En pausad leverans eller ett pausat standardvarv är därför inget
bevis på att arbetaren står still.

- **Kvitton.** 02 följer upp kl. 08.15 lokal tid 31 december–7 januari.
  Kontrollera först om morgonjobbet fortfarande körs. Invänta avslut,
  läs om kvittona i `logs/sf10/<körnings-id>/` och kontrollera lås före
  eventuell samordnad manuell torrkörning. Dokumentera datum, faktisk
  revision, policy, inkorg, leverans och utfall per steg. Räkna inte
  pausade, överhoppade eller tekniskt orienterande varv som godkända.
- **Beslut.** Se [kalendern](#kalender) för veckan, reservplanen och
  Karls separata beslut. Inga skarpa standardsteg aktiverade.
- **Underlag.** [Novemberperioden](../scripts/simulation/period_2026_11/RAPPORT.md),
  [januarirepetitionen](../scripts/simulation/januari_repetition/RAPPORT.md),
  [kalender B](motpartskalender_beslutsunderlag.md) och
  [migrationsskriptet](../scripts/migrations/migrate_flow_exception.py).

#### SF10 vid årsskiftet

02:s schemakvitton i `logs/sf10/`, drift `1201a4d`, policy
`standard-flow-v1@667629ec8ac1`. Båda dagarna startade schemat kl. 07.05
med slutkod 0, utan levererade filer eller köposter hos arbetaren.

| Dag | Torrkörning | Tolkning |
|---|---|---|
| 31 dec | `SF-20261231-060509` | December pågick. |
| 1 jan | `SF-20270101-060510` | December blockerad före AVK. Separat läsning reproducerade saknad avkastning. Bokningen senare samma dag var manuell. |

Två tekniska kvitton. Varken representativ vecka, faktisk utloggning
eller aktivering är styrkt. Kontrollera nästa varvs månadsstatus.

#### Decemberstängning 2026

02:s Lakebase-kvitton 1 januari, drift `1201a4d`. AVK-SIM-2026-03
antogs med +0,20 % från 1 december efter backup `20270101T092757Z`.
Före bokningen verifierades en ny backup `20270101T100234Z` med 66
tabeller och 94 897 rader. Granskning och bokning hade samma
`review_checksum` (`c52760c0a14401ea08e213f8cd1d7f7809c0c4d2e6f360593e94b5f23cf60cdd`).
Kvitto `logs/simulation/paket-b-steg3/close_month_2026-12_postgresql.json`
visar ny bokning. Efterkontroll med `verify_month` godkänd, 17/17
journalkontroller, 45 532 journalposter. Egen PAUS återställd.

| Kundkapital | Förändring eller saldo i kr |
|---|---:|
| Ingående | 74 132 633,70 |
| Avkastning | +148 265,27 |
| Avgift | −12 355,47 |
| Skattebelastning | −21 869,20 |
| Premier, 4 kvitton och 42 allokeringar | +87 089,63 |
| Pensionsdebitering, 5 anspråk | −21 664,63 |
| **Utgående** | **74 312 099,30** |

Garantier 239 063,40 kr/mån. Bolagskapital 10 520 000 kr.
Stöd och ofinansierat belopp 0 kr. CASE-000011 kvarstår separat med
36 261,66 kr på avstämningskontot. Premierna avser november och rester
från oktober. Decemberlönerna väntas först i januari.

### AP4 Finops

K5 · OC-2, team- och periodbudget, D10 och fakturaavstämning.

**G2 och G4 ingår i main.** [G2](finops_g2.md) håller isär faktisk
debitering, CLI-användningsvärde och fördelad licenskostnad. [G4](finops_g4.md)
visar D10 och angivna teamtak per period. Okänd kostnad och öppna
reservationer särredovisas. Ingen gemensam teknisk budgetspärr är införd.

- **[G3](finops_g3.md)** integrerat i `d984669`, 1 639 godkända integrationsprov
  enligt 03. Rotens egna anrop särredovisas från hela uppdragskedjan.
- **[G5](finops_g5.md)** integrerat i `b1c63cf`, 1 642 godkända och 108
  bortvalda enligt 03. Läsvyn visar uppskattningar. Driftvisning mot
  Lakebase och faktisk debitering återstår att verifiera.
- **Nästa steg.** G6. Följ anrop till vy och faktura. Redovisa luckor och teamtak.
- **Karl.** Stäm av faktiska projekthänförliga debiteringar från 12 december
  per period och betalväg, inklusive externa CLI. D10 är 50 USD för bygge
  och prov. Restutrymmet är okänt. Nya betalda prov kräver avstämning och
  separat OK. Enligt B-065 D10 gäller taket fram till genomgången.
  Den 8 februari är redovisning vid kontrollpunkten. Kontrollera att
  G4:s periodgräns följer beslutet innan slutavstämning.

### AP5 Compliance-yta och register

K6, K7 · Källor, tolkningar, produktregler, översyn, AI- och behandlingsregister.

**Beskriven** käll- och regelstruktur. Complianceöversyn **byggd och lokalt verifierad**, tidigare 0 fel och 18 informationsfynd. Register ska vara Markdown. Ingen färdig compliance-yta belagd.

- **Återstår.** Rollen har `areas: []`, `pending` i `roles.yaml:111–115`. Läsvy, register och beslut om översynens verktygsmandat återstår. Projekt 12:s skal finns.
- **Ansvar och tid.** Karl beslutar mandat och registeransvar. Planerat vecka 52, bör förberedas omedelbart.
- **Nästa steg.** F bidrar till gränssnittsgranskning. Skapa separat AP5-kort för register och läsvy samt ett för mandat och körning.
- **Underlag.** `compliance_review.py:1–23`, `03_skills/regelverk/complianceöversyn.md`, `roles.yaml:111–115`, `ATT_GORA.md` lägre prioritet.

### AP6 DORA-grund

K8 · IKT-register, kontinuitetsmål, incidentlogg, backup och provåterställning.

**Byggd och Postgres-verifierad** återställningsrättning för sekvenser. Commit `58e0331` dokumenterar provåterställning till `svc_test`. `96cbc39` rättar Postgres-provets miljöinläsning. Backup med kontrollsummor och schemaverktyg finns. Backup från Lakebase före AP9-migration finns dokumenterad. Ingen belagd schemalagd backup eller komplett register-/incidentleverans.

- **Återstår.** IKT-register, kontinuitetsmål, incidentlogg, kopieringsplats och schemabeslut. Återställning av roller, loggar och tabeller utan modell har kvarstående begränsningar.
- **Ansvar och tid.** Karl väljer kopieringsplats och schema. Separat OK för ny Lakebase-läsning när den behövs.
- **Nästa steg.** Nytt AP6-kort för register och incidentlogg. Avsluta backupbeslut och dokumentera provets omfattning.
- **Underlag.** `backup_beslutsforslag.md:53–84,106–111`, `src/utils/backup.py:321–373`, `restore_database.py`, Git `58e0331`, `96cbc39`.

### AP7 Spårbarhet

K9 · Körjournal, invocation-id och spår från underlag till kontrollerad effekt.

**Byggd** journal, händelselogg och läsning av körspår. `trace.py` läser körjournal. Ärenden och stängningar har kontrollsummor. `operation_events` och delar av domänspåren finns. Journalen ligger lokalt. Samlad spårväg för samtliga fyra ingångar saknas.

- **Återstår.** Beslut om index i Lakebase eller länkad lokal journal med kontrollsumma. För över invocation-id och bind källa, förslag, beslut, effekt och kontroll. Orkestratorspåret beror på AP1, kundfrågan på AP13.
- **Ansvar och tid.** Karl beslutar lagringsväg och eventuell migration. Första del kring årsskiftet.
- **Nästa steg.** C4 och E. Börja med ärende och stängning. Lägg till kundfråga när AP13 finns.
- **Underlag.** `src/agents/trace.py:45–85`, `src/agents/journal.py:7–21`, `src/services/operations/journal.py:1–12`, A/B:s slutsatser.

### AP8 Styrdokument

K12 · Fyra minimala styrdokument med giltighetsdag och mänskligt antagande.

**Utkast** till SD-STYR-001 v0.1. Placeringsriktlinjen är också ett utkast. Tre obligatoriska policyer saknar belagd färdig leverans. Ej databasberoende.

- **Återstår.** Färdigställ hierarkin och AI-policy, informationssäkerhet/kontinuitet samt dataskydd. AP5 och AP6 ger underlag.
- **Ansvar och tid.** Karl antar som styrelse och VD, med beslutsreferens och giltighetsdag. Utkast vid årsskiftet, antagande vecka 2–3.
- **Nästa steg.** Inga uttryckliga A–K-byggkort för hela AP8. Lägg upp fyra beslutsunderlag och en gemensam granskningspunkt.
- **Underlag.** `05_styrdokument/styrdokumentshierarki.md:1–18`, `B-065 D6`, AP8 i driftplanen.

### AP9 Förhandsmiljö och utvecklaragent

K13, K14 · Isolerad miljö, Claude CLI, GitHub-läsning, K13 och K14.

Förhandsmiljö **Postgres-verifierad**. `ClaudeCli` verkligt kort demoanrop 14 december, 0,0224 USD av 1 USD. GitHubReader läste PR #1. Utvecklingsyta fungerar i förhandsmiljön. Ändringsärendenas tre tabeller **införda 19 december**, tomma. Övriga 63 tabellers radantal oförändrade. Ytan är avstängd i Lakebase.

- **Återstår.** Verkligt litet ändringsärende, mänskligt kandidatprov, granskad merge/införande utanför appens demo. Separat styrningsändring och nästa körnings versionsbild.
- **Ansvar och tid.** Karl godkänner verkliga prov, kandidat, merge och införande. K13/K14 vecka 2–3. Driftvisning är separat beslut.
- **Nästa steg.** Inget färdigt A–K-kort. Skapa två AP9-ärenden med kvittofält och gräns mellan app och Git.
- **Underlag.** `ATT_GORA.md:69–76`, `projekt/11_utveckling_och_andringshantering/PROJEKTPLAN.md:275–292`, `src/web/database.py:125–126`, `src/web/app.py:101–113`, Git `978f254`.

### AP10 Standardflödet etapp 2

K18 · Aviseringar, kvitton, bankfil, mänskligt godkännande.

**Beskriven**, SF11–SF17 är utkast. Pensionsprovet ger facit och januari är repeterad på kopia. Underliggande pensions- och bankfilstabeller finns. Etapp 2 saknar belagt beslut och bygge.

- **Underlag 4 januari.** Efter stängning finns en betalningsskuld på 21 664,63 kr. Skrivskyddad plan 1 januari gav fyra uppdrag, fem rader, brutto 21 664,63 kr, skatt 6 418 kr och netto 15 246,63 kr. Inga blockerade. Ingen fil eller betalning skapad.
- **Återstår.** AP3, januariutbetalningen och bankkvitton. Bygg och verifiera efter beslut. Februari torrkörs mot handläggarens fil.
- **Ansvar och tid.** Karl beslutar efter 4 januari, godkänner bankfil 4 januari och 1 februari. Första skarpa etapp 2 tidigast mars enligt utkastet.
- **Nästa steg.** Nytt AP10-kort. Förbered prov och underlag nu, vänta med beslutet till verkliga kvitton.
- **Underlag.** `STANDARDFLODEN_ETAPP2_BESLUTSFORSLAG.md:146–215`, `januari_repetition/RAPPORT.md:21–43`.

### AP11 Utskick

K19 · Versionsbundna mallar, händelser, logg och kundinkorg.

**Beskriven**. Kommunikationspaket finns som tom grund, men ingen levererad utskickskedja hittad. Ingen belagd utskicks- eller inkorgsmigration.

- **Återstår.** AP12:s inkorg och händelser från AP3/AP10. D13 begränsar utskick till syntetisk kundinkorg och logg.
- **Ansvar och tid.** Karl beslutar eventuella mandat. Plan vecka 2–3, förbered kontrakt tidigare.
- **Nästa steg.** Nytt kort för händelse, mottagare, mallversion, idempotens och logg. Samordna inkorgskontrakt med AP12.
- **Underlag.** `src/skills/communication/__init__.py`, `projekt/07_kundchattbot/PROJEKTPLAN.md`, driftplan §5 AP11.

### AP12 Kundportal

K20 · Kundinloggning, egna uppgifter, besked och begäran om paus/uppskov.

**Beskriven**. Gemensam pensionsbackend finns. Egen kundroll, portal och radavgränsning saknar belagd implementation. Ingen kundroll eller rättighetsmigration belagd.

- **Återstår.** Projekt 12:s skal, D13, egen kundidentitet och databasroll. AP11 behöver inkorgens kontrakt.
- **Ansvar och tid.** Karl godkänner kundidentitet och rättigheter. Planering vecka 52, bygg vecka 2–3.
- **Nästa steg.** Nytt kort för identitet och negativt åtkomstprov, därefter vyer och ärendeskapande.
- **Underlag.** `projekt/03_kundportal/PROJEKTPLAN.md:5–30`, `src/web/roles.yaml`, `PENSIONSAVRAKNING_DESIGNSTOPP.md` §10.1 Z12.

### AP13 Kundchattbot

K21 · Källbundna svar, AI-upplysning, överlämning och eget tak.

**Beskriven**. Harness och regelverksläsning är återanvändbara. Ingen kundbot eller egen AI-registerpost belagd. Ingen kundbotsfunktion belagd.

- **Återstår.** AP12:s kundidentitet och AP5:s register. Kundscope, källkontroll, överlämning utan beslut och budget krävs.
- **Ansvar och tid.** Karl godkänner mandat och budget. Plan vecka 4–5 är sen för verifiering.
- **Nästa steg.** Nytt kort för läsmandat och testfall kan börja före färdig portal. Integrera efter identitetsgränsen.
- **Underlag.** `projekt/07_kundchattbot/PROJEKTPLAN.md:5–27`, `02_system/harness.md` §5–6, driftplan §5 AP13.

### AP14 ALM och solvens

K22 · Kassaflöden, tillgångar, räntekänslighet, förenklad standardformel och granskning.

FTA, E_min, kvartalsvärdering och känsligheter **byggda** enligt B-059. Aktuariell arbetsbänk finns. Ingen komplett ALM-/solvensberäkning belagd. Värderings- och kontrolltabeller införda. Novemberkontroll dokumenterad. Resultatlagring för ALM saknar belägg.

- **A8 per 31 december.** 02 sparade och efterkontrollerade utkast version 1
  (`draft`) i Lakebase 1 januari, drift `1201a4d`. Backup `20270101T201304Z`
  verifierad mot 66 tabeller och 140 510 rader. Kontrollsumma för utkastet
  `5bf2a6c0a5403428f44f480d4ef6bc7ae376ff4a76e1198ebac4a471f93b16ad`.
  4/4 kontroller godkända. Stressgap 2 745 041,19 kr och likviditetsbehov
  259 975,56 kr ger E_min 3 005 016,75 kr. Bolagskonto 10 520 000 kr,
  brist 0 kr. Karl godkände granskningen i chatten 1 januari.
  **G1 är inte registrerad.** Senast verifierad status är `draft`.
  02 stoppade före skrivning. [Aktuarievyn](../src/web/routes/actuary.py)
  är skrivskyddad. Mänsklig registrering av decemberkontrollen via
  `review_capital_buffer_check` och efterkontroll återstår.
- **04 och aktuarieområdet.** [A8-BI-1 och A8-BI-2](oppna_bolagsuppdrag.md#a8-och-bi)
  följer upp stressgapet varje månad och möjliga februaristarter före
  januaristängningen. Första jämförelsen visar korrekt totalskillnad.
  Fördelningen på orsaker och startbelopp återstår.
- **Återstår.** A8 och aktuarieytan. Tillgångssidan hämtas ur kapitaljournalen tills Codex har K16. Metod, beräkning, migration, granskning och januariunderlag återstår.
- **Ansvar och tid.** Karl godkänner metod och införande, granskar per 31 januari. Decemberstängning ger första basen.
- **Nästa steg.** Nytt kort för metod och datakontrakt nu. Separat beräknings- och granskningskort före januari. Codex äger projekt 5.
- **Underlag.** `A8_BUFFERT_OCH_BOKSLUT_DESIGNSTOPP.md:3–16,65–96`, `projekt/06_avdelningsfunktioner/PROJEKTPLAN.md:22–38`, `src/capital/month_sources.py`.

## Kriterier

**2 uppfyllda, 11 delvis uppfyllda, 8 ej uppfyllda och 1 okänt av 22.**
Detta mäter belägg för driftstart. K16 är bör-krav (B), övriga är obligatoriska (M).
K2 räknas nu som uppfyllt enligt det förnyade belägget i AP2. K4 kräver en faktisk körning utan inloggad användare.

| ID | Krav i korthet | Bedömning och belägg | Saknas | Slutprov och ansvar |
|---|---|---|---|---|
| **K1** | M. Fråga i `/samtal` mot Lakebase, minst två team, källor, rapport och beslutskort. | **Delvis**. C3, aggregatvyn och E2 är integrerade med lokala prov. | Verkliga roller, driftaktivering och självständigt teamval. | AP1, E3–E4 och C4–C5. Följ två team, källor, kostnad, rapport och beslut i Lakebase. |
| **K2** | M. Körbar kontroll som nekar HUMAN_ONLY, fel person, okända fält, fel tabell, budgetöverskridande och icke godkänd regel. | **Uppfyllt**. [16 av 16 nekade](guardrailkontroll_belagg.md) i `svc_test` 19 december på `7081b85`. | Inget för nuvarande policy. | AP2. Förnya vid ändring av berörda policyfiler. |
| **K3** | M. Skarpt intag, filgodkännande och fakturering för 2026-12 och 2027-01, undantag som ärenden. | **Delvis**. Migrationen är klar och kalender B ingår i schemats leveranssteg. | Representativ SF10-vecka, aktiveringsbeslut och två skarpa standardperioder. | AP3. Spara leverans, statusrader, eventuella undantagsärenden och efterkontroll per period. |
| **K4** | M. Ärendearbetare och standardflöde kör utan att Karl är inloggad. | **Ej uppfyllt**. Två [schemakvitton](#sf10-vid-årsskiftet) med slutkod 0. | Belägg för utloggad användare vid körning. | AP3. Verifiera att ingen var inloggad och att alla tre steg gav väntade kvitton. Enbart Ready räcker inte. |
| **K5** | M. December–februari per team, modell och uppdrag, täckning, okänd kostnad, teamtak, D10 och fakturaavstämning. | **Delvis**. G2–G5 integrerade på main. | G6, driftutfall, täckning, teamtak och fakturor. | AP4. Redovisa täckning och D10 den 8 februari. Lämna framtida februariutfall öppet. |
| **K6** | M. Compliance-yta med källregister, tolkningar, produktregler, version/giltighet och körbar översyn. | **Delvis**. Dokument och översyn finns, tidigare lokalt prov 0 fel/18 information. Compliance saknar webbområde. | Läsvy, beslutat mandat och körning från ytan. | AP5. Visa versionsuppgifter och spara en översyn med fynd från compliance-rollen. |
| **K7** | M. AI-register per team/agent med ändamål, ansvar, modell, risk, tillsyn och kontroller samt behandlingsregister för fem verksamhetsområden. | **Ej uppfyllt**. Regelverksunderlag och design finns. Kompletta register och läsvy har inte hittats. | Markdown-register för samtliga angivna områden, ägare och visning. | AP5/AP12/AP13. Granska täckning mot aktuella team och behandlingar samt visa poster i compliance-yta. |
| **K8** | M. IKT-register för Databricks, Anthropic, OpenAI, GitHub och lokal dator, kontinuitetsmål, incidentlogg och prövad återläsning. | **Delvis**. Backup och Postgres-återläsning dokumenterade i Git `58e0331`. Sekvensfel rättat. | Komplett register, kontinuitetsmål, incidentlogg och schemabeslut. | AP6. Visa register, incidentlogg och återställningskvitto med tabell- och sekvensavstämning. |
| **K9** | M. Spår från ärende, stängd månad, kundfråga och agentkörning genom underlag, beslut, effekt och kontroll. | **Delvis**. Händelseloggar, körjournal, kontrollsummor och körspår finns. Ingen sammanhängande Lakebase-väg för alla fyra. | Lagringsbeslut, invocation-id, kundspår och sammanhållen vy eller skript. | AP7/C4/E. Följ fyra verkliga exempel i Lakebase och kontrollera länkar och versioner. |
| **K10** | M. Karl handlägger vinterns ärenden i Lakebase, minst ett där agenten förbereder, Karl tar över och agenten fortsätter. | **Delvis**. B-063, ärendesamtal och godkännandeflöde har driftbelägg från tidigare ärenden. Exakt överlämningskedja under vintern saknas. | Ett daterat ärende med samtliga steg och samtal. | Befintlig driftväg i projekt 1/12. Välj ett naturligt vinterärende och dokumentera överlämning samt fortsättning. |
| **K11** | M. Genererad beslutsrätt per roll med mänskliga exklusiva beslut och nekat agentförsök. | **Uppfyllt**. `beslutsratt_per_roll.md`, läsvy `/central/beslutsratt`, G01:s nekade bankgodkännande och händelselogg är dokumenterade. | Inget identifierat för kärnkravet. Ny generering och kontroll behövs efter ändrade mandat. | AP2. Bevara kopplingen mellan register, läsvy och G01. Samordna med K2:s omkontroll. |
| **K12** | M. Karl antar hierarki, AI-policy, informationssäkerhets-/kontinuitetspolicy och dataskyddspolicy. Placeringsriktlinje om Codex och Karl vill. | **Ej uppfyllt**. Hierarkin är uttryckligen utkast 0.1. Placeringsriktlinjen är också utkast. | Tre policyer, färdig hierarki, antaganden och giltighetsdagar. | AP8 efter AP5/AP6. Karl fattar och dokumenterar fyra beslut. |
| **K13** | M. Styrningsändring som ändringsärende, prövad i förhandsmiljö, granskad och införd. Nästa körning visar ny version. | **Ej uppfyllt**. Ändringsyta och förhandsmiljö finns, men inget genomfört sådant ärende belagt. | Verklig styrningsändring, kvitton och versionsbild i nästa körning. | AP9. Genomför exempelvis ärendepolicyändring med separat godkännande och efterkontroll. |
| **K14** | M. Verkligt litet utvecklingsärende med riktig modell i separat förhandsmiljö, Karl provar före merge och införande. | **Delvis**. CLI:s riktiga kortprov, GitHub-läsning och PostgreSQL-yta är dokumenterade. Kortprovet gällde demoärende. | Ett helt verkligt ändringsärende med kandidatprov, merge och införandekvitto. | AP9. Använd Claude CLI med ärendetak, Karl provar kandidaten på port 8766 före införandet. |
| **K15** | M. Intern månadsrapport för december och januari ur Lakebase, genom orkestratorn i Digital klarhet. | **Delvis**. December är stängd. Pilotrapport finns. | Januaristängning och båda källbundna rapporterna genom bolagsorkestratören i Lakebase. | AP1/C5. Följ [rapportuppdraget](uppdrag_k15_december.md). Spara rapporter med källor och granskning. |
| **K16** | B. Kapitalförvaltningen kopplad till kapitaljournalen i Lakebase. | **Delvis**. Portföljtabeller införda tomma, aggregerad läsvy provad med driftroll, kapitalets Lakebase-yta har byggts. Första manuella läsperioden är planerad efter decemberstängning. | Godkänt periodunderlag och faktisk verksamhetskoppling till journalen. | Codex, projekt 5. Verifiera decemberperioden och behörigheter med separata kvitton. K16 får redovisas som känd lucka. |
| **K17** | M. Ordinarie månadsdrift använder endast standardflöde, webb och generella driftskript. | **Okänt**. Manuella periodskript har använts för övergången. Bevakningen genomfördes och verifierades 19 december. Novemberperiodens bankdel verifierades 30 december. December stängdes med paketskript. SF10 är ännu torrkörning. | Driftens faktiska körlista och en månads genomförda ordinarie körningar. | AP3. Dokumentera återhämtningen separat och stäm av ordinarie körlista och loggar efter aktivering. |
| **K18** | M. Etapp 2 beslutad och byggd, februari torrkörd med matchande filkontrollsumma. Människa godkänner bankfil. | **Ej uppfyllt**. SF11–SF17 är utkast. December är stängd. [Januariplanen](#ap10-standardflödet-etapp-2) saknar betalningskvitton. Kalender B påverkar kommande premieperioder och uppfyller inget av utbetalningskraven. | Beslut efter januariutbetalningen, byggd kedja, Postgres-prov och februaris torrkörningskvitto. | AP10. Jämför mot handläggarens fil 1 februari och bevara mänskligt godkännande. |
| **K19** | M. Versionsbundna besked till kundinkorg, spårbara till händelse och mottagare i utskickslogg. | **Ej uppfyllt**. Ingen färdig leveranskedja eller inkorg belagd. | Mallar, händelser, logg, inkorg och införda tabeller. | AP11/AP12. Skicka premie-, utbetalnings- och ärendebesked till syntetisk kund och följ respektive kvitto. |
| **K20** | M. Syntetisk kund ser pension, förmåner, utbetalningar, besked och ärenden. Begär paus/uppskov som blir ärende. | **Ej uppfyllt**. Gemensam pensionslogik finns. Kundportal och kundidentitet saknas. | Kundroll, avgränsad databasroll, vyer och begäran till handläggaren. | AP12. Logga in som syntetisk kund, kontrollera annan kund nekas och verifiera skapat ärende. |
| **K21** | M. Kundbot svarar med egna uppgifter, villkor och produktregler, visar källor och AI-identitet, fattar inga beslut, lämnar över till människa. | **Ej uppfyllt**. Allmän harness och regelkällor finns. Kundbot, AI-registerpost och överlämnat ärende saknas. | AP12/AP5, kundscope, eget budgettak och säkra svar. | AP13. Prova relevant fråga, otillåten kundåtkomst och mänsklig överlämning med källor. |
| **K22** | M. ALM och solvens per 2027-01-31, kassaflöden mot tillgångar, räntekänslighet och förenklad standardformel, granskad av Karl. | **Delvis**. FTA, E_min, känsligheter och värderingsgranskning ger underlag. Ingen komplett ALM-/solvensleverans belagd. | Tillgångskälla, metod, beräkning, resultatmigration och granskningsbeslut. | AP14 med projekt 5:s underlag. Spara beräkning i Lakebase och Karl granskar mot metodnot och källor. |

## Arbetskort

[Uppdragsbeskrivningar och beroenden](oppna_bolagsuppdrag.md).
Kortens verifiering gäller respektive revision. De ändrar ingen K-bedömning automatiskt.

| Kort | AP | K | Status och bedömning |
|---|---|---|---|
| A | AP1, AP7 | K1, K9, K15 | Genomförd utredning. SQLite, demo, operatörskontroll och samtidighet identifierade. |
| B | AP1 | K1, K15 | Genomförd utredning. Fasta pilotvägar och begränsat teamval identifierade. |
| C1 | AP1 | K1, K15 | Postgres-verifierad lagring i isolerat schema. |
| C2 | AP1 | K1, K15 | Integrerad i main `4c60530`. Separata identiteter och negativa rättighetsprov lokalt i Postgres. |
| C2b | AP1 | K1, K15 | Beslutsunderlag mergat i main `ed04a16`. [TEMP-inventering](bolagsroller_c2b_temp_inventering.md) klar. Faktiska klientbehov och undantagslista kräver besked. Inga gemensamma rättigheter ändrade. |
| C3 | AP1 | K1, K15 | Webb och arkiv integrerade i `a98ec08`. Isolering provad med fem syntetiska roller. Aggregatläsning integrerad i `92d2471`. Endast `get_company_metrics` via `company_metrics_aggregate`, övriga operationer nekas på denna väg. Se [AP1](#ap1-orkestratorn-i-drift) för kvarstående rollprov. |
| C4 | AP1, AP7 | K1, K9, K15 | Återstart, beslut, färskt underlag och journal. Planen placerar kortet efter E4. |
| C5 | AP1, AP7 | K1, K9, K15 | Förbered [K15:s underlag](uppdrag_k15_december.md) nu. Riktiga verksamhetsprov efter C4 och G. |
| D1 | AP1 | K1, K15 | Mergat i main `c111ca0` 2026-12-19. Isolerat öppet läskontrakt, skriptade svar. Inte aktiverat. |
| D2 | AP1 | K1, K15 | Mergat i main `c111ca0` 2026-12-19. Talkontroll: bara kontrollerad text, hela tal, mått före fasta tal, ingen enhetsomvandling. |
| D3 | AP1 | K1, K15 | Mergat i main `7081b85` 2026-12-19 (B-066): podden `team_results`, `read_team_result`, `allowed_parts`, personuppgiftskontroll. Kopplingen till `CompanyMissions` gjordes i E1. Omplanering tillkom i E2. |
| E | AP1, AP7 | K1, K9, K15 | E3 väntar på rollproven. E4 följer med sammanhängande verksamhetsprov enligt [byggordningen](oppna_bolagsuppdrag.md#integration). |
| E1 | AP1 | K1, K15 | Integrerat i main `f84aa59`. Funktionen är avstängd som standard och inte aktiverad i drift. `order_open` och `TeamResults` per deluppdrag verifierades lokalt på `claude/e1-oppna-uppdrag` med 1 165 godkända, 92 bortvalda och 0 överhoppade prov utan Postgres. Följ [E2 och C3](oppna_bolagsuppdrag.md#integration) inför E3. Se [kontraktsdokumentet](oppna_uppdrag_kontrakt.md#e1-öppna-uppdrag-i-uppdragsflödet-bakom-en-avstängd-flagga). |
| E2 | AP1 | K1, K15 | Mergat i main 2026-12-30: ersättning med `replaces`, aktualitet i flera led, kontroll före körning, läsning och slutsvar samt återupptagning. Spärren är fortsatt av och inget är aktiverat i drift. Kravet att `answered` redovisar allt gällande arbete gäller även det typade flödet. Full lokal svit på det sammanslagna läget: 2 597 godkända, 177 bortvalda och 0 överhoppade prov, utan Postgres och betalda anrop. Se [kontraktsdokumentet](oppna_uppdrag_kontrakt.md#e2-omplanering-beroenden-och-återupptagning). Ovanpå E2 byggdes 2026-12-30 [verktygsschemat efter konfigurationen](oppna_uppdrag_kontrakt.md#verktygsschemat-efter-konfigurationen) och mergades efter E3-underlaget och FinOps G3: spärren styr vad modellen ser, anrop prövas mot hela kontraktet och sparade uppdrag kräver ingen avstämning. Inget är aktiverat i drift. |
| F | Projekt 12, AP5, AP12 | Indirekt K6, K20, K21 | Oberoende vy- och rollinventering. Ger inget komplett kund- eller compliancebygge. |
| G | AP4 | K5 | G1 utrett. G2 integrerat i `d7c3c6e`. G4 integrerat i `bce2a5a` efter lokalt urval på arbetsgrenen med 1 601 godkända och 107 bortvalda. Se [AP4](#ap4-finops) för G3, G5 och nästa steg G6. |
| H | AP4, projekt 11/12 | Stöd för K1, K5 | Prov- och utvärderingsmall. Förslag, ingen modellkörning. |
| I | AP4, projekt 11 | Indirekt K5 | Modellval och lokal spärr inför eventuell pilot. Ny ambition utanför direkt K-leverans. |
| J | Projekt 12, dokumentation | Indirekt samtliga | Idéregister och dokumentationsgenomgång. Ingen obligatorisk driftleverans i sig. |
| K | Projekt 12, dokumentation | Indirekt samtliga | Registerinförande efter J. Automatiska kontroller av register och verksamhetsstatus. |

**Belägg för C2**

- Helsvit med isolerad lokal Postgres på C2-trädet gav 2 629 godkända och ett
  överhoppat prov. Förhandskopian i `svc_test` saknades i provmiljön.
- Separata inloggningar provades för uppdrag, aggregat och tre team. Båda nya
  anslutningarna nekar fel identitet och effektiv TEMP. Förhandsmiljöns
  spärrlista och avvisning av driftadresser provades lokalt.
- På sammanslaget main-träd gav katalogkontrollen 142 klassificerade testfiler.
  Orkestratörsprovet gav 87 godkända och 13 bortvalda Postgres-prov.
  Inga gemensamma rättigheter eller driftanslutningar ändrades.

**Belägg för C1 och D1–D3 enligt respektive sessions rapport**

- C1, `b94a416`, integrerat i main `0e4fa83`. Lokal svit 2 382 godkända,
  168 bortvalda. Orkestrering inklusive isolerad Postgres 24 godkända.
  Ingen webbaktivering.
- D1–D2, mergat i main `c111ca0` (2026-12-19, B-066 loggad). Före merge:
  1 076 godkända, 85 bortvalda, 0 överhoppade, 0 fel (52 testfiler, lokalt,
  Postgres-prov bortvalda). Öppna uppdrag är inte aktiverade. Talkontrollen
  bevisar ännu inte att rätt mått, period och enhet kopplats till ett tal.
- D3, mergat i main `7081b85` (2026-12-19, B-066 med tillägget `allowed_parts`).
  Verifierat på det sammanslagna läget med C2 (`4c60530`) plus D3, jämförelsebas
  `4c60530`: 1 141 godkända, 92 bortvalda, 0 överhoppade, 0 fel (urval agents,
  orchestration, tooling och web, lokalt). Postgres-proven var bortvalda i det
  lokala urvalet och kördes inte. `tests/test_team_results.py` har 61 prov. Ingen Postgres- eller Lakebase-körning
  och inga modellanrop. Öppna uppdrag är inte aktiverade.
- **Guardrailbelägget förnyat på main** 2026-12-19:
  [guardrailkontroll_belagg.md](guardrailkontroll_belagg.md), svc_test med eget
  temporärt schema (kontrollerat borttaget), kodläge `7081b85`, 16 av 16 nekade.
  Kontrollsummor: `access_register` `298dfb8b4ede`, `ecosystem` `97de59ea6ee2`,
  `agent_roles` `85ed7ffb7da2`. Ingen rättighet ändrades och förhandsmiljön
  återställdes inte. Guardrailkontrollen kördes separat i svc_test, medan det
  lokala testurvalet inte körde Postgres. C2b (`ed04a16`) ändrade ingen av de
  tre policyfilerna, så belägget gäller fortfarande. Det måste köras om vid nästa
  ändring av `ecosystem.yaml`, `access_register.yaml` eller `agent_roles.py`.
- `TeamResults` använder uppdragslagringens anslutning. Kontrollera
  läsgränser med separata databasroller i E3.
- Kapitalförvaltningen ansluts till `read_team_result` först genom ett separat beslut.

## Kalender

Planerade datum och observerade luckor. Följ B-064 och B-065 vid driftarbete.

| Datum | Planerat arbete | Bedömning |
|---|---|---|
| 15 december | INV-000003, 1 392,12 kr, förfallobevakning | Genomförd 19 december med separat OK. CASE-000031 och en logghändelse skapades. Efterkontrollen godkändes. |
| 16 december → 30 december | Bankdelen för period 2026-11 | Klar och avstämd. Se [AP3](#ap3-standardflödet-skarpt). |
| 19 december | AP9:s tabeller i Lakebase | Införande dokumenterat. Det är en del av AP9. |
| 30 december | Migration, teknisk torrkörning och Windows-registrering | Genomförda. Se [schemakvitton](#sf10-vid-årsskiftet). |
| 31 december–6 januari | Planerad SF10-vecka | Kvitton finns 31 december och 1 januari. Följ upp dagligen 08.15. Nyårsdagen är en fredag och ingår i schemat. För 2–3 januari behövs samordnade manuella torrkörningar med verifierad backup och kontrollerade spärrar. |
| 1 januari | [AVK och stängning](#decemberstängning-2026) | Bokade och verifierade. Se [A8](#ap14-alm-och-solvens) för kvartalsbasen. |
| 4 januari | Första utbetalningen | Karl godkänner bankfil. Kvitton avgör efterföljande SF11–SF17. |
| Början av januari | 2027 års skatteunderlag | Förbered `customer_tax_rate` inför januaristängningen. Den behövs inte för decemberstängningen enligt steg 9. |
| 7 januari, tidigast | Karl granskar SF10 | Kräv sju förflutna dygn från första giltiga start, dagliga kvitton och representativa isolerade prov. Flytta granskningen vid luckor. |
| 8 januari | Kalender B, första planerade leveransen för december | Verifiera leverans och kompletterande torrkörning. Skarp standardbehandling först efter godkänd vecka och separat beslut per steg. Se reservplanen nedan. |
| 11–24 januari | AP9 K13/K14, AP8, AP10, AP11/12 | Hårt belastat fönster. Kundidentitet och ALM-metod bör redan vara förberedda. |
| 25 januari–7 februari | AP13, AP14, rapporter och etapp 2-prov | Riskfyllt om allt börjar här. Kräver färdiga kontrakt, miljöer och testdata. |
| 1 februari | Andra utbetalningen, SF17-torrkörning, januaristängning när underlaget är klart | K18 kräver matchande kontrollsumma. K22 behöver läge per 31 januari. K15 behöver stängd januari. |
| 8 februari | Kontrollpunkt K1–K22 och planerat intag för januari | K3:s andra period. Kalender B ger leverans den 8:e vid införande. Tidigare 25:e-regel skulle tidigast ge filen 25 februari om arbetsgivaren fanns. Se [kalenderunderlaget](motpartskalender_beslutsunderlag.md). |
| 15 februari | Kodfrys | Därefter endast rättelser. |
| 22–26 februari | Driftgenomgång vecka 8 | K1–K22 granskas i ordinarie arbetsytor mot Lakebase. K16 får vara känd lucka. |
| 1 mars | Tredje utbetalningen | Första skarpa etapp 2 enligt utkastets rekommendation, förutsatt godkänd februaritorrkörning. |

**Reservplan 8 januari.** Om standardflödet inte kan aktiveras behöver
Karl separat godkänna manuellt intag, filgodkännande och fakturering.
Kontrollera kalender B, version och seed, två arbetsgivare, aktivt
premiebetalande bestånd, redan mottagna filer och fakturor, kontrollsummor,
antal och löneavvikelser enligt B-064. Granska avvikelser som ärenden.
Samordna paus och backup. Spara kvitton och stäm av saldon. Vid fakturering
8 januari väntas normal betalning 13 januari och förfall 8 februari.
Räkna om vid förskjutning. Ingen automatisk bankimport eller stängning
ingår. Vid otillräckligt underlag, flytta intaget och ompröva K3-prognosen.

## Kritiska beroenden

- AP3 → SF10 → godkända standardsteg → två premieperioder (K3).
- AP1 → roller och webb → verifierade beslut och omstart → K1. K15 kräver två stängningar.
- Januarikvitton → beslut SF11–SF17 → AP10 → kontrollsumma i februari (K18).
- AP12 → AP11:s inkorg och AP13:s kundåtkomst. AP5 behövs för botens register.
- A8 och kapitaljournal → januariunderlag → AP14 och granskning. K16 får kvarstå som lucka.

## Karls beslut och kontroller

| När | Karls uppgift |
|---|---|
| Från 31 december | Granska första obevakade körningen och följ upp eventuella avbrott. Undvik samtidiga manuella och schemalagda varv. |
| 7–8 januari, tidigast | Granska SF10 och leveransprovet. Besluta separat om aktivering eller manuell reservplan. |
| Före nya betalda prov | Ge tillgång till fakturabelopp och besluta budgetfördelning inom D10:s 50 USD. Bekräfta eventuella nya modell- och provmandat. |
| Före driftaktivering | Godkänna Postgres-roller, migrering och operatörsgräns för AP1. Besluta körjournalens lagring, complianceöversynens mandat och eventuell Lakebase-visning av utvecklingsytan. |
| December/januari | Välja kopieringsplats och besluta schemalagd backup. Anta fyra styrdokument när underlagen finns. |
| 1–4 januari | Registrera [G1 för A8 version 1](#ap14-alm-och-solvens) med egen identitet. Pröva aktuellt pensionsunderlag och besluta separat om bankfil och utbetalning. Besluta SF11–SF17 efter januariutbetalningens kvitton. |
| Januari | Prova AP9-kandidaten i förhandsmiljön, ge uttryckligt OK för varje merge/införande och granska styrningsändringen. |
| 1 februari | Godkänna bankfil och stängningssteg, jämföra etapp 2:s torrkörning mot handläggarfilen. |
| 8 februari | Bedöma K1–K22, redovisa kostnadstaket och besluta om vecka 8 håller. |
| Före vecka 8 | Granska ALM/solvens, slutliga rapporter och ärende med övertagande. Redovisa eventuella kvarstående K16-luckor. |

## Förslag till kompletterande uppdrag

Underlag för prioritering i [backloggen](../ATT_GORA.md). Inga nya mandat.
H–K och dynamisk verktygsupptäckt är inga villkor för driftstart.

| Föreslaget kort | Ägare | Leverans och godkänt resultat |
|---|---|---|
| B-064 införandekvitto | Karl med Codex som underlagsstöd | Komplettera [AP3](#ap3-standardflödet-skarpt) med faktisk första och sista giltiga torrkörning, avvikelser, leveransprov och beslut per steg. |
| AP4 kostnadsavstämning | Codex/G | Ett huvuduppdrag, två barn och omförsök räknas en gång. Visa källa, okänd kostnad, teamtak och D10-rest. |
| AP5 compliance-yta | Claude Code | Rollens läsvy för källor, tolkningar och produktregler. Separat beslut om att köra översynen. |
| AP5/AP6 registerunderlag | Claude Code | AI-, behandlings- och IKT-register i Markdown med ansvar och kontinuitetsmål. Incidentlogg med tydlig rutin. |
| AP8 beslutsunderlag | Claude Code, Karl beslutar | Fyra versionsbundna dokument med föreslagen giltighetsdag och länkar till AP5/AP6. |
| AP9 K13/K14 | Claude Code med Karl | Två separata ärenden. Ett verkligt kodärende, ett styrningsärende, kandidatprov och efterföljande versionskvitto. |
| AP12 kundidentitet | Claude Code | Syntetisk inloggning, egen databasidentitet, positiva egna läsningar och nekad åtkomst till annan kund. |
| AP11/AP12 inkorg | Claude Code | Mallversion, händelse, mottagare och utskickslogg. Upprepad händelse ger inte dubbelt besked. |
| AP10 provkontrakt | Claude Code | Återanvänd pensionsprovets facit. Förbered filhash och mänsklig bankgodkännandegräns inför SF11–SF17. |
| AP14 metod och källor | Claude Code med Codex för kapitalunderlag | Ange kassaflöden, kapitaljournal, räntechocker, förenklad standardformel och granskningsgrind. Lås datum 31 januari. |
| AP13 kundbotens mandat | Claude Code | Läsning av egna uppgifter och villkor, AI-upplysning, källor, budget och mänsklig överlämning. Aktiveras efter AP12/AP5. |
| K10 övertagande | Karl med handläggarteamet | Ett verkligt vinterärende där agent förbereder, Karl tar över och agent fortsätter. Samla händelser och samtal. |

## Uppdatering

- **Här** finns samlad status för AP, K och arbetskort. Uppdatera berörda
  rader vid leverans, integration och driftprov. Ange datum, miljö, revision,
  belägg och nästa lucka. Räkna om sammanfattningen när K ändras.
  Behåll okänt när underlag saknas. Hänvisa till kvitton utan kunddata.
- **[Beslutsloggen](../BESLUTSLOGG.md) och driftplanen** styr krav och omfattning.
  Projektplaner och körprotokoll innehåller detaljer och historiska belägg.
  ATT_GORA prioriterar och arbetskorten beskriver genomförandet.
- **J och K** förvaltar idéernas livscykel i idéregistret. Länka en idé till
  relevant AP, K eller kort när den tas upp. Hämta leveransläget härifrån.
  Vid parallella ändringar lämnar respektive gren underlag till den som
  samordnar integrationen. Den personen uppdaterar status en gång.
- Vid nästa genomgång, jämför äldre nästa-steg-rubriker med aktuell plan,
  AP6:s äldre återställningsförslag med provbelägg och AP9:s införda tabeller
  med faktisk webbåtkomst. Bevara historik och ange källa när uppgifter skiljer sig.

### Källor

- [BESLUTSLOGG.md](../BESLUTSLOGG.md) – B-065 och B-064.
- [Driftplanen](driftstart_beslutsforslag.md) – K1–K22, AP1–AP14 och kalender.
- [Öppna bolagsuppdrag](oppna_bolagsuppdrag.md) – A–K och beroenden.
- [ATT_GORA.md](../ATT_GORA.md) – aktuell backlog och delbelägg.
- [Guardrailbelägg](guardrailkontroll_belagg.md) – 16 dokumenterade nekanden.
- [Januarirepetitionen](../scripts/simulation/januari_repetition/RAPPORT.md) – simulerad kalender mot isolerad Postgres.
- [Novemberperiodens rapport](../scripts/simulation/period_2026_11/RAPPORT.md) – dokumenterade Lakebase-steg.
- [Projekt 11](../projekt/11_utveckling_och_andringshantering/PROJEKTPLAN.md) – förhandsmiljö, CLI och införda ändringsärendetabeller.
- [Projekt 5](../projekt/05_kapitalförvaltning/PROJEKTPLAN.md) och [A8](../projekt/06_avdelningsfunktioner/A8_BUFFERT_OCH_BOKSLUT_DESIGNSTOPP.md) – kapital- och värderingsunderlag.
