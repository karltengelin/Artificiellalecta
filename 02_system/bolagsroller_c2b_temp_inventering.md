# C2b – inventering och förslag för PUBLIC TEMP i svc_test

## Lägesbild

Beslutet gäller enbart `svc_test`. Lakebase omfattas inte. Ingen gemensam
rättighet ändras genom detta underlag.

Den skrivskyddade kataloginventeringen den 19 december 2026 gjordes i
PostgreSQL 17.12. Den visade TEMPORARY och CONNECT för PUBLIC, 15
inloggningsroller och fem roller utan egen inloggning utöver Postgres
inbyggda roller. De två nya bolagsrollerna fanns ännu inte.
En befintlig rättighet visar att en roll kan använda TEMP. Den visar inte att
rollen behöver den. Inventeringen läste inga klientfrågor eller verksamhetsdata.

Sökning i `src/` och `scripts/` hittade ingen uttrycklig SQL för att skapa
temporära tabeller. C2:s negativa prov använder `CREATE TEMP TABLE` i
`tests/test_company_store_postgres.py`. Sådana prov visar behov i provmiljön
och ger inget belägg för ordinarie klienters behov. Dynamisk SQL, externa
verktyg, backup och driftjobb kan ha andra behov.

## Namngivna roller

| Roll | Användning i projektet | Bedömning av TEMP |
|---|---|---|
| `app_backend` | Betrodd anslutning för tjänstelager och migrationer. | Ingen uttrycklig användning hittad. Kontrollera externa migrations- och driftverktyg. |
| `agent_forsakring` | Begränsad läsning och förslagsloggning. | Ingen uttrycklig användning hittad. Kontrollera faktisk klienttrafik. |
| `agent_aktuarie` | Aktuariens avgränsade läsning och loggning. | Ingen uttrycklig användning hittad. Kontrollera faktisk klienttrafik. |
| `agent_compliance` | Compliances avgränsade läsning och loggning. | Ingen uttrycklig användning hittad. Kontrollera faktisk klienttrafik. |
| `kapital_driftlasare` | Läsning av kapitalets driftstatus. | Ingen uttrycklig användning hittad. Kontrollera externa läsverktyg. |
| Övriga befintliga roller | Tidigare inventering omfattade ytterligare tio inloggningar och fem roller utan egen inloggning. | Identifiera nuvarande roller och medlemskap. Be ansvariga styrka eventuellt TEMP-behov. |

Ingen namngiven roll har hittills ett styrkt verksamhetsbehov av en ny direkt
TEMP-tilldelning. Faktisk användning är fortfarande okänd. En redan direkt
tilldelad rättighet lämnas oförändrad i förslaget.

## Effekt efter återkallelse

Följande är en beräkning ur ACL och medlemskap för rollernas ordinarie
identiteter. Ingen rättighet ändrades i databasen. Möjliga rollbyten behöver
också kontrolleras inför genomförandet.

| Roller | Beräknad effekt |
|---|---|
| `agent_forsakring`, `agent_aktuarie`, `agent_compliance`, `kapital_driftlasare` | Förlorar TEMP via PUBLIC. Ingen annan TEMP-källa hittades. |
| `authenticator`, `databricks_gateway`, `databricks_monitor`, `databricks_reader_16406`, `databricks_reader_17059`, `databricks_writer_16406`, `databricks_writer_17059` | Förlorar TEMP via PUBLIC. Faktiskt behov hos plattformen är obelagt. |
| `databricks_all_writer_perms`, `databricks_synced_table_helper`, `neon_extension_manager`, `token_roles` | Roller utan egen inloggning förlorar TEMP via PUBLIC. Kontrollera användning genom plattformens rollbyten. |
| `app_backend` | Behåller TEMP genom ärvt medlemskap i `databricks_superuser`. Ingen ny direkt tilldelning behövs för att behålla nuvarande rätt. |
| `databricks_superuser` | Har redan uttrycklig TEMP med grant option. Bevara tilldelningen tills plattformsägaren bedömt den. |
| Databasägaren och `cloud_admin`, `databricks_control_plane` | Ägaren har uttrycklig TEMP. De två andra är superanvändare och behåller åtkomst. Ägarens namn har maskerats som `managed_4db2cf2155`. |

Rollernas namn beskriver åtkomst och ansvar, men styrker inte faktisk
TEMP-användning. Förslaget innehåller därför inga nya godkända undantag.
Bekräfta plattformens behov för de sju namngivna inloggningarna ovan med
Databricks ansvariga innan återkallelse. Om de behöver behålla åtkomsten under
en övergång ska Karl godkänna en uttrycklig, tidsbegränsad undantagslista.
Den listan bevarar befintlig åtkomst och ska följas upp med klientbelägg.

De tre befintliga agentrollerna har `rolreplication=true`. C2:s
`company_session_factory` nekar förhöjda rättigheter även för teamnamnen.
En framtida användning av den fabriken för befintliga teamanslutningar kräver
därför separat bedömning före C3 eller AP7. Nuvarande teamtjänster använder
`agent_service_layer`. Verifiera behovet av replikeringsrätt med ansvarig och
prova fabriken mot motsvarande rollattribut innan eventuell inkoppling. Ingen
roll eller spärr ändras här.

De nya bolagsrollerna saknades i `svc_test`. Deras isolering har provats med
syntetiska roller i lokal Postgres och behöver verifieras vid ett separat
godkänt införande. Ett återtagande av PUBLIC ensamt tar inte bort rättigheter
som tilldelats via medlemskap.

## Skrivskyddad kontroll

Samordna läsfönstret innan anslutning. Använd en skrivskyddad transaktion mot
den verifierade `svc_test`-anslutningen. Spara inga anslutningsuppgifter eller
frågetexter från andra klienter. Frågorna nedan läser katalogmetadata.

```sql
BEGIN READ ONLY;
SELECT current_database(), current_setting('transaction_read_only');

SELECT datname, datdba::regrole AS owner, datacl
FROM pg_database WHERE datname = current_database();

SELECT CASE WHEN a.grantee = 0 THEN 'PUBLIC'
            ELSE pg_get_userbyid(a.grantee) END AS grantee,
       pg_get_userbyid(a.grantor) AS grantor,
       a.privilege_type, a.is_grantable
FROM pg_database d
CROSS JOIN LATERAL aclexplode(coalesce(d.datacl, acldefault('d', d.datdba))) a
WHERE d.datname = current_database()
ORDER BY 1, 2, 3;

SELECT rolname, rolcanlogin, rolsuper,
       rolcreaterole, rolcreatedb, rolreplication, rolbypassrls, rolinherit,
       has_database_privilege(oid, current_database(), 'CONNECT') AS can_connect,
       has_database_privilege(oid, current_database(), 'TEMPORARY') AS can_temp,
       has_database_privilege(oid, current_database(), 'CREATE') AS can_create
FROM pg_roles ORDER BY rolname;

SELECT member::regrole AS member, roleid::regrole AS granted_role,
       admin_option, inherit_option, set_option
FROM pg_auth_members ORDER BY 1, 2;

ROLLBACK;
```

Kontrollera även indirekta medlemskap och möjligheten till `SET ROLE`.
Ägar- och administratörsrättigheter behöver bedömas separat. Tilldelningar
via grupper kan göra TEMP effektiv även efter en återkallelse från PUBLIC.
För varje relevant roll och direkt TEMP-mottagare kan `pg_has_role` med
`USAGE` respektive `SET` kontrollera ärvda rättigheter och rollbyte. Frågorna
ovan använder kolumner som finns i PostgreSQL 16 och senare.

En senare undersökning av faktisk användning kräver separat samordning.
Om `pg_stat_statements` redan finns och är läsbar kan observerade anrop
aggregeras per roll. Detta prov genomfördes lokalt med syntetisk användning.
Det kördes inte mot `svc_test`. Använd extensionens verifierade schema i
mallen nedan. Frågetexterna ska inte skrivas ut. Aktivera ingen extension och
begär inga utökade rättigheter för denna inventering.

```sql
SELECT r.rolname, sum(s.calls) AS observed_calls
FROM <stats_schema>.pg_stat_statements s
JOIN pg_roles r ON r.oid = s.userid
WHERE s.dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
  AND s.query ~* '(CREATE[[:space:]]+(GLOBAL[[:space:]]+|LOCAL[[:space:]]+)?TEMP(ORARY)?[[:space:]]+TABLE|CREATE[[:space:]]+TABLE[[:space:]]+pg_temp[.]|INTO[[:space:]]+TEMP(ORARY)?[[:space:]]+)'
GROUP BY r.rolname ORDER BY r.rolname;
```

Kontrollera synlighet, insamlingsperiod, återställningar och om
verktygsfrågor spåras. Statistik kan vara ofullständig eller saknas. Ett
observerat anrop behöver kopplas till en ansvarig klient och skiljas från
prov. Frånvaro av träffar bevisar inget om sällan körda jobb. Bekräfta behovet
med ansvariga innan ett undantag föreslås.

## Förslag till genomförande

Avvakta återkallelse tills plattformsansvariga har bedömt de sju berörda
plattformskontona och övriga klientägare har granskat sina flöden. Föreslagen
lista över nya direkta tilldelningar är tills vidare tom. Om plattformsägaren
bekräftar ett övergångsbehov kan Karl godkänna TEMP för de berörda namngivna
kontona under en bestämd period. Ge inga nya tilldelningar till teamrollerna
eller `kapital_driftlasare` utan belagt behov. Kontrollera även rollbyten till
roller utan egen inloggning.

Återkalla enbart `TEMPORARY` från PUBLIC i `svc_test` efter ett separat
genomförandebeslut. Behåll CONNECT, CREATE och befintliga direkta tilldelningar.
De nya rollerna `company_missions` och `company_aggregates` ska sakna effektiv
TEMP. Ge endast uttrycklig TEMP till namngivna befintliga roller med styrkt
behov som annars förlorar rättigheten. Dokumentera klient, ägare, observation
och motivering för varje undantag.

Administratören sparar ACL och medlemskap före ändringen. Kör sedan i en
transaktion med godkänd rollista. Mallen visar ordningen.

```sql
BEGIN;
GRANT TEMPORARY ON DATABASE svc_test TO <godkand_roll>;
REVOKE TEMPORARY ON DATABASE svc_test FROM PUBLIC RESTRICT;
-- Kontrollera ACL och effektiva rättigheter före COMMIT.
COMMIT;
```

Utelämna GRANT om inga undantag godkänts. Ett ändrat PUBLIC påverkar även
andra klienter och nya roller. Kontrollera externa jobb och anslutningspooler
med driftansvariga. Genomförande kräver samordning, aktuell backup och eget
godkännande. Behörighetsändringar och skrivande funktionsprov ingår inte i
inventeringen.

## Verifiering och återgång

Vid C2b:s integration godkändes 173 Postgres-prov i lokal isolerad Postgres.
Orkestreringsgruppen med beroenden gav 1 153 godkända och 92 bortvalda prov.
De lokala skyddskontrollerna nekade 16 av 16 otillåtna fall. Detta omfattar
ingen skrivande kontroll i `svc_test`. D3:s separata belägg för förhandsmiljön
förvaltas i dess eget underlag.

Jämför ACL, CONNECT och medlemskap med inventeringen. Kontrollera de två
bolagsrollernas effektiva rättigheter med separata inloggningar. Prova
temporär och beständig DDL samt tillåtna och nekade tabelloperationer i
godkänd testmiljö. Prova berörda befintliga flöden med respektive roll.

Vid avvikelse före COMMIT används ROLLBACK. Efter COMMIT återställs tidigare
ACL från den sparade inventeringen. Om PUBLIC tidigare hade TEMP återges den.
Återkalla endast nya direkta TEMP-tilldelningar som saknades i utgångsläget.
Stäm av samtidiga ACL-ändringar med administratören och kontrollera CONNECT
och berörda flöden efter återgången.

## Beslut

Karl behöver godkänna återkallelsen i `svc_test`, den namngivna undantagslistan
och testfönstret. Om användning inte går att belägga behöver ansvariga först
bedöma externa klienter och kvarvarande osäkerhet. Lakebase kräver en egen
inventering och ett separat beslut.

Se [C2b:s tidigare beslutsunderlag](bolagsroller_c2b_beslutsunderlag.md).
