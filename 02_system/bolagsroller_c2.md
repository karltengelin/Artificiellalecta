# Bolagsuppdragens Postgres-roller

## Föreslagen fördelning

| Anslutning | Rättigheter | Nekas och verifieras |
|---|---|---|
| `company_missions` | SELECT, INSERT och UPDATE på `company_missions` | DELETE, TRUNCATE, beständig DDL och läsning av individdata. Ägare, miljö och dataset kontrolleras av MissionStore. |
| `company_aggregates` | SELECT på `company_metrics_aggregate` | Skrivning, uppdrag och individtabeller. Vyn följer måtten och småcellsskyddet i `get_company_metrics`. |
| `agent_aktuarie` och `agent_compliance` | Befintliga teamrättigheter via respektive anslutning | Direktåtkomst till uppdrag och ändring av domändata. Försäkringsteamets befintliga roll provas också. |
| `app_backend` | Befintlig betrodd anslutning och schemaägare för migrationen | Ingen ny teambehörighet. Migrationen skapar tabellen och vyn. |

Rollerna för uppdrag och aggregat skapas av operatören. Anslutningarna använder
egna inloggningar. `company_session_factory` kontrollerar både sessionens
inloggning och aktuell roll samt nekar förhöjda rättigheter och medlemskap.
Rättighetsverktyget återanvänder `RoleGrants` och kontrollerar även åtkomliga
objekt i andra scheman och kolumnrättigheter.

Migrationen visas utan anslutning med
`python scripts/migrations/migrate_company_missions.py`. Förberedda
rollrättigheter visas med `scripts/setup/grant_agent_role.py --service
company_missions` respektive `company_aggregates`. Skarp migration och
rättighetssättning kräver operatörens separata besked, samordning och backup
enligt AGENTS.md §4.5. Lakebase har inte ändrats.

## Förslag till separat beslut om TEMP

I den läsande inventeringen av `svc_test` hade `PUBLIC` CONNECT och
TEMPORARY. Alla 15 befintliga inloggningsroller hade därmed möjlighet att skapa
temporära tabeller. Bland dem finns `app_backend`, de tre agentrollerna och
`kapital_driftlasare`. Därutöver fanns tio andra inloggningar samt fem roller
utan egen inloggning. Databricks förvaltade roller och databasägaren behöver
bedömas tillsammans med driftansvariga. Inventeringen avser testdatabasen
2026-12-19. Lakebases rättigheter är inte inventerade.

Ingen befintlig kod i `src/`, `scripts/` eller `tests/` använde uttrycklig
`CREATE TEMP TABLE` vid sökningen, utöver C2:s prov. Externa verktyg och
driftrutiner behöver kontrolleras separat.

Föreslagen separat ändring efter godkännande.

1. Inventera databasens ACL, medlemskap och faktisk användning för drift,
   migration, backup och Databricks. Fastställ vilka roller som behöver TEMP.
2. Ge dessa roller uttrycklig TEMPORARY-rättighet och återkalla därefter
   PUBLICs TEMPORARY på den aktuella databasen i en transaktion. Behåll
   CONNECT oförändrad. De nya bolagsrollerna får ingen TEMPORARY-rättighet.
3. Prova befintliga flöden och kontrollera att båda bolagsrollerna nekas
   `CREATE TEMP TABLE`, beständig DDL och otillåtna skrivningar. Förbered
   återgång genom att återställa tidigare ACL om verifieringen misslyckas.

Postgres har ingen negativ rättighet som kan neka en enskild roll TEMP när
PUBLIC har den. Förslaget ändrar därför en gemensam databasrättighet och
kräver ett eget godkännande. Ingen sådan ändring ingår i C2.

## Fortsatt arbete

C3 behöver koppla webbens verifierade operatör och rätt miljö och dataset till
uppdragsanslutningen. Övriga befintliga ledningsaggregat använder tills vidare
betrodda läsvägar. Motsvarande skyddade vyer behöver verifieras före eventuell
direkt användning genom aggregatrollen.

C4 behöver ge `guard_activation` en verifierad Postgres-läsväg för aktuellt
beslutsunderlag och kontrollera ägare, miljö, dataset, revision och kvitto.
Spärren körs i dag i godkännandets transaktion och accepterar bara SQLite.
Den nya läsvägen behöver binda kontrollen till den version som verkställs
och hantera samtidiga ändringar. Teamens direkta åtkomst till
uppdragstabellen ska fortsatt vara stängd. AP7:s
körjournaler och utkast behåller sina nuvarande åtkomstgränser tills
förvaringen har beslutats och provats.
