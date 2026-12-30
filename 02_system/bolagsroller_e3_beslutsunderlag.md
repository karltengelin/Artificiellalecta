# E3 – återstående rollbeslut

## Belägg och begränsningar

[C2b-inventeringen](bolagsroller_c2b_temp_inventering.md) beskriver katalogläget
19 december. PUBLIC hade TEMPORARY och CONNECT. De tre agentrollerna hade
`rolreplication=true`. `app_backend` behöll TEMP genom medlemskap och
plattformens konton hade varierande rättighetskällor. Detta är historiska
belägg. Aktuellt katalogläge och faktisk klientanvändning är obekräftade.

Sökning i projektets kod gav inget uttryckligt behov av temporära tabeller
för ordinarie teamflöden. Negativa prov använder TEMP för att kontrollera
spärrar. Externa klienter, driftjobb och sällankörda migrationer kan ha andra
behov. Katalogrättigheter och rollnamn styrker inget sådant behov.

Den integrerade [anslutningsspärren](../src/agents/company_connections.py)
kräver rätt inloggning utan förhöjda attribut eller medlemskap. Den nekar
replikering även för teamrollerna och effektiv TEMP för uppdrags- och
aggregatrollerna. Befintliga teamtjänster använder `agent_service_layer`.
Att återanvända deras inloggningar genom spärren kräver därför ett beslut om
replikeringsattributen. Behåll spärren tills frågan är löst. E3:s skyddade
aggregatväg läser endast `company_metrics_aggregate`.

## Beslut före E3

1. Fastställ aktuella ACL, medlemskap och klientägare med en separat
   skrivskyddad inventering i godkänt fönster. Begär belägg för TEMP från
   plattformsägare och ägare till externa jobb. Befintlig statistik kan ge
   observationer men frånvaro av träffar bevisar inget behov. Aktivera ingen
   statistikinsamling inom inventeringen.
2. Karl behöver besluta om PUBLIC TEMP får återkallas i `svc_test`, vilka
   namngivna befintliga klienter som vid styrkt behov får behålla TEMP och
   hur länge. Förslaget är inga nya undantag utan belägg. Bedöm även roller
   utan login och möjliga rollbyten. CONNECT och övriga rättigheter bevaras.
3. Rollansvariga behöver bedöma varför varje agentlogin har REPLICATION.
   Karl behöver separat besluta om attributet får tas bort från befintliga
   roller efter klientkontroll, eller om separata begränsade inloggningar
   ska utredas med oförändrade verksamhetsmandat. Ingen försvagning av
   anslutningsspärren föreslås. Bedöm effekter på externa klienter och
   anslutningspooler före beslut.
4. Godkänn separat rollprovisionering, schemavgränsning, testfönster,
   administratör och återgång. Lakebase kräver egen inventering och eget beslut.

## Verifiering efter separat genomförandebeslut

Spara ACL med grant options, rollattribut, medlemskap och schema-/objekträttigheter
före ändring. Kontrollera databasidentitet och schema med separata faktiska
inloggningar. Kontrollera `session_user`, `current_user`, effektiv TEMP,
CREATE, medlemskap och REPLICATION. Enbart `SET ROLE` räcker inte för att
verifiera inloggning. Kontrollera att andra scheman inte är åtkomliga.

Prova i godkänd isolerad testmiljö att uppdragsrollen får läsa, skapa och
uppdatera uppdrag, att fel ägare, miljö, dataset, revision och anspråk nekas
och att samtidiga uppdateringar inte skriver över varandra. Neka DELETE,
DDL och TEMP. Prova att aggregatrollen endast kan läsa vyn och att värden,
perioder och småcellsskydd motsvarar befintlig beräkning. Neka domänläsning
och skrivning. Prova teamens tillåtna läsningar och loggning med respektive
login, neka direkt uppdragsåtkomst och förbjudna tabeller. Prova betrodd
validering separat. Kontrollera befintliga klienters anslutning och funktion.
Utan separat godkännande för skrivande prov får dessa inte köras i delad miljö.

## Återgång och beroenden

Vid avvikelse före COMMIT används ROLLBACK. Efter COMMIT jämförs aktuell ACL
med sparad ACL och samtidiga ändringar stäms av med administratören. Återge
PUBLIC TEMP om den fanns och återkalla endast nya direkta tilldelningar.
Återställ rollattribut endast enligt separat godkänd plan och kontrollera
klienter, CONNECT och effektiva rättigheter på nytt. Vid återgång ska de nya
bolagsanslutningarna fortsatt neka otillåten TEMP. E3 förutsätter godkända
rollprov och separat aktiveringsbeslut. C4:s verkställighet och AP7:s journaler
och utkast behöver egna beslut och verifiering. Inga ändringar ingår här.
