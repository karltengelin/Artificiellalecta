# Backupstrategi – beslutsförslag

> **Status:** Förslag 2026-12-06, justerat samma dag efter operatörens besked: högst en backup i
> månaden, och den nya ersätter den förra. Verktygen är byggda och testade lokalt men inte körda mot
> Lakebase, och inget schema är skapat. Inget är infört i `BESLUTSLOGG.md`.
> **Hör till:** ATT_GORA, *Att utreda / oklart*, "Backup-strategi för databas och dokument".
> **Bygger på:** `src/utils/backup.py`, `scripts/maintenance/`, AGENTS.md §4.5.

## 1. Läget i dag

Backuperna tas för hand med `backup_database.py`, nästan alltid före en Lakebase-migration.
Det har fungerat som en säkerhetsspärr inför ingrepp. Som skydd mot dataförlust är det tunt:

| Observation (2026-12-06) | Konsekvens |
|---|---|
| 40 backuper i `backups/`, 1,1 GB, cirka 61 MB var och en | Mappen växer för varje migration och ingen gallrar. |
| Alla ligger på samma disk som repot (C:, 93 % full, cirka 18 GB ledigt) | Ett diskfel eller en förlorad dator tar både databasens kopia och arbetsmaterialet. |
| Ingen schemalagd körning | Allt som bokats sedan senaste manuella backup går inte att återskapa. |
| Manifestet hade inga kontrollsummor | En trasig eller avkortad backup upptäcks först när någon behöver den. |
| Backuperna läser tabell för tabell i en vanlig anslutning | Vid samtidiga skrivningar kan en tabell vara nyare än en annan. |
| Återställningen kan bara läsa in tabeller som finns i modellerna | Se avsnitt 4. |
| Ingen provåterställning har gjorts mot riktig data | Ingen vet i förväg att en backup går att läsa in. |

Det som inte går att återskapa med skript är det som skapats genom tjänstelagret: bokade månader,
kapitaljournalen, pensionsdelar, ärenden, beslut och händelseloggen. Lakebase-projektet har redan
försvunnit en gång (2026-10-11), och sedan dess har betydligt mer bokförts.

## 2. Det som byggts (lokalt, testat)

- **Kontrollsummor i manifestet.** Varje tabellfil får SHA-256 och storlek. Äldre backuper utan
  kontrollsummor kan fortfarande kontrolleras på radantal och giltig JSON.
- **`verify_backup.py`.** Läser hela backupen, jämför kontrollsummor och radantal, och med `--drill`
  provåterställer den till en tom SQLite i minnet. Rör ingen databas.
- **En ögonblicksbild.** Mot Postgres läser backupen alla tabeller i en `REPEATABLE READ`-transaktion.
  *Ej provat mot Postgres: första körningen mot Lakebase bör följas.*
- **Ingen halv mapp.** En avbruten backup städas bort. Manifestet skrivs sist och visar att den blev färdig.
- **`scheduled_backup.py`.** Backup → kontroll → valfri kopia till en annan plats (`--mirror`) →
  gallring, i den ordningen. Gallring sker bara om både backup och kopia klarat kontrollen.
  Slutkod 0 (ok), 1 (backup tagen men trasig), 2 (ingen backup kunde tas), så att Schemaläggaren visar
  fel. Varje körning loggas i `logs/backup.log`. Felmeddelanden loggas bara som typ, eftersom de kan
  innehålla anslutningsuppgifter.
- **Den nya backupen ersätter den förra.** Schemat behåller bara den senaste schemalagda backupen
  (`--keep 1`), så att datamängden inte växer. Den förra tas bort först när den nya och kopian är
  kontrollerade. Bara backuper med `meta.scheduled` i manifestet kan gallras: manuella backuper
  (till exempel före en migration) och mappar utan manifest rörs aldrig. Med kopia på annan plats
  blir det en backup på vardera stället, cirka 61 MB var.

Tester ligger i `tests/test_backup.py` (gruppen `data`, 205 godkända). Jag körde kontrollen på alla
40 befintliga backuper (läsning från disk, ingen databas): alla är hela och läsbara. En
provåterställning av den senaste (94 734 rader, 58 tabeller) till SQLite gick igenom, med
undantaget i avsnitt 4.

## 3. Val som behövs från dig

1. **Frekvens.** Beslutat av operatören: högst en gång i månaden, förslagsvis den 1:a kl. 07.10. Då
   fångas bokningarna fram till månadsskiftet. Backupen är skrivskyddad mot databasen. Den körs bara när du
   är inloggad, och en missad start körs så snart som möjligt. En månad är också den mest data du kan
   förlora mellan två backuper. Inför större bokningar, till exempel en månadsstängning, kan du
   köra skriptet för hand. Den backupen ersätter då den förra schemalagda, och det är oftast det du vill.
2. **Kopia på en annan plats (`--mirror`).** Utan den är ett diskfel fortfarande en förlust. Du väljer
   plats: extern disk, nätverksmapp eller en mapp som synkas till moln. Datan är fiktiv, men
   backuperna är gitignorerade av princip. Jag väljer inte plats åt dig.
3. **De 40 befintliga manuella backuperna.** De gallras inte av schemat och tar de flesta av de
   1,1 GB. Du kan själv besluta vilka som ska sparas (till exempel de som migrationer pekar på) och vilka som kan tas bort. Jag har inte raderat något.
4. **Första körningen mot Lakebase.** Den kräver ditt OK enligt AGENTS.md §4.5, och den bör följas,
   eftersom ögonblicksbilden inte är provad mot Postgres.

## 4. Luckor som backupen inte täcker

- **Tabeller utan modell återställs inte.** Backupen läser vad som faktiskt ligger i databasen, men
  `restore_database` läser bara in tabeller som finns i modellerna. Provåterställningen visade tre
  sådana tabeller i dag: `flows`, `flow_steps` och `flow_gate_decisions`, det avvecklade flödesmotorns
  uppdragsarkiv (FLOW-000001–000005). De finns i backupen men skulle inte komma tillbaka vid en
  katastrofåterställning. Alternativ: (a) acceptera det, eftersom arkivet är historiskt och
  leveranserna ligger kvar i `logs/deliveries/`, eller (b) låta återställningen skapa och läsa in
  tabeller som saknas i modellerna utan typer. Jag rekommenderar (b) för säkerhets skull, men det
  är en ändring av återställningsvägen och bör göras separat och provas noga. Det är inte gjort.
- **Roller och rättigheter finns inte i backupen.** Databasrollerna (`agent_aktuarie`, `app_backend` m.fl.)
  och kolumnrättigheterna återskapas inte av en återställning. De återskapas med de befintliga
  rollskripten (till exempel `grant_agent_role.py`), och ordningen bör skrivas ner i en
  återställningsrutin.
- **`logs/` ingår inte.** Körjournaler och leveranser (`logs/agent_runs/`, `logs/deliveries/`) ligger
  på disken och är små (under 1 MB i dag), men flöden i Lakebase pekar på dem. De kan läggas
  in i samma backupmapp om du vill.
- **Dokument och kod** versioneras i git och GitHub. `.env` med hemligheter ska aldrig i en backup.

## 5. Så sätter du igång schemat

Skripten finns på `main` först när den här committen är mergad. Kör sedan i PowerShell. Lägg till
`--mirror <mapp>` i argumenten när du valt plats för kopian. Uppgiften körs som din användare när du
är inloggad. PowerShells `New-ScheduledTaskTrigger` saknar månadsval, så uppgiften skapas med
`schtasks`, och inställningen "kör så snart som möjligt efter missad start" läggs till efteråt.
Kommandona är inte provade här.

```powershell
schtasks /Create /TN "Artificiellalecta-backup" /SC MONTHLY /D 1 /ST 07:10 /TR "cmd.exe /c cd /d C:\Claude\Artificiellalecta && .venv\Scripts\python.exe -X utf8 scripts\maintenance\scheduled_backup.py"
$task = Get-ScheduledTask -TaskName "Artificiellalecta-backup"
$task.Settings.StartWhenAvailable = $true
$task.Settings.MultipleInstances = "IgnoreNew"
Set-ScheduledTask -InputObject $task
```

Kontrollera efter första körningen att `logs/backup.log` har en `OK`-rad och att en ny mapp finns i
`backups/` (och i kopian om du valt en). Kör gärna `verify_backup.py <mapp> --drill` på den.

## 6. Återstår efter ett godkännande

1. Ditt val av kopieringsplats (avsnitt 3).
2. Första körningen mot Lakebase med ditt OK, och skapandet av schemat.
3. Beslut om luckan för tabeller utan modell (avsnitt 4) och en kort återställningsrutin.
4. En loggad beslutspost när du godkänt, och att posten i ATT_GORA bockas av.
