# Compliance, styrning och kontinuitet – utredning av AP5, AP6 och AP8

> **Status:** Utredning och planeringsunderlag 2027-01-01. Inga beslut är fattade och inget är byggt.
> **Underlag:** `origin/main` på `98f298f`. Kod, dokument och Git-historik är lästa. Lakebase och `svc_test` har inte lästs.
> **Kompletterad:** 2027-01-01 med §9, som skiljer våra egna driftstartskriterier från kraven på ett verkligt tjänstepensionsföretag.
> **Gäller:** K6, K7, K8 och K12 i [driftplanen](driftstart_beslutsforslag.md) (B-065) inför genomgången vecka 8.
> **Hör ihop med:** [programstatus](programstatus.md), [backupförslaget](backup_beslutsforslag.md), [styrdokumentshierarkin](../05_styrdokument/styrdokumentshierarki.md).

## 1. Sammanfattning

Grunden är god. Regelkedjan från källa till produktregel finns, behörigheterna ligger i ett enda åtkomstregister
och mänskliga beslut är tekniskt spärrade. Det som saknas är lagret ovanpå: register, antagna styrdokument, en
incidentlogg och en arbetsyta för compliance.

| Kriterium | Läge | Det som avgör |
|---|---|---|
| K6 compliance-yta | Delvis | Översynen och läsgatewayen finns. Yta, mandat och sparat kvitto saknas |
| K7 AI- och behandlingsregister | Ej uppfyllt | Uppgifterna finns utspridda i konfigurationen, men inget register finns |
| K8 IKT, kontinuitet, incidenter, återläsning | Delvis | Backup och återställning är byggda. Register, mål och incidentlogg saknas |
| K12 fyra antagna styrdokument | Ej uppfyllt | Ett av fyra finns som utkast och gäller bara kapitalförvaltningen |

**Uppfyllda kriterier betyder inte att lagen är uppfylld.** K1–K22 är Karls egna mål för vecka 8. Ett verkligt
tjänstepensionsföretag måste därutöver ha tillstånd, lämplighetsprövade personer, fyra centrala funktioner och
rapportering till Finansinspektionen. [§9](#9-interna-kriterier-och-kraven-på-ett-verkligt-företag) går igenom
kraven ett för ett.

Fyra iakttagelser påverkar planen mest:

1. **Inkomstbasbeloppet för 2027 saknas i repot.** Årsskiftesrutinen är inte utförd, och översynen slutade varna
   vid nyår. Saknas värdet även i Lakebase stoppar det premierna för januari 2027, som planeras in den 8 februari (§3.5).
2. **K12 täcker inte lagens lista.** LTF 9 kap. 4 § räknar upp nio styrdokument. K12 kräver fyra, och tre av dem står
   inte i den listan. Det går att starta så, men luckan ska vara synlig (§3.4).
3. **Riskhantering och internrevision saknar utpekat ansvar.** Lagen kräver fyra centrala funktioner. Compliance
   kan inte granska sitt eget arbete oberoende (§4.4).
4. **En månadsvis backup räcker inte som kontinuitetsmål** när bolaget bokför och betalar ut varje månad (§3.3).

**Rekommenderat första bygguppdrag:** kort [AP5-1](#ap5-1-täta-complianceöversynen-och-årsskiftet), som rättar översynen och
årsskiftet. Det är litet, kräver inget mandatbeslut och ger de automatiska kontroller som registren sedan byggs på.

## 2. Nuläge

### 2.1 Styrdokument och beslutshierarki

| Del | Finns | Status |
|---|---|---|
| Fyrlagermodellen: källa, tolkning, styrdokument, operativt arbete | B-010 | Beslutad |
| Compliance äger regelverk och styrdokumentsstruktur | B-011 | Beslutad |
| SD-STYR-001, styrdokumentshierarkin | v0.1, 2026-10-24 | Utkast. Omfattar bara kapitalförvaltningen |
| SD-KAP-001, placeringsriktlinjen | v0.1, 2026-10-24 | Utkast |
| SD-KAP-SIM-001, aktiv simulerad förvaltning | v0.1 | "Beslutsunderlag och provpolicy". Saknar standardmetadata och versionshistorik |
| AI-policy, informationssäkerhet och kontinuitet, dataskydd | – | Saknas |
| `01_styrelse/`, `02_policies/`, `04_processer/` | Mappar | Tomma |

I praktiken styrs bolaget av `BESLUTSLOGG.md`, åtkomstregistret, körpolicyn och policyfilerna för ärenden och
standardflöde. De är versionsstyrda och verkställs av kod. De är däremot inte knutna till antagna styrdokument.

### 2.2 Regelverk, tolkningar och produktregler

- Källregistret v1.0 och regelverkskartan v2.0 (kontroll 2026-10-11), elva regelverksunderlag, tio tolkningar och
  34 produktregler finns.
- Gatewayen `regelverk` läser 72 godkända dokument med handtag, version, status och kontrollsumma
  ([regulatory.py](../src/agents/gateways/regulatory.py)). 19 av dem saknar versionsuppgift, bland annat alla elva
  regelverksunderlagen.
- [Complianceöversynen](../03_skills/regelverk/complianceöversyn.md) gör tio maskinella kontroller av spårbarheten.
  Körd på den här revisionen 2027-01-01: **0 fel, 2 varningar och 17 informationsfynd**.
- [Regelförändringsflödet](Agentsystem/regelförändringsflöde.md) är beskrivet men inte byggt som helhet.
  Parameterändringar går genom bolagsorkestratören.

### 2.3 Complianceagenten

| Fråga | Läge |
|---|---|
| Verktyg | Läser regeldokument och produktparametrar, räknar en exempelpremie, skriver utkast, delegerar till aktuarien och läser andra teams resultat |
| Spärrar | Ingen kunddata. Databasrollen `agent_compliance` läser två tabeller och kan bara lägga till loggrader |
| Tak | 16 steg, 30 verktygsanrop och 1,50 USD per körning |
| Kan inte | Köra översynen, läsa styrdokumenten, läsa register (de finns inte) |
| Mänsklig roll | Inloggningsrollen `compliance` finns, men har inga områden och ingen beslutsrätt |
| Arbetsyta | Saknas. Startsidan visar en väntetext |

### 2.4 Register

Inget av de tre registren finns. Det mesta av det tekniska innehållet går däremot att läsa ur konfigurationen:

| Register | Finns redan | Måste skrivas av en människa |
|---|---|---|
| AI-register | Agent, team, verktyg, tak (`ecosystem.yaml`), modell och reserv (`ai_config.yaml`), beslutsrätt (`beslutsratt_per_roll.md`) | Ändamål, ansvarig, riskklass med skäl, mänsklig tillsyn |
| Behandlingsregister | 46 av tjänstelagrets 98 operationer är märkta som personuppgifter. Tabellbehörighet per databasroll | Ändamål, rättslig grund, kategorier, mottagare, överföring, gallring |
| IKT-register | AI-leverantörerna i `ai_config.yaml`. Externa adresser i koden | Kritikalitet, mål, avtal, region, utträdesplan |

### 2.5 Incidenter, kontinuitet, backup och återställning

- **Backup.** Kontrollsummor, ögonblicksbild, verifiering och gallring är byggda. Standardflödet tar egen backup
  innan det skriver. Backup tas för hand före migrationer.
- **Återställning.** `restore_database.py --prov-svc-test` återställer till ett tillfälligt schema i `svc_test` och
  jämför radantal och sekvenser. Ett fel i sekvenserna hittades och rättades 2026-12-19 (`58e0331`, `96cbc39`).
- **Stopp.** Spärrfilen `drift/PAUS` stoppar standardflödet och motpartsleveransen.
- **Saknas.** Schemalagd backup, kopia utanför datorns disk, kontinuitetsmål, incidentlogg, klassning och en skriven
  återställningsrutin. Databasroller, `logs/` och tabeller utan modell följer inte med i en återställning.
- Två händelser skulle ha stått i en incidentlogg: **förlusten av Lakebase-projektet** (upptäckt 2026-10-11) och
  **sekvensfelet** i återställningen (2026-12-19).

### 2.6 Spårbarhet, ansvar och mänskliga beslut

- Nekade försök, förslag, godkännanden och ändringar skrivs till `operation_events`, som agenterna bara kan lägga till rader i.
- 64 operationer är `HUMAN_ONLY`. Beslutsrätten genereras ur samma register som spärren använder, och ett test
  faller om dokumentet är inaktuellt.
- Guardrailkontrollen nekade 16 av 16 försök i `svc_test` 2026-12-19.
- Agenternas körjournal finns bara som lokala filer och ingår inte i backupen. Lagringen avgörs i AP7.
- Karl bär alla mänskliga roller. Roll och beslut loggas, men det är ingen oberoende kontroll.

## 3. Luckor mot kriterierna

*Byggt* betyder att koden finns. *Verifierat* betyder att det finns belägg för att den fungerat.

### 3.1 K6 – compliance-yta

| Krav | Finns | Byggt | Verifierat | Återstår |
|---|---|---|---|---|
| Visa källregister, tolkningar och produktregler med version och giltighet | Dokumenten | Läsgateway, webbens skal, inloggningsroll | Gatewayen testad lokalt | Läsvyn, och versionsuppgift på 19 dokument |
| Köra översynen därifrån | Skill och skript | Tio kontroller | Körd lokalt 2027-01-01 | Mandat, körning från ytan och kvitto |

**Kvittot måste byggas medvetet.** Tjänstelagret loggar bara operationer som ändrar data eller rör personuppgifter
(`ServiceLayer.execute`). En ren läskörning av översynen lämnar alltså inget spår.

### 3.2 K7 – AI-register och behandlingsregister

| Krav | Finns | Byggt | Verifierat | Återstår |
|---|---|---|---|---|
| AI-register per team och agent | Sex aktiva agentprofiler | Underlaget i konfigurationen | Beslutsrätten testas mot källan | Registret, klassningen, kontroll och läsvy |
| Behandlingsregister för fem områden | PR-ITP1-031, GDPR-underlaget | PII-märkning i tjänstelagret | – | Registret, kontroll och läsvy |

Utöver de sex agenterna behöver registret **utvecklaragenten** (Claude via CLI, B-060), **kundchattboten** (planerad, K21)
och **utvecklingsverktygen** Claude Code och Codex. De går utanför AI-lagret men kan se bolagets material.

### 3.3 K8 – IKT, kontinuitet, incidenter och återläsning

| Krav | Finns | Byggt | Verifierat | Återstår |
|---|---|---|---|---|
| IKT-register för fem leverantörer | – | – | – | Registret |
| Kontinuitetsmål | – | – | – | Beslut om mål |
| Incidentlogg | – | `operation_events` och driftloggar | – | Logg, klassning och rutin |
| Prövad återläsning | Commitmeddelande | Provåterställning | Uppges utförd 2026-12-19 | Sparat kvitto med backup, radantal, sekvenser och tid |

Kriteriets fem leverantörer räcker inte. Koden använder också Google Fonts, unpkg (webbens htmx), och nyhetsflöden från
Nasdaq, Riksbanken och ECB. Om unpkg inte svarar kan webbens interaktiva delar sluta fungera. Den enklaste åtgärden är
att lägga htmx och typsnittet lokalt.

**Backupfrekvensen.** Karls tidigare besked är högst en schemalagd backup i månaden. Det kan ge upp till en månads
förlust av handlagda ärenden och beslut. Standardflödets egen backup minskar risken, men bara när flödet skriver.
Jag föreslår att frekvensen styrs av händelser i stället för kalendern (beslut 5).

### 3.4 K12 – fyra antagna styrdokument

| Dokument | Finns | Återstår |
|---|---|---|
| Styrdokumentshierarkin | Utkast v0.1 | Vidga till hela bolaget, lägg till styrdokumentsregister, anta |
| AI-policy | – | Skriv och anta |
| Informationssäkerhet och kontinuitet | – | Skriv och anta |
| Dataskyddspolicy | – | Skriv och anta |

[LTF 9 kap. 4 §](https://lagen.nu/2019:742) kräver styrdokument för nio områden. De ska fastställas av styrelsen och ses
över minst en gång per år:

| LTF 9 kap. 4 § | Läge i bolaget |
|---|---|
| 1. Riskhantering | Saknas |
| 2. Internkontroll | Saknas. Delar är byggda som spärrar och kontroller |
| 3. Internrevision | Saknas |
| 4. Försäkringstekniska riktlinjer | Innehåll finns i [aktuariell grund](../01_domän/aktuariell_grund.md), inte som styrdokument |
| 5. Uppdragsavtal | Saknas. IKT-registret ger underlag |
| 6. Uppgiftslämnande till FI | Saknas |
| 7. Ersättningar | Saknas. Sannolikt ett kort dokument i simuleringen |
| 8. Investeringsriktlinjer | Utkast: placeringsriktlinjen |
| 9. Intressekonflikter | Saknas |

Min rekommendation är att **behålla K12 som det är** och låta styrdokumentsregistret visa alla nio med status. Då hinner
fyra bra dokument bli klara, och genomgången visar ärligt vad som återstår. Placeringsriktlinjen är frivillig i K12 men
ett lagkrav i den regim som simuleras. Den bör därför prioriteras efter de fyra, i samråd med Codex.

### 3.5 Motsägelser och fel

| # | Iakttagelse | Följd | Åtgärd |
|---|---|---|---|
| M1 | Inkomstbasbelopp 2027 saknas i källregistret och i `seed_base_amounts.py` på den granskade revisionen. Koden gissar inte utan stoppar: "Inkomstbasbelopp saknas för 2027" | Januari 2027 kan inte premieberäknas. Om Lakebase redan har värdet är inte kontrollerat | AP5-1, sedan ett eget Lakebase-steg |
| M2 | Översynens årsskifteskontroll körs bara oktober–december och letar bara efter nästa år (`_check_year_end`) | Varningen försvann 1 januari utan att något åtgärdats | AP5-1 |
| M3 | Översynen känner bara igen orden "utkast", "inte antaget" och "ej antaget" | SD-KAP-SIM-001 är inte antaget men rapporteras inte som det | AP5-1 |
| M4 | Ändringar i `04_regulatoriskt/` och `05_styrdokument/` väljer inte testgruppen `compliance` (`tests/suites.toml`) | Dokumenten kan ändras utan att översynen körs | AP5-1 |
| M5 | [agentekosystem.md](agentekosystem.md) §5.4 och agentens mandat säger att styrdokument kan läsas och granskas. Gatewayen saknar `05_styrdokument/` | Agenten kan inte utföra sitt dokumenterade mandat | AP5-5, beslut 2 |
| M6 | Guardrailbelägget binder tre policyfiler. Gatewayens dokumentlista, `ai_config.yaml`, `roles.yaml` och de två flödespolicyerna ingår inte | En utökad läsrätt kan införas utan att belägget ser inaktuellt ut | AP5-5 |
| M7 | Programstatus och översynens beskrivning anger 0 varningar och 18 informationsfynd | Inaktuellt sedan SD-KAP-SIM-001 kom till | Vid merge |
| M8 | Backupförslaget säger att återställning inte provats mot Postgres | Inaktuellt sedan `58e0331` | AP6-3 |
| M9 | [T-ITP1-010](../04_regulatoriskt/tolkningar/T-ITP1-010-tvarregler.md) avgör inte vilken DORA-nivå bolaget har | Med över 500 försäkrade gäller varken undantaget (högst 15 medlemmar) eller den förenklade ramen (färre än 100) | AP5-2 |
| M10 | AI-underlaget är från 2026-10-11 och nämner inte sommarens ändringsförordning | Datumen för högriskkrav är fel om man följer ursprungstexten | AP5-2 |
| M11 | Lakebase låg i `us-east-2` när projektet skapades 2026-07-08. [Mönstret för externa tjänster](externa_tjanster_monster.md) (utkast) kräver behandling inom EU/EES. Regionen efter återskapandet 2026-10-11 är inte dokumenterad | Måste redovisas som överföring till tredje land, även om uppgifterna är syntetiska | AP5-4 och AP6-1 |
| M12 | [harness.md](harness.md) anger 30 dagars gallring av samtalshistorik. Jag hittade ingen kod som gallrar | Registret får inte påstå en gallring som inte sker | AP5-4 |
| M13 | SD-KAP-SIM-001 låter en person granska sitt eget förslag. SD-STYR-001 kräver att beredning, granskning och beslut framgår | Godtagbart i simuleringen om det skrivs ut som undantag | AP8-1 |

### 3.6 Rättsläge som registren ska bygga på

Kontrollerat 2027-01-01. Texten är underlag för AP5-2, inte en fastställd tolkning.

- **LTF 9 kap.** (läst i [lagen.nu](https://lagen.nu/2019:742), ändrad till och med SFS 2026:641). 8 § kräver funktioner
  för riskhantering, regelefterlevnad och internrevision samt en aktuariefunktion. Enligt 12 § ska internrevisionen vara
  oberoende av det den granskar. 2 § kräver beredskapsplan och hänvisar till DORA. 20–21 §§ kräver en egen risk- och
  solvensbedömning varje år.
- **DORA.** Undantaget gäller högst 15 medlemmar ([artikel 2](https://www.springlex.eu/en/packages/dora/dora-regulation/article-2/))
  och den förenklade ramen färre än 100 ([artikel 3](https://www.springlex.eu/en/packages/dora/dora-regulation/article-3/)).
  Registret över IKT-leverantörer krävs enligt [artikel 28](https://www.springlex.eu/en/packages/dora/dora-regulation/article-28/).
- **AI-förordningen.** Ändringsförordningen [gäller sedan 27 juli 2026](https://www.lewissilkin.com/insights/2026/07/27/the-digital-omnibus-on-ai-enters-into-force-today-102nedo).
  Kraven för fristående högrisksystem flyttades till 2 december 2027. Skyldigheten att upplysa den som talar med en AI
  flyttades inte och gäller sedan 2 augusti 2026, vilket berör kundchattboten. Uppgifterna kommer från
  advokatbyråers sammanfattningar och ska kontrolleras mot EUT i AP5-2.

## 4. Målarkitektur

### 4.1 Princip: en källa per sak

| Uppgift | Enda källa | Visas i |
|---|---|---|
| Vad en agent får göra | `access_register.yaml`, `ecosystem.yaml` | Beslutsrätt per roll, AI-registret (härlett) |
| Vilken modell som används | `ai_config.yaml` | AI-registret (härlett), IKT-registret (kontrolleras) |
| Vad en människa får göra | `roles.yaml` | Beslutsrätt per roll |
| Varför AI används, riskklass och tillsyn | AI-registret | Compliance-ytan |
| Varför personuppgifter behandlas | Behandlingsregistret | Compliance-ytan |
| Leverantörer och mål | IKT-registret | Compliance-ytan |
| Principer och mandat | Antagna styrdokument | Compliance-ytan |
| Vad som hänt | `operation_events`, körjournal, incidentlogg | Spårvyn (AP7), compliance-ytan |

**Registren ger aldrig behörighet.** De beskriver och bedömer det som konfigurationen redan tillåter. Strider de mot
varandra gäller konfigurationen tekniskt, och avvikelsen blir ett fynd.

### 4.2 Registrens form

Markdown i repot enligt B-012 och B-065 D5, förslagsvis i `04_regulatoriskt/04_register/`:

```text
04_regulatoriskt/04_register/
├── ai_register.md
├── behandlingsregister.md
├── ikt_register.md
└── incidentlogg.md
```

Styrdokumentsregistret läggs som en tabell i SD-STYR-001. Varje registerpost får ett stabilt ID, till exempel
`AI-FORS-01`, `BEH-LON-01` eller `IKT-LAKEBASE`.

AI-posten har två delar:

1. **Bedömning, skriven av människa:** ändamål, ansvarig roll, riskklass med skäl, mänsklig tillsyn, berörda
   behandlingar, bedömningsdatum och ett **fingeravtryck** av den konfiguration som bedömdes.
2. **Teknikblock, genererat:** modell, reserv, verktyg, personuppgifter och beslutsrätt, enligt samma metod som
   [beslutsrätten per roll](beslutsratt_per_roll.md).

Ändras modell, reserv, verktyg eller åtkomstnivå stämmer fingeravtrycket inte längre. Posten visas då som
**behöver omprövas** tills en människa bedömt den på nytt. Kostnadstak räknas inte in, eftersom de inte ändrar risken.

### 4.3 Compliance-ytan

En yta i det befintliga skalet, `/team/compliance`, med fyra områden enligt [idélistan](idelista.md):

| Område | Innehåll | Steg |
|---|---|---|
| Regelverk och styrdokument | Källor, tolkningar, produktregler och styrdokument med version, status och giltighet | AP5-5 |
| Register | AI, behandlingar och IKT, med poster som behöver omprövas överst | AP5-6 |
| Översyn och åtgärder | Kör översynen, se fynd, hitta tidigare kvitton | AP5-7 |
| Incidenter | Öppna och avslutade incidenter | AP5-6 |

Läsvyn använder regelverksgatewayen. Då ser människa och agent samma dokument, version och kontrollsumma.
Webben har i dag ingen funktion som visar Markdown som HTML. Börja med strukturerade fält och tabeller och visa
brödtext som text, så behövs inget nytt beroende.

Samtalet med complianceagenten ska enligt B-062 (G9) bli rollens startsida. Det är inget krav i K6 och byggs efter läsvyn (AP5-8).

**Översynen som återanvändbar operation.** Samma funktion används från fyra håll: skriptet, testet, ytan och agenten.
Den registreras en gång i tjänstelagret, utan personuppgifter, och lämnar ett kvitto med datum, commit, kontrollsumma
och antal fynd. Rapporten går att återskapa exakt, eftersom samma dokument och datum ger samma resultat.

### 4.4 Ansvar och oberoende kontroll

| Linje | Vem | Uppgift |
|---|---|---|
| 1. Verksamheten | Försäkring, kapital, aktuarie och övriga team, med ansvarig människa | Gör rätt, äger sina registerposter, rapporterar incidenter |
| 2. Regelefterlevnad | Complianceteamet och compliance-rollen | Tolkar regler, håller register och struktur, kör översynen, rapporterar till styrelse och VD |
| 2. Riskhantering | **Inget utpekat.** Karl tills vidare, med underlag från aktuarien | Samlad riskbild och risk- och solvensbedömning |
| 2. Aktuariefunktion | Aktuarieteamet och aktuarierollen | Kvalitet i beräkningar. Lagen kräver en oberoende ansvarig |
| 3. Internrevision | **Saknas** | Granskar även compliance, oberoende |
| Styrelse och VD | Karl | Antar styrdokument, tar emot rapporter, beslutar om åtgärder |

Tre regler ger så mycket oberoende som simuleringen tillåter:

1. **Tolka och granska är skilda körningar.** Den körning som skrivit en tolkning eller ett styrdokument granskar den inte.
2. **Granskaren kommer från en annan modellfamilj.** Codex granskar det Claude skrivit, och tvärtom, med enbart läsrätt
   och utan författarens samtal. Det täcker de fyra styrdokumenten inför vecka 8.
3. **Granskningen rapporteras till Karl som styrelse**, inte till compliance, och fynden ändras inte av den granskade.

En internrevisionsagent bör bli ett eget team senare. Till dess skrivs luckan ut i SD-STYR-001. Karl har alla mänskliga
roller, så detta är en simulering av oberoende och inte ett verkligt oberoende.

### 4.5 Vad som kräver en människa

| Agenten får | Bara en människa får |
|---|---|
| Läsa regler, styrdokument och register | Anta styrdokument och sätta giltighetsdag |
| Köra översynen | Fastställa riskklass och rättslig grund |
| Föreslå registerposter och styrdokumentstext som utkast | Godkänna tolkningar |
| Föreslå incidentklass | Klassa och stänga en incident |
| Föreslå åtgärder | Ändra mandat, modell eller leverantör |

Inget nytt godkännandeverktyg behövs i första versionen. Antagandet görs genom Karls uttryckliga besked, en
beslutspost och ifylld metadata. Merge är inte ett antagande, vilket SD-STYR-001 redan anger.

### 4.6 Förslag till kontinuitetsmål

Värdena är mina förslag och kräver Karls beslut. Inget av dem är uppmätt.

| Förmåga | Längsta avbrott | Största dataförlust | Hur |
|---|---|---|---|
| Bokföring, utbetalning och beslut i Lakebase | 2 arbetsdagar | Arbetet sedan senaste händelsestyrda backup, högst 7 dagar | Backup före och efter stängning och utbetalning, annars varje vecka |
| Den lokala datorn | 5 arbetsdagar | Som ovan | Repo på GitHub, backupkopia på annan plats, skriven rutin |
| AI-leverantör | 1 arbetsdag | Ingen | Reserv hos den andra leverantören, annars manuell handläggning |
| GitHub | 5 arbetsdagar | Senaste push | Lokala kloner |

Viktigast av allt: efter en återställning ska banken stämmas av **innan** en utbetalning körs igen (PR-ITP1-034).

## 5. Arbetskort

Korten är numrerade efter arbetspaket, så att de inte förväxlas med K- och D-numren i driftplanen.

Nivåer: **liten** (Haiku), **mellan** (Sonnet), **stor** (Opus eller motsvarande Codex). Modellen är ett förslag och
granskningen ska alltid göras av någon annan än den som byggt.

### Översikt

| Kort | Innehåll | K | Beror på | Nivå | Karls beslut |
|---|---|---|---|---|---|
| [AP5-1](#ap5-1-täta-complianceöversynen-och-årsskiftet) | Täta översynen och årsskiftet | K6 | – | Mellan | Nej |
| [AP5-2](#ap5-2-uppdatera-regelunderlaget) | Uppdatera regelunderlaget | K7, K8 | – | Stor | Godkänna tolkningen |
| [AP5-3](#ap5-3-ai-register) | AI-register med kontroll | K7 | AP5-1, beslut 1 | Stor, sedan mellan | Riskklasser |
| [AP5-4](#ap5-4-behandlingsregister) | Behandlingsregister med kontroll | K7 | AP5-1, beslut 1 | Mellan | Rättslig grund, gallring |
| [AP6-1](#ap6-1-ikt-register-och-kontinuitetsmål) | IKT-register och mål | K8 | Beslut 1 och 4 | Mellan | Målen |
| [AP6-2](#ap6-2-incidentlogg-och-klassning) | Incidentlogg och klassning | K8 | Beslut 1 | Liten | Klassningen |
| [AP6-3](#ap6-3-backup-schema-och-återställningsrutin) | Backup, schema och återställning | K8 | Beslut 5 | Mellan | Plats, schema, Lakebase-läsning |
| [AP5-5](#ap5-5-läsvy-för-regelverk-och-styrdokument) | Läsvy för regler och styrdokument | K6 | Beslut 2 | Mellan | Läsrätten |
| [AP5-6](#ap5-6-läsvy-för-register-och-incidenter) | Läsvy för register och incidenter | K7, K8 | AP5-5, AP5-3, AP5-4, AP6-1, AP6-2 | Liten | Nej |
| [AP5-7](#ap5-7-översynen-från-ytan-och-för-agenten) | Översynen från ytan och agenten | K6 | AP5-1, AP5-5, beslut 3 | Stor | Mandatet |
| [AP8-1](#ap8-1-styrdokumentshierarkin-för-hela-bolaget) | Hierarkin för hela bolaget | K12 | AP5-2 | Stor | Antagande |
| [AP8-2](#ap8-2-tre-policyer) | Tre policyer | K12 | AP8-1, AP5-3, AP5-4, AP6-1, AP6-2 | Stor | Antagande |
| [AP8-3](#ap8-3-oberoende-granskning-och-antagande) | Oberoende granskning och antagande | K12 | AP8-1, AP8-2 | Stor, annan leverantör | Fyra beslut |
| [AP5-8](#ap5-8-samtal-med-complianceagenten) | Samtal med complianceagenten | – | AP5-5–AP5-7 | Mellan | Efter vecka 8 om tiden inte räcker |

**Gemensamt för alla kort:** egen gren, inga skrivningar i Lakebase om det inte står, inga personuppgifter i register
eller logg, relevanta tester gröna och redovisade, merge efter Karls OK.

### AP5-1 Täta complianceöversynen och årsskiftet

> **Läge 2027-01-01:** byggt på grenen `claude/ap5-1-arsskifte`, inte mergat. IBB 2027 är kontrollerat mot den
> officiella [SFS 2026:1870](https://svenskforfattningssamling.se/doc/20261870.html).

- **Mål:** Översynen ska inte kunna visa grönt när årsskiftet är ogjort eller ett dokument saknar antagande.
- **Gör:** Kontrollera både innevarande och nästa år (M2). Kräv ett av hierarkins statusvärden (M3). Låt ändringar i
  `04_regulatoriskt/`, `05_styrdokument/` och `01_domän/produktregler/` välja testgruppen `compliance` (M4). För in
  K-IBB-2027 i källregister, parameterregister och `seed_base_amounts.py` från förordningen.
- **Godkänt när:** Översynen per 2027-01-01 på dagens dokument ger en varning om IBB 2027, och varningen försvinner när källan är införd.
  SD-KAP-SIM-001 rapporteras som ej antaget. Regeringen har [fastställt 86 600 kr](https://www.regeringen.se/artiklar/2026/11/inkomstbasbelopp-och-inkomstindex-for-ar-2027-faststallt/).
  Värdet och SFS-numret ska kontrolleras mot den publicerade förordningen innan de förs in.
- **Verifiering:** Nya fall i `tests/test_compliance_review.py`, testgrupperna `compliance`, `premiums` och `tooling`.
- **Ingår inte:** Införandet i Lakebase. Det är ett eget steg med backup och Karls OK, före 8 februari. Resten av
  årsskiftesrutinen (SLR, skattetabell, SINK och bankkalender) redovisas som en lista med läge per post.

### AP5-2 Uppdatera regelunderlaget

- **Mål:** Registren och policyerna ska vila på aktuell rätt.
- **Gör:** Uppdatera `dora.md`, `ai_forordningen.md` och `ltf.md` med §3.6, kontrollerat mot EUR-Lex och Riksdagen.
  Ge alla elva underlagen versionsuppgift. Föreslå ny version av T-ITP1-010 som tar ställning till DORA-nivån.
- **Godkänt när:** Varje påstående har artikel eller paragraf och kontrolldatum. Advokatbyråers sammanfattningar är inte enda källa.
- **Verifiering:** Översynen utan nya fel. Oberoende läsning av tolkningen.

### AP5-3 AI-register

- **Mål:** Varje AI-användning har ändamål, ansvarig, riskklass, tillsyn och kontroller.
- **Gör:** Registerformatet enligt §4.2, poster för de sex agenterna, utvecklaragenten, utvecklingsverktygen och kundchattboten
  (planerad). Team utan AI anges uttryckligen. Generator för teknikblocket och fingeravtryck.
- **Godkänt när:** Ett test faller om en aktiv agent saknar post, om en post pekar på en agent som inte finns eller om
  teknikblocket är inaktuellt. En ändrad modell gör posten "behöver omprövas".
- **Verifiering:** Test med ändrad kopia av konfigurationen, som i `tests/test_decision_rights.py`.
- **Uppdelning:** Format, generator och klassningsförslag av stor modell. Posternas text av mellanstor.

### AP5-4 Behandlingsregister

- **Mål:** De fem områdena i K7 är beskrivna så att GDPR artikel 30 går att följa.
- **Gör:** Poster för löneunderlag, premier, utbetalningar, ärenden och kundsidan (planerad). Lägg till agentsamtal och
  loggar, inloggningar samt backuper. Ange båda AI-leverantörerna som mottagare där reservkedjan kan nå dem. Redovisa
  region och gallring som de faktiskt är (M11, M12).
- **Godkänt när:** Alla 46 operationer med personuppgifter hör till en behandling. Ett test faller om en ny sådan operation saknar post.
- **Verifiering:** Testet samt stickprov mot databasrollerna i `agent_roles.py`.

### AP6-1 IKT-register och kontinuitetsmål

- **Mål:** Leverantörer, beroenden och mål är kända och beslutade.
- **Gör:** De fem i K8 samt tjänsterna i §3.3, Claude-licensen för CLI och Codex. Per post: tjänst, kritikalitet, data,
  region, avtalsläge, mål, reserv och utträde. För in de mål som Karl beslutat. Föreslå om htmx och typsnittet ska läggas lokalt.
- **Godkänt när:** Ett test faller om en leverantör i `ai_config.yaml` eller en extern adress i `src/` saknar post.
- **Verifiering:** Testet. Karl bekräftar uppgifter som bara syns i hans konton, till exempel Lakebase-regionen.

### AP6-2 Incidentlogg och klassning

- **Mål:** En incident går att registrera, klassa, följa upp och avsluta.
- **Gör:** Logg med ID, tid, upptäckt, påverkan, klass, åtgärd, rotorsak och beslutande. Tre klasser: låg, betydande och
  allvarlig. Rutin på en sida: stoppa med `drift/PAUS`, säkra spår, bedöm, återställ, stäm av och lär. Registrera de två
  händelserna i §2.5 i efterhand.
- **Godkänt när:** Båda posterna är kompletta utan personuppgifter eller hemligheter. Rutinen anger när
  personuppgiftsincident och DORA-rapportering ska bedömas.
- **Verifiering:** En torr genomgång av ett påhittat fall, till exempel dubbel bankfil efter återställning.

### AP6-3 Backup, schema och återställningsrutin

- **Mål:** Bolaget kan återställas inom de beslutade målen, och det finns bevis.
- **Gör:** Uppdatera backupförslaget (M8). Skriv återställningsrutinen med ordning för databas, roller och avstämning mot
  bank. Låt provåterställningen spara ett kvitto. Ta ställning till tabeller utan modell och `logs/`.
- **Godkänt när:** Ett kvitto visar backupens namn, commit, radantal, sekvenser och tidsåtgång. En kopia finns på en annan
  disk och klarar kontrollen.
- **Verifiering:** Provåterställning till `svc_test`. Första schemalagda körningen följs upp.
- **Kräver Karl:** Kopieringsplats, schemats aktivering i Windows och OK för läsningen av Lakebase.

### AP5-5 Läsvy för regelverk och styrdokument

- **Mål:** Compliance-rollen ser källor, tolkningar, produktregler och styrdokument med version och giltighet.
- **Gör:** `/team/compliance` i skalet, egen yta i `roles.yaml` och styrdokumenten i gatewayen. Utöka
  guardrailbeläggets kontrollsummor med gatewayens dokumentlista (M6).
- **Godkänt när:** Rollen landar på ytan, andra roller utan behörighet nekas och ett utkast aldrig kan förväxlas med ett gällande dokument.
- **Verifiering:** Webbtester för rollerna, guardrailkontrollen lokalt och i `svc_test`, prov i förhandsmiljön.

### AP5-6 Läsvy för register och incidenter

- **Mål:** Registren och incidentloggen syns i ytan.
- **Gör:** Lägg registren i gatewayen och visa posterna. Poster som behöver omprövas ligger överst.
- **Godkänt när:** Alla poster visas, varje post länkar till agent, behandling eller leverantör, och ett trasigt register ger ett tydligt fel.
- **Verifiering:** Webbtester och prov i förhandsmiljön.

### AP5-7 Översynen från ytan och för agenten

- **Mål:** Översynen körs av människa eller agent genom samma operation och lämnar kvitto.
- **Gör:** Operation i tjänstelagret, egen podd som bara compliance får, knapp i ytan och kvitto enligt §4.3.
  Utöka översynen med registrens kontroller.
- **Godkänt när:** Körning från rollen sparar aktör, commit, kontrollsumma och fynd. Andra team nekas. Beslutsrätten är omgenererad.
- **Verifiering:** Guardrailkontrollen 16 av 16 plus ett nytt fall, och en körning mot Postgres i förhandsmiljön.

### AP8-1 Styrdokumentshierarkin för hela bolaget

- **Mål:** SD-STYR-001 v0.2 gäller hela bolaget.
- **Gör:** Vidga omfattningen, för in ansvarslinjerna i §4.4, undantaget i M13 och ett styrdokumentsregister med lagens nio områden.
- **Godkänt när:** Varje område har dokument, status och ägare eller en öppen lucka. Registret visar internt kriterium
  och lagkrav i skilda kolumner (§9.5).
- **Verifiering:** Översynen och AP8-3.

### AP8-2 Tre policyer

- **Mål:** AI-policy (SD-AI-001), informationssäkerhet och kontinuitet (SD-SAK-001) och dataskydd (SD-DATA-001).
- **Gör:** Högst två sidor vardera. Skriv principer och mandat. Länka till register och konfiguration i stället för att
  upprepa värden.
- **Godkänt när:** Varje skall-krav pekar på en kontroll som finns eller på en öppen lucka. Standardmetadata är komplett.
- **Parallellt:** De tre kan skrivas samtidigt när registren är på plats.

### AP8-3 Oberoende granskning och antagande

- **Mål:** Karl kan anta fyra granskade dokument.
- **Gör:** Granskning av en annan leverantörs modell med enbart läsrätt. Karl går igenom fynden och beslutar per dokument.
  Därefter beslutspost, metadata, giltighetsdag och nästa översyn.
- **Godkänt när:** Fyra dokument har status *gällande* eller *antagen, kommande*, med beslutsreferens.
- **Verifiering:** Översynen visar inga ej antagna dokument bland de fyra.

### AP5-8 Samtal med complianceagenten

- **Mål:** Rollens startsida blir ett samtal, som för handläggare och aktuarie.
- **Gör:** Återanvänd den gemensamma samtalsmodellen. Samma läsrätt som i AP5-5–AP5-7 och inga skrivverktyg utöver utkast.
- **Godkänt när:** Svar anger källa, version och status.

### Ordning och parallellitet

| Period | Parallellt | Kommentar |
|---|---|---|
| 2–10 januari | AP5-1 · AP5-2 · AP6-2 | Rör olika filer. AP6-2 kräver beslut 1. AP5-1 först, eftersom testvalet hjälper alla andra |
| 11–17 januari | AP5-3 · AP5-4 · AP6-1 · AP5-5 | Kräver beslut 1, 2 och 4. AP5-3 fastställer formatet först |
| 18–24 januari | AP6-3 · AP8-1 · AP8-2 | AP8-2 använder registren. Karls tid är den trånga resursen |
| 25–31 januari | AP5-6 · AP5-7 · AP8-3 | Granskning och antagande |
| 1–7 februari | Rättningar och prov i förhandsmiljön | Inför kontrollpunkten 8 februari |
| Efter det | AP5-8 | Bara om K6–K8 och K12 är klara |

Antagandet hamnar därmed en vecka senare än driftplanens vecka 2–3. Skälet är att policyerna annars skrivs före
registren. AP5-1, AP5-3, AP5-4 och AP6-1 ändrar testfiler och översynen, så **en session i taget** bör äga `compliance_review.py`.
AP5-5 och AP5-7 ändrar mandat och ska inte ligga samtidigt med AP1:s rolländringar i samma filer.

**Lämpar sig för mindre modeller:** AP6-2, AP5-6, texterna i AP5-3 och AP5-4, versionsuppgifter i AP5-2 och schemadelen i AP6-3.
**Bör göras av stor modell:** tolkningar, riskklassning, mandatändringar (AP5-7), policytext och granskning.

## 6. Långsiktig förvaltning

### 6.1 Vad som händer när något nytt införs

| Förändring | Vad fångar den automatiskt | Vad en människa gör |
|---|---|---|
| Ny agent | Test: AI-post saknas | Skriver ändamål, klassar risk, beslutar om mandat |
| Ny modell eller reserv | Fingeravtrycket stämmer inte | Omprövar risk, mottagare och avtal |
| Nytt verktyg eller högre åtkomst | Fingeravtrycket, beslutsrätten och guardrailbelägget blir inaktuella | Godkänner mandatet, omprövar posten |
| Ny operation med personuppgifter | Test: behandling saknas | Anger ändamål och grund |
| Ny leverantör eller extern adress | Test: IKT-post saknas | Bedömer kritikalitet, data och utträde |
| Ny verksamhetsprocess | Delvis, genom operationerna ovan | Kontrollfråga i arbetskortet: ändras ändamål, data, leverantör eller mandat? |
| Ny eller ändrad lag | Ingen automatik ännu, bara gammalt kontrolldatum | Tolkning, konsekvens och beslut |
| Nytt år | Översynens årsskifteskontroll (AP5-1) | Fastställer årsvärdena |

Principen är att **den som inför förändringen uppdaterar registerposten i samma merge**. Compliance granskar men blir
inte sekreterare åt övriga team.

### 6.2 Automatiska kontroller

| Kontroll | När | Följd |
|---|---|---|
| Registrens täckning och teknikblock | Testgruppen `compliance` vid varje berörd ändring | Testet faller |
| Fingeravtryck som inte stämmer | Samma test och i ytan | Varning. Stoppar inte bygget men ska vara åtgärdat före merge till drift |
| Översynen | Vid dokumentändring och varje månad | Fel stoppar, varningar blir åtgärder |
| Översynsdatum på styrdokument och poster | Månadsvis | Varning när datumet passerat |
| Guardrailkontrollen | Vid ändrat mandat | Nytt belägg krävs |
| Provåterställning | Varje kvartal och efter ändrad datamodell | Kvitto, annars incident |

Repot har ingen automatisk byggserver. Kontrollerna körs bara när någon kör testerna. Tills vidare räcker det att
testurvalet väljer dem. En GitHub-körning av `compliance`-gruppen, som varken behöver databas eller nycklar, är ett
naturligt senare steg.

### 6.3 Återkommande rytm

| Intervall | Aktivitet | Ansvarig |
|---|---|---|
| Månad | Översyn, öppna incidenter, poster att ompröva | Compliance |
| Kvartal | Kort rapport till styrelsen, provåterställning | Compliance, operatör |
| Oktober–december | Årsvärden för nästa år | Compliance, aktuarie |
| År | Styrdokument, riskklasser, leverantörer och oberoende granskning | Karl som styrelse |

Undvik att lägga till fler register. Ett nytt behov ska i första hand bli ett fält i ett befintligt register, och ett
register som ingen kontroll eller vy använder ska tas bort.

## 7. Beslut som Karl behöver fatta

| # | Beslut | Rekommendation | Behövs före |
|---|---|---|---|
| 1 | Var registren ska ligga och hur poster bedöms | `04_regulatoriskt/04_register/`, genererat teknikblock och fingeravtryck | AP5-3, AP5-4, AP6-1, AP6-2 |
| 2 | Läsrätt till styrdokument och register genom regelverksgatewayen | Ja, endast läsning. Det utökar även läsningen för försäkring, aktuarie och orkestratorn, som delar podden | AP5-5 |
| 3 | Complianceagentens mandat att köra översynen | Ja, som egen podd bara för compliance, utan rätt att ändra något | AP5-7 |
| 4 | Kontinuitetsmål | Värdena i §4.6 som startvärden | AP6-1, AP8-2 |
| 5 | Backup: frekvens, kopieringsplats och schema | Före och efter stängning och utbetalning samt varje vecka. Kopia på extern disk eller i moln. Ersätter beskedet om högst en gång i månaden | AP6-3 |
| 6 | Ansvar för riskhantering och internrevision | Karl håller riskhantering tills vidare. Oberoende granskning av annan leverantörs modell. Luckan skrivs ut | AP8-1 |
| 7 | K12:s omfattning | Behåll fyra dokument, visa lagens nio med status och ta placeringsriktlinjen därefter | AP8-1 |
| 8 | Anta de fyra styrdokumenten, ett beslut per dokument | Efter oberoende granskning, mål före 8 februari | K12 |

Beslut 1–3 kan fattas nu. Beslut 4 behövs före 11 januari och 5–7 före 18 januari. IBB 2027 i Lakebase är ett separat OK före 8 februari.

## 8. Avgränsningar och osäkerheter

- Utredningen ändrar ingen kod, konfiguration, databas, beslutspost eller gemensam statusfil.
- Om IBB 2027 finns i Lakebase, vilken region Lakebase har och vilka avtal som gäller är **inte kontrollerat**.
- Provåterställningen 2026-12-19 är belagd genom commitmeddelandet. Jag har inte sett ett separat kvitto.
- Rättsuppgifterna i §3.6 är underlag och ersätter inte kontroll mot officiell text i AP5-2.
- Riskklasser föreslås inte här. De ska bedömas per användningsfall i AP5-3.
- Tidsperioderna bygger på driftplanens datum, inte på en uppskattad arbetstid.

**Vid merge** behöver den som samordnar statusen länka utredningen från programstatus (AP5, AP6 och AP8), rätta M7 och
lägga in de kort som godkänns i ATT_GORA. Mappstrukturen i MASTER_CONTEXT uppdateras först när registermappen skapas.

## 9. Interna kriterier och kraven på ett verkligt företag

### 9.1 Två olika måttstockar

| | Internt driftstartskriterium (K1–K22) | Krav på ett verkligt tjänstepensionsföretag |
|---|---|---|
| Källa | Driftplanen, beslutad i B-065 | Lag, EU-förordning och Finansinspektionens föreskrifter |
| Vem bestämmer nivån | Karl | Lagstiftaren och FI |
| Vem bedömer | Karl vid genomgången vecka 8 | Styrelsen, de centrala funktionerna, revisorn och FI |
| Kan det ändras eller skjutas upp | Ja, genom ett nytt beslut | Nej. Lättnader finns bara där regelverket anger dem |
| Vad *uppfyllt* betyder | Förmågan finns och är visad i simuleringen | Kravet följs löpande, av behöriga personer och med bevis |
| Följden av en lucka | Kriteriet underkänns eller senareläggs | Överträdelse som kan leda till ingripande (LTF 15 kap.) |

Därför används tre skilda uttryck i register, styrdokument och genomgång:

- **Kriteriet är uppfyllt:** K-numret är godkänt med sitt belägg.
- **Kravet simuleras:** arbetssättet finns, men personen, avtalet eller myndigheten är inte verklig.
- **Kravet uppfylls inte:** det saknas, eller kan inte finnas i en simulering.

"Bolaget följer LTF" ska inte skrivas någonstans, inte heller när alla kriterier är gröna.

### 9.2 Kraven i LTF och FFFS 2019:21

Kolumnen *I simuleringen* visar hur långt det går att komma utan verkliga personer, avtal och myndigheter.

| Krav | Internt kriterium | Läge vid vecka 8 enligt planen | Så uppfyller ett verkligt företag kravet | I simuleringen |
|---|---|---|---|---|
| **Tillstånd.** LTF 2 kap. 1 och 4 §§, FFFS 2 kap. | Inget | Saknas | Ansökan till FI med bolagsordning, verksamhetsplan, minst tre års prognoser och kapital | Nej |
| **Lämpliga ägare, styrelse, VD och funktionsansvariga.** LTF 9 kap. 3 §, FFFS 8 kap. 3–4 §§ och 9 kap. | Inget | Karl har alla roller | Prövning av kunskap, erfarenhet, ärlighet och ekonomi. Styrelsens samlade kompetens bedöms. Ändringar anmäls till FI | Nej |
| **Företagsstyrningssystem.** LTF 9 kap. 1 § | K9, K11, K12 delvis | Beslutsrätt och spårbarhet är byggda. Hierarkin antas | Dokumenterad organisation med ansvar, rapportvägar och regelbunden översyn | Delvis |
| **Nio styrdokument.** LTF 9 kap. 4 § | K12 kräver fyra andra | Lagens nio visas med status (§3.4) | Alla nio fastställs av styrelsen och ses över minst varje år | Ja, som dokument |
| **Försäkringstekniska riktlinjer och beräkningsunderlag.** LTF 9 kap. 5 §, FFFS 8 kap. 29–30 och 37–38 §§ | Inget | Innehållet finns i aktuariell grund och produktreglerna | Ges in till FI senast när de börjar användas, med konsekvensredogörelse | Ja, utom ingivandet |
| **Investeringsriktlinjer.** LTF 9 kap. 7 §, FFFS 8 kap. 44–49 §§ | Frivilligt i K12 | Placeringsriktlinjen är utkast | Ges in till FI och offentliggörs, med konsekvensredogörelse | Ja, utom ingivandet |
| **Ersättningar.** LTF 9 kap. 6 och 19 §§, FFFS 8 kap. 42–43 §§ | Inget | Saknas | Styrdokument och system för ersättning, information på webbplatsen | Ja, som kort dokument |
| **Funktion för regelefterlevnad.** LTF 9 kap. 11 § | K6, K7 | Agent, yta och översyn. Karl beslutar | Ansvarig person som rapporterar till styrelse och VD, ger råd och bedömer regeländringar | Delvis |
| **Funktion och system för riskhantering.** LTF 9 kap. 10 och 14–17 §§, FFFS 8 kap. 16, 59–61 §§ | K22 delvis | ALM och solvens beräknas. Ingen har den samlade riskbilden | Ansvarig person, risktolerans, strategier och rapportering för alla riskområden i 15 § | Delvis |
| **Internrevision.** LTF 9 kap. 12 §, FFFS 8 kap. 6 § | Inget | Saknas. Annan modell granskar de fyra dokumenten | Oberoende funktion med egen kompetens som rapporterar direkt till styrelsen. Läggs ofta ut i små företag | Bara som övning |
| **Aktuariefunktion.** LTF 9 kap. 13 §, FFFS 8 kap. 8–15 och 53–57 §§ | K22 delvis | Agenten beräknar. Karl granskar | Ansvarig aktuarie med föreskriven utbildning och minst tre års praktik av de senaste sju. Årlig skriftlig rapport | Arbetet ja, behörigheten nej |
| **Anmälan från funktionsansvarig till FI.** LTF 9 kap. 9 § | Inget | Saknas | En personlig skyldighet när ledningen inte åtgärdar en allvarlig brist | Nej |
| **Internkontroll.** LTF 9 kap. 18 § | K2, K11, K18 | Spärrar, avstämningar och godkännanden är byggda | Ramar, metoder och rapportering samlade i ett system som internrevisionen prövar | Ja, till stor del |
| **Egen risk- och solvensbedömning.** LTF 9 kap. 20–22 §§, FFFS 8 kap. 64–68 §§ | K22 ger underlag | Saknas som helhet | Görs minst varje år och vid väsentlig förändring, används i besluten och rapporteras till FI | Ja, utom rapporteringen |
| **Uppdragsavtal.** LTF 9 kap. 23–26 §§, FFFS 8 kap. 69–71 §§ | K8 delvis | Leverantörerna står i IKT-registret | Skriftliga avtal, anmälan till FI innan de börjar gälla, uppföljning samt insyn för FI och revisor | Delvis |
| **Kontinuitet och beredskapsplan.** LTF 9 kap. 2 § | K8 | Mål, register, incidentlogg och prövad återläsning | Beredskapsplan för hela verksamheten, övad och beslutad, och DORA för IKT | Ja, till stor del |
| **Avsättningar, kapitalbas och kapitalkrav.** LTF 5, 7 och 8 kap. | K22 | Förenklad standardformel per 2027-01-31 | Löpande beräkning enligt föreskrifterna, granskad av aktuariefunktionen | Delvis |
| **Uppgifter till FI.** LTF 14 kap. 5 §, FFFS 2019:22 | Inget | Saknas. K15 är en intern rapport | Återkommande rapporter med kvalitetskontroll | Underlaget ja, inlämningen nej |
| **Revision.** LTF 14 kap. 9 § | Inget | Saknas | Extern revisor som ska rapportera allvarliga förhållanden till FI | Nej |
| **Information till försäkrade.** LTF 4 kap., FFFS 3 kap. | K19, K20 | Besked och portal för syntetiska kunder | Lagstadgat innehåll vid rätt tidpunkt till verkliga personer | Ja, till stor del |

### 9.3 Andra regelverk

Här är kraven sammanfattade från känd rätt och från §3.6. Lydelsen ska kontrolleras mot officiell text i AP5-2.

| Regelverk | Internt kriterium | Vad kriteriet visar | Vad ett verkligt företag behöver därutöver |
|---|---|---|---|
| DORA | K8 | Fem leverantörer, mål, incidentlogg och en provåterläsning | Ledningens ansvar för IKT-risker, en full ram för riskhantering, tester, avtalsvillkor, register i FI:s format som lämnas årligen och rapportering av allvarliga incidenter inom korta tidsfrister |
| GDPR | K7, K12 | Register för fem områden och en policy | Biträdesavtal med varje leverantör, prövad grund för överföring utanför EU/EES, konsekvensbedömning för profilering och AI, rutin för registrerades rättigheter, anmälan av incidenter inom 72 timmar och bedömning av om dataskyddsombud krävs |
| AI-förordningen | K7, K21 | Register, riskklass och att boten säger att den är en AI | Rättslig klassning per användning. För högrisk även dokumentation, loggning, tillsyn och kvalitetsstyrning |
| Redovisning (FFFS 2019:23) | K15 | En intern månadsrapport | Årsredovisning enligt lagen om årsredovisning i försäkringsföretag, reviderad och fastställd |
| Distribution och klagomål | K20, K21 delvis | Frågor och ärenden tas emot | Klagomålsansvarig och rutin. Distributionsreglerna i den omfattning som gäller kollektivavtalad pension |

### 9.4 Vad storleken ändrar

Lagen kräver att styrningen står i proportion till verksamheten. Det ger lättnader, men färre än man kan tro:

- **FI:s detaljregler är lättare för små företag.** FFFS 2019:21 8 kap. 2 § undantar företag med mindre än fem miljarder
  kronor i tillgångar från bland annat 17–19, 22–25, 31–36, 51, 52, 56, 58 och 67 §§. Bolagets kundkapital var 74 miljoner
  kronor vid novemberstängningen, så undantaget skulle gälla. Styrdokumentet för riskhantering kan då göras betydligt kortare.
- **Lagens krav finns kvar.** Undantaget tar inte bort de nio styrdokumenten, de fyra funktionerna, den årliga
  risk- och solvensbedömningen eller anmälningarna till FI.
- **DORA mäter något annat.** Där räknas antalet medlemmar. Med omkring 500 försäkrade gäller varken undantaget eller den
  förenklade ramen (M9). Bolaget är alltså litet enligt FI:s styrningsregler men inte enligt DORA.

### 9.5 Vad ett verkligt företag skulle behöva bygga om

Om Certa skulle bli ett verkligt företag räcker det inte att skriva fler dokument. Fyra saker saknas i grunden:

1. **Människor.** En styrelse med samlad kompetens, en VD och ansvariga för fyra funktioner. Små företag kan lägga ut
   funktioner, men ansvaret ligger kvar. Internrevisionen måste vara oberoende av det den granskar.
2. **Mänskligt ansvar för AI-agenternas arbete.** Lämplighetskravet prövar utbildning, erfarenhet, ärlighet och ekonomi.
   Min läsning är att en agent därför kan utföra arbete åt en funktion men aldrig vara den som ansvarar för den.
3. **Avtal.** Molntjänster och AI-leverantörer på kostnadsfria eller vanliga kundvillkor ger knappast den insyn, den
   uppföljning och det utträde som reglerna kräver. Villkoren är inte granskade.
4. **Relationen till FI.** Tillstånd, ingivna riktlinjer, anmälda avtal, återkommande rapporter och incidenter.

Det mesta som byggs i AP5, AP6 och AP8 går att återanvända: register, spårbarhet, spärrar, översyn och kvitton. Det är
bevisen ett verkligt företag behöver, men inte organisationen bakom dem.

**Så hålls måttstockarna isär i arbetet:**

- Styrdokumentsregistret (AP8-1) får två kolumner: *internt kriterium* och *krav i LTF*, med egen status för var och en.
- Varje styrdokument får en kort rad om vad som är simulerat och vilket krav som inte uppfylls.
- Genomgången vecka 8 redovisar först K1–K22 och därefter tabellen i §9.2 som egen punkt utan godkänt eller underkänt.
- Ett område utan internt kriterium, till exempel internrevision, redovisas som lucka även om alla kriterier är gröna.

**Underlag:** LTF lästes i [lagen.nu](https://lagen.nu/2019:742), ändrad till och med SFS 2026:641. FFFS 2019:21 lästes i
[FI:s konsoliderade utgåva](https://www.fi.se/contentassets/77f3d56daed74051aed8044001cdcd37/fs1921k-250221.pdf) från
2025-02-21. Senare ändringar av föreskriften är inte kontrollerade. Genomgången är ett utredningsunderlag och ingen juridisk bedömning.
