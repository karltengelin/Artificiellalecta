# Projekt 12 – designstopp för roller, skal och dialogyta (F4)

> **Status:** valen G1–G14 godkända av Karl 2026-12-06 och loggade som **B-062**. Steg 1 (roller och skal) är byggt 2026-12-06 och mergat 2026-12-07. Steg 2 (operatörens dialogyta) är byggt och mergat 2026-12-07. Steg 3 (förmågorna bakom) är byggt och mergat 2026-12-07. Steg 4 (aktuariens yta) är byggt och mergat 2026-12-07. Steg 5 (handläggarens yta) är byggt 2026-12-08 efter B-063 och mergat 2026-12-09.
> **Underlag:** [B-061](../../BESLUTSLOGG.md), [inventeringen](INVENTERING.md), [intervjun](INTERVJU.md)
> och de godkända [skisserna](SKISSER.md).
> Bygget börjar med steg 1 i byggordningen (§3).

## 1. Vad som ska avgöras

Skisserna visar hur det ska se ut. Designstoppet avgör hur det byggs: vilka roller som finns och hur
de styrs, hur skalet och dialogytan fungerar, vad agenten får se av en vy och vilka nya förmågor
orkestratorn behöver för att dialogen ska klara de fyra frågetyperna. Varje val har ett förslag och
de alternativ som övervägts.

## 2. Valen

### Märke och skal

| Val | Förslag | Alternativ | Följd |
|---|---|---|---|
| **G1 Namn i gränssnittet** | Gränssnittet heter **Certa**, med rollens yta som undertitel (Tjänstepension, Försäkring, Aktuarie …), som i skisserna och den befintliga inloggningen. Bolagets och projektets namn ändras inte genom detta. Namnbytet ligger kvar som vilande idé i [idélistan](../../02_system/idelista.md#certa-som-möjligt-namn-för-bolaget-och-projektet) | Behålla ordmärket Artificiellalecta i webben (inloggning och webb heter då olika saker). Byta namn på hela bolaget nu | Ordmärke och märke byts i webbens skal. Rapporter och dokument följer när namnfrågan avgörs |
| **G2 Skal och meny** | En sidomeny till vänster med högst två nivåer: arbetsytorna och arbetsytans sidor. Menyn byggs från rollens behörigheter. Toppmenyerna, centralens länklistor och de utgråade "kommande" sidorna tas bort | Behålla toppmenyn och lägga dialogen ovanpå | Alla sidmallar får nytt skal. Sidornas innehåll ändras inte i steg 1 |
| **G3 Miljö i menyn** | Menyn ändras inte mellan Demo, Test och Lakebase. Saknas en funktion i miljön visas en notis på sidan i stället för att menyvalet försvinner | Som i dag, där menyval försvinner per miljö | Inventeringens §3 punkt 3 åtgärdas |

### Roller och behörighet

| Val | Förslag | Alternativ | Följd |
|---|---|---|---|
| **G4 Roller** | Sex roller: operatör, handläggare, aktuarie, kapitalförvaltare, compliance och utvecklare. Varje roll har en startsida, en mängd arbetsytor och de godkännandeoperationer den får besluta om. Operatören har alla | Färre roller i första steget | Aktuariens och utvecklarens ytor finns. Compliance saknar yta och får en först i steg 6. Kapitalförvaltarens yta hör till Codex |
| **G5 Behörighet som konfiguration** | Rollernas arbetsytor och godkännandeoperationer beskrivs i en granskad konfigurationsfil, som servern, menyn och sökningen läser. Prov vaktar att menyn bara visar tillåtna sidor och att servern nekar övriga | Fortsätta med listor i koden (`HANDLER_AREAS` och `HANDLER_APPROVALS`) | Samma källa styr både det man ser och det servern tillåter |
| **G6 Konton** | Kontona provisioneras som i dag i `.env`, ett namngivet konto per roll, med samma skript och Argon2id. Sessionerna ligger kvar i serverns minne | En kontotabell i databasen med flera konton per roll | Ingen databasändring. Fler konton per roll eller varaktiga sessioner blir ett senare steg vid behov |
| **G7 Nekad sida och inloggning** | En direktlänk till en annan rolls sida ger bolagets felsida med texten "hör till en annan roll" och en knapp till startsidan (status 403 kvar). Inloggningssidan slutar länka till centralen | Skicka direkt till startsidan utan förklaring | Inventeringens §3 punkt 1–2 åtgärdas |
| **G8 Byte av datakälla** | Alla roller kan byta datakälla som i dag, med varning om osparade ändringar (intervjun §1) | Bara operatören | Oförändrat beteende |

### Dialogytan

| Val | Förslag | Alternativ | Följd |
|---|---|---|---|
| **G9 Dialog som startsida** | Varje roll möter en dialogyta. Operatören pratar med bolagsorkestratören och teamrollerna med sitt teams ledande agent, inom teamets mandat (B-036). Bolagsläget, dagens `/central`, blir en vy i menyn | Dialog bara för operatören | Handläggarens dialog kräver ett **utökat mandat för handläggaragenten**. I dag får den bara läsa det ärende den körs för (B-033). Steg 5 i G14 förutsätter ett separat beslut om det mandatet |
| **G10 Samtalen och historiken** | Samtalen sparas i de lagringar som finns: operatörens i bolagsorkestratörens uppdrag, där en följdfråga redan blir en ny version, och aktuariens i aktuariedialogens tabeller. Sidomenyn listar dem som samtal. Uppdatering under körning sker som i aktuariedialogen (HTMX som frågar var tredje sekund) | En ny gemensam samtalsmodell för alla roller | Ingen ny tabell i första steget. En gemensam modell prövas när fler roller får dialog |
| **G11 Beslut i samtalet** | Ett beslutskort i svaret anropar samma operationer som godkännandekön, med operatörens session och formulärskydd, och loggas likadant. Kortet visar underlag, effekt och länk till kön | Bara länk till kön | Ingen ny beslutsväg. Kön förblir källan för väntande beslut |
| **G12 Vyns kontext** | Varje vy beskriver vad den visar (vy, objekt, period, mått, källa och de aggregat som syns) i en maskinläsbar del av sidan. Sidochatten skickar beskrivningen med frågan och visar den som etiketter som går att ta bort. Inga skärmbilder och inga uppgifter utöver dem rollens agent redan får läsa | Skärmbild till modellen. Ingen vykontext | Varje vy som ska stödja sidochatten behöver en sådan beskrivning. Diagram får ett id |

### Förmågorna bakom dialogen

Förmågorna ägs av projekt 10 och domänprojekten enligt B-061 men behövs för att dialogen ska klara de
fyra frågetyperna (inventeringen §4).

| Val | Förslag | Alternativ | Följd |
|---|---|---|---|
| **G13 Vad orkestratorn når** | En blandning av tre vägar. (a) Processbeskrivningarna läggs till i dokumentgatewayen: `01_domän/processer_översikt.md` och utvalda systembeskrivningar. (b) Läsverktyg för aggregat utan personuppgifter direkt hos orkestratorn: centralens mått, bestånd och premier, ärenden, pensioner, fordringar och kapitalbuffert. (c) Öppna frågor till teamets ledande agent genom delegering när svaret kräver analys, till exempel aktuarien. Orkestratorns budgettak (0,50 USD och 12 verktygsanrop per körning) ses över när (c) prövas | Bara läsverktyg. Bara delegering | Nya läsoperationer i tjänstelagret och ny montering i `ecosystem.yaml`. Granskas mot B-008, B-026 och harnessens regler |
| **G14 Rapporter och bilder** | Bygg `create_documentation` och `create_presentation` som gemensamma skills ovanpå rapport- och presentationsmallen, och en förmåga för flödesbilder (noder och pilar beskrivs som data och ritas i Digital klarhet). De monteras hos orkestratorn och teamen. [Exempelrapporten](skisser/exempelrapport_fran_faktura_till_kapital.pdf) är målbilden | Bara rapporter, inga bilder | Uppfyller ATT_GORA:s planerade dokumentskills. Sparandet i mappar är en [idé](../../02_system/idelista.md#rapporter-och-arkiv-med-mappar-som-agenten-väljer), inte en del av detta |

## 3. Byggordning

Föreslagen ordning. Varje steg byggs på egen branch, verifieras i webbläsaren och mergas efter Karls OK.

1. **Roller och skal** (G1–G8): konfigurationen, sidomenyn, den nekande sidan och konton för de sex
   rollerna. Befintliga sidor får det nya skalet men behåller sitt innehåll.
2. **Operatörens dialogyta** (G9–G11): startsidan med samtal, historik, genvägar och beslutskort,
   ovanpå orkestratorn som den är i dag (regel- och villkorsfrågor).
3. **Förmågorna bakom** (G13–G14): processdokumenten, läsverktygen, delegeringen till teamen och
   rapport- och bildförmågan. Här börjar dialogen klara alla fyra frågetyperna.
4. **Aktuariens yta** (G9, G12): aktuariedialogen som startsida och sidochatten med vykontext i
   värderings- och kapitalvyerna.
5. **Handläggarens yta** (G9, G12): dialog och sidochatt, efter ett separat beslut om handläggaragentens
   mandat.
6. **Övriga roller:** utvecklarens yta, en första compliance-yta och, efter samordning med Codex,
   kapitalförvaltarens yta.

## 4. Det som inte ingår

- Ny frontendteknik. FastAPI, Jinja2 och HTMX räcker enligt designspråket.
- Kundportalen (projekt 3) och kundchattboten (projekt 7).
- Namnbyte av bolaget och projektet (G1).
- Sparande av rapporter i mappar (idélistan).
- Ändringar i Lakebase. Inga tabeller tillkommer i steg 1–2.
