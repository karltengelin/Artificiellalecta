# Utvecklaragent

## Grundinformation

| Fält | Värde |
|------|-------|
| **Funktionsområde** | IT & dataplattform |
| **Team** | Utveckling & plattform (`utveckling`) – se `../agentekosystem.md` §3 (B-026) |
| **Roll i teamet** | Ledande agent (orkestrerare) |
| **Status** | 🟡 Ändringskö, kodkörning och granskad mergebegäran verifierade med testdubblar i [U1–U5](../../projekt/11_utveckling_och_andringshantering/PROJEKTPLAN.md#prova-u5-i-demo) |
| **Skapad** | 2026-05-15 |

## Mandat

Ansvarar för att ta tilldelade ändringsärenden från undersökning till testad kod
och verifierat införande inom beslutad policy. Ett ärende kan komma från en
människa, ett team, ett driftflöde eller en antagen regel som kräver ny kod.

**Utvecklarroll.** Undersöker kodbasen och beroenden, planerar ändringen och
dokumenterar risker och motåtgärder. Ändrar berörd kod, kör tester, felsöker och
rättar inom uppdragets gränser. Levererar ändring, testbevis och införandeplan.

**Dataplattformsroll.** Hanterar ändringsärenden om datapipelines, datamodeller
och dataintegritet med respektive miljös godkännande och införandekrav.

## Skills

Planerade förmågor är att läsa källkod och tester, arbeta i en isolerad kopia av
repot och använda test- och Git-verktyg inom ärendets mandat. En mänsklig kodare,
Codex eller Claude Code ska kunna arbeta med samma uppdrags- och resultatkontrakt.

## Behörigheter

### Ändringskön (U3)

Vid uttrycklig start får U3-körningen ett mandat från betrodd kod. Agenten
listar nya ärenden inom mandatet och kan ta ett av dem. Samma transaktion
reserverar ärendet för körningen och sätter status *Pågår*. Efter godkända
tester sparar körningen referenser till diff och testbevis och lämnar
ärendet i *Väntar på granskning*. Boarden och detaljen visar ansvarig, status
och den gemensamma historiken. Operatören kan ta över och spärra den tidigare
körningens överlämning.

Den lokala körningen använder fiktivt underlag och den kodare operatören väljer
(B-060): `ClaudeCli` eller `CodexCli`, med licens eller API-nyckel och kostnadstak per
ärende (D7). Båda adaptrarna är provade med processdubblar. `ClaudeCli` verifieras med
en kort riktig körning efter operatörens OK. Den skriptade kodaren finns bara som
testdubbel och i U6:s policyprov. Automatisk bevakning
och villkoren för när kön ska starta en körning behandlas separat.

### Kod och införande

I U5 kan den aktiva demokörningen begära merge inom sitt ärendemandat.
Beslutet om version och testbevis fattas av den inloggade operatören.
Betrodd kod kontrollerar pull request och prov, verkställer mot GitHub-dubbeln
och stämmer av oklara utfall. Operatören inför och verifierar den mergade
versionen mot målmiljöns testdubbel.

Agenten arbetar med källkod och testdata på egen branch. Den kan committa och
begära push, pull request och merge enligt ärendets mandat. Standard är att en
utsedd granskare godkänner den exakta versionen före införande. Merge till
`main` kräver operatörens uttryckliga godkännande enligt AGENTS.md §4.6.
U6 provar autonomt kodgodkännande för en förhandsgodkänd syntetisk
offertändring genom en separat lokal startare. Betrodd kod prövar faktiskt
Git-underlag och provbevis före den simulerade mergen. Granskat läge är
standard i utvecklingsytan och ny pensionslogik kräver mänsklig granskning.
Produktionsbehörigheter och releasekontroller hanteras utanför agentens
kodmiljö. [Sandlådepolicy och körning](../../projekt/11_utveckling_och_andringshantering/U6_SANDLADEPOLICY.md)

### Agentinteraktioner
- Kan be compliance eller aktuarien precisera förväntad effekt och testfall.
- Kan samarbeta med Data scientist-agenten kring datainfrastruktur.
- Lämnar tillbaka spårbara ändrings- och verifieringsbevis till beställaren.

## Byggplan

[Projekt 11](../../projekt/11_utveckling_och_andringshantering/PROJEKTPLAN.md)
äger ärendets arbetsgång, kontrollkrav, GitHub-koppling och utvecklingsyta.
