# Idélista – eventuellt att göra

Idéer att ta upp när de blir aktuella. Prioritet och utformning avgörs då.

## Certa-plugin i kundens egen AI-assistent

Idé från Karl 2026-12-30. Allt fler använder en personlig agent i ChatGPT, Claude
eller liknande. Låt kunden koppla Certa till sin egen assistent och fråga om sin
tjänstepension där. Assistenten hämtar uppgifterna från Certa efter att kunden
har loggat in och godkänt åtkomsten.

- **Enkla frågor.** "Vad är mitt kapital?" och "Hur länge har jag tjänat in pension?"
- **Svårare frågor.** "Hur har andra med en liknande karriär valt att ta ut sin
  pension, och vad blev utfallet?" Det kräver särskilda analysverktyg och ett
  jämförelsebestånd på Certas sida.

En och samma MCP-server kan användas från båda assistenterna. Pluginet blir en
tredje ingång till kundsidan, bredvid kundportalen (AP12) och chattboten (AP13),
med samma kundidentitet och tjänstelager. Assistenten väljer bland färdiga
verktyg och får aldrig fri tillgång till databasen.

[Förstudien](certa_plugin_forstudie.md) beskriver krav, arkitektur, skydd och
byggordning. Kundsidan är sluten enligt B-065 (D13), så en extern koppling
behöver ett eget beslut. Idén ändrar inte omfånget för genomgången vecka 8.

## Agenternas samarbetsarkitektur

Idé från Karl 2026-12-19. Gör det möjligt att byta modell, specialist eller
arbetssätt i ett team utan att bygga om hur hela bolaget samarbetar.
Skilj fyra ansvar åt i [öppna bolagsuppdrag](oppna_bolagsuppdrag.md).

| Ansvar | Fråga | Exempel vid en regeländring |
|---|---|---|
| Orkestrering | Vad behöver göras och av vem? | Ompröva teamvalet om en ny tolkning även berör placeringar. |
| Delegering | Vem tar emot uppdraget och följer upp svaret? | Beställ en effektanalys med mål, avgränsning och förväntat resultat. Teamet kan begära komplettering. |
| Resultatdelning | Vilket underlag behöver mottagaren? | Ge aktuarien en behörighetskontrollerad referens till relevant del av tolkningen. |
| Verifiering | Håller slutsatsen och fick beslutet avsedd effekt? | Följ källversion, beräkning, godkännande och kvitto. Ompröva beroende svar när källan ändras. |

Detta är ansvar som kan kombineras i olika ordning. En enkel fråga kan
besvaras direkt. En medarbetare kan börja hos sitt eget team. Använd
[kontraktet för öppna uppdrag](oppna_uppdrag_kontrakt.md) och de beslutade
gränserna för `team_results` i [B-066](../BESLUTSLOGG.md). Ett utdrag är
underlag och ger inga nya instruktioner eller mandat.

**Providé.** Ge två varianter av samma fråga där bara den ena kräver ett
ytterligare team. Kontrollera teamval, källspår och omprövning. Mät även
antal överlämningar, tokenåtgång och kostnad per godkänd leverans.

## Operativ verksamhetsbevakning

Idé från Karl 2026-12-19. Upptäck när förväntat arbete uteblir, även när
jobbet som skulle utföra arbetet aldrig startar. Inventera först vad som
redan täcks av [standardflödet, kontinuitetsarbetet och spårbarheten](driftstart_beslutsforslag.md)
(AP3, AP6 och AP7), [ärendearbetaren](arendedialog_och_automation.md) och
operatörscentralen i projekt 10.

1. Ange för varje händelse period, förväntad tid, ansvarigt team, godtagbart
   verksamhetskvitto och giltiga undantag. Jämför även leveranskalendern med
   mottagarens tidsgräns och kontrollera att rätt motpart finns.
2. Låt kod jämföra förväntningar med kvitton utan modellanrop i normalfallet.
   Skilj på genomfört, ännu inte förfallet, giltigt undantag, uteblivet och
   okänt när underlag saknas. En jobbstart bevisar inte en bokad betalning.
3. Visa avvikelsen i operatörscentralen. Skapa eller uppdatera samma ärende
   för samma händelse, objekt och period. Teamet utreder orsaken och
   orkestratören samordnar vid behov. Kräv belägg för rättelse innan avslut.
   Ett saknat kvitto ger aldrig i sig mandat att köra om ett betalningssteg.
4. Visa senaste lyckade bevakning och upptäck även en tyst bevakare genom
   en oberoende kontroll. Låt AR följa återkommande fel och falsklarm.

**Providé.** Pröva utebliven lönefil, avbrutet jobb, försenat bankkvitto
och en otillgänglig logg. Två kontroller ska inte skapa dubbla ärenden.
När kvittot kommer ska det gå att följa avvikelsen till verifierad effekt.
Den löpande driftbilden hör hemma i bolaget. [Programstatus](programstatus.md)
följer införandet av förmågan. Förslaget ändrar inga driftkrav eller mandat.

## Fristående driftmiljö för schemalagda jobb

Förslag 2026-12-30 · AP3, AP4, AP6 och AP7. Pröva om bolagets dagliga
arbete kan fortsätta när operatörens dator är avstängd. Börja med
simulator, standardflöde i torrläge och ärendearbetare i en isolerad
miljö. Utvärdera därefter agentjobb, FinOps och säkerhetskopiering.

- Jämför nuvarande Windows-lösning med en separat körmiljö utifrån
  kostnad, tillgänglighet, åtkomst, uppdateringar och återställningstid.
- Prova att en enda miljö i taget får utföra varje jobb. Verifiera
  gemensam paus, lås och överlämning utan dubbletter när en värd försvinner.
- Låt [verksamhetsbevakningen](#operativ-verksamhetsbevakning) från en
  oberoende plats upptäcka uteblivna kvitton. Prova med avstängd värd.

Första beslutet gäller om ett avgränsat försök är motiverat. Leverantör,
driftflytt, kostnadstak och nya behörigheter är öppna frågor.

## Återställ hela bolaget i en tom miljö

Förslag 2026-12-30 · AP6 och AP7. Utvidga
[befintliga återställningsprov](backup_beslutsforslag.md) med ett scenario
där ursprungsmiljön är otillgänglig. [Decemberkörningen](programstatus.md#ap3-standardflödet-skarpt)
visade varför även databasens struktur behöver kunna återskapas.

1. Inventera vad som kan återskapas från versionsstyrd kod och migrationer,
   vad som finns i kopiorna och vad som behöver säkras separat. Ta med
   roller, rättigheter, policyer, journaler, filer, beslut och kvitton.
2. Återställ i en tom, isolerad miljö med egna identiteter och spärrade
   externa effekter. Håll driftens hemligheter utanför kopior och Git.
3. Kontrollera schema inklusive villkor och sekvenser, kontrollsummor,
   radantal, saldon, nekad obehörig åtkomst och spår från beslut till kvitto.
   Återuppta ett avbrutet uppdrag utan att upprepa en redan utförd åtgärd.
4. Mät tidsåtgång och hur mycket arbete som skulle gå förlorat.
   Jämför med beslutade kontinuitetsmål eller föreslå mål om de saknas.

## Omvärldssimulator för ett AI-drivet tjänstepensionsbolag

Idé från Karl 2026-12-19. Låt en simulerad omvärld skapa händelser som
bolagets människor och agenter får upptäcka och hantera genom sina vanliga
arbetsytor. Då kan vi pröva hur organisationen reagerar på en ny situation
utan att i förväg ange vilka team som ska agera eller i vilken ordning.

Bygg vidare på [motpartskalendern](../src/simulation/counterparty_calendar.py),
[dess konfiguration](../src/simulation/counterparty_calendar.yaml) och
[befintliga simuleringar](../src/simulation/). Inventera först vilka
händelser som redan går att leverera och vilka mottagare som saknas.

| Simulerad avsändare | Exempel på händelser |
|---|---|
| Arbetsgivare | Nyanställning, avslutad anställning, löneändring, ny arbetsgivare eller utebliven lönefil |
| Bank | Delbetalning, försenad betalning, dubbelbetalning eller kvitto som dröjer |
| Kund eller annan uppgiftslämnare | Kundfråga, begäran om pensionsuttag eller dödsfallsbesked |
| Marknad eller regelgivare | Marknadsrörelse eller ny fiktiv bestämmelse med framtida giltighetsdag |

Simulatorn levererar syntetiska underlag genom ordinarie ingångar. Bolaget
äger besluten och ändrar sitt tillstånd genom verksamhetstjänsterna.
Håll facit utanför agenternas åtkomst. Spara startläge, slumpfrö, kalender,
scenarioversion och faktiskt levererade händelser så att samma förlopp kan
upprepas i en [isolerad förhandsmiljö](#digital-tvilling-för-förändringar-och-försök).
Variera sedan en händelse i taget. Skilj fel i simulatorn från fel i bolaget.

**Första prov.** Låt två kända arbetsgivare ha samma rapporteringsdag.
En fil kommer i tid och en försenas. Kontrollera att
[verksamhetsbevakningen](#operativ-verksamhetsbevakning) upptäcker rätt
avvikelse, att normalfallet fortsätter och att den sena filen behandlas
exakt en gång. Mät upptäcktstid, tid till verifierad rättelse, mänskliga
ingripanden och modellkostnad. Bedöm utfallet oavsett vald arbetsordning.

Håll isär försöken och ordinarie leveranser enligt B-064. Idén ändrar
varken motpartskalendern, arbetsgivarunderlaget eller driftkraven i B-065.

## Chattrum för agenternas samarbete

När agenter behöver samarbeta kan operatören öppna en chattvy för ärendet eller
uppdraget. Där går det att följa vem som skickade en fråga eller lämnade över en
uppgift till vem, vilket underlag som skickades med och vilket svar som kom
tillbaka. Historiken går att öppna även efter att arbetet är klart.

## Visa när en agent arbetar

När någon skickar ett uppdrag till en agent kan gränssnittet visa en liten
aktivitetsikon medan arbetet pågår. I handläggargränssnittet kan den exempelvis
sitta vid agentknappen eller chatten i ärendet. En kort statustext kan visa det
aktuella steget, till exempel ”Hämtar premiehistorik” eller ”Väntar på svar från
aktuariens agent”. Samma idé kan användas i andra gränssnitt där agenter arbetar.
Ikon och placering bestäms när respektive gränssnitt utformas.

## Erfarenhetsminne för agenter och agentteam

När en agent stöter på ett problem skriver den en kort anteckning i sitt eller
teamets beständiga minne. Anteckningen beskriver problemet, vad som prövades,
hur det löstes och hur utfallet kontrollerades. Om problemet fortfarande är öppet
framgår nästa steg. Koppla anteckningen till [körjournalen](harness.md) så att
utfallet går att följa upp. Samla återkommande fall under samma lärdom.

Vid ett liknande uppdrag kan agenten hämta relevanta lärdomar för sitt mandat.
Spara återanvändbara mönster utan kunduppgifter. Förslag från agenten kan granskas
och markeras som verifierade innan de används som rekommenderat arbetssätt.
Gällande regler, behörigheter och godkännanden styr alltid själva åtgärden.

## AR-team för omvärldsbevakning av AI-tekniken

Bolaget har få eller inga mänskliga medarbetare och därmed ingen HR-avdelning.
Ett eget AR-team kan i stället bevaka hur AI-tekniken utvecklas och bedöma vad
som är värt att pröva i bolagets AI-styrning. Det gäller nya modeller, nya sätt
att organisera agenter, nya mönster för skills, minne och RAG, nya protokoll och
annat som dyker upp. Tekniken går fort, och bolaget behöver ett ställe där någon
har till uppgift att se det.

Teamet behöver känna till hur [harnessen](harness.md) och
[agentekosystemet](agentekosystem.md) är uppbyggda, så att en iakttagelse kan
jämföras med hur bolaget gör i dag. Leveransen är korta rapporter: vad som hänt,
vad det skulle betyda för bolaget, vad ett litet försök skulle kosta och vad som
talar emot. Teamet ska inte jaga hype, så rapporten ska alltid redovisa
invändningarna.

### Teamet föreslår men ändrar inte

AR bedömer och föreslår. Teamet ändrar inte agenternas instruktioner, skills,
behörigheter eller harness. Ändringar går genom samma väg som övriga
kodändringar: ett ärende i [utvecklingsteamets ändringskö](../projekt/11_utveckling_och_andringshantering/PROJEKTPLAN.md),
som kan väckas av ett team och genomförs av utvecklaragenten med granskning och
operatörens godkännande före införande. Skälen:

- Den som hittar på en förändring ska inte också bedöma och genomföra den.
- [Regelförändringsflödet](Agentsystem/regelförändringsflöde.md) täcker lagkrav
  och föreskrifter, inte förändringar av hur agenterna arbetar. AR-förslagen
  behöver en egen, lika spårbar ingång.
- Skills och poddar ägs av ett team ([agentekosystemet §5](agentekosystem.md)).
  Behörighetsenheten är podden, och en ändring av en pods behörighet är mer än
  en textändring.
- Ny pensionslogik och beräkningar kräver mänsklig granskning i dag, vilket inte
  får kringgås via en agents egen anpassning.

### Agenternas eget lärande

Den inre vägen är [erfarenhetsminnet](#erfarenhetsminne-för-agenter-och-agentteam).
Agenter får skriva anteckningar och lärdomar, men skriver inte om sina egna
instruktioner eller skills. Minnet är underlag, och återkommande, verifierade
lärdomar kan bli förslag.

| Nivå | Innehåll | Beslut |
|------|----------|--------|
| Lärande | Anteckningar och lärdomar i erfarenhetsminnet | Agenten själv |
| Förslag | ”Skill X bör ändras så här”, med belägg ur minnet och körjournalen | Agenten eller AR föreslår |
| Omvärld | ”Det här har hänt och kan vara värt att pröva” | AR föreslår |
| Ändring | Faktisk ändring av skill, instruktion, harness eller behörighet | Ärende via utvecklingsteamet, granskning och operatörens OK |

Både omvärldsförslag och förslag inifrån går genom samma ärendeväg. Mindre
risk kan på sikt få lättare granskning, till exempel ändrad formulering i en
skills beskrivning som en granskningsagent godkänner. Ändringar av mandat,
behörigheter och beräkningar kräver alltid operatörens beslut.

### Från upprepat arbete till förbättringsförslag

Förslag från Karl 2026-12-19. När en medarbetare eller agent för andra
gången löser samma delproblem kan den nominera arbetssättet. AR jämför
två verifierade exempel och ett fall där metoden vore fel. Spara hänvisningar
till körningarna och utelämna kundinnehåll. Gruppera dubbletter.

Välj minsta användbara ändring. En bättre beskrivning av ett befintligt
verktyg kan räcka. Om ordningen varierar passar ett frivilligt arbetsexempel.
En stabil delberäkning kan bli en återanvändbar skill. En helt regelstyrd
rutin kan höra hemma i standardflödet. Avstå om vinsten är liten.
Andra gången utlöser en prövning. Ändringar går genom den vanliga granskningen
ovan. Följ upp kvalitet, total kostnad och mänsklig tid före och efter.

AR kan också förvalta jämförelseproven för modeller, verktyg och agentloopar.
Verksamhetsteamet äger facit och godkänner resultatet. Operatören ser utfallet
i centralen och Compliance kan granska det oberoende. Se
[arbetskorten för AR och FinOps](oppna_bolagsuppdrag.md#uppföljning).

### Öppna frågor

- Hur ofta bevakningen körs och vilka källor som räknas.
- Om AR är ett eget team med ledande agent eller först en återkommande körning
  i utvecklingsteamet (jämför [teamindelningen](agentekosystem.md), där
  internrevision av samma skäl anses behöva vara oberoende).
- Hur försök provas i en avgränsad miljö innan något når det skarpa flödet.
  [Utvecklingsytans sandlådepolicy](../projekt/11_utveckling_och_andringshantering/U6_SANDLADEPOLICY.md)
  är en möjlig grund.

## Jämför månadsstängningar med olika antaganden

Idé från årsskiftet 2026–2027. Låt aktuarie och BI på uppdrag av operatören
eller bolagsorkestratören besvara frågor som ”Hur hade december slutat om
avkastningen varit −0,20 % i stället för +0,20 %?” Använd samma frysta
underlag och ordinarie beräkningsregler för basfallet och alternativet.
Visa skillnaden i kronor för kundkapital, avgifter, pensionsrätter och
eventuellt bolagsstöd. Visa även vilka kontroller som faller och varför.

Utgå från [decemberprototypen](https://github.com/karltengelin/Artificiellalecta/blob/daf9df5eb538be20d569e394d94ae8ffd83c71ef/scripts/simulation/paket_b_steg9/preview_december_close.py)
på grenen `claude/decemberstangning-prognos`. Den anropar `plan_month` med
en granskad avkastningsserie i minnet. Börja med valfri månad och avkastning.
Pröva sedan lägre premieinflöde eller ändrade avgifter i en isolerad kopia
inom [den digitala tvillingen](#digital-tvilling-för-förändringar-och-försök).

Märk varje resultat som prognos och ange period, källversioner, kontrollsumma
för underlaget och ändrade antaganden. Ett scenario får aldrig ändra
driftdata eller anta en beräkningsgrund. Bokning kräver alltid en separat
ordinarie granskning med egen granskningssumma.
Första provet är att jämföra decemberprognosen med ordinarie granskning
efter antagen avkastning. Vid identiska indata ska beloppen stämma på öret.

## Digital tvilling för förändringar och försök

Ge Utveckling & plattform en möjlighet att starta en separat, produktionslik
förhandsmiljö för ett ändringsärende. Återskapa den ordinarie versionen av de
arbetsytor, roller, agentflöden och systemdelar som försöket behöver. Där kan
operatören och berörda team prova en ny modell eller teknik från AR-teamets
bevakning, en ny modul, ett verktyg för en viss roll eller en ny grafisk profil.
Det ska gå att använda de vanliga arbetsvägarna och jämföra utfallet före och
efter ändringen.

Förhandsmiljön får en egen adress, databas och köridentitet. Den använder
syntetiska, återställbara scenarier och testanslutningar för exempelvis utskick
och betalningar. Skrivbehörigheter och nycklar gäller bara förhandsmiljön.
Schemalagda jobb, köer och integrationer använder egna testinstanser.
Operatören ska tydligt se vilken miljö som används och kunna återställa samma
utgångsläge för ett nytt prov.

Bygg vidare på [utvecklingsteamets ändringsflöde](../projekt/11_utveckling_och_andringshantering/PROJEKTPLAN.md)
och [U6:s isolerade sandlådeprov](../projekt/11_utveckling_och_andringshantering/U6_SANDLADEPOLICY.md).
Spara basversion, kandidatversion, testresultat och vid behov skärmbilder i
ändringsärendet. Ett godkänt försök ger underlag för ordinarie granskning och
införandebeslut. Första provet kan vara en ny vy som öppnas som både handläggare
och operatör mot samma syntetiska ärenden.

## Separata kodrepon och gemensamma utvecklingsregler

I dag delar produktmotor, tjänstelager, intern webb och UX-material ett Git-repo.
Delprojekten har egna projektplaner. Kod och tester ligger i gemensamma träd.
[Nuvarande projektstruktur](../MASTER_CONTEXT.md)

### Repo per område

Bolaget kan ha flera repon för olika delar av verksamheten. Produktmotor, intern
webb och en framtida kundportal är exempel på möjliga områden. Utred vilka delar
som vinner på eget ägarskap och egen utgivning. Låt ansvar och tekniska beroenden
avgöra antalet repon och var gränserna dras. Kartlägg först dagens importer och
gemensamma datamodeller. Om delar flyttas isär behöver de versionssatta kontrakt
för sina anrop och en plan för hur ändringar samordnas över repogränserna.

### Egna tester och agentinstruktioner

Ge varje repo egna lokala tester och CI-körningar samt en `AGENTS.md` som beskriver
områdets ansvar, hur agenter bygger och testar koden och hur ändringar granskas.
Behåll gemensamma kontrakts- och integrationstester för flöden som går genom flera
repon. Utgå från dagens testgrupper och deras dokumenterade beroenden.
[Teststrategin](teststrategi.md)

### Centrala arkitekturbeslut och kodstandarder

Versionssätt bolagets gemensamma arkitekturbeslut, kodstandarder och testkrav i en
central källa. Låt varje repo ange vilken version det följer och länka till den
från sin `AGENTS.md`. Pröva att automatiskt föreslå uppdateringar via pull requests
och använda gemensamma CI-kontroller där reglerna går att testa. Ange vem som äger
reglerna och hur lokala undantag dokumenteras och godkänns.

## Lokal modell för bolagets agenter

*Införandeförslag från diskussionen 2026-12-07. Modellvalet uppdaterades 2026-12-30 för
Karls nya dator. Installation och modellprov återstår.*

Ge bolagets agenter en lokal modell som tredje leverantör bredvid OpenAI och
Anthropic. Börja med svenska dokumentfrågor, sammanfattningar, ärendeklassning
och extraktion av uppgifter. Modellen ska också kunna hämta underlag genom
behöriga läsverktyg. Första leveransen är ett manuellt startat, skrivskyddat
bolagsuppdrag i demo som hämtar en intern ITP1-rutin och svarar med
källhänvisning. Samma modellserver kan senare provas för utvecklingsarbete.

### 1. Installera och välj en modell på den egna datorn

Den nya datorn har GeForce RTX 5070 Ti med 16 GB grafikminne, Ryzen 7 9800X3D,
32 GB RAM och 2 TB SSD. Grafikminnet sätter gränsen. En modell på omkring 12B
ryms helt på kortet med plats kvar för längre underlag.

| Modell | Paket | Användning |
|---|---|---|
| **Hemma 12B** (Gemma 4 12B, svenskanpassad av NAISS) | 7–10 GB | Förstaval att prova för `fast`, därefter enskilda uppgifter i `standard` |
| `gemma4:12b` | 8 GB | Installeras först, finns direkt i Ollama. Referens för Hemma |
| `gpt-oss:20b` | 14 GB | Snabbt alternativ. Ryms knappt, och svenska resultat saknas |
| `qwen3.6:35b-a3b` | 23 GB | Svårare resonemang. Delas mellan grafikkort och RAM |

Täta 27B-modeller (17–19 GB) väntas bli för långsamma för agentkörningar.
`qwen4:35b-a3b` (37 GB) är för stor när Windows och Certa också ska köra.

I EuroEvals svenska chattlista 2026-12-30 har Hemma 12B v0.7 87,2 för att följa
instruktioner och 69,7 för verktygsanrop. Claude Haiku 5.5 har 87,0 och 76,5.
Jämförelsen är ungefärlig, eftersom modellerna delvis är testade på olika urval.
En komprimerad version kan vara något sämre. Verktygsanropen är alltså det
viktigaste att prova. Räkna inte med att en lokal modell ersätter rollen `deep`.

Hemma är en forskningsmodell under Gemmas licens. De komprimerade filer som
hittades för nyare versioner är gjorda av en utomstående användare. Granska
källa och version före nedladdning. Välj modell efter faktisk kvalitet, svarstid
och minnesförbrukning på pilotfallen.
[EuroEval](https://euroeval.com/leaderboards/swedish),
[Hemma](https://huggingface.co/naiss-se),
[Gemma 4](https://ollama.com/library/gemma4/tags),
[gpt-oss](https://ollama.com/library/gpt-oss/tags),
[Qwen3.6](https://ollama.com/library/qwen3.6/tags),
[Qwen4](https://ollama.com/library/qwen4/tags)

Installera Ollama med Windowsinstallationen. Låt servern lyssna på
`127.0.0.1:11434`, sätt `OLLAMA_NO_CLOUD=1` i serverns miljö och starta om
Ollama. Ladda sedan ner den lokala modellen och ge den en kort svensk
uppgift.
[Windowsinstallation](https://docs.ollama.com/windows),
[Ollamas lokala läge](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)

```powershell
ollama pull gemma4:12b
ollama run gemma4:12b
```

Börja runt 4 000 tokens kontext och kontrollera faktiskt kontextfönster och
fördelning mellan GPU och CPU med `ollama ps` i en annan terminal medan
modellen är laddad. En 12B-modell ska ligga helt på GPU:n. Koppla gärna skärmen
till moderkortet, så att mer grafikminne blir ledigt. Prova en svensk uppgift utan internet efter nedladdningen.
Anteckna modellversion, svarstid vid första och följande anrop samt hur lång
kontext som fungerar med rimlig svarstid. Öka kontexten först när ett valt
arbetsfall kräver det. [Kontext och minnesanvändning](https://docs.ollama.com/context-length)

### 2. Prova bolagets uppgifter med facit

Använd syntetiska fall i demo. Kör samma fall med dagens `fast`-modell som
referens och med en andra lokal modell om utfallet motiverar det.

| Arbetsfall | Kontroll |
|---|---|
| Sammanfatta ett svenskt Markdown-underlag | Centrala fakta och källhänvisningar stämmer. Modellen anger när uppgifter saknas. |
| Klassificera ett handläggningsärende | Ärendet får förväntad typ. Ofullständiga eller motstridiga underlag markeras för granskning. |
| Extrahera period och belopp | Resultatet följer svarsschemat och värdena stämmer mot underlaget. |
| Slå upp en intern rutin genom ett läsverktyg | Modellen väljer rätt verktyg och argument, får tillbaka underlaget i nästa modellsteg och svarar med en verifierbar källhänvisning. |

Återanvänd [AI-lagrets röktest](../scripts/diagnostics/smoke_test_ai.py) för
text, strukturerat svar och verktygsloop. Anteckna sakfel, schemafel,
verktygsutfall och svarstid per fall. Prova även avstängd modellserver,
för lång kontext och en fråga där källan saknar svaret. Godkänn varje
arbetsfall för sig.

### 3. Anslut modellen genom AI-lagret

Bolagets agenter använder redan rollerna `fast`, `standard` och `deep`.
Registrera Ollama som egen leverantör i en separat demokonfiguration via
`AI_CONFIG_FILE`. Prova att återanvända OpenAI-adaptern med lokal
`base_url` och en lokal platshållare för SDK:ns nyckelfält. Stäng av
OpenAI-specifika anropsflaggor som den lokala servern saknar stöd för,
till exempel begäran om krypterad resonemangshistorik.
Ett prov 2026-12-30 mot en låtsasserver visade att OpenAI-adaptern fungerar med
lokal `base_url` och enbart ändrad konfiguration. Verktygsloop, strukturerade svar
och en riktig modell är inte provade. Platshållarnyckeln måste anges uttryckligen
med `api_key_env`. Utan den skickar SDK:n molnnyckeln i `OPENAI_API_KEY` till
den lokala servern, om variabeln är satt.
Ollama stöder den statslösa formen av Responses API. Verifiera särskilt
verktygsresultat över flera modellsteg och Pydantic-validerade svar. Om
anrop eller svar behöver översättas, gör det i `src/ai/providers/`.
Agentloopen, tjänstelagret, verktygsmandaten och granskningsstegen kan
återanvändas för piloten.
[AI-abstraktionen](ai_abstraktion.md),
[Ollamas Responses-stöd](https://docs.ollama.com/api/openai-compatibility#responses-api)

Välj en uttrycklig lokal modellkedja för pilotuppdraget. En överstyrning
med bara `AI_ROLE_<ROLL>` lämnar rollens befintliga reserver kvar. I lokalt
läge ska hela uppdraget, inklusive eventuella barnkörningar och återupptag,
använda lokalt tillåtna modeller. Om modellen är nere ska körningen stanna
med ett begripligt fel. En blandad kedja med molnreserv kan prövas senare
för uppdrag vars underlag får skickas till den leverantören.

### 4. Hantera nollpris och körgränser

Sätt modellens pris till 0 USD för in- och utdatatokens. Ett
konfigurationsprov har visat att AI-lagret då räknar 0 USD även med
tokenförbrukning. Dollartaket för själva körningen måste vara positivt i
dag. Okänd anropskostnad stoppar körningen. Modellsteg, verktygsanrop,
kontextstorlek, utdatatokens och aktiv tid begränsas som vanligt. Sätt
pilotens anropstimeout utifrån mätt svarstid. Visa leverantör, modell,
tokenförbrukning, tid och API-kostnad i körjournalen.
[Körgränserna](harness.md#63-tak-och-kostnader)

Den schemalagda handläggningen reserverar hela ärendets återstående
dollartak från en dagsbudget före start. Den kan därför reservera pengar
även när bara en lokal modell körs. Börja med ett manuellt uppdrag i demo.
Om schemalagd lokal handläggning blir aktuell ska reservationen ta hänsyn
till vilka modeller körningen får använda. Dagens tak för antalet ärenden
och de vanliga körgränserna gäller även vid noll API-pris.
[Handläggningens budgetreservation](../src/agents/case_workspace.py)

### 5. Godkänn pilot och utöka användningen

Första piloten är godkänd när det skrivskyddade ITP1-uppdraget hämtar rätt
källa, ger ett verifierbart svenskt svar och visar den lokala modellen,
verktygsanropet och 0 USD i körjournalen. Kontrollera också att en avstängd
modellserver ger ett synligt fel utan molnanrop och att en källfråga utan
svar markeras som sådan. Kör berörda grupper med projektets
[testkörare](teststrategi.md). Om en lokal modell läggs i standardkatalogen
behöver konfigurationstesterna uttryckligen tillåta nollpris för den och en
lokal roll utan molnreserv.

Öppna därefter lokal routing för de arbetsfall som klarat jämförelsen.
Använd demokonfigurationen i piloten och anslut senare modellvalet till
OC-5 och 3b-9 när den gemensamma styrningen införs. Piloten kan stängas av
genom att återgå till ordinarie demokonfiguration.
[Modellpolicy och körgränser i backloggen](../ATT_GORA.md#-operatörscentral-på-vd-nivå--projekt-10)

### 6. Prova utvecklaragenten med samma modellserver

Projekt 11 har ett eget kodkontrakt, `Coder.propose`. B-060 omfattar
Codex CLI och Claude Code med personlig licens eller API-nyckel. Codex har
en första adapter och Claude-adaptern är beslutad. Ett lokalt CLI-läge
föreslås som ett tillägg till B-060. Codex CLI kan använda Ollamas
Responses-gränssnitt och Claude Code kan använda dess Anthropic-kompatibla
gränssnitt.
[B-060](../BESLUTSLOGG.md#b-060--2026-12-06--utvecklingsspåret-kör-modeller-via-leverantörernas-clier-med-val-mellan-licens-och-api-nycklar),
[Projekt 11](../projekt/11_utveckling_och_andringshantering/PROJEKTPLAN.md),
[Codex med Ollama](https://docs.ollama.com/integrations/codex),
[Claude Code med Ollama](https://docs.ollama.com/integrations/claude-code)

Prova Codex först eftersom adaptern finns. Kör samma lilla ändringsärende
med lokal och ordinarie modell i den isolerade körmiljön. Använd syntetiska
underlag eller bolagets egen källkod enligt B-060. Kräv ett giltigt
`EditProposal` och samma testbevis och granskning för båda körningarna.
Upprepa med Claude Code när adaptern är byggd. Journalför CLI, modell och
körläge. Betrodd kod tillämpar och testar ändringen enligt projekt 11:s
befintliga godkännandeflöde.

## Behörighetstrappa för utvecklaragentens ändringar

Utvecklaragenten kan ta ändringsärenden även utanför försäkringssystemet. Ändringsärendets
fält "berört system" hindrar det inte. Mandatet kan i stället trappas efter hur stor skada en
felaktig ändring kan göra:

1. **Försäkringslogik.** Som i dag, med mänsklig granskning av ny pensionslogik.
2. **Plattformen runt** (webb, dataflöden, dokument, tester). Granskat läge. Autonomi först
   efter en egen policy per område.
3. **Styrlagret** (harness, `ecosystem.yaml`, åtkomstregister, `src/ai/`, mergepolicy och
   agentens egen sandlåda). Agenten får föreslå och förbereda med testbevis, men aldrig
   godkänna själv.

Två regler hör ihop med nivå 3. En körning får inte kunna ändra de regler som styr just den
körningen. Och den modell som skrev en ändring i styrlagret bör inte vara den enda som
granskar den. Med både Claude- och Codex-adapter kan den ena skriva och den andra granska,
utöver den mänskliga granskningen. [Förslaget i projekt 11](../projekt/11_utveckling_och_andringshantering/CLAUDECLI_BESLUTSFORSLAG.md)
Om repot delas upp enligt idén ovan kan nivåerna bli behörighet per repo.

## Juridik och compliance som skilda roller, senare ett legalt team

Compliance och juridik gör olika saker. Compliance övervakar och granskar att bolaget följer
reglerna. Juridik tolkar rätten, skriver villkor och hanterar tvister och klagomål. I dag gör
compliance-agenten båda (B-011), och det är rimligt så länge det inte finns eget juridiskt arbete.

- **Nu.** Behåll ett team, men håll isär "tolka" och "granska" som två skilda körningar och roller
  inom compliance. Den som tolkar en lag bör inte också vara den som granskar att styrdokumenten
  följer tolkningen, samma princip som oberoende granskning av utvecklaragentens ändringar.
  [Complianceöversynen](../03_skills/regelverk/complianceöversyn.md) är en sådan granskning av tolkningsarbetet.
- **Senare.** En juridikagent och ett legalt team av compliance och juridik när det finns eget
  arbete: kundklagomål och tvister enligt FAL, ändrade villkor och kundinformation,
  dataskyddsförfrågningar och en kundchattbot som svarar på regelfrågor. Compliance och juridik bör då inte
  ledas av samma agent, för att behålla oberoendet.
- **Att kontrollera först.** Vilka funktioner ett tjänstepensionsföretag måste ha enligt LTF och
  FI:s föreskrifter, och om juridik behöver vara en egen funktion eller kan ingå i compliance.
  Det är inte kontrollerat mot källorna.

B-008 (hellre fler skills än fler agenter) och B-011 (compliance äger regelverkskunskap och
styrdokumentsstruktur) gäller tills vidare.

## Regelverksuppslag, bevakning och spårbara kontroller

Ge Compliance en arbetsyta där bolaget kan slå upp relevanta lagar,
föreskrifter, kollektivavtal och andra krav som det har bedömt. Bygg på
[regelverkskartan](../04_regulatoriskt/regelverkskarta.md) och
[källregistret](../04_regulatoriskt/kallregister.md). Visa källans version och
giltighet, varför kravet berör bolaget, granskad tolkning, ansvarig funktion och
när bedömningen senast kontrollerades. Bevara tidigare versioner så att det går
att se vad som gällde när ett beslut fattades.

Låt compliance-agenten på schema bevaka ändringar i registrerade källor och
göra återkommande kontroller av bolagets tillämpning. Jämför godkända krav med
tillgängliga belägg i till exempel styrdokument, processer, system och tester.
Redovisa vilka kontroller som kunde göras, var belägg saknas och vilka möjliga
avvikelser som behöver utredas. En människa fastställer tolkningar och beslutar
om åtgärder. Låt godkända ändringsbehov bli underlag för
[regelförändringsflödet](Agentsystem/regelförändringsflöde.md).

Gör sambanden sökbara åt båda håll. Från ett krav ska man kunna hitta vilka
kontroller, vyer, arbetsmoment och tester som berörs. I
[AI-tillsynsvyn](#ai-tillsyn-av-agenter-och-agentteam) ska man till exempel
kunna utgå från en kontroll och se varför den finns, vilken källa och
bedömning den bygger på och vilket belägg den ger. Använd stabila
referenser i tjänstelagret eller i versionsstyrd metadata bakom gränssnittet,
så att behöriga användare kan få fram motiveringen på begäran i Fråga bolaget.
Ange när en kontroll följer av ett bedömt krav och när den är en intern åtgärd
som bolaget har valt.

### Compliance i Certa

Föreslagen första uppdelning av Compliance-ytan:

- **Regelverk och styrdokument** för källor, tolkningar, gällande versioner och de interna dokument som omsätter kraven.
- **Granskning och åtgärder** för nya regeländringar, eskaleringar från team, öppna avvikelser och uppföljning av ansvarig, tidsfrist och belägg.
- **[AI-tillsyn](#ai-tillsyn-av-agenter-och-agentteam)** för användningsfall, riskbedömningar och teamens kontrollmått.
- **[Behandlingsregister](#behandlingsregister)** för bolagets behandlingar av personuppgifter.

Använd samma mönster för dialog och vykontext som i
[projekt 12, B-062 G9 och G12](../projekt/12_arbetsytor_och_granssnitt/DESIGNSTOPP.md#dialogytan).
Samtalet med compliance-agenten är rollens startsida. I respektive vy ska
användaren kunna markera exempelvis ett diagram, en tabellrad, ett regelavsnitt
eller en avvikelse och fråga om det i sidochatten. Visa valen både i vyn och
som etiketter som kan tas bort före frågan, enligt
[aktuarievyn i skiss 4](../projekt/12_arbetsytor_och_granssnitt/SKISSER.md#de-fem-skisserna).
Ett diagram över kompletteringar i löneunderlag och den kontroll som gav
utslag kan exempelvis markeras tillsammans för frågan ”Vad behöver vi
undersöka här?”. Servern hämtar period, version, källa och behörigt innehåll
för de markerade objekten. Markeringen ger agenten underlag att läsa, samtidigt
som beslut om regler och stängning av avvikelser följer den mänskliga
godkännandevägen.

### Behandlingsregister

Ge Compliance en gemensam förteckning över behandlingar av personuppgifter
med utgångspunkt i [GDPR artikel 30](https://www.imy.se/verksamhet/dataskydd/det-har-galler-enligt-gdpr/fora-register-over-behandling)
och [bolagets befintliga dataskyddsunderlag](../04_regulatoriskt/02_tvärgående/gdpr.md).
Börja med löneunderlag och premieadministration, pensionsutbetalningar och
kundärenden. I registret finns namn och kontaktuppgifter för den
personuppgiftsansvarige och i förekommande fall dataskyddsombudet. Varje post
beskriver ändamål, kategorier av personer och uppgifter, mottagare, eventuella
tredjelandsöverföringar och relevanta skyddsåtgärder, samt gallringsfrister
och en allmän beskrivning av säkerhetsåtgärderna där det går att ange.
Dokumentera också rättslig grund och ansvarig funktion och länka vid behov
till biträdesavtal och konsekvensbedömningar. Registret beskriver behandlingarna
på verksamhetsnivå.

Länka till berörda användningsfall i [AI-tillsyn](#ai-tillsyn-av-agenter-och-agentteam)
när agenter behandlar personuppgifter. Då kan användaren markera en registerpost
i sidochatten och fråga vilka agenter och externa leverantörer som kan få del av
uppgifterna för just det ändamålet. Compliance förvaltar förteckningen och kan
ta fram den vid en granskning. Berörda team lämnar underlag när exempelvis
ändamål, uppgifter, system eller mottagare ändras.

## AI-tillsyn av agenter och agentteam

Ge Compliance en gemensam arbetsyta där en behörig människa vid behov kan
visa vilka AI-system bolaget använder, vad agenterna gör och hur användningen
följs upp. Utgå från [agentkartan](agentkarta.md) och registrera avsett ändamål,
ansvarig, modellversion, dokumenterad riskbedömning och tillämpliga krav per
användningsfall. Knyt bedömningen till
[regelverksuppslaget](#regelverksuppslag-bevakning-och-spårbara-kontroller)
och ange vilka kontroller bolaget valt utifrån
[AI-förordningen](../04_regulatoriskt/02_tvärgående/ai_forordningen.md).

Ge varje team kontroller för sina uppgifter. Försäkring & kund kan följa
missade fel och onödiga kompletteringar i löneunderlag. Aktuarie & analys kan
följa avvikelser mot fastställda beräkningar. Vid individpåverkan ska det gå
att följa modellens förslag, handläggarens beslut och det faktiska utfallet.
Visa vid behov gruppjämförelser efter exempelvis kön och ålder för jämförbara
ärenden. Redovisa antal och osäkerhet så att skillnader kan utredas.

Hämta belägg från körjournalen och tjänstelagrets händelser. Ge
granskningsjournalen ett eget skrivskydd mot alla agenter. Kontrollregler,
riskklassningar och avslut av avvikelser kräver en verifierad mänsklig
behörighet. Från en avvikelse ska granskaren kunna följa underlaget, se vem
som beslutade vad och vid behov pausa AI-stödet för just den uppgiften.
Vid granskning ska Compliance kunna ta fram versionsbundet underlag över
bedömningar, kontroller och åtgärder.

Börja gärna med löneunderlag som ett befintligt fall av möjlig individpåverkan.
En separat, syntetisk högriskanvändning i
[den digitala tvillingen](#digital-tvilling-för-förändringar-och-försök)
kan visa hur samma tillsyn skulle fungera när högriskkraven är tillämpliga.

## Dataklasser som får lämna bolaget

Köpta verktyg och externa AI-tjänster (se [mönstret för externa tjänster](externa_tjanster_monster.md))
behöver en tydlig struktur för vilka dataklasser som får skickas vart. Utforma klasserna (till exempel
syntetiskt, publikt, bolagsintern, personuppgift, särskilda kategorier) och koppla varje klass till
tillåten leverantörstyp, avtal (biträdesavtal enligt B-006) och region. Gatewayen ska kunna neka ett anrop
vars indata saknar tillåten klass. Löses inte nu, utan när första verkliga leverantör blir aktuell.

### Modellval efter informationsklass och uppgift

Förslag från Karl 2026-12-19. Koppla ihop [lokal modell](#lokal-modell-för-bolagets-agenter)
och [dataklasser](#dataklasser-som-får-lämna-bolaget). Harnessen känner
uppdraget och mandatet. AI-lagret verkställer leverantörsvalet före varje
anrop, även vid reservmodell, återupptag och delegering.

1. Betrodd kod fastställer tillåten behandling innan något skickas ut.
   Kontrollera fråga, historik, bilagor, vyval och verktygssvar tillsammans.
   Oklar klass stoppar extern överföring. Skicka aldrig material till en
   extern modell för att avgöra om det får lämna bolaget.
2. Vid krav på lokal behandling gäller det hela den berörda körkedjan.
   Tillåt bara godkända lokala mål, även för verktyg, loggar och telemetri.
   Saknas en godkänd lokal modell med rätt förmåga, stoppa och lämna över
   till behörig människa. Inga externa reserver eller manuella genvägar.
3. Välj inom den tillåtna mängden efter verktygsstöd, språk, provad kvalitet,
   svarstid och kostnad per godkänd leverans. Använd en enkel tabell från
   AR:s prov innan en extra modell får göra urval. Bevara samma mandat.
4. Journalför klass, policyversion, vald modellversion och skäl utan att
   kopiera känsligt material. Prova särskilt en ofarlig startfråga som får
   ett skyddat verktygssvar, lokal driftstörning och försök till extern reserv.

Gäller som idé även för separata körvägar som utvecklarens CLI. Kartlägg
vilka vägar som faktiskt går via AI-lagret före en pilot. Inga dataklasser,
leverantörer eller nya behörigheter godkänns genom detta förslag.

## Certa som möjligt namn för bolaget och projektet

Vilande namnförslag. Om operatören aktiverar namnbytet används **Certa** för
både bolaget och projektet, med **Tjänstepension** som underrad i logotypen.

Använd bilden nedan som förlaga för logotypfilerna vid ett namnbyte. Den valda
versionen vidareutvecklar Geminis idé med ett öppet C. Diagonalen växer fram ur
C:ets nedre kurva och en andra indigoton markerar svängen. Ordmärket sätts i
DM Sans Bold (700). [Digital klarhet](../06_design/designsprak.md)

- **Ljus grundversion (vänster).** För webb och dokument. Indigo (`#6951CF`)
  och mörkt ordmärke (`#252440`) på den ljusa bakgrunden (`#EEEDF6`).
- **Mörk version (höger).** För exempelvis titelbilder. Ljus indigo (`#D2C5FF`)
  och ljust ordmärke (`#F4F2FF`) på mörk indigo (`#252440`).

![Den valda Certa-logotypen i ljus grundversion och mörk presentationsversion](../06_design/koncept/certa-digital-klarhet.png)

## Rapporter och arkiv med mappar som agenten väljer

*Idé från Karl 2026-12-06, under skisserna i [projekt 12](../projekt/12_arbetsytor_och_granssnitt/SKISSER.md).*

**Bakgrund.** Enligt B-061 är operatörens startsida en dialogyta mot bolagsorkestratören. Där
kan operatören beställa rapporter, presentationer och bilder i Digital klarhet, till exempel
rapporten *Från faktura till kapital*. Skisserna har en arbetsyta i sidomenyn som heter
*Rapporter och arkiv*, men det är inte bestämt vad den innehåller. I dag hamnar leveranserna
under respektive uppdrag i Fråga bolaget, i aktuariedialogen eller i uppdragsarkivet. Det finns
inget gemensamt ställe där operatören själv ordnar det som är värt att spara.

**Idén.** I *Rapporter och arkiv* finns mappar (fack) där rapporter och andra leveranser kan sparas
undan. Operatören säger till exempel "spara den här" i samtalet eller klickar på *Spara* på ett
rapportkort. Agenten väljer då en befintlig mapp utifrån innehållet, till exempel *Premier och
fakturering* eller *Månadsstängningar*, eller föreslår en ny mapp när ingen passar. Operatören kan
flytta, byta namn på och ta bort mappar själv.

**Att tänka på när idén tas upp:**

- Det sparade ska vara en låst version med kontrollsumma, period, källor och körspår, så att det
  går att se vad rapporten byggde på även om underlaget ändras senare.
- Agentens mappval bör synas och gå att ändra med ett klick. En ny mapp kan kräva operatörens OK
  så att arkivet inte växer okontrollerat.
- Behörighet per mapp och roll, så att till exempel aktuariens rapporter inte syns för handläggaren
  (B-061).
- Personuppgifter ska inte sparas i den allmänna dokumentytan (harness §5.2).
- Hör ihop med de gemensamma förmågorna för rapporter och presentationer (`create_documentation`
  och `create_presentation`) och med uppdragsarkivet, som i dag bara rymmer historiska körningar.
