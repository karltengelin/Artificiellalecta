# C3 – förberedelse för webbens uppdragslager

## Nuvarande läge

C2 är integrerad i main genom `4c60530`. Separata anslutningar för uppdrag
och aggregat kräver begränsade Postgres-inloggningar. De nekar effektiv
TEMPORARY. Gemensam rättighet i `svc_test` är kvar och C2b väntar på beslut.

Webbens bolagsfunktion är aktiverbar enbart för SQLite-demo.
[Appen](../src/web/app.py) och [starten](../src/web/__main__.py) behåller
gränsen. [Databasvalet](../src/web/database.py) har en förberedd byggväg för
separata förhandsanslutningar. Den anropas inte vid webbstart. Ingen
driftaktivering ingår i C3.

## Kan byggas oberoende av TEMP-beslutet

1. Förbered en injicerbar byggfunktion och lokala prov för hur
   `CompanyMissions` får en uppdragsfabrik, tjänstelager och dataset från
   betrodd serverkonfiguration. Behåll SQLite-vägen. Prova fel eller saknad
   fabrik och att ingen reservanslutning används. Ändra inte startens
   aktiveringsvillkor under förberedelsen.
2. Prova identitetsgränsen för `/samtal`, `/central/fragor` och äldre adresser.
   [operator_actor](../src/web/operator_auth.py) hämtar operatören ur den
   verifierade sessionen. `operator_action` kontrollerar även CSRF.
   Använd två operatörer och ett teamkonto. Läsning, skrivning, granskning,
   följdfrågor, utkast, bilagor och körspår ska följa samma gräns.
3. Prova miljö och dataset med separata lokala lagringsinstanser. Fel ägare,
   miljö och dataset ska ge 404 eller avslag utan att röja innehåll.
   `WebSettings.dataset_ref` använder ett konfigurerat ID eller ett
   miljöbundet standardvärde. För en återställd förhandskopia behöver ett
   tillförlitligt dataset-ID följa kopian och ändras när kopian byts ut.
4. Prova det separata [uppdragsarkivet](../src/agents/mission_archive.py).
   Dess befintliga ägarfilter gäller `rule_change_code` via `created_by`.
   Kontrollera listor, direktadresser, leveranser, utkast och journaler för
   den typen. Kartlägg övriga arkivtyper innan eventuella ändringar av
   synligheten föreslås.

De här proven kan köras med SQLite, testdubblar och vid behov en egen lokal
Postgres-instans. De kräver ingen ändring av gemensamma databasrättigheter.
Samordna berörda webbfiler och kontrakt med D3 före ändring.

## C3:s avgränsade genomförande

Byggvägen kräver separata fabriker för uppdrag, aggregat, team och betrodd
validering. Den kontrollerar databas, enbart förhandsschema och kopians
schemakommentar vid varje anslutning. Dataset-ID härleds från kopians
metadata och måste stämma med serverns konfiguration. Saknade anslutningar,
fel kopia eller fel inloggning avvisas. SQLite-demo behåller sin tidigare väg.

De lokala webbproven omfattar två operatörer, ett teamkonto, formulärskydd,
direktadresser, uppföljning, beslut, utkast, körspår och arkivets ägarfilter.
Ett separat Postgres-prov använder fem syntetiska inloggningar i ett
disponibelt loopback-kluster. Det kontrollerar klustrets datakatalog före DDL
och återställer testets roller, schema och PUBLIC TEMP efteråt. Provet kräver
uttryckliga `C3_LOCAL_POSTGRES_URL` och `C3_LOCAL_POSTGRES_DIR` och hoppas
över när de saknas. Ingen verklig förhandskopia eller Lakebase har provats.

## Återstår före E3

- Besluta om PUBLIC TEMP och eventuella namngivna undantag enligt
  [C2b:s inventering](bolagsroller_c2b_temp_inventering.md). Prova de verkliga
  separata inloggningarna, deras effektiva rättigheter och schemavgränsningen
  efter separat godkännande.
- De befintliga teamrollerna i `svc_test` har replikeringsrätt. C2:s
  anslutningsspärr avvisar dem. Bedöm detta med rollansvariga före inkoppling.
  Ingen ändring av roller eller spärrar ingår.
- Aggregatrollen får endast läsa `company_metrics_aggregate`. Befintliga
  läsoperationer frågar domäntabeller direkt. Förbered en separat granskad
  läsväg för de mått som vyn stöder och låt övriga operationer avvisas tills
  deras skyddade vyer och behov har bedömts. Inga nya rättigheter föreslås här.
- Webbaktivering, E1:s öppna uppdrag och C4:s Postgres-kontroll av
  verkställighet kräver egna verifieringar och beslut. `guard_activation`
  förblir spärrad för Postgres. AP7:s förvaring av journaler och utkast
  återstår att besluta och prova.

## Förslag för aggregatläsning före E3

Avgränsa en separat läsväg för `get_company_metrics` till den befintliga
typen `CompanyMetrics` och vyn `company_metrics_aggregate`. Använd
aggregatrollens anslutning och kontrollera att den saknar åtkomst till
domäntabeller och skrivning. Avvisa övriga operationer utan reservanslutning
tills deras läsvägar har bedömts. Behåll teamens befintliga mandat.

Prova hela anropet från orkestratorns lästjänst i isolerad Postgres. Jämför
periodgränser, värden, felstatus och småcellsskydd med `get_company_metrics`
för aktuell och de elva föregående månaderna. Ta med tomt bestånd, gränserna
9 och 10 personer samt saknade och framtida betalningsdatum. Vyn använder
databasens `CURRENT_DATE`. Vid avvikelse från tjänstens affärsdatum behöver
anropet avvisas tills datumhanteringen har granskats. Prova också att fel
roll och saknad vy ger avslag utan reservväg. Ändra inga rättigheter för att
få proven att gå igenom.

## Kräver separat beslut och verifiering

- C2b och rollprovisionering krävs innan en gemensam miljö kan använda de nya
  Postgres-anslutningarna. Verifiera riktiga separata inloggningar, nekad TEMP,
  förbjuden DDL och rätt tabell- och vykontroll i den aktuella miljön.
- Förhandsmiljön spärrar båda driftadresserna i dag. En eventuell
  förhandsanslutning behöver egna godkända inloggningar och uttrycklig
  schemavgränsning till `forhandsmiljo`. Verifiera att ingen anslutning kan nå
  drift eller ett annat schema. Testa först efter samordning med den som
  använder `svc_test`.
- En senare aktivering behöver verifierad operatörsinloggning, korrekt
  miljö och dataset, samt beslut om var aktivering får ske. Kontrollera även
  `/samtal`, `/central/fragor`, äldre bokmärken och arkiv i den sammansatta
  webbappen. Ingen aktivering av bolagsorkestratören i drift ingår här.

## C4, E och AP7

[guard_activation](../src/agents/company_decisions.py) nekar Postgres och
läser i dag SQLite-underlag för demo. Behåll avslaget tills C4 efter E har en
verifierad läsväg för aktuellt uppdrag. Bind kontrollen till ägare, miljö,
dataset, revision, beslutsunderlag och kvitto i verkställighetens transaktion.
Pröva återtaget underlag, ändrad policy och samtidiga ändringar. En eventuell
ny behörighet för verkställighet behöver bedömas separat. Ändra inte
teamens mandat eller ge dem direktåtkomst till uppdragen.

AP7 behöver ett separat beslut om förvaring av körjournaler och utkast.
Prova saknat och ändrat underlag samt kontrollsummor för leveranser. D3:s
öppna läskontrakt och omplanering behöver versionsbindas vid E. Samordna
gemensamma kontrakt innan berörda filer ändras.

Se [C2b:s beslutsunderlag](bolagsroller_c2b_beslutsunderlag.md) och
[arbetskorten C3–C4 och E](oppna_bolagsuppdrag.md).
