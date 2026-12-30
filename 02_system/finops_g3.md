# FinOps G3 – uppdragskedjan

Agentloopen binder körning, deluppdrag, förälder, rot och fortsättning till AI-anropen.
`ai.cost_rollup` summerar individuella observationer per kostnadsgrund och valuta.
Egen kostnad avser rotens egna anrop. Kedjans summa omfattar även barn och fortsättningar
med samma rot. Team, agent, modell, körning, deluppdrag och förälder kan följas var för sig.
Omförsök och reservmodeller har egna anrops-ID. Dubbletter räknas en gång och
motstridiga poster undantas. Journalens redan summerade värden används endast för avstämning.

Prissatta observerade försök och samtliga observerade försök redovisas separat.
Andelen prissatta försök styrker inte täckning av alla körvägar. Saknade kopplingar,
okända belopp och konflikter kräver avstämning. Faktura och prisuppskattning redovisas
var för sig. G6 kräver verkliga underlag för att styrka täckning och debitering.

Det syntetiska provet omfattar två specialistteam, fel, omförsök, reservmodell,
fortsättning och okänt pris. Sex debiterade försök om 0,10 USD ger 0,60 USD och ett
okänt försök. Rotjournalens 0,60 USD ger avvikelse noll vid avstämning.
