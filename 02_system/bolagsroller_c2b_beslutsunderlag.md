# C2b – beslut om TEMP på Postgres-databasen

## Beslut som återstår

Föreslå att återkalla `TEMPORARY` från `PUBLIC` i den isolerade databasen
`svc_test` och ge uttrycklig TEMPORARY endast till granskade befintliga roller
som behöver den. Behåll CONNECT och övriga rättigheter. Roller för bolagsuppdrag
och aggregat ska sakna effektiv TEMPORARY och medlemskap som ger den.

Karl behöver ta ställning till principen och den namngivna listan över roller
som får behålla TEMPORARY. Listan behöver färdigställas med driftansvariga och
eventuella leverantörer före ett genomförandebeslut. Ett godkännande av C2 eller
detta underlag ger inget godkännande för ändringar i `svc_test` eller Lakebase.
Lakebase kräver egen inventering och eget beslut. Inga gemensamma rättigheter
har ändrats i C2b.

## Utgångsläge och konsekvenser

Den tidigare skrivskyddade inventeringen av `svc_test` den 19 december visade
CONNECT och TEMPORARY för PUBLIC, 15 inloggningsroller och fem roller utan
egen inloggning. Bland de kända inloggningarna finns `app_backend`,
`agent_forsakring`, `agent_aktuarie`, `agent_compliance` och
`kapital_driftlasare`. Rollen för databasen och externa driftklienter behöver
kontrolleras med ansvariga. Uppgifterna behöver uppdateras före genomförande.

Postgres ger normalt PUBLIC rätt att skapa temporära tabeller. En roll kan
fortfarande ha rättigheten genom en direkt tilldelning eller ett medlemskap.
Superanvändares åtkomst och ägares rätt att ändra tilldelningar måste bedömas
separat. Nya bolagsroller ska vara egna begränsade inloggningar utan sådana
vägar. C2:s kontroll nekar anslutningen om effektiv TEMPORARY finns kvar.

Återkallelsen kan påverka alla klienter i databasen som förlitar sig på PUBLIC,
inklusive backup, migrering, externa verktyg och schemalagda jobb. SQL-koden i
repot hade vid sökningen ingen uttrycklig användning av temporära tabeller
utanför proven. Dynamisk SQL och externa klienter omfattas inte av sökningen.
Nya roller får ingen TEMPORARY automatiskt efter ändringen. Befintliga
inloggningar kan behöva återanslutas för ett entydigt prov.

En övergång med uttrycklig rättighet till samtliga nuvarande inloggningar kan
minska risken för avbrott, men behåller fler rättigheter än vad som är
belagt nödvändigt. Rekommendationen är att först identifiera behov och
granska varje roll. Okända klienter och roller kräver besked före ändring.

## Inventering och förberedelse

Följ AGENTS.md §4.5. Samordna med övriga sessioner, särskilt Claude Codes
prov i `svc_test`. Bekräfta mål och ansvarig administratör. Ta en aktuell
säkerhetskopia och spara databasens ACL, ägare, medlemskap och effektiva
rättigheter före ändring. Spara även vilka direkta tilldelningar som redan
finns och eventuella grant options. För Lakebase gäller en separat plan.

Följande frågor är skrivskyddade och avser den databas som anslutningen går till.
Kontrollera databasnamnet och utför dem med godkänd administrativ läsåtkomst.

```sql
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

SELECT rolname, rolcanlogin, rolsuper, rolcreaterole, rolcreatedb,
       has_database_privilege(oid, current_database(), 'CONNECT') AS can_connect,
       has_database_privilege(oid, current_database(), 'TEMPORARY') AS can_temp
FROM pg_roles ORDER BY rolname;

SELECT member::regrole AS member, roleid::regrole AS granted_role,
       admin_option
FROM pg_auth_members ORDER BY 1, 2;
```

Granska direkta och indirekta medlemskap, inklusive möjligheten att använda
`SET ROLE`, samt ägar- och administratörsrättigheter. Koppla varje befintlig
inloggning till en ägare och dess faktiska TEMP-behov. Kontrollera roller utan
inloggning som ger rättigheter via medlemskap. Godkänn en namngiven lista och
testfönstret innan något skrivs.

Utgå från `app_backend`, `agent_forsakring`, `agent_aktuarie`,
`agent_compliance` och `kapital_driftlasare` i genomgången. De övriga tio
inloggningarna behöver identifieras och bedömas med driftansvariga. Ingen
av dessa roller får en ny direkt tilldelning enbart genom detta förslag.

## Föreslagen ändring efter separat godkännande

Administratören ger de godkända befintliga rollerna TEMPORARY där det behövs
och återkallar sedan endast TEMPORARY från PUBLIC i samma transaktion.
Behåll CONNECT och övriga rättigheter oförändrade. SQL nedan visar ordningen
med platshållare som ska ersättas efter inventering.

```sql
BEGIN;
GRANT TEMPORARY ON DATABASE <databas> TO <godkand_roll>;
REVOKE TEMPORARY ON DATABASE <databas> FROM PUBLIC;
-- Kontrollera ACL och effektiva rättigheter före COMMIT.
COMMIT;
```

Upprepa GRANT endast för godkända roller. Avbryt transaktionen med ROLLBACK
vid oväntade rättigheter. Använd inga generella ändringar av CONNECT, roller,
scheman eller standardrättigheter. Ny rollprovisionering och migrationer
hanteras separat.

## Verifiering

1. Jämför ACL och medlemskap med inventeringen. CONNECT och övriga rättigheter
   ska vara oförändrade. Kontrollera att de två bolagsrollerna saknar effektiv
   TEMPORARY, CREATE och oväntade objekt- eller medlemskapsrättigheter.
2. Prova separata inloggningar för uppdrag och aggregat. `CREATE TEMP TABLE`
   ska nekas, liksom beständig DDL och otillåtna skrivningar. Uppdragsrollen
   ska kunna läsa, skapa och uppdatera uppdrag, medan aggregatrollen bara får
   läsa den skyddade vyn. Fel identitet och ändrat anspråk ska nekas.
3. Prova varje berört befintligt flöde med dess egen roll och kontrollera
   anslutning, eventuell temporär tabell och regressionsprov för teamen.
   Dokumentera utfall och revision utan anslutningsuppgifter.
4. Kör projektets Postgres-prov i godkänd isolerad miljö. Test som skriver
   kräver separat samordning och backup. C2:s lokala Postgres-prov omfattade
   separata inloggningar och nekad TEMPORARY. Simulerade sessionssvar i C2b
   provar att båda anslutningarna avvisas när TEMPORARY finns kvar. Verklig
   förhandskopia provades inte.
5. I en fristående lokal Postgres 16 provades transaktionsåtergång,
   fyra syntetiska inloggningar och återställning av ACL. CONNECT var kvar,
   de två nya rollerna nekades temporära tabeller och tidigare ACL återställdes.

## Återgång

Före COMMIT räcker ROLLBACK. Efter COMMIT återställs tidigare ACL utifrån den
sparade inventeringen. Om PUBLIC tidigare hade TEMPORARY ges just den tillbaka.
Återkalla endast de direkta TEMPORARY-tilldelningar som infördes i ändringen
och som saknades i utgångsläget. Bevara tidigare tilldelningar och eventuella
grant options. Kontrollera samtidiga ACL-ändringar med administratören innan
återgången genomförs. Kontrollera CONNECT och berörda flöden efteråt.

Om kontrollen visar att bolagsrollerna åter får TEMPORARY ska anslutningarnas
spärrar fortsätta neka dem. Återstart av anslutningspooler och eventuell
återställning samordnas med driftansvarig.

## Underlag

- [C2:s roller och befintliga spärrar](bolagsroller_c2.md)
- [TEMP-inventering och konkret förslag](bolagsroller_c2b_temp_inventering.md)
- [PostgreSQL 16 om rättigheter](https://www.postgresql.org/docs/16/ddl-priv.html)
- [PostgreSQL 16 om REVOKE](https://www.postgresql.org/docs/16/sql-revoke.html)
