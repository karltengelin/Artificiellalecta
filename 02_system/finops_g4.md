# FinOps G4 – budgetuppföljning

`management.finops_budget` visar D10 och uttryckligen angivna teamtak per period. D10
omfattar 50 USD för faktiskt tillkommande debitering i bygge och prov från 12 december
2026 till genomgången 8 februari 2027. Sluttiden är exklusiv och anges av anroparen.
CLI med projekthänförlig direkt debitering ingår. Användningsvärde, fasta avgifter och
fördelade kostnader redovisas separat enligt [G2](finops_g2.md).

Okända belopp och öppna reservationer visas separat. Tak minus styrkt direkt belopp
är högst ett övre gränsvärde för återstående utrymme. Saknas styrkt belopp visas inget
gränsvärde. Fullständigt restutrymme verifieras genom avstämning. Månadens gränser
beräknas i vald tidszon, inklusive årsskifte och sommartid. Teamtak måste anges från
ett godkänt underlag. Agenternas körtak är inte automatiskt teamens periodtak.

## Verkställighet och begränsningar

Agentloopen och rotens budgetbok kontrollerar sina befintliga körtak. De använder
beräknad kostnad och kan inte garantera ett gemensamt fakturerat tak. Claude CLI får
återstående ärendetak och behåller reservation vid förlorat svar. Codex har ingen
motsvarande teknisk beloppsspärr. G4 visar budgetar utan att stoppa nya körningar.
Parallella läsare kan se samma utrymme. Ingen atomär gemensam reservation finns här.
Nya spärrar, budgettak eller driftmandat kräver separat beslut.

G3 behövs för fullständig uppdragskedja och teamkoppling. G6 kräver Karls underlag för
faktiska debiteringar inklusive externa CLI, öppna reservationer, period och täckning
av körvägar. Vid blandade miljöer krävs uttrycklig kategori och ursprungsreferens.
Okänd kategori får inte föras till drift eller bygge genom antagande. Inga nya betalda
prov får göras innan utrymmet verifierats och separat klartecken givits.
