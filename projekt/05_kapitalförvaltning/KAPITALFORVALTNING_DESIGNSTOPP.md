# Designstopp för återstart av kapitalförvaltningen

> Beslutsunderlag för projekt 5, 2026-11-29.

Kapitalteamet ska kunna förvalta en kollektiv portfölj för traditionell ITP1
och förklara hur portföljens resultat påverkar de försäkrade. Första leveransen
är en reproducerbar portföljmånad med egen paper trading. Aktieanalytikern
bygger samtidigt bolagsakter och daglig bevakning. Portföljförvaltaren använder
analysen när en idé ska bedömas mot hela portföljen.
[Projektplan](PROJEKTPLAN.md) · [B-019](../../BESLUTSLOGG.md#b-019--2026-07-12--kapitalförvaltning-som-paper-trading--inget-riktigt-kapital)

## 1. Nuläge och mandat

[Paket D steg 0–1](KAPITALPAKET_STEG_0_1.md) har ett eget diagnostiskt rapportprov för Atlas Copco B.

SD-STYR-001 och SD-KAP-001 finns som beslutsutkast. Portföljer, instrument
och affärsförslag finns som lokalt testade modeller. Steg 1 har ett syntetiskt
kontrollprov och en historisk diagnostisk återspelning med låsta kurser.
Löpande kursintag, godkänd instrumentlista, beståndskassaflöden och teamyta
återstår. Portföljförvaltaren är
beskriven som ledande agent för `kapital`. På försäkringssidan finns en
operativ kapital- och garantijournal som tar emot en antagen månadsavkastning.
Hittills använder aktuariens AVK-underlag en syntetisk serie.
[Placeringsriktlinje](../../05_styrdokument/03_riktlinjer/placeringsriktlinje.md) ·
[Datamodell](DATAMODELL_BESLUTSFORSLAG.md) ·
[Pensionsavräkning](../01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#10-operationer-befogenheter-och-samordning-pb12)

| Styrning | Innehåll |
|---|---|
| Investeringspolicy | Uppdrag för de försäkrades räkning, riskaptit, betalningsberedskap, intressekonflikter och beslutsmandat. |
| Investeringsstrategi | Långsiktigt avkastningsmål, strategisk allokering, referensportfölj, rebalansering, aktiv riskbudget och principer för säkring. |
| Placeringsriktlinje | Mätbara limiter, tillåtna instrument, datakrav, kontroller och eskalering. Tjänstelagret tillämpar versionssatta regler och sparar resultatet med varje förslag. |

Använd 55 % räntor, 25 % globala aktier, 10 % svenska aktier och 10 % kassa
som testreferens enligt SD-KAP-001. Välj instrument först när prisdata,
fondvillkor och genomlysning kan verifieras. Förvaltning av det kopplade
beståndet kräver en avstämning med aktuarien av betalningsprofil, likviditet
och ränterisk före beslut om strategiska vikter. Beståndets starttillgångar
och finansiering ska kunna verifieras. Operatören fastställer policy,
riktlinje och mandat med dokumentversion och giltighetsdag.
[Styrdokumentshierarki](../../05_styrdokument/styrdokumentshierarki.md) ·
[Placeringsriktlinje](../../05_styrdokument/03_riktlinjer/placeringsriktlinje.md)

## 2. Handelssimulering och marknadsdata

Projekt 5 lagrar portföljens kassa, instrument och avslut i bolagets system
och hämtar kurser från en separat marknadsdatakälla. Operatören kan själv
förbereda och granska affärer genom samma tjänsteoperationer som teamet
använder. Ett godkännande binds till instrument, storlek, prisvillkor,
kostnadsram, underlag och gällande mandat. Regelstyrd kod kontrollerar
villkoren igen när ett simulerat avslut ska bokas.

- **Pris och värdering.** Börja med dagsdata. Spara kurstyp, valuta, källa
  och tidpunkt. Separera kursen som användes för beslutet från priset för
  avslutet. Bestäm en avslutsregel för varje instrumenttyp som medger köp
  först efter godkännande. Hantera utdelning, kostnader och bolagshändelser
  så att inget belopp räknas två gånger.
- **Affär och avveckling.** Spara affärsdag och likviddag. Reservera kassa
  för godkända köp. En försäljningslikvid blir disponibel vid avveckling.
  Förslaget behöver prövas igen om prisvillkor, mandat eller kassaläge
  ändras. Ett upprepat utförande ska ge samma kvittens utan dubbla poster.
- **Historisk återspelning.** Kör en månad med låsta kurser, bolagshändelser,
  godkännanden och kassaflöden. Använd uppgifter som fanns tillgängliga vid
  den simulerade beslutstidpunkten. Kör sedan samma flöde mot löpande
  dagsdata. Extern mäklarsimulering blir aktuell om ett senare uppdrag
  behöver testa en specifik mäklarintegration.

Den första demokörningen prövar fördröjd avveckling med separata kvittenser
för godkännande och utförande. Rapporten visar öppna likvidfordringar,
skulder och reserver. Provet stämmer av att portföljvärderingen räknar
värdepapper och likvid exakt en gång vid övergången.
[Datamodellens ursprungliga avvecklingsval](DATAMODELL_BESLUTSFORSLAG.md#e-nav-reservationer-och-avveckling) ·
[Körning av den fristående portföljmånaden](PROJEKTPLAN.md#kör-den-fristående-portföljmånaden)

Oktober 2025 återspelas i samma motor med tre historiska SEK-NAV-serier,
delat granskningsflöde och kontrollsummabunden data och testpolicy.
Källans publiceringstid per rad ersätts med en dokumenterad fördröjning.
Korgens instrument och affärsvillkor har diagnostisk status.
[Historisk körinstruktion och avgränsningar](PROJEKTPLAN.md#spela-upp-oktober-2025-med-historiska-fondkurser)

## 3. Kapitalteamets arbete

| Roll | Arbete och skills |
|---|---|
| Aktieanalytiker | Ansvarar för bolagsakter och bevakning. Läser rapporter, normaliserar kassaflöde och skuldsättning, jämför bolag och värderar med DCF och scenarier. Varje tes innehåller källor, huvudsaklig invändning och en händelse som kan ändra bedömningen. |
| Portföljförvaltare | Leder teamet. Läser portfölj, jämförelseindex, risk och likviditet. Bereder rebalansering och förslag med risk och vikter före och efter, kostnad, finansiering och uppföljning. Räntor och kredit börjar som skills för kurva, löptid, räntekänslighet och kreditspread. |
| Aktuarie, risk, compliance och ekonomi | Aktuarien levererar aggregerade åtaganden och betalningsprognoser. Risk granskar likviditet, limiter och stress utanför förvaltarens mandat. Compliance granskar regelverk och jäv. Ekonomi stämmer av kassa, portföljvärde och resultat. Operatören fattar besluten i simuleringen. |

Bolagsakten är gemensam för analytikern och förvaltaren. Den innehåller
källmaterial, versionssatta beräkningar, tes, bevakningspunkter och beslut.
En analys ska gå att öppna igen med dess underlag. Det ger en konkret
tillämpning av samma arbetssätt som Rogo beskriver hos Bairds aktieanalytiker.
Värdering, limiter, likviditet och avkastning beräknas i verifierbar kod.
Agenternas uppgifter är att söka, tolka, formulera invändningar och föreslå
åtgärder genom den gemensamma körmiljön.
[Rogo om Baird Equity Research](https://rogo.com/customers/baird-equity-research) ·
[Agentekosystem](../../02_system/agentekosystem.md)

## 4. Morgonbevakning

Föreslagen starttid är kl. 07.00 varje dag i `Europe/Stockholm`. Börja med en
manuellt vald bevakningslista och komplettera med aktuella portföljinnehav när
portföljmotorn är ansluten. Prioritera innehaven. Första källorna är
bolagsrapporter, officiella börsmeddelanden och bolagshändelser.

1. Hämta sedan senaste lyckade hämtning per källa. Spara identitet, publicerings-
   och hämtningstid, källreferens och koppling till emittent. Samla dubbletter
   under samma händelse och behåll källreferenserna.
2. Låt aktieanalytikern jämföra väsentliga händelser med den senaste bolagsakten.
   Visa vad som ändrades och om det kräver ny värdering, riskbedömning eller
   uppföljning. Föräldrade eller ofullständiga uppgifter anges i underlaget.
3. Publicera morgonöversikten på kapitalteamets arbetsyta. Väsentliga händelser
   får en uppföljningsuppgift. Ett affärsförslag följer samma riskkontroll
   och operatörsgodkännande som ett manuellt förslag.
4. Spara körstatus, täckning och källfel. Efter en partiell körning ska nästa
   körning kunna ta igen saknat material. En tom översikt med full täckning
   ska gå att skilja från en tom översikt med otillgängliga källor.

Godkänt prov omfattar en ny rapport för ett innehav, samma meddelande från
två källor, en otillgänglig källa och återhämtning efter ett missat dygn.
Den befintliga ärendearbetarens schemalagda engångskörning ger ett mönster
för start och uppföljning. Aktivering för kapitalteamet förutsätter fungerande
källor, bevakningslista och verifierade körningar.
[Schemalagd ärendearbetare](../../02_system/arendedialog_och_automation.md)

## 5. Förvaltarens arbetsyta

Kapitalteamet får en arbetsyta i den gemensamma plattformen. Operatörscentralen
kan visa senaste körning, väsentliga avvikelser och beslut som väntar.
Förvaltaren arbetar vidare i tre vyer.

| Vy | Arbete |
|---|---|
| I dag | Läs morgonöversikt och täckning. Se berörda innehav, limitavvikelser, kommande likviditetsbehov och väntande beslut. Öppna källan och ta upp en uppföljning. |
| Portfölj | Se innehav, fri kassa, kommande avveckling, risk och avvikelser mot referensen. Pröva själv en ändring och granska dess påverkan före och efter. |
| Bolag och beslut | Läs bolagsakt, värdering och tesens historik. Begär komplettering, dokumentera att innehavet behålls eller avgör ett förslag med motivering. |

Första arbetsfallet börjar med en kvartalsrapport för ett innehav. En
förvaltare ska kunna gå från morgonöversikten till källdata och ändrad
värdering, pröva en åtgärd mot portföljen och dokumentera sitt beslut.
Samma arbetsfall ska fungera när förvaltaren själv tar initiativet.
[Operatörscentral](../../02_system/operatörscentral.md)

## 6. Försäkringskoppling och risk

Projekt 5 tar emot avstämda premieallokeringar, verkställda pensions-
och skattebetalningar samt en prognos för kommande anspråk. Använd
beständiga referenser för avstämning och omkörning. Stäm av ingående
portföljtillgångar, bolagets fria buffert och betalningsskulder var för sig
före en beståndskopplad körning. Kundkapitalet i journalen är underlag för
avstämning av startläget. En insättning behöver en egen finansieringshändelse.
[Pensionsavräkning](../01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) ·
[PR-ITP1-028](../../01_domän/produktregler/PR-ITP1-028-garantifinansiering.md)

Kapitalteamet levererar verifierad **tidsviktad totalavkastning i SEK**
efter direkta placeringskostnader och före produktens kapitalavgift och
avkastningsskattebelastning. Aktuarien granskar underlaget i befintlig
AVK-process. Journalen fördelar avkastningen per uttagsdel utifrån
ingående kapital. Månadens nya premier deltar från följande månad.
Intjänad garanti och pensionskapital följs separat.
[PR-ITP1-020](../../01_domän/produktregler/PR-ITP1-020-kapitalordning.md) ·
[PR-ITP1-021](../../01_domän/produktregler/PR-ITP1-021-avkastning.md)

Prova hur portföljens resultat i kronor stäms av mot den fördelade
kundavkastningen när externa flöden sker under månaden. En första lösning
att pröva är en gemensam stoppunkt för när mottagna premier får exponeras
mot portföljen. Visa hur utdelning, avgift, skatt, pension och avrundning
påverkar avstämningen. Oförklarade differenser tas upp för granskning före
fastställande av månadsunderlaget.

Jämför tillgångarnas räntekänslighet och betalningsprofil med åtagandena
(ALM). Mät valutaexponeringen från start. Pröva först likviditetsbuffert och
löptider för SEK-räntor. Pröva därefter valuta- och räntesäkring i separata
scenarier med nettoeffekt, kostnad, säkerhetskrav, motpart och likviditetsstress.
Ett utökat mandat för direktägda värdepapper, derivat eller alternativa tillgångar
kräver ett uppdaterat styrdokument och ett separat beslut.

För en onoterad investering ska teamet bedöma hur ägaravtal och bolagsordning
påverkar inflytande, ekonomiska rättigheter och möjligheten att avyttra.
Värderingen ska visa effekterna av villkoren och riskanalysen ska täcka
kapitalanrop, belåning, avgifter och likviditet vid stress. Jämför också
bidraget till portföljen med en likvid placering.

## 7. Byggordning och godkännande

[Paket D:s föreslagna designstopp](KAPITALPAKET_DESIGNSTOPP.md) bryter ned den
övergripande ordningen nedan i byggsteg med verifieringsfall och beroenden
mot övriga bolaget.

| Steg | Leverans | Godkänt när |
|---|---|---|
| 0 | Policy- och strategiutkast, instrumentkrav, mandat och kontrakt för finansiering, priser och avkastning. | Operatören har valt testreferens och princip för avslut respektive likviddag. Aktuarie, ekonomi och kapital har ett granskningsbart gränssnitt för månadsunderlaget. |
| 1 | Fristående portföljmånad i demo med låsta dagsdata, regelstyrd rebalansering och operatörsgodkänd affär. Fortsätter Fas 2d och 2e. | Körningen kan upprepas med samma utfall. En försenad försäljningslikvid, saknad kurs, limitbrott och en dubbel händelse hanteras enligt sina kontroller. |
| 2 | Aktieanalytiker, morgonbevakning, portföljförvaltare och första arbetsfallet i teamytan. Aktieanalysen kan påbörjas med låsta källor under steg 1. | Rapporten leder till spårbar analys och en granskad portföljbedömning. Operatören kan driva samma arbetsfall. Direktägda aktieidéer följs i ett avskilt scenario tills instrumentmandatet beslutats. |
| 3 | En avstämd beståndsmånad med finansierade starttillgångar, premieflöde, affär och pensionsbetalning. | En granskad AVK kan följas till kundkapital, med förklarad avstämning mellan portföljresultat, kundavkastning och externa kassaflöden. |
| 4 | Fördjupad ALM, säkringsscenarier och prövning av utökat investeringsmandat. | Varje ny förmåga har beslutad riskram, begripliga kostnader och verifierad värdering och likviditet i normal- och stressläge. |

Första bygguppdraget omfattar steg 0–2. Besluten närmast byggstart gäller
vilka instrument och data som bär testmånaden, hur avslutsregeln och
likviddagen sätts samt vem som granskar respektive fastställer förslaget.
Beståndskopplingen i steg 3 använder kontrakten från steg 0 och kräver att
startfinansieringen har stämts av.
