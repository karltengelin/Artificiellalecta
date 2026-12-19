# C3 – förberedelse för webbens uppdragslager

## Nuvarande läge

C2 är integrerad i main genom `4c60530`. Separata anslutningar för uppdrag
och aggregat kräver begränsade Postgres-inloggningar. De nekar effektiv
TEMPORARY. Gemensam rättighet i `svc_test` är kvar och C2b väntar på beslut.

Webbens bolagsfunktion byggs i dag endast för SQLite. `build_company_missions`
i [databasvalet](../src/web/database.py) returnerar ingen funktion för
Postgres. [Appen](../src/web/app.py) begränsar uppbyggnaden till demo med
operatörsinloggning. [Starten](../src/web/__main__.py) håller samma gräns.
Ingen driftaktivering ingår i C3:s förberedelse.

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
