# Driftstart januari 2027 – beslutsförslag

> **Status:** Förslag 2026-12-12 på Karls begäran i chatten. Inget är infört i `BESLUTSLOGG.md`, och
> förslaget startar inget bygge och ingen körning mot Lakebase.
> **Bygger på:** visionen i [MASTER_CONTEXT §1](../MASTER_CONTEXT.md#1-vision-och-syfte) (B-024, B-037),
> [struktureringsplanen](../struktureringsplan_uppbyggnad_och_live.md) §6 punkt 4 ("Vad räknas som Live-start?"),
> B-064 (standardflödet), B-060 (utvecklingsspåret), B-063 (handläggaragentens mandat) och
> [januarirepetitionen](../scripts/simulation/januari_repetition/RAPPORT.md).
> **Hör till:** ATT_GORA, *Hög prioritet*.

## 1. Vad som föreslås

Bolaget går från **uppbyggnad** till **drift** i januari 2027. Driftstarten är ett delmål med
kontrollerbara kriterier, inte en visning. Den bedöms med en **genomgång av verksamheten under
vecka 4 (2027-01-25–29)**, där Karl driver och granskar bolaget i dess ordinarie arbetsytor mot
Lakebase.

Målet är det Karl beskrev 2026-12-12: ett så fullständigt bolag som möjligt där

1. orkestreringen fungerar,
2. guardrails är rimligt implementerade och går att visa,
3. standardflöden går automatiskt,
4. AI-kostnaderna (finops) är kända och styrda,
5. den regulatoriska bilden är känd och spårbar till källor,
6. audit trails kan påvisas från underlag till beslut och effekt,
7. AI-förordningens, DORA:s och GDPR:s följder syns i hur bolaget arbetar,
8. det går att operera bolaget och handlägga ärenden,
9. människa och AI arbetar i tandem,
10. vissa beslut fattas bara av människa, och det går att visa,
11. styrningen fungerar och saker kan ändras kontrollerat,
12. utvecklaragenten kan göra ändringar live i en annan miljö än drift, där de prövas innan de förs in.

**Förhållande till B-037.** B-037 säger att demonstrationer inte får styra arkitektur eller
byggordning och att ingen demo-knapp får byggas in. Förslaget följer det. Allt som byggs är
ordinarie förmågor som behövs för drift, och genomgången använder bolagets riktiga data och
arbetsytor. Ett eventuellt visningsmanus skrivs separat och styr inte bygget. Det som inte hinns med
redovisas som en känd lucka, inte som en tillfällig lösning.

## 2. Läget 2026-12-12 per förmåga

Bedömningen bygger på ATT_GORA, MASTER_CONTEXT och berörda drift- och projektdokument per main `52164d0`, med kapitalets läsväg från `d5a1520`.

| # | Förmåga | Finns i drift (Lakebase) | Finns bara lokalt eller i demo | Saknas |
|---|---|---|---|---|
| 1 | Orkestrering | Handläggarens och aktuariens samtal (samtalstabellerna infördes 2026-12-09) | Bolagsorkestratören och operatörens `/samtal`. `company_missions` ligger i den lokala SQLite-demon ([databasschema](databasschema.md)) | Orkestratorns uppdrag i Lakebase och prov mot riktig modell och riktiga roller |
| 2 | Guardrails | Åtkomstregistret, golven, dispatchern, resursmandatet, begränsade databasroller per team, steg- och kostnadstak | – | En samlad, körbar redovisning som visar vad som nekas och varför |
| 3 | Automatiska flöden | Ärendearbetaren (vardagar 07.05, bara när Karl är inloggad). H9 avslutar löneunderlag utan godkännande | B-064 etapp 1, med standardflödets varv | Migration, en vecka med `--dry-run` och skarpa steg. Utbetalningen (etapp 2) beslutas först efter januari |
| 4 | Finops | AI-anropslogg och körjournal på disk | OC-1 och en smal OC-2 på `/central` | Kostnadsvyn verifierad mot verkliga körningar, budget per team och period, avstämning mot leverantörernas fakturor |
| 5 | Regulatorisk bild | Produktregler PR-ITP1 v1.0, villkor, tio tolkningar, källregister och regelverkskarta (som dokument) | Complianceöversynen (skill och skript, 0 fel och 18 informationsfynd) | En compliance-yta för uppslag och kontroller. Styrdokumenten är beslutsutkast, och inget är antaget |
| 6 | Audit trail | `operation_events` med aktör, motivering och regelstatus. Granskningsbeslut och kontrollsummor i ärenden, stängningar och värderingar | Körjournalen ligger lokalt i `logs/agent_runs/` | En spårvy från beslut till underlag. Körjournalens koppling till Lakebase är inte beslutad (ATT_GORA, *Att utreda*) |
| 7 | AI-förordningen, DORA, GDPR | Underlag på produktnivå i `04_regulatoriskt/02_tvärgående/` | – | Register för AI-användningsfall, behandlingsregister enligt artikel 30, IKT-tillgångs- och leverantörsregister, incidentlogg, prövad återläsning (idéer finns i [idélistan](idelista.md)) |
| 8 | Operera och handlägga | `/forsakring/samtal`, `/arenden`, `/premier`, `/pensioner`, `/godkannanden` och aktuariens yta | – | Fler naturliga ärenden. Januari ger `payment_overdue`, `flow_exception` och utbetalningsärenden |
| 9 | Tandem | Sidochatt, beslutskort, stickprov och övertagande (B-063) | – | Ett prov i drift där agent och människa lämnar över till varandra i samma ärende |
| 10 | Bara människa beslutar | `HUMAN_ONLY`, `APPROVAL` och golven. Förteckningen [tjänstelager_operationer.md](tjänstelager_operationer.md) | – | En läsbar beslutsrättsförteckning per roll som visas där Karl arbetar |
| 11 | Styrning och ändring | Produktparametrar med versioner, policyer för ärenden och flöden, `ecosystem.yaml` | – | OC-5 och 3b-9 är inte byggda. Inga styrdokument är antagna |
| 12 | Ändringar i en annan miljö | – | U1–U6 i lokal demo med testdubblar. `svc_test`-kopian av Lakebase från januarirepetitionen | `ClaudeCli`-adaptern (B-060), en förhandsmiljö med egen adress och databas, och skarp GitHub-läsning |
| – | Kapitalförvaltning | Portföljtabellerna infördes tomma 2026-12-07. En skrivskyddad läsväg för driftstatus i Certa är mergad (main `d5a1520`) | Paket D steg 1–6 i demo | Koppling till kapitaljournalen i Lakebase. **Codex driver projekt 5**, och Claude tar inte delen |
| – | Ekonomi och rapportering | Månadsstängning, E_min och bolagskonto | Rapport- och presentationsmallar | En första intern månadsrapport ur Lakebase (V-12) och ekonomimodellen (V-10) |
| – | Kundsidan | – | – | Kundportal, kundchattbot och kommunikationsagent har inte påbörjats |

**Slutsats:** kärndriften (premie, pension, stängning, värdering och ärenden) är längst kommen. De
största luckorna mot målet ligger i tre lager som binder ihop bolaget: **orkestratorn i drift**,
**compliance och tillsyn som arbetsyta** och **en förhandsmiljö för ändringar**.

## 3. Januari ger verkliga händelser att arbeta med

Driftstarten behöver inga konstruerade händelser. Kalendern ger dem redan, och spärrarna gäller som förut:

| Datum | Händelse | Spärr |
|---|---|---|
| 2026-12-15 | Bevakningen av INV-000003 | Karls OK och backup |
| 2026-12-16 | Bankdelen för period 2026-11. Därefter får B-064:s migration köras | Karls OK och backup |
| 2026-12-16–23 | En vecka med `--dry-run` av standardflödet (SF10) | Karl granskar statusraderna |
| 2027-01-01 | Decembers AVK och stängning (steg 9 punkt 8), därefter A8:s kvartalsbas | Karls OK per punkt |
| 2027-01-04 | Första utbetalningen till pensionärerna, för hand enligt B-064 punkt 9 | Karl godkänner bankfilen |
| Början av januari | `customer_tax_rate` 2027 och Skatteverkets tabeller för 2027 | Kräver publicering |
| cirka 2027-01-08 | Intag och fakturering för period 2026-12, med standardflödet om det är skarpt | B-064 |
| 2027-01-25–29 | Genomgången av verksamheten | – |

Januaris stängning (från 2027-02-01) ligger efter genomgången. Stängningen som visas är decembers.

## 4. Kriterier för driftstart

Varje kriterium har ett belägg som Karl själv kan kontrollera. **M** = måste vara uppfyllt för
driftstart. **B** = bör, och redovisas som känd lucka om det inte hinns med. Arbetspaketen (AP) står i §5.

| # | Kriterium | Belägg | Nivå | AP |
|---|---|---|---|---|
| K1 | Karl ställer en fråga i `/samtal` mot Lakebase. Orkestratorn delar upp den på minst två team och lämnar en granskningsbar rapport med källor och beslutskort | Uppdraget i Lakebase med deluppdrag, körspår, kostnad och Karls granskning | M | AP1 |
| K2 | En körbar guardrail-kontroll visar att agenterna nekas det de inte får göra: `HUMAN_ONLY`, fel person utanför mandatet, okända fält, tabeller utanför rollen, budgettak, regel som inte är godkänd | Kontrollskript med väntade nej i förhandsmiljön, och utfallet sparat som belägg | M | AP2 |
| K3 | Standardflödet har kört minst intag, filgodkännande och fakturering skarpt i Lakebase. Undantagen blev ärenden | Statusrader, `flow_exception`-ärenden och efterkontroll | M | AP3 |
| K4 | Ärendearbetaren och standardflödet går utan att Karl behöver vara inloggad, eller så är begränsningen ett uttryckligt val | Windows-uppgiftens inställning och loggrader | B | AP3 |
| K5 | Karl ser AI-kostnaden för december och januari per team, modell och uppdrag i centralen, med täckningsgrad och okänd kostnad. Budgettaken per team syns | Vyn mot Lakebase-körningarna och avstämning mot leverantörernas fakturor | M | AP4 |
| K6 | En compliance-yta visar källregistret, tolkningarna och produktreglerna med version och giltighet. Complianceöversynen kan köras därifrån | Läsvyn och en körning med fynd | M | AP5 |
| K7 | Det finns ett AI-register (användningsfall per team och agent: ändamål, ansvarig, modell, riskklass, mänsklig tillsyn och kontroller) och ett behandlingsregister för löneunderlag, premier, utbetalningar och ärenden | Registren i repot och synliga i compliance-ytan | M | AP5 |
| K8 | Ett IKT-register (Databricks, Anthropic, OpenAI, GitHub, den lokala datorn) med kontinuitetsmål, en incidentlogg och en prövad återläsning av backupen | Registret, loggen och provets kvitto | M | AP6 |
| K9 | Från ett valt ärende, en stängd månad och en agentkörning går det att följa underlag, förslag, vem som beslutade, effekt och kontroll | En spårvy eller ett spårskript mot Lakebase | M | AP7 |
| K10 | Karl handlägger januaris ärenden i Lakebase genom arbetsytorna, varav minst ett där agenten förbereder, Karl tar över och agenten fortsätter | Ärendena med händelser och samtal | M | – (finns) |
| K11 | En beslutsrättsförteckning per roll visar vad bara en människa får göra, och ett nekat agentförsök kan visas (K2) | Förteckningen, genererad ur åtkomstregistret | M | AP2 |
| K12 | Karl har som styrelse och VD antagit en minimal uppsättning styrdokument: styrdokumentshierarkin, en AI-policy, en policy för informationssäkerhet och kontinuitet och en dataskyddspolicy. Placeringsriktlinjen antas om Codex och Karl vill | Dokumenten med status *antagen* och giltighetsdag | M | AP8 |
| K13 | En styrningsändring (till exempel ett budgettak eller en ärendepolicy) görs som ändringsärende, prövas i förhandsmiljön, granskas och förs in. Nästa körning visar den nya versionen | Ändringsärendet med kvitton och versionsbilden i körjournalen | M | AP9 |
| K14 | Utvecklaragenten genomför ett verkligt litet ändringsärende med riktig modell i förhandsmiljön (egen adress, egen databas som är en kopia av Lakebase, miljönotis). Karl provar kandidaten där innan merge och införande | Ärendet med testbevis, Karls prov och införandekvitto | M | AP9 |
| K15 | En intern månadsrapport för december tas fram ur Lakebase av orkestratorn i Digital klarhet | Rapporten med källor | B | AP1 |
| K16 | Kapitalförvaltningen är kopplad till kapitaljournalen i Lakebase | Enligt Codex plan | B | Codex |
| K17 | Byggpaketens körskript används inte för ordinarie månadsdrift, bara standardflödet, webben och generella driftskript | Driftens körlista | B | AP3 |

**Ingår inte i driftstarten:** kundportal, kundchattbot, kommunikationsagent och utskick, verkliga
externa integrationer, utbetalningen i standardflödet (etapp 2), full ALM och solvens, fullständig
ekonomimodell och omstruktureringen av repot (struktureringsplanens fas 1–2, efter genomgången).

## 5. Arbetspaket

Paketen är gjorda för att kunna gå parallellt i egna worktrees enligt AGENTS.md §4.2.
Beroendena anges, och alla Lakebase-ingrepp följer §4.5 med backup och Karls OK.

| AP | Innehåll | Beroenden | Rör Lakebase |
|---|---|---|---|
| **AP1 Orkestratorn i drift** | Flytta `company_missions` till Postgres med migration, behörig roll för orkestratorn och läsning av bolagets aggregat med teamens roller. Prova mot `svc_test`-kopian och riktig modell, därefter Lakebase. December-rapporten (K15) blir första ordinarie uppdrag | Projekt 12 steg 2–3 (mergade) | Migration och rättigheter |
| **AP2 Guardrails och beslutsrätt** | Kontrollskript med väntade nej (K2), genererad beslutsrättsförteckning per roll (K11) och en kort guardrailkarta i `02_system/` som pekar på var varje skydd sitter | – | Nej, körs i förhandsmiljön |
| **AP3 Standardflödet skarpt** | Migrationen, dry-run-veckan, Windows-uppgiften och skarpa steg enligt B-064. Karls val om körning utan inloggning (K4) | B-064, datumen i §3 | Ja, enligt B-064 |
| **AP4 Finops** | OC-2 mot verkliga körjournaler och anropsloggar, budget per team och period som läsvy (en första del av 3b-9 och OC-5, utan ändringsväg i webben), avstämning mot fakturor som manuell månadsrutin | – | Läsning |
| **AP5 Compliance-yta och register** | Compliance-rollens yta i projekt 12:s skal: uppslag i källregister, tolkningar och produktregler, complianceöversynen som läsverktyg (kräver mandatbeslut), AI-registret och behandlingsregistret som Markdown med läsvy | Projekt 12:s skal. Mandatbeslut för översynen | Nej |
| **AP6 DORA-grund** | IKT-register, kontinuitetsmål, incidentlogg och klassning, schemalagd backup enligt [backupförslaget](backup_beslutsforslag.md) och en provåterställning till `svc_test` | Karls val av kopieringsplats | Backup och läsning |
| **AP7 Spårbarhet** | Beslut om körjournalens lagring (index i Lakebase eller länkad lokal journal med kontrollsumma), invocation-id genom tjänstelagret, spårvy från ärende, stängning och körning | AP1 för orkestratorns spår | Ja, om index i Lakebase |
| **AP8 Styrdokument** | Färdigställ SD-STYR-001 och skriv AI-policy, policy för informationssäkerhet och kontinuitet och dataskyddspolicy på grund av AP5 och AP6. Karl antar | AP5, AP6 | Nej |
| **AP9 Förhandsmiljö och utvecklaragent** | Förhandsmiljön: worktree, `svc_test` som återställbar kopia av Lakebase (januarirepetitionens metod), egen port, miljönotis och egna nycklar. `ClaudeCli`-adaptern enligt B-060. Skarp GitHub-läsning. Ett verkligt ändringsärende hela vägen (K14) och en styrningsändring (K13) | B-060, Karls inloggning i Claude CLI och läsnyckel för GitHub | Nej, bara införandet efter merge |

**Förslag på ordning:**

- **Vecka 51 (2026-12-14–20):** AP3 (datumen 12-15 och 12-16, därefter dry-run), AP2, AP6 och AP9:s förhandsmiljö.
- **Vecka 52 (2026-12-21–27, helger):** AP1 mot `svc_test`, AP4, AP5.
- **Vecka 53 till vecka 1 (2026-12-28–2027-01-10):** decembers stängning, utbetalningen 2027-01-04, AP1 och AP7 i Lakebase, AP9:s `ClaudeCli` och första ändringsärendet, AP8:s utkast.
- **Vecka 2 (2027-01-11–17):** standardflödet skarpt för period 2026-12, Karl antar styrdokumenten och genomför K13 och K14, och en generalrepetition av genomgången görs på en `svc_test`-kopia.
- **Kodfrys 2027-01-18.** Därefter bara rättelser, med samma granskning som förut.
- **Vecka 4 (2027-01-25–29):** genomgången av verksamheten.

**Kapacitet:** nio paket på drygt fem veckor över jul och nyår är mycket. AP1, AP5 och AP9 är
störst. Prioriteringen vid tidsbrist är M före B och därefter AP1, AP3, AP9, AP5, AP2, AP7, AP6,
AP4 och AP8. Det som inte hinns med redovisas i genomgången som en känd lucka med plan.

## 6. Miljömodell

| Miljö | Roll | Data | Vem skriver |
|---|---|---|---|
| **Drift** = Lakebase | Bolaget i drift | Bolagets data (syntetisk men behandlad som verklig) | Tjänstelagret via arbetsytor, standardflödet och ärendearbetaren. Migrationer bara efter merge, backup och Karls OK |
| **Förhandsmiljö** = `svc_test` med återställbar kopia av Lakebase | Pröva ändringar, guardrails och repetitioner | Kopia av drift vid ett angivet tillfälle, märkt i miljönotisen | Utvecklaragenten, proven och Karl |
| **Demo** = lokal SQLite | Utveckling och snabba prov | Fiktivt testbestånd | Alla |

Förhandsmiljön får aldrig skriva till Lakebase. Den har egna nycklar och egen köridentitet, och dess
scheman och jobb är avstängda om de inte uttryckligen startas där. Det motsvarar *Digital tvilling*
i [idélistan](idelista.md#digital-tvilling-för-förändringar-och-försök) i en första, enkel form.

## 7. Val för Karl

| Val | Fråga | Rekommendation |
|---|---|---|
| D1 | Driftstart som delmål med kriterierna i §4 och genomgången vecka 4 (2027-01-25–29) | Ja |
| D2 | Nivåerna M och B i §4 och avgränsningen *Ingår inte* | Ja |
| D3 | Miljömodellen i §6, med `svc_test` som förhandsmiljö | Ja |
| D4 | Orkestratorns uppdrag flyttas till Lakebase (AP1), med egen databasroll och samma golv som övriga team | Ja |
| D5 | Registren för AI-användningsfall, behandlingar och IKT förs som Markdown i repot med läsvy, inte som databastabeller i första versionen (B-012) | Ja |
| D6 | Karl agerar styrelse och VD och antar de fyra minimala styrdokumenten i K12 före genomgången | Ja |
| D7 | Utvecklaragenten kör med Karls Claude-licens via CLI i förhandsmiljön (B-060), med kostnadstak per ärende | Ja, efter en kort verifierande körning med Karls OK |
| D8 | Ärendearbetaren och standardflödet körs även när Karl inte är inloggad (Windows-uppgiften *kör oavsett inloggning*) | Karls val. Kräver att uppgiften sparar inloggningsuppgifter i Windows |
| D9 | Kodfrys 2027-01-18 | Ja |
| D10 | Ett kostnadstak för modellkörningar i bygge och prov fram till genomgången | Karls val. Förslag: 50 USD totalt, följt i AP4 |
| D11 | Kapitalförvaltningens koppling (K16) tas upp med Codex som eget B-kriterium | Ja. Claude ändrar inte projekt 5 |
| D12 | Efter genomgången förs nya behov och regeländringar som ändringsärenden (projekt 11). Struktureringsplanens fas 1–3 påbörjas i februari | Ja |

## 8. Utkast till beslutspost

Loggas bara efter Karls godkännande.

> **B-065 | 2027-?-? | Driftstart i januari 2027 med kontrollerbara kriterier**
>
> **Beslut:** Bolaget går från uppbyggnad till drift i januari 2027. Driftstarten bedöms med
> kriterierna K1–K17 i [driftstartsförslaget](02_system/driftstart_beslutsforslag.md) §4. M-kriterierna
> ska vara uppfyllda, och B-kriterier som saknas redovisas som kända luckor. Genomgången av
> verksamheten görs vecka 4 (2027-01-25–29) i de ordinarie arbetsytorna mot Lakebase. Miljömodellen
> drift, förhandsmiljö och demo gäller enligt §6. Valen D1–D12 enligt Karls besked.
>
> **Motivering:** Kärndriften finns i Lakebase. Det som återstår är att binda ihop bolaget med
> orkestrering, tillsyn, spårbarhet och kontrollerad förändring. Ett datum och kontrollerbara
> kriterier ger de tolv delprojekten en gemensam mållinje. Avgränsningen följer B-037: inget byggs
> för visningens skull.
>
> **Påverkar:** ATT_GORA (prioritering), projekt 1, 2, 10, 11 och 12, `04_regulatoriskt/`,
> `05_styrdokument/`, AGENTS.md §4.5 (förhandsmiljön), struktureringsplanen §6 punkt 4.
