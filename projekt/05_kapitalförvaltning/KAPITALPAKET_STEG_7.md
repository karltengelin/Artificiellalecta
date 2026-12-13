# Paket D steg 7 – införande och första manuella läsperiod

**Status 2026-12-07.** De tre portföljtabellerna är införda tomma i
Lakebase och det tekniska läsprovet med driftrollen är godkänt. Första
manuella läsperioden planeras för december 2026 efter ordinarie stängning.
Periodunderlaget och paus- och återställningsrutinen ska granskas före
start. Morgonbevakningens schema är avstängt.
[Designstoppet, §6–8](KAPITALPAKET_DESIGNSTOPP.md).

## Vad som kan tas i bruk

| Del | Befintlig arbetsväg | Kvar före första läsperioden |
| --- | --- | --- |
| Portfölj, instrument och affärer | `Portfolio`, `PortfolioHolding` och `Trade` i SQLAlchemy och verifierade tomma tabeller i Lakebase. Driftrollen har verifierad läsrätt på den aggregerade statusvyn. | Godkänn en källbild för perioden och verifiera läsvägen för just det periodunderlaget. [Databasschema §9d–9f](../../02_system/databasschema.md#9d-tabell-portfolios--simulerade-portföljscenarier) |
| Källversioner, analys, ordergrupp, uppdrag och bevakning | Kapitalets käll- och uppdragsjournaler ligger i en separat SQLite-fil. Kapitalytans GET anropar initiering och seed i Demo. Kapitalets väg från centralen är också Demo-bunden. | Första läsperioden kan köras manuellt med låsta filer och en begränsad läsväg för godkända aggregat. En kapitalyta i Lakebase kräver skrivfri initiering, serverprövade roller och resursgränser samt eget prov i målmiljön. [Webbväg](../../src/web/routes/capital.py) · [Miljöval och central](../../src/web/database.py) |
| Försäkringskoppling och AVK | `month_sources` avstämmer kapitaljournalen, premieallokeringar samt pensions- och skattekvitton. Steg 6 fryser periodens underlag och använder den befintliga AVK-processen. | Ekonomi och försäkring lämnar avstämda, godkända aggregat med källreferenser. Aktuarien granskar finansieringsbas, AVK och periodgräns. Läsperioden slutar med en driftrapport. Formellt AVK-förslag och antagande är senare skrivande åtgärder. [Källuttag](../../src/capital/month_sources.py) · [Steg 6](KAPITALPAKET_STEG_6.md) |
| Daglig källa och uppföljning | Engångsprovet kan köras i en separat Demo och sparar ett körningskvitto. | Första läsperioden använder låsta källor. En löpande källa, rättigheter, budget, driftägare, paus och separat schemabeslut krävs för tidsstyrning. [Steg 5](KAPITALPAKET_STEG_5.md) |

## Föreslagen roll- och behörighetsmatris

Namnge operatör, köransvarig och granskare i införandebeslutet. Matrisen beskriver
målbilden för försöket. `grant_agent_role.py` har profiler för försäkring,
aktuarie och compliance. Kapitalteamets två poddroller är domänbehörigheter i
Demo. [Befintliga databasprofiler](../../src/utils/agent_roles.py) ·
[Kapitalgateway](../../src/capital/gateway.py).

| Funktion | Läsmandat under försöket | Skrivmandat och ansvar |
| --- | --- | --- |
| Operatör och utsedd ställföreträdare | Godkänd portfölj, källversion, NAV, likvid, risk och driftprotokoll via namngiven läsidentitet. | Pausar, avgör avvikelser och godkänner återstart. Operatören fattar införandebesluten. Läsidentiteten har enbart godkänd läsrätt. |
| Analytiker och portföljförvaltare | Versionsbundet källpaket samt godkänd portfölj och period. Underlag får kopieras eller exporteras inom källvillkoren. | Manuell analys och driftnotering utanför målmiljön. |
| Ekonomi och försäkring | Egna verifikationer inom sitt befintliga mandat. Kapital får godkända aggregat, källreferenser och kontrollsummor. | Ekonomi stämmer öppningsfinansiering och banklikvid. Försäkring bekräftar Paket A:s allokeringar och Paket B:s pensions- och skatteunderlag. |
| Aktuarie | NAV-brygga, avkastningsmetod, låst underlag och fördelningsbas. | Granskar och signerar avstämningen. Befintligt AVK-antagande prövas separat vid behov. |
| Risk och compliance | Risk och compliance får underlagen för limit-, källrätts- och mandatgranskning. | Signerar sitt respektive kontrollområde. Registrera eventuell rollväxling. Kalla granskningen oberoende först när olika personer utför den. |
| Databasansvarig | Databasens radantal, schemakatalog och effektiva rättigheter för kontrollen. | Separat identitet för backup, migration, behörighet och återställning inom respektive godkänd etapp. |
| Kapitalets portföljförvaltningsagent | Certas läsverktyg lämnar enbart radantalen från driftstatusvyn. | Databasanslutningen tillhör Certas läsväg. Agenten får varken databasbehörighet eller skrivverktyg i körningen. |
| Andra agentroller, oinloggad eller fel roll | Kapitalets nya målresurser ska vara stängda för dessa identiteter i första perioden. | Prova effektiv åtkomst via rollmedlemskap, standardrättigheter och `PUBLIC`. |

Första periodens läsare ska använda en separat identitet utan ägarskap och utan
rätt till DML, DDL, rollbyte till en skrivare eller individdata. Tilldela
bara `USAGE` där det behövs och `SELECT` på uttryckligen godkända resurser.
Om en bastabell omfattar flera portföljer ska läsaren få en
serverprövad vy eller ett aggregat som avgränsar portfölj och period.
Använd rollens faktiska anslutning och `BEGIN READ ONLY` under läsprovet.
Skydda gränsen även utanför den transaktionen genom att verifiera de effektiva
rättigheterna.

## Schemaövning, backup och radavstämning

Det avgränsade DDL-paketet omfattar `portfolios`, `portfolio_holdings`
och `trades` med modellernas index och villkor. Det inför inga data, breda
schemaändringar eller standardrättigheter. Använd SQLAlchemy-metadata som
befintliga [create_tables.py](../../scripts/setup/create_tables.py) och
[kapitaljournalens migration](../../src/utils/migration_capital_ledger.py).
Den sistnämnda gäller Paket B:s försäkringsjournal. Dess mönster för
skrivskyddad förkontroll, default-ACL, DDL-transaktion och radavstämning gäller
också här. `create_tables.py` omfattar hela modellen och ska därför inte
användas som avgränsat migreringskommando i målmiljön.

Generera granskningsbar Postgres-DDL från samma modeller i projektets Pythonmiljö.
Kommandot nedan kräver ingen databas. Kör DDL i den isolerade kopian först.
Den eventuella målmiljömigrationen behöver binda den granskade DDL-versionen,
databasen, schemat och backupmanifestet.

```powershell
New-Item -ItemType Directory -Force tmp | Out-Null
$env:PYTHONPATH = 'src'
@'
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable
from models import Portfolio, PortfolioHolding, Trade

dialect = postgresql.dialect()
for model in (Portfolio, PortfolioHolding, Trade):
    table = model.__table__
    statements = [CreateTable(table)]
    statements.extend(CreateIndex(index) for index in sorted(table.indexes, key=lambda index: index.name))
    for statement in statements:
        print(str(statement.compile(dialect=dialect)).strip() + ";")
'@ | python - | Set-Content -Encoding utf8 tmp/portfolio-postgresql.sql
```

| Kontroll | Arbetsgång och acceptans |
| --- | --- |
| Förkontroll | Samordna fönstret med operatören enligt AGENTS.md §4.5. Bekräfta att ingen annan agent migrerar, seeder eller skriver till samma underlag under avstämningen. Kontrollera databas och schema från anslutningen. Inventera samtliga befintliga tabeller och exakta radantal i en skrivskyddad transaktion. Alla tre måltabeller saknas före ny migration. Om någon redan finns, stäm av fullständigt mot modellen och kvittenser innan något ändras. Kontrollera default-ACL, `PUBLIC` och rollmedlemskap. |
| Backup | Använd [backup_database.py](../../scripts/maintenance/backup_database.py). Kör [verify_backup.py](../../scripts/maintenance/verify_backup.py) med `--drill` på den nya backupmappen. Kontrollera att filerna har SHA-256, att manifestets radantal stämmer och att provåterställningen inte utelämnar någon tabell. Jämför manifestet med före-bilden. Journaler och källfiler utanför databasen måste omfattas av en separat filbackup med checksummor om de tas i drift. |
| Torrkörning | Visa de fem DDL-satserna, radbasen och eventuella hinder från en skrivskyddad kontroll av målbilden. Prova DDL i en skrivande transaktion i isolerad Postgres och rulla tillbaka. Prova samma DDL på nytt och verifiera kolumner, nycklar, index, tomma tabeller, befintliga radantal och nekad effektiv kapitalåtkomst. |
| Migration efter separat OK | Kör den granskade DDL-versionen i en transaktion med låst schema och kontroll av radbas före commit. De tre tabellerna ska vara tomma. Alla befintliga radantal ska stämma med före-bilden och backupmanifestet. Varje kontrollavvikelse ska leda till rollback. Efter commit, öppna en ny skrivskyddad anslutning och kontrollera utfallet igen. |
| Behörighetsändring efter separat OK | Tilldela endast godkända läsrättigheter i en egen etapp. Spara före- och efterbild av de effektiva rättigheterna. Prova tillåtna läsningar och kontrollera nekad åtkomst för andra roller, andra portföljer och individkällor. Avsluta med verifierad radavstämning. |

### Utförd isolerad övning

1. Kontrollerade SHA-256 för steg 6:s syntetiska databas och kopierade den.
   De tre måltabellerna var tomma och togs bort på provkopian för att
   återskapa läget före migrationen. Ordinarie backup och
   `verify_backup.py --drill` återställde **55 tabeller och 237 rader**
   med giltiga checksummor (lokalt backup-id `20261206T170739Z`).
2. Skapade modellerna på provkopian två gånger med begränsad `create_all`.
   Därefter verifierades **58 tabeller och 237 rader**, varav noll rader i
   de tre nya tabellerna. Före- och efterexporten för varje befintlig
   tabell var byteidentisk. `verify_backup.py --drill` återställde även
   efterbilden (lokalt backup-id `20261206T170740Z`).
3. Provade modellernas **fem DDL-satser** lokalt i PostgreSQL 17.5 via
   PGlite 0.3.15. Skrivskyddad transaktion nekade DDL. Transaktion med
   rollback lämnade tabellerna oskapade. Ny applicering gav tre tomma
   tabeller med oförändrad syntetisk kontrollrad. En namngiven provroll
   med ärvd SELECT kunde läsa alla tre. DELETE, läsning från annan roll
   eller agentroll och läsning av en källa utanför mandatet nekades.
   Återkallad SELECT spärrade läsaren igen. Provet använde lokala provroller
   och kontrollerade inga Lakebase-inloggningar eller tjänsteanslutningar.
4. Verifierade också den befintliga filbackupen `20261206T101917Z` utan
   databasanslutning. Den innehåller **58 tabeller och 94 734 rader** och
   saknar kontrollsummor. Standardprovet återställde 55 tabeller och
   utelämnade arkivets `flows`, `flow_steps` och `flow_gate_decisions`
   trots slutstatus `OK`. En kompletterande övning i separat Pythonprocess
   kopierade de tre befintliga tabellmodellerna från `ArchiveBase.metadata`
   till återställarens modellmetadata med `Table.to_metadata` och körde
   ordinarie `restore_database` till tom SQLite i minnet. Alla 58 tabeller
   och 94 734 rader stämde mot manifestet, med noll främmande-nyckelavvikelser.
   Den äldre filbackupen är underlag för övningen. Ta en ny backup med
   checksummor inför ett skarpt ingrepp och godkänn hur arkivet ska ingå.
   [Backupförslaget, §4](../../02_system/backup_beslutsforslag.md#4-luckor-som-backupen-inte-täcker).

### Utförd Lakebase-migration 2026-12-07

Efter operatörens godkännande skapades `portfolios`, `portfolio_holdings`
och `trades` tomma i `public` med fem DDL-satser. Underlaget togs från
`571ff74`. Alla 148 Postgres-prov godkändes i `svc_test` med de redan
verifierade 2 192 lokala proven bortvalda. Samma SQL passerade ett
separat prov i `svc_test`, där hela testschemat rullades tillbaka.

Backup `backups/20261207T044643Z` verifierades med kontrollsummor och
provåterställdes inklusive uppdragsarkivet. Alla **58 befintliga tabeller
och 94 738 rader** stämde mot manifestet före och efter migrationen.
Efterkontrollen från en ny skrivskyddad anslutning verifierade tre tomma
tabeller med modellens nycklar, index och villkor. `PUBLIC` och
agentrollerna saknade effektiv åtkomst till alla tre tabellerna.
Första verksamhetsskrivningen har ett eget beslut.

### Verifierad läsbehörighet 2026-12-07

Efter operatörens godkännande skapades `public.kapital_driftstatus`
och `kapital_driftlasare` fick `SELECT` på vyn. Vyn visar endast
ett radantal per portföljtabell. Rollen är skapad via SQL med
`NOREPLICATION`. `PUBLIC` och agentrollerna saknar åtkomst till vyn.

Backup `backups/20261207T181600Z` verifierades med kontrollsummor och
provåterställdes inklusive uppdragsarkivet. **61 tabeller och 94 738 rader**
stämde före och efter ändringen. Läsaren fick tre nollrader via sin egen
anslutning i en skrivskyddad transaktion. Direktläsning av portfölj- och
individtabeller nekades. Skrivning i vyn och tillfällig DDL nekades också
under provet. Databasens befintliga `TEMP` via `PUBLIC` gäller utanför
den skrivskyddade transaktionen.

### Driftstatus i Certa

I Lakebase-läget visar `/team/kapital` och kapitalförvaltarens startsida
`/team/kapital/samtal` driftstatus för operatör och kapitalförvaltare.
Ange den befintliga driftläsarrollens anslutning i
`KAPITAL_DRIFTLASARE_DATABASE_URL`. Vyn läses i en skrivskyddad transaktion.
Radantalen visas även när alla tre är noll. Om statusläsningen är
otillgänglig visar Certa en notis och fortsätter visa ett verifierat
periodunderlag när det finns.

Kapitalöversikten har en sidochatt som använder driftstatusens och
periodunderlagets befintliga läsverktyg. Välj grafen eller affärstabellen för
att ta med det avsnittet enligt B-062 G12. Vyn markerar valet och visar det
som en avtagbar etikett vid skrivfältet. Servern bygger kontexten från det
verifierade underlag som översikten visar.

Sidochatten behåller de senaste replikerna i den inloggade Certa-sessionen
för samma periodversion. Kapitalförvaltaren bereder och operatören
beslutar. Rapportanalys, bevakning, orderberedning och orderbeslut har
sina ordinarie vägar i den lokala utvecklingsmiljön.

Under skrivfältet visas upp till tre frågeförslag utifrån de underlag som
finns i vyn. Att välja ett förslag fyller skrivfältet. Frågan kan redigeras
före sändning. Ordningsföljden anpassas efter frågetyper som användaren
nyligen har skickat, även från egen text. Webbläsaren sparar en kort lista
med frågetyper per användare, miljö och vy. Frågetexterna sparas inte för
rangordningen. Samma beteende finns i den lokala kapitaldialogen och dess
sidochattar, där rapportanalys, bevakning och order har egna förslag.

### Godkänt periodunderlag i Certa

När operatören har godkänt månadsrapporten konfigureras dess sökväg i
`KAPITAL_PERIODUNDERLAG_FIL`, den i beslutet godkända kontrollsumman i
`KAPITAL_PERIODUNDERLAG_SHA256` och beslutsreferensen i
`KAPITAL_PERIODUNDERLAG_BESLUT`. Återanvänd Paket D:s låsta månadsformat
med `body` och `checksum`, direkt eller i fältet `month`. Kontrollsumman
gäller rapportens kanoniska `body`. Certa jämför både filens innehåll och
dess angivna kontrollsumma med den separat konfigurerade kontrollsumman.
Använd en plats där ansvariga sakägare hanterar källfilerna enligt
beslutet om periodunderlaget.

Kapitalöversikten visar portfölj, period, version, utgående NAV, fri och
avvecklad kassa samt utestående fordran och skuld. *Order och likvid*
leder till periodens bokade affärer med instrument, antal, kurs,
affärsdag, likviddag, kostnad och kvittensreferenser. Händelser som hör
till öppningsportföljen ligger utanför periodens affärslista.

Överst visas NAV, fri kassa och tidsviktad avkastning. Grafen delar upp
NAV-förändringen i priseffekt, avslutspriseffekt, handelskostnader,
externa flöden och avrundning. Tillgångsvikter utgår från periodens avstämda positioner och låsta
slutkurser. Räntedelen visas för sig. En vikt i en räntefond beskriver fondens
andel av NAV. Underlag för innehaven inuti fonden, portföljens jämförelseindex
och matchning mot pensionsåtaganden behöver tas fram separat.

Vid frågor om perioden läser kapitalagenten samma versionsbundna värden
som Certa visar. Läsningen omfattar avkastning, NAV, likviditet, värdeförändring,
tillgångsvikter, totalt antal bokade affärer och upp till tjugo av de senaste
bokade affärerna.
Godkännandereferenser och affärskvittenser stannar i den mänskliga arbetsytan.

Vid saknad konfiguration eller ändrad fil visas periodunderlaget som
otillgängligt. Driftstatusen har sin egen skrivskyddade läsning från
Lakebase. Periodvisningen läser den godkända filen lokalt.

### Innehav och bolagsanalys i Lakebase-läget

Flikarna i kapitalytan leder till `/team/kapital/innehav` och
`/team/kapital/bolag`. Innehaven räknas från samma godkända
periodfil, slutkurser och NAV-avstämning som tillgångsvikterna. Sidochatten
kan läsa de tjugo största positionerna och det valda innehavet.

Bolagsakten visar det diagnostiska Atlas Copco B-fallet med daterad rapport,
syntetisk kurs och vinstantaganden. Daterade fondrader matchas mot exakt
instrument-ID och visas först när källan är tillgänglig vid vyns bryttid.
Raden för AMF Aktiefond Sverige gäller fondens innehav den 30 juni 2026.
Den syntetiska novemberportföljens `TEST-SVERIGE` har ett eget ID.
Vikten i den daterade fondrapporten ger ingen verifierad aktuell
portföljexponering.

De mänskliga rapport- och fondkällorna stannar i vyn. Sidochatten får
modellgodkända syntetiska värderingsscenarier i bolagsakten samt
positionerna ur det godkända periodunderlaget i innehavsvyn. Bolagsakten
har ett eget samtal i Certa-sessionen. Översikten och innehavsvyn delar
portföljens samtal.

### Modellportföljen med bolagsregister

[Öppningsunderlaget](../../data/examples/capital_model_portfolio.json)
beskriver ett fristående simuleringsscenario med 1 000 000 kr i NAV,
150 000 kr fri kassa, tre fondpositioner och tio aktieserier i bolagsregistret.
Kurserna för öppningsbokningen är syntetiska 100 kr per fondandel. Modellen
lagrar finansieringskvittot, instrumenten och öppningskvittensen i
`portfolios`, `portfolio_holdings` och `trades`. En avstämning kontrollerar
att de bokade raderna summerar till samma NAV och kassa som källunderlaget.

Provkör en särskild lokal databas med en namngiven operatör och
beslutsreferens:

```powershell
$env:PYTHONPATH = "src"
python -m capital.model_portfolio --sqlite tmp/certa-modellportfolj.sqlite3 --beslut "Godkänd modellöppning i isolerat prov" --operator karl
```

Samma öppning kan läsas om utan dubletter. En ny version av bolagsunderlaget
kan lägga till instrument och nya daterade observationer. Tidigare rader
och öppningsbelopp måste finnas kvar. Bolagslistan och fondvyn läser
registret vid varje förfrågan, så tillskott syns utan ändring i webbens kod.
Aktieserier utan en länkad daterad fondrad kan visas för bevakning.
Atlas Copcos befintliga bolagsanalys är knuten till B-aktiens ISIN.

I Lakebase-läget läser Certa den fasta vyn `public.kapital_modellportfolj`
med samma verifierade läsroll som kapitalets driftstatus. Funktionen
`install_read_view` i `capital.lakebase_model_portfolio` förbereder vyn
vid en separat, samordnad införandekörning. Funktionen `publish_opening`
skriver under operatörens beslut i en separat transaktion. Därefter väljer
`KAPITAL_MODELLPORTFOLJ_SCENARIO` det uttryckliga scenariot. Den avstämda
öppningsbilden visas tills en verifierad periodfil för samma portfölj finns.
Öppningen har ingen periodavkastning. Fondrapporterna stannar i människovyn.

## Läsprov och driftrapport

Den första uppgiften är att manuellt öppna ett godkänt, låst källpaket,
spela upp avstämningen och ställa den mot det godkända periodunderlaget.
Operatören kör i läsläge. Rapporten sparas i en behörig dokumentyta utanför
verksamhetstabellerna.

```powershell
python scripts/simulation/replay_capital_month.py data/examples/capital_month_2026_11.json
```

| Prov | Godkänt när |
| --- | --- |
| Fryst kontrollfall | Underlagsversion 1 och SHA-256 `889ae31f78978a513668d17e5ddfbcb3d02a658c79b393c814b3f79e22da056f`. NAV går från 47 089,49 till 52 787,19 kr. TWR är +0,80720486 %. Oförklarad differens är 0,00 kr. Syntetiskt facit återspelat med dessa värden. [Steg 6](KAPITALPAKET_STEG_6.md) |
| Läsprov i målmiljön | Kontrollera `current_database()`, `current_user`, `current_schema()` och `SHOW transaction_read_only`. Läs schema, radantal och tillåtet periodunderlag med läsarens egen anslutning. Underlag utan innehåll ska visas som otillgängligt, medan verifierat nollutfall får visas som noll. |
| Roll, resurs och skrivskydd | Prova namngivna identiteter. Granska effektiv SELECT på tabell, vy och kolumner, DML, schema- och rollrättigheter. En obehörig läsning med rollens egen anslutning ska nekas. Gör försök till skrivning i en isolerad kopia. Om en ny webbväg används ska oinloggad, fel roll och fel portfölj kontrolleras även via direktlänk. |
| Periodens avstämning | Ekonomi och försäkring signerar IB, godkända premieöverföringar och verkställda pensions- och skattekvittenser med stoppunkt. Kapital stämmer depå, prisdag, kostnad, avveckling, fri kassa, NAV och TWR. Aktuarien stämmer fördelningsbas och AVK-status. Oförklarad differens, oklar rättelse eller saknad källtäckning spärrar godkännande. |
| Paus och återstart | Köransvarig stoppar en manuell körning och journalför sista kvittens. Bekräfta att inga körled väntar på att skriva. Läs den senaste godkända versionen på nytt, jämför kontrollsummor och verifiera läsrätt innan operatören medger återstart. |

Använd följande fält för varje manuell driftkörning. Vid avvikelse lämnas det
berörda provet öppet med ansvarig och nästa kontrollpunkt.

| Fält | Rapportera |
| --- | --- |
| Identitet och period | Miljö, kodrevision, portfölj, månad, stoppunkt, källversioner och checksummor, körnings-id, tid, köransvarig och granskare. |
| Avstämning | IB/UB NAV, premie, pension, skatt, kostnad, värdeförändring, fri kassa, utestående likvid, TWR, oförklarad differens och källtäckning. |
| Tekniska prov | Backup-id och verifiering, radantal per tabell före/efter, rollprovens utfall, återspelningsreferens samt vilka prov som återstår. |
| Driftbeslut | Avvikelser och åtgärdsägare, senaste godkända kvittens, paus-/återstartsläge, granskningsbeslut och nästa kontrollpunkt. |

## Paus och återställning

- **Paus.** Köransvarig avbryter vid källbrist, rad- eller NAV-differens,
  oväntad behörighet, oförklarat körutfall eller oklar periodgräns.
  Driftansvarig stoppar nya manuella körningar, säkrar kontrollsummor och
  kvittenser och meddelar operatören och berörd sakägare. Om rättigheter är
  felaktiga isolerar databasansvarig läsvägen och lägger fram ändringen för
  operatörens godkännande. Demo har en separat pausfunktion per operatör.
- **Före commit.** Vid migreringsfel rullas hela transaktionen tillbaka.
  Databasansvarig verifierar radbas och schema mot före-bilden.
- **Efter commit eller okänt utfall.** Kontrollera utfallet från en ny
  skrivskyddad anslutning. Vid behov spärrar databasansvarig läsvägen enligt
  godkänd åtgärd. Prova återställning från verifierad backup till en tom,
  isolerad målbild. Använd [restore_database.py](../../scripts/maintenance/restore_database.py)
  efter kontroll av anslutning och backup. Spara och jämför schema, rättigheter,
  radantal och kontrollsummor. Skriptet återläser modellrader och skapar
  tabeller enligt aktuell modell. Exakt återställning av tidigare schema och
  ACL kräver därför en separat före-bild för schema och rättigheter.
  Operatören godkänner eventuell återställning eller växling av målmiljö
  först efter kontroll av senare händelser och deras konsekvenser.
- **Återstart.** Operatören granskar avvikelsen och beslutar om återstart
  efter nytt läsprov, kontrollerad radbas, godkänt källpaket och signering
  från ansvariga sakägare. Om ett underlag rättas får det ny version och
  länkas till föregående version. En redan antagen AVK kräver aktuariell
  omprövning före rättelse av kundjournalen.

## Första manuella läsperioden – december 2026

Planeringsunderlaget gäller en manuell läsperiod med likviddag till och
med **2026-12-31**. Körningen kan ske **tidigast 2027-01-01**, efter
ordinarie stängning och kontroll att samtliga relevanta källor täcker
stoppunkten. Operatören ska före start godkänna den namngivna portföljen,
den frysta källversionen och vem som signerar varje avstämning.
Den befintliga driftrollen läser statusvyn. Periodens sifferunderlag
lämnas som ett avgränsat, låst aggregat från respektive sakägare.

| Underlag | Status 2026-12-07 | Kontroll före periodgodkännande |
| --- | --- | --- |
| Försäkringsjournalens ingående referens | Novemberstängningen i Lakebase är verifierad. Utgående kundkapital **74 132 633,70 kr**, verifikation `93f00e71-e8eb-5a84-ad80-4cbfaacd4271`, kontrollsumma `2d79ad0da2746768eb858c0e12b10cfff57035e91b649d0f31ae9320960b0cf4`. | Försäkring och ekonomi bekräftar gällande journalversion. Ekonomi lämnar portföljens egna öppningsunderlag med en godkänd finansieringskvittens och avstämning mot depån. Kundkapitalet används som journalreferens. |
| Premie, pension och skatt | Till och med 7 december fanns inga registrerade decemberinbetalningar, premieallokeringar eller pensionskvitton i den skrivskyddade kontrollen. | Försäkring och ekonomi stämmer allokering mot banklikvid och godkänd överföring. Pensions- och skattekvitton verifieras per likviddag. Godkända nollutfall kräver full källtäckning. |
| Portfölj och marknadsunderlag | Driftrollens statusvy gav noll rader i alla tre portföljtabellerna. | Kapitalförvaltningen lämnar godkänt portfölj-id, positions- och kassaunderlag, kurser, avslut, direkt kostnad och likviddagar. Källversion och kontrollsumma ska låsas. |
| Avkastning och kundfördelning | Decemberstängningen var öppen och `AVK-SIM-2026-03` fanns ännu inte registrerad. Satsen +0,20 % är beslutad för Paket B:s ordinarie stängning. | Aktuarien verifierar antagen AVK och bokad kundstängning enligt Paket B:s ordning. Kapitalförvaltningen räknar portföljens NAV-brygga och tidsviktade avkastning ur portföljens låsta källor. Aktuarien granskar fördelningsbas och förklarar eventuell skillnad. |

Operatören godkänner det samlade underlaget när källorna täcker
stoppunkten, avstämningen går ihop på öret och ansvariga har signerat.
Om källor eller kvittenser saknas ligger perioden kvar för granskning.
Fryst syntetisk november från steg 6 behålls som regressionsprov.
[Ordinarie decemberstängning](../../scripts/simulation/paket_b_steg9/RAPPORT.md) ·
[Syntetiskt kontrollfall](KAPITALPAKET_STEG_6.md).

## Beslut och etapper i Lakebase

1. **Period och driftform.** December 2026 planeras som första manuella
   läsperiod. Operatören granskar portföljen och den slutliga källbilden
   efter ordinarie stängning.
2. **Läsresurser och mandat.** Fastställ om en fryst periodrapport och en
   avgränsad läsväg för aggregat räcker för försöket. Godkänn matris,
   källrättigheter, granskningsansvar och den dataägda överlämningen.
   En skrivfri kapitalyta mot Postgres kan tas upp som eget efterföljande
   byggsteg om webben ska omfatta mer än läsrapporten.
3. **Godkännande före migration.** Genomförd 2026-12-07. Vid ny migration,
   samordna med övriga databasarbeten och
   rapportera målmiljöns förkontroll, verifierade backup, Postgres-prov
   enligt teststrategin, avgränsad DDL och återställningsväg i chatten.
   Stäm av hur det äldre uppdragsarkivet ska återställas och verifieras.
   Invänta separat OK för migrationen.
4. **Godkännande före behörighetsändring.** Genomförd 2026-12-07 för
   statusvyn. Rapportera schema, radavstämning,
   målroller och föreslagen minimiåtkomst. Invänta separat OK, verifiera
   därefter med rollernas egna anslutningar och godkänn fall 19 först när
   målmiljöproven och paus-/återställningsrutinen är granskade.
5. **Godkännande före första verksamhetsskrivning.** Återkom med
   periodunderlag, beslutsreferens, ny backup och kontrollsumma för den
   föreslagna åtgärden. Formell simulerad handel behöver antagna
   placeringsriktlinjer, instrumentlista, riskram, likvidkalender och rätt att
   använda prisunderlaget. AVK-förslag, antagande och kundstängning följer sina
   egna verksamhetsbeslut. Håll morgonbevakningen oschemalagd.

## Testurval

```powershell
python scripts/testing/run_tests.py --changed --base origin/main --run
python scripts/testing/run_tests.py --suite capital --suite data --dependents --run
```

Ändringsurvalet klassade de tre filerna som förklarande Markdown och valde
noll prov. Det uttryckliga urvalet täcker kapitalmotorn, webbens miljögräns,
backup, migrationer och kapitalets koppling till Paket A/B. Det gav
**271 godkända prov**, **55 bortvalda Postgres-prov** och **0 fel eller
överhoppade prov** med en skrivbar lokal temporärkatalog.

Det första bredare urvalet med även `pensions` och `web` gav 673 godkända,
62 bortvalda och 598 fel vid förberedelse av testfixturer i standardkatalogen.
Omförsöket av det bredare urvalet avbröts när det riktade urvalet var klart.
Den tidigare helkörningen på sammanslaget steg 6 redovisas där.
[Steg 6:s integrationsprov](KAPITALPAKET_STEG_6.md#integration-till-main).

Innan migration eller seed i Lakebase krävs även
`python scripts/testing/run_tests.py --all --postgres --run` mot den isolerade
testdatabasen enligt [teststrategin](../../02_system/teststrategi.md).
