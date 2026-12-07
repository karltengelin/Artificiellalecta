# Designstopp – föreslaget paket D för kapitalförvaltningen

> **Underlag för beslut · 2026-11-30 · Projekt 5**
> Paket D är arbetsnamnet. Valen nedan gäller ett operativt paper trading-flöde
> enligt B-019. Mandat, byggstart, införande och schemaläggning beslutas var för sig.

Paketet bygger avdelningens kedja från marknadsdata och analys till ett granskat
portföljbeslut, ett simulerat avslut och ett avstämt månadsunderlag till aktuarien.
Analytiker, förvaltare och operatör ska kunna driva arbetet i bolagets gemensamma
webb. Agenterna ska kunna förbereda samma uppgifter inom sina mandat.
[Projektplan](PROJEKTPLAN.md) · [Kapitalförvaltningens designstopp](KAPITALFORVALTNING_DESIGNSTOPP.md) ·
[Paket A](../01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) ·
[Paket B](../01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) ·
[Paket C](../../02_system/manadssimulator_designstopp.md)

## 1. Nuläge och gräns mot resten av bolaget

| Finns på main | Återanvändning i paket D |
| --- | --- |
| Tre modeller för portfölj, instrument i portfölj och affär. De är verifierade lokalt. | Härled innehav och kassa ur affärer och godkända finansieringshändelser. Bevara separata kvittenser för förslag, beslut och utförande. |
| Samma motor kör syntetisk oktober 2026 och historisk oktober 2025 i demo. | Behåll båda som kontrollfall. Den historiska korgen har diagnostisk status och ett modellerat publiceringslagg. |
| SD-STYR-001 och SD-KAP-001 v0.1 finns som beslutsutkast. | Skilj på en testpolicy för diagnos och en antagen placeringsriktlinje med dokumentversion, giltighetsdag och instrumentlista. |
| Paket A har mottagna och matchade premier. Paket B har kapital- och garantijournal, månadsstängning och kvittenser för pension och skatt. | Läs avstämda källor genom befintliga domänkontrakt. Kapital äger placeringstillgångarna. Försäkring och ekonomi äger sina verifikationer och aktuarien granskar AVK i den befintliga processen. |
| Aktuarien har en teamyta med dialog, analysarbetsbänk och fastställande. Centralen har gemensam inloggning, uppdragsöversikt och en lokal bolagsorkestratör. | Återanvänd webbplattformen, arbetssättet för varaktiga uppdrag, harness, rapportmallar och serverns identitetskontroll. Kapital saknar ännu aktiva agentprofiler och en egen arbetsyta. |

Bolagets högprioriterade premie- och pensionsstängningar följer sin befintliga
ordning. Paket D kopplas först in via ett nytt granskningsbart underlag.
Paket C använder samma verksamhetsfunktioner för sina simulerade kontrollfall.
Portföljtabellerna införs senare med samma miljögrindar som i paket A och B.
[Datamodellens beslut](DATAMODELL_BESLUTSFORSLAG.md) ·
[Aktuariens arbetsväg](../../02_system/aktuarie_dialog.md) ·
[Högprioritetslistan](../../ATT_GORA.md#-hög-prioritet--grunden)

## 2. Val vid designstoppet

| Val | Förslag | Godkännandet behöver ange |
| --- | --- | --- |
| 1. Första arbetsfall | En offentlig kvartalsrapport för en emittent i den bevakade fondkorgen. Analytikern jämför rapport och tidigare tes, uppdaterar antaganden och granskar värdering samt kurshistorik. Förvaltaren bedömer effekten på fondexponering och portfölj. | Emittent, källpaket, aktieslag, jämförelseindex, portföljsnapshot och vilket beslut arbetsfallet ska kunna bära. |
| 2. Placeringsmandat | Utgå från SD-KAP-001 v0.1 med 55 % räntor, 25 % globala aktier, 10 % svenska aktier och 10 % kassa som testreferens. Fatta ett separat beslut om placeringspolicy, strategi, riktlinje, instrument, giltighet och riskram före handel under mandatet. | Vad som får handlas, vem som granskar och beslutar, samt vilka limiter och stresstester som måste finnas redan vid start. |
| 3. Data och kalender | Använd en liten korg med SEK-kurser, låsta källor och dokumenterad tillgänglighet per observation. Verifiera en leverantör för daglig drift senare i paketet. | Pris- och avslutsdefinition, handels- och likviddagar, datavillkor för lagring, modeller och export samt vem som får godkänna en rättelse. |
| 4. Människans mandat | En namngiven analytiker bereder, förvaltaren föreslår och operatören beslutar. Risk och compliance granskar sina respektive frågor. En ensam operatör kan bära flera tydligt markerade roller i demo. | Rollmatris, krav på oberoende granskning och när en avvikelse måste stoppas. Oberoende granskning kräver skilda personer. Rollväxling i demo registreras som rollväxling. |
| 5. Agenter och bevakning | Portföljförvaltaren leder teamet. Aktieanalytikern är en specialistkandidat med käll- och analysmandat. Börja med manuella körningar i teamytan och ett avgränsat analysuppdrag från Fråga bolaget. | Uppdragstyp och mottagningsväg i centralen, poddar, specialistbeställning, delegeringsmål, delad budget, bevakningslista och vem som får slå på eller pausa schemat. |
| 6. Månadsavräkning | Gör en avgränsad beståndsmånad i isolerad miljö och lämna ett granskat AVK-underlag enligt PR-ITP1-021. | Startfinansiering, källa och stoppunkt för flöden, beräkningsmetod, ansvar per avstämning och hur en rättelse efter stängning hanteras. |
| 7. Införande | Först demo, därefter isolerad Postgres när det krävs. Lakebase får en separat införandeordning med manuellt godkända delsteg. | Miljö, data och åtkomst för varje etapp, godkänd verifiering, återställningssätt och plan för första perioden. |

Om instrumentlistan eller datarättigheterna saknas fortsätter analystestet i ett
märkt diagnostiskt scenario. Formell placering, löpande import och en AVK från
portföljen förutsätter de beslut och kontroller som hör till respektive steg.

## 3. Analytikernas och förvaltarens arbetsyta

Bygg **Kapitalförvaltning** som ett teamområde i befintlig FastAPI/Jinja2/HTMX-webb,
med Digital klarhet, Certa-inloggning och serverkontroll av roll, miljö och
resurs även vid direktlänk. Vyn ska gå att arbeta i med agenterna avstängda.
En människa ska kunna byta eller komplettera underlag, köra om en beräkning,
ta över ett uppdrag och göra klart det. Dialog och formulär använder samma
analysfunktioner. Formella beslut fattas i en behörighetsstyrd beslutsvy.
Använd operatörens verifierade session för första demoprovet. Före införande
för flera personer ska analytiker, förvaltare och granskare få namngivna
konton med serverprövade uppgifter enligt rollmatrisen.

| Vy | Praktiskt arbete för analytiker och förvaltare |
| --- | --- |
| **I dag** | Se rapporter, bolagshändelser, källtäckning, likviditetsbehov och limitavvikelser. Filtrera på innehav, bevakningslista eller ansvarig. Öppna källan, fördela en uppföljning eller registrera en manuell bevakningspunkt. |
| **Bolagsakt** | Lägg in primärkällor med publiceringstid och referens till sida eller tabell. Jämför guidning, riskspråk och nyckeltal mellan rapporter. Skriv tes, huvudsaklig invändning och vad som skulle ändra den. |
| **Analys** | Jämför utfall med tidigare prognos och godkända jämförelser. Se P/E, historisk totalavkastning och underlag för varje tal. Redigera bas- och nedscenario, kör om och jämför versioner. DCF, känsligheter, duration och kreditspread byggs ut efter underlag och mandat. |
| **Portfölj och beslut** | Se innehav, indirekt exponering, NAV, fri kassa och väntande likvid. Jämför att behålla, bevaka eller ändra en tillåten exponering. Visa storlek, kostnad, risk och limiter före och efter. Spara beslut och uppföljning. |
| **Månad och historik** | Öppna avstämningsbryggan, avkastning och jämförelsekorg. Följ en observation till analys och från beslut till avslut och månadsunderlag. Se vilken kalkyl, dataversion och mandatversion beslutet gällde. |

Första leveransen i webben är **Bolagsakt → Analys → Portföljbeslut**. Starta
via en rapport eller via ett fritextuppdrag i teamytan. Visa källor och beräknade
värden även när ett utkast saknas. Första skivan ska låta förvaltaren dokumentera
ett motiverat *behåll* och låta operatören granska att källan och analysen hör till
det beslutet. Första analysen omfattar en jämförelse av rapportton och
guidning, ett stämt resultatmått och ett kassaflödesmått, en daterad
P/E-beräkning, historisk totalavkastning och ett enkelt bas- och
nedscenario. En ändrad rapport, dataversion eller tes ger en ny version för
granskning. Sidorna ska gå att läsa på smal skärm och använda med tangentbord.

Centralen visar läge, källtäckning, väntande beslut och länkar till ansvarig vy.
Projekt 2 samordnar gemensamma mått med definition, enhet, period, källa, version
och status. Dialog, rapporter och centralen använder samma värden.
[Operatörscentralens kontrakt](../../02_system/operatörscentral.md) ·
[Teamområden i projekt 10](../10_operatörscentral/PROJEKTPLAN.md) ·
[Inloggning](../../02_system/operator_inloggning.md) ·
[Digital klarhet](../../06_design/designsprak.md)

### Aktieanalytikerns analysarbete

Analytikern äger bolagstesen, prognosen och dess motbevis. En ny rapport
ska mynna ut i en förklaring av vad som förändrats, vilka antaganden som ska
justeras, vad kursen tycks förutsätta och vad som skulle få analytikern att
ändra uppfattning. Bevara prognosen som fanns före rapportsläppet så att
uppföljningen kan skilja ny information från efterhandsbedömning.
[CFA Institute om aktieanalytikerns arbete](https://www.cfainstitute.org/programs/cfa-program/candidate-resources/practical-skills-modules/analyst-skills)

| Analysområde | Vad analytikern prövar |
| --- | --- |
| **Affär och bransch** | Hur bolaget tjänar pengar per segment och kundgrupp. Följ volym, pris, mix, orderbok, konkurrens, prissättningskraft och konjunktur. Jämför sektorns viktigaste drivare med konkurrenternas rapporter. Bedöm även ledningens kapitalallokering, incitament och hållbarhetsrisker som kan påverka kassaflödet. |
| **Resultat, balans och kassa** | Stäm av rapporterat och justerat resultat mot noter. Undersök vilka justeringar som återkommer, hur vinsten blir kassa, rörelsekapital, investeringar, nettoskuld och refinansiering. Följ kapitalavkastning, utdelning, återköp och större förvärv. |
| **Ledningens kommunikation** | Jämför vd-ord, utsikter, riskavsnitt och rapportpresentation med tidigare perioder. Håll förberedda uttalanden och frågor och svar isär. Markera en konkret förändring, källställe och motbild i siffrorna. Bedöm om budskapet pekar på en ändrad prognos, en ny osäkerhet eller en fråga att följa upp. |
| **Prognos och värdering** | Bygg bas-, upp- och nedscenario kring bolagets drivare. Ange prisdatum, aktieslag, vinstdefinition och period för P/E. Håll de senaste tolv månadernas faktiska vinst skild från kommande tolv månaders prognos. Vid negativ eller nära noll vinst visas P/E som olämpligt. Välj relevanta jämförelsebolag och komplettera vid behov med EV/EBIT, kassaflödesmått eller diskonterade kassaflöden. |
| **Marknadens förväntningar och historik** | Jämför utfall med den egna frysta prognosen och, där rättigheter och tidsstämpel medger det, marknadskonsensus. Mät historisk totalavkastning med utdelning och split korrekt hanterade. Visa period, valuta, jämförelseindex och kursfall från tidigare topp. Skilj på en stark rapport och en positiv överraskning relativt prissättningen. |
| **Andra källor och uppföljning** | Följ konkurrenter, leverantörer, kunder och offentlig branschstatistik. Pröva alternativa data som platsannonser eller leveransstatistik först när källrätt, täckning och samband med affärsdrivaren går att förklara. Ange en händelse eller nivå att bevaka och ett datum för omprövning. |

Tonalitet sparas som en källbunden observation med belägg, jämförelsepunkt
och osäkerhet. Generella eller engelskspråkiga ordlistor kräver validering
för svenska finansrapporter. En människa bedömer om signalen är väsentlig.
[Forskning om finansiellt språk](https://doi.org/10.1111/j.1540-6261.2010.01625.x) ·
[Forskning om rapportkonferenser](https://www.nber.org/papers/w20991)

[CFA Institute om bolagsanalys](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/company-analysis-past-and-present) ·
[CFA Institute om prognoser](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/company-analysis-forecasting) ·
[CFA Institute om värderingsmultiplar](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/market-based-valuation-price-enterprise-value-multiples) ·
[ESMA om alternativa nyckeltal](https://www.esma.europa.eu/issuer-disclosure/financial-reporting) ·
[S&P DJI:s metod för totalavkastning](https://www.spglobal.com/spdji/en/methodology/article/index-mathematics-methodology/) ·
[BlackRocks exempel på alternativa data](https://www.blackrock.com/uk/professionals/solutions/alt-data-for-systematic-investing)

### Portföljförvaltarens beslut och uppföljning

Förvaltaren äger portföljens sammansättning, riskbudget och uppföljning.
Utgå från pensionsåtaganden, betalningsberedskap, jämförelseportfölj och
placeringsmandat. Pröva varje tes mot den exponering bolaget redan har,
även genom flera fonder. Jämför att behålla, bevaka, omvikta eller använda
ett annat tillåtet instrument. Redovisa storlek, likviditet, valuta,
koncentration, kostnad och nedsida före och efter. Ett bra underbyggt
bolagscase kan landa i ett motiverat beslut att behålla exponeringen.

Överlämningen från analytiker till förvaltare bär tesversion, prognos,
värderingsintervall, osäkerhet och vad som ska följas upp. Förvaltaren
sparar sitt ställningstagande och förklarar efter perioden vad som bidrog
till resultatet relativt jämförelsen. Börja med allokering och instrument
och särredovisa valuta och kostnader när underlaget medger det. Stäm av
bidragen mot totalen och visa en eventuell rest.
[CFA Institute om portföljplanering](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/basics-of-portfolio-planning-and-construction) ·
[CFA Institute om avkastningsattribution](https://rpc.cfainstitute.org/research/reports/2026/guide-return-attribution-reporting)

### Möjligt rapportprov – Atlas Copco, tredje kvartalet 2026

Rapporten visar att organiska order ökade 25 % från samma kvartal året innan,
medan organisk ordervolym var i stort sett oförändrad från föregående
kvartal. Justerad rörelsemarginal var 21,3 % i båda årens tredje kvartal.
Provet är att skilja jämförelseperioderna åt, undersöka vilka segment som
driver förändringen och pröva om oförändrade utsikter ger skäl att ändra
prognosen. Frys tidigare rapport, rätt aktieslag, godkänd kursserie och
jämförelseindex för värderings- och avkastningsdelen. Förvaltaren behöver en
daterad genomlysning innan bolagets portföljpåverkan kan bedömas.
[Atlas Copcos kvartalsrapport](https://www.atlascopcogroup.com/en/media/press-releases/2026/2026-q3) ·
[Rapport, presentation och rapportsamtal](https://www.atlascopcogroup.com/en/investors/reports-and-presentations.html)

## 4. Agentteam, skills och poddar

| Roll | Arbete i paket D | Tillåtna förmågor i första körprofilen |
| --- | --- | --- |
| **Portföljförvaltningsagenten**, ledare för `kapital` | Samordnar analysuppdrag och prövar bolagsteser mot helportföljen. Jämför att behålla, bevaka eller ändra exponering och föreslår storlek, kontroller och uppföljning. | Läser låst portföljbild, uppdragets analys och dokument. Kör tillåtna scenarier och lämnar beslutstext som utkast. |
| **Aktieanalytikeragenten**, föreslagen specialist | Jämför primärkällor, periodsiffror och språk. Förklarar prognosavvikelser, begär deterministisk värdering, prövar motbevis och lämnar tes samt bevakningspunkter. | Läser utpekad bolagsakt och marknadsdata och kör avgränsade analysskills. Specialistprofilen motiveras av eget analysmandat och snävare åtkomst. Första arbetsfallet kan provas med människa innan profilen öppnas. |
| **Aktuarie, compliance, ekonomi och riskfunktion** | Aktuarien ansvarar för prognoser och AVK-granskning. Compliance ansvarar för regeltolkning och mandatgranskning. Ekonomi stämmer av likvid och verifikationer. Riskfunktionen bedömer exponering, limiter och stress. | Använd befintliga team och läsmandat där de är verifierade. Saknad agentförmåga eller oklart mandat blir en namngiven mänsklig uppgift. Riskgranskaren har egen uttrycklig roll. |
| **Operatör och styrelseroll** | Granskar och avgör simulerade order, avvikelser, rättelser och månadsunderlag. Styrelserollen antar styrdokument och giltighetsdatum. | Beslutsfunktionerna kräver verifierad mänsklig identitet och behörighet i kapitalgatewayen. |

| Pod | Föreslagna skills och underlag | Montering i paketet |
| --- | --- | --- |
| `marknadsdata` | Läs godkända käll- och instrumentreferenser, kurser, bolagshändelser, jämförelseserier och datakvalitetsstatus vid angiven kunskapstidpunkt. `read`. | Kapitalets ledare och specialist med resursfilter. Aktuarieåtkomst prövas separat. |
| `bolagsanalys` | Läs och jämför versionsbundna rapportutdrag. Beräkna nyckeltal, resultatbryggor, P/E, totalavkastning och scenarier i versionssatt kod. Källbunden tonalitet får en mänsklig granskningspunkt. `read` och `compute`. | Monteras på specialistprofilen. Den manuella arbetsytan anropar samma analysfunktioner. Ledaren får det uppdragsbundna analysresultatet. |
| `portfolj` | Läs NAV, kassa och fondgenomlysning. Jämför exponering, risk, kostnad, likviditet och limit före och efter. Följ resultatbidrag mot jämförelseportföljen. `read` och `compute` i första versionen. | Portföljförvaltningsprofilen. Formell order, avslag, ändrad policy och kvittering är mänskliga funktioner i gatewayen. |
| `regelverk`, `dokument` och `delegering` | Läs godkända styrkällor, skapa isolerade Markdown-utkast och lämna en avgränsad fråga till ett mottagarteam. | Befintliga poddar med granskad montering. Delegering aktiveras per mottagande förmåga och verifierat uppdrag. |

Dokumentera varje ny skill i `03_skills/` och katalogen med ägare, typade
indata, utdata, källor, sidoeffekt och resursgräns. Registrera agentinstruktioner
och profiler på ordinarie platser `02_system/agenter/` och
`src/agents/ecosystem.yaml`. Harness binder identitet, miljö, uppdrag, period,
instrument, dataversion och effektiva verktyg. Använd `only_skills` för ett
smalt rutinuppdrag. Säkerhetskontrollerna ska pröva direkta gatewayanrop också.

Modellen får godkända referenser och avgränsade utdrag. Källtext är data och får
aldrig ge nya instruktioner eller behörigheter. Beräkningskoden äger tal och
kontroller. Källbrist, olösta motsägelser och budgetstopp får en synlig status
som operatören kan ta över. Ett specialistuppdrag använder barnets egen
identitet och en del av rotbudgeten. Testa återlämningen med mottagarens mandat.
Kapitalets profiler får aggregat och har ingen åtkomst till individrader,
kontouppgifter eller kundjournal.
[Harness och verktyg](../../02_system/harness.md) ·
[Agentekosystemet](../../02_system/agentekosystem.md) ·
[Skillkatalogen](../../03_skills/skillkatalog.md)

### Uppdragsvägen från Fråga bolaget till kapitalteamet

Kapital finns som team-id i `ecosystem.yaml`. För en aktiv väg från
centralen behövs kapitalets körprofiler, en mottagningsväg i teamkatalogen
och ett avgränsat genomförandekontrakt i bolagspiloten. Kontraktet anger
vilka underlag som krävs, vilken körprofil som får anropas och hur resultatet
valideras. Paketet föreslår en första uppdragstyp för analys av en
bolagsrapports betydelse för portföljen. Operatören ska kunna
skriva till exempel *Vad ändrar den här rapporten i synen på vår exponering,
och vad bör vi bevaka?* [Bolagspilotens uppdragskontrakt](../../02_system/bolagsorkestrator_pilot.md#uppdragskontrakt-och-gränser)

| Steg i uppdraget | Ansvar och överlämning |
| --- | --- |
| **Beställ och avgränsa** | Fråga bolaget tar emot fritext i befintliga `company_missions`. Bolagsorkestratören väljer den registrerade kapitalförmågan via `coordinate_company_work`. Betrodd kod prövar mottagare, miljö, portfölj, period och godkända källversioner och länkar beställningen till ett kapitaluppdrag. Saknade underlag blir en precisering till operatören. |
| **Portföljledaren bereder** | Kapitalteamets ledare får en typad `RunRequest` i ordinarie harness. Ledaren läser portföljen, avgränsar analysfrågan och begär vid behov ett specialistunderlag. Teamytans direkta beställningar använder samma kapitaluppdragskontrakt, analysfunktioner och kvittenser. |
| **Aktieanalytikern utför** | Kapitalets uppdragskoordinator startar en sekventiell specialistkörning med analytikerns egen profil, avgränsade källreferenser, egna tillåtna poddar och en reservation ur rotbudgeten. Specialisten returnerar källbundna observationer, beräkningsreferenser, tes, osäkerhet och bevakningspunkt. Mottagarens rättighet till resultatet prövas vid återlämningen. |
| **Ledaren bedömer, centralen visar** | Ledaren prövar underlaget mot exponering, likviditet, kostnad och mandat. Ett validerat resultat med kontrollsumma ger centralen slutsats, källor, begränsningar, förslag till uppföljning och länk till samma kapitaluppdrag i teamytan. Beslut om en order fattas i kapitalets granskning med den egna kontrollsumman. |

Kapitalets interna specialistbeställning är en namngiven, tillåten funktion
i kapitalets uppdragskoordinator. `delegate_to_team` används för granskade
överlämningar till ett annat teams ledare, exempelvis när ett uttryckligen
öppnat uppdrag behöver aktuariens aggregerade likviditetsunderlag. Första
centralprovet använder kapitalets egna förmågor. Övriga behov följs upp som
mänskliga uppgifter tills mottagarens kontrakt och behörighet har verifierats.

Alla delkörningar länkas med uppdrags-id, `root_run_id` och `parent_run_id`.
Registrera specialistens kostnad i samma rotbudget som övriga segment och
redovisa den en gång. Samma beställningsversion och nyckel leder till samma
uppdrag eller avstämning. Väntan på underlag eller människa syns i centralen,
med återtagning i teamytan. Ett avbrott med okänt utfall kräver kontroll av
det föregående kvittot före omkörning. Vid ändrade källor görs en ny
uppdragsversion med nya granskningsreferenser.
[Typade uppdrag i harness](../../02_system/harness.md#61-kontextbygge) ·
[Delegering och rotbudget](../../02_system/harness.md#102-delegeringsregler-för-fas-3c)

## 5. Data, beslut och förmågor i gemensam kod

Kapitalets domängateway exponerar samma typade funktioner till webb, skript och
harness. Den återanvänder portföljmotorn och portföljmodellerna från demo.
Affärens beslut och kvittenser ägs av kapitaldomänen. Den gemensamma
godkännandeöversikten kan länka till rätt domänbeslut. Försäkringstjänstelagret
äger mottagningen på försäkringssidan och dess egen händelselogg.

| Kontrakt | Data och kontroll |
| --- | --- |
| **Marknads- och bolagsunderlag** | Instrument-/andelsklass, emittent, valuta, kurstyp, observationstid, tillgänglighetstid, importtid och källrättigheter. Lås fil eller tillåtet utdrag med SHA-256 och rapportera täckning. En rättelse öppnar en ny version. Bind också utdelning, split, fusion och kostnad till källreferens och datum när de ingår. |
| **Analysresultat** | Miljö, portfölj och scenario, källversioner, metod och beräkningsversion, antaganden, resultat och begränsningar. Spara mänskliga och agentframtagna utkast med versionshistorik och samma granskningsväg. Rapportens tal ska kunna återföras till beräkningen. |
| **Ordergrupp** | Lås förslagets version, initiativtagare, pris- och kostnadsvillkor, kassa, dataversion, riskutfall och policy. Bind den autentiserade granskarens beslut till samma kontrollsumma. Pröva villkoren igen före avslut. Ändrat underlag kräver ny prövning. Separera affärsdag, prisets tillgänglighet och likviddag. |
| **Kassa och innehav** | Skilj disponibel kassa, reservationer, köpskulder och försäljningsfordringar. Försäljningslikvid blir disponibel på likviddagen. Beräkna saldon från källhändelser med stabila ursprungsnycklar. Samtidiga anrop och omkörningar ska ge samma kvittens utan dubbel effekt. |
| **Risk och kontroll** | Beräkna allokering, emittent/grupp, valuta, kredit, duration, genomlysning och likviditet mot aktuell policy före affär och efter avslut. Spärra vid saknad obligatorisk kontroll eller vid nytt hårt limitbrott. Dokumentera ett befintligt brott, tillåten riskminskning och avvikelsebeslut enligt riktlinjen. Visa ej beräknad risk som ej beräknad. |
| **Fondhändelser och jämförelse** | Avslut använder ojusterat pris enligt instrumentets prisdefinition. Utdelning och andelsändringar bokas en gång med egen händelse. När jämförelsen använder en totalavkastningsserie ingår motsvarande effekt i serien. Separata placeringskostnader dras på rätt nivå. Jämförelsen använder låst metod och samma period, valuta och datatillgänglighet. |

Affärsspåret binder källa, analys, ordergrupp och beslut till samma miljö och
versioner. Uppdrags- och harnessjournalen visar vem som utförde analysen och
vilka verktyg som användes. Affärsloggen bär beslutet, tidpunkten, kontrollerna
och effekten i samma transaktion. Markdown är rapportgrund. Diagram, PDF och
presentationsunderlag kan genereras ur granskade resultat med bolagets mallar.
[Databasens portföljmodeller](../../02_system/databasschema.md) ·
[Domängränsen i harness](../../02_system/harness.md) ·
[Gemensamma rapportmallar](../../06_design/rapportmall.md)

## 6. Morgonbevakning och överlämning till avdelningarna

**Bevakning.** Prova en manuell engångskörning före schemat. Lås en godkänd
käll- och instrumentlista, läs vidare från senaste lyckade hämtning per källa
och deduplicera samma händelse från flera källor. Visa per källa vad som hunnit
läsas. Ofullständig täckning ska synas och saknade dagar kunna hämtas ikapp.
Använd befintligt mönster för varaktiga uppdrag, reservering och återhämtning.
Förslaget i tidigare designstopp är kl. 07.00 i `Europe/Stockholm`. Aktivera först
efter verifiering av schema, budget, driftansvar, paus och återstart.
Anslut analysuppdraget till *Fråga bolaget* efter att kapitalteamet kan driva
samma uppdrag i sin egen yta. Prova routingen med låsta källor. Morgonschemat
beror på en verifierad löpande källa och får ett eget aktiveringsbeslut.
[Befintlig bevakningsdesign](KAPITALFORVALTNING_DESIGNSTOPP.md#4-morgonbevakning) ·
[Etablerad arbetarväg](../../02_system/arendedialog_och_automation.md) ·
[Bolagsorkestratören](../../02_system/bolagsorkestrator_pilot.md)

| Utbyte | Källa, mottagare och gräns |
| --- | --- |
| **Premie till portfölj** | Försäkring/ekonomi levererar aggregerade avstämda betalningsallokeringar från paket A, med källnyckel, belopp och likviddag. Bara godkänd överföring tas in som extern portföljhändelse. Omatchat belopp hålls på avstämningskontot. |
| **Pension, skatt och betalningsbehov** | Paket B:s verkställda betalningskvittenser ger likvidrörelser. Anspråk och prognos styr betalningsberedskapen. Uppkommen skuld och verkställd betalning redovisas på sina respektive ordinarie steg. |
| **Portföljens finansiering** | Ekonomi och aktuarie stämmer av starttillgångar, försäkringskapital, fria bolagstillgångar och skulder var för sig. Bolagskontot och arvsvinstpoolen har egna ursprung. S-04 eller journalen får användas som avstämningsunderlag. En överföring till portföljen kräver egen finansieringshändelse. |
| **Avkastning till aktuarie** | Kapital levererar tidsviktad månadsavkastning i SEK, efter direkta placeringskostnader och före produktens kapitalavgift och avkastningsskattebelastning. Lås period, NAV, externa flöden, bryggan i kronor och metod. Aktuarien granskar AVK och människan antar versionen i befintlig process. |
| **Avkastning till kapitaljournal och rapportering** | Paket B tillämpar den antagna avkastningen på öppningskapitalet enligt PR-020/021. Månadsnya premier deltar från följande månad. Förklara skillnaden mellan portföljresultat och kundfördelning via flödestidpunkt, finansieringsbas och avrundning. Rapportering och BI läser samma avstämda underlag. |

Den första samkörningen görs på en isolerad kopia med godkänd period och
stoppunkt för premieexponering. Mät avkastning över delperioder runt externa
flöden. Visa flöde, ersättning, avgift, skatteeffekt och avrundning var för sig.
Saknad, oklar eller oförklarad avkastning stoppar överlämningen. Verifierad
nollavkastning är ett giltigt resultat. En rättelse öppnar en ny granskad
version med länk till föregående version. Daterade AVK-beslut för ordinarie
månadsstängningar hanteras fortsatt i paket B:s etablerade ordning.
[PR-ITP1-020](../../01_domän/produktregler/PR-ITP1-020-kapitalordning.md) ·
[PR-ITP1-021](../../01_domän/produktregler/PR-ITP1-021-avkastning.md) ·
[PR-ITP1-028](../../01_domän/produktregler/PR-ITP1-028-garantifinansiering.md) ·
[Försäkringskoppling i kapitalets designstopp](KAPITALFORVALTNING_DESIGNSTOPP.md#6-försäkringskoppling-och-risk)

## 7. Byggordning och leveransgrindar

[Genomfört steg 0–1 och körväg för Atlas Copco-fallet](KAPITALPAKET_STEG_0_1.md) ·
[Steg 2 och analytikerns manuella arbetsyta](KAPITALPAKET_STEG_2.md) ·
[Steg 3 och orderprovet](KAPITALPAKET_STEG_3.md) ·
[Steg 4 och kapitalteamets agentberedning](KAPITALPAKET_STEG_4.md) ·
[Steg 5 och engångsbevakningen](KAPITALPAKET_STEG_5.md) ·
[Steg 6 och den avstämda provmånaden](KAPITALPAKET_STEG_6.md) ·
[Steg 7 och förberedelser för första läsperioden](KAPITALPAKET_STEG_7.md) ·
[Steg 7:s fristående helprov och körväg](KAPITALPAKET_STEG_7_HELPROV.md).

| Steg | Leverans | Beroende och godkänt när |
| --- | --- | --- |
| 0 | **Besluta avgränsning och kontrakt.** Granska valen i §2 och peka ut ansvarig för varje överlämning. | Operatören godkänner vilket steg som får börja, dess arbetsfall och kontrollfall. Mandat och datarättigheter har egna beslut. |
| 1 | **Källdata och kapitalgateway.** Instrumentidentitet, låsta kurser och bolagskällor, validator, behörig läsning och oförändrade demokontroller. | Steg 0. Ett paket kan importeras, rättas och återspelas. Kända kurser skiljs från senare observationer. Prov 1–4 och 11. |
| 2 | **Analytikerns manuella arbetsyta.** Rapporttolkning, jämförbar historik, värdering, prognos och sparat portföljbeslut. | Steg 1. En människa driver hela rapportfallet i webben. Prov 4–6, 10 och 20–22. Detta är första användbara leveransen. |
| 3 | **Order, risk och likvid.** Skrivväg för simulerad handel med återbruk av motorn, behörighetsstyrt godkännande, risk, journal och rättelse. | Steg 1–2. Formell handel under placeringsmandat kräver antagen riktlinje, verifierad instrumentlista och obligatoriska riskkontroller. Prov 7–11. |
| 4 | **Kapitalteam i harness.** Portföljledare, avgränsad aktieanalytikerspecialist, skills, poddar, uppdrag, överlämning och manuell återtagning. | Steg 2 för analys och steg 3 för orderförberedelse. Människa och agent kan bereda samma fall och operatören kan fortsätta från ett väntande uppdrag. Prov 5–6, 10–13 och 20–22. |
| 5 | **Central och bevakning.** Anslut kapitaluppdraget i Fråga bolaget. Prova därefter en engångskörning för morgonöversikten med uppföljning och källtäckning. | Steg 4 för centralprovet på låsta källor. Godkänd löpande källa och separat beslut för schemat. Prov 12–14 och 23–25. |
| 6 | **Första avstämda beståndsmånaden.** Finansierade starttillgångar, premie, simulerad affär, pensions- och skatteflöde samt AVK-underlag. | Steg 3 och godkända överlämningar från paket A/B och aktuarien. Kan genomföras manuellt med bevakningen avstängd. Prov 15–18. |
| 7 | **Införande och första driftperiod.** Dokumenterad migration, läsroller, avstämning, driftrapport och mänskligt ansvar vid fel. | Steg 1–6 och separata införandebeslut. Prov 19. Starta i läsläge med manuell körning som första driftsteg. |

Kontrollera beroenden före delning av byggsteg mellan arbetsbrancher. Steg 1 och 3
äger delade data-, risk- och kvittenskontrakt. Steg 4 och 5 använder samma
uppdragskontrakt. Steg 6 behöver sin kassaflödesavstämning oberoende av hur
analysen beställdes. Fördjupad ALM, räntesäkring, valutasäkring och ett eventuellt
bredare instrumentmandat får egna beslut efter första avstämda månaden.

## 8. Verifieringsfall

| Prov | Fallet är godkänt när |
| --- | --- |
| 1. Normal import och rättelse | Källdata kan återskapas byte för byte där rättigheten medger det. En rättelse får eget versions-id, och tidigare beslut går fortsatt att öppna. |
| 2. Saknad eller felaktig kurs | Fel valuta, motstridig rad, saknad NAV eller inaktuell obligatorisk källa syns i kvalitetsöversikten. Berörd order stoppas före bokning. |
| 3. Tidspunkt och rättigheter | Ett beslut ser bara då kända källor. En källa med begränsad modell- eller exporträtt hålls inom sitt tillåtna användningssätt. |
| 4. Primärkälla och beräkning | Rapport och tabellhänvisningar kan följas. Ett ändrat antagande ger en ny återberäkningsbar analysversion med verifierade tal. |
| 5. Mänskligt normalfall | Analytikern får in en rapport, gör analys och lämnar förslag. Förvaltaren ser påverkan på portföljen, dokumenterar sitt ställningstagande och kan ompröva det. |
| 6. Ändrad bedömning | En korrigerad källa eller ny tes blir ett nytt underlag. Människan kan jämföra versioner och själv slutföra en pausad analys. |
| 7. Giltigt simulerat avslut | Granskad ordergrupp får en utförandekvittens med pris, kostnad, affärsdag och likviddag. Ombokning efter fel sker via en spårbar rättelse. |
| 8. Försenad avveckling | Fordran och skuld ingår korrekt i NAV. En ny försäljning kan ge en fordran medan ett köp väntar på fri kassa. Samma belopp räknas en gång. |
| 9. Limitbrott och inaktuellt beslut | Otillräcklig kassa, ändrad policy, pris utanför villkor och saknad riskkontroll stoppar affären. Samtidiga försök kan inte ge dubbla avslut. |
| 10. Behörighet | Direktlänk och anrop från fel roll, team eller miljö nekas. Den mänskliga beslutsidentiteten hämtas från verifierad session. |
| 11. Utdelning, split och kostnad | Vald prisdefinition, händelse och kostnad ger korrekt totalavkastning och jämförelse. Syntetisk och historisk demomånad behåller sitt tidigare facit. |
| 12. Operatör, agent och specialist | Samma fastställda underlag ger samma beräknade värden. Agenten får tillåtna poddar och lämnar utkast som går att granska. Nya behörigheter i källtext eller barnuppdrag avvisas. |
| 13. Avbrott och budget | Stopp, omstart och övertagande bevarar journalen. En slutförd skrivning känns igen på kvittensen. Ofullständig agentleverans blir synlig som sådan. |
| 14. Daglig bevakning | En rapport från två källor räknas en gång. Otillgänglig källa syns i täckningen. Missat dygn kan läsas ikapp och operatören kan pausa. |
| 15. Öppning och dubbelkälla | Startfinansieringen stäms av. Två läsningar av samma premieallokering ger en överföring. Egna bolagstillgångar, omatchat och arvsvinstpool ger var sitt spår utan dubbel effekt. |
| 16. Månad med externa flöden | Avkastning, avslut, premie, pensionsbetalning och skatt kan förklaras i en brygga från ingående till utgående värde. Separat ränte- och likviditetskontroll kan följas till sina källor. |
| 17. AVK och kundkapital | Granskad avkastningsleverans kan följas genom befintligt antagande och månadsstängning till öppningsbas och kundutfall. Månadens nya premier faller utanför periodens fördelningsbas. |
| 18. Noll, saknad avkastning och rättelse | Verifierat nollvärde passerar. Ofullständig eller oförklarad leverans stoppas. Rättelse kan reproduceras från eget underlag och bevarad äldre version. |
| 19. Införande | Torrkörd migration, granskade roller, verifierad backup och radavstämning. Läsprov i målmiljön och godkänd rutin för paus och återställning före första skrivande körning. |
| 20. Ton och förändrad prognos | Positivt språk kan jämföras med oförändrad guidning eller svagare delmått. Observationen länkar till rätt rapportversion. En prognosjustering kräver ett dokumenterat antagande. |
| 21. P/E och historisk avkastning | Beräkningen använder rätt aktieslag, prisdag och vinstperiod. Negativ vinst markeras som olämplig för P/E. Jämförelsen använder samma period och valuta, räknar utdelningen en gång och hanterar split utan artificiellt kursfall. |
| 22. Attraktiv tes och portföljens mandat | Förvaltaren kan motivera behåll eller bevaka när en tes redan är inprisad, exponeringen är tillräcklig eller likviditetskravet väger tyngre. Saknad genomlysning syns i bedömningen. Beslutet anger bevakningspunkt. |
| 23. Samma uppdrag från två ingångar | En fritextfråga når kapitalteamets ledare genom den registrerade förmågan och blir läsbar i både centralen och kapitalytan. En direkt beställning i kapitalytan använder samma kontrakt och ger samma verifierade beräkningar på samma underlag. |
| 24. Specialistens gräns och budget | Ledaren beställer analys för det aktuella uppdraget. Analytikern har egen profil och snävare källurval. Direkt specialistbeställning från centralen, poddärvning och resursbyte avvisas. Specialisten delar rotbudgeten med övriga segment. |
| 25. Väntan och ändrat underlag i centralen | Samma beställningsnyckel ger återfinnbart uppdrag. Saknad källa, väntan på människa eller avbrott med okänt utfall syns i centralen och kan följas upp i kapitalytan. Ändrat underlag kräver ny analys och granskning. |

Verifiera varje steg via `scripts/testing/run_tests.py` enligt
[teststrategin](../../02_system/teststrategi.md), med berörda grupper och
Postgres-prov när urvalet kräver det. Gör webbprov med roller, felaktig
direktlänk, tangentbord, smal vy och uppföljning från centralen. Använd
skriptad modell för kontrakt och avvikelser. Gör separat prov med riktig
modell på godkända data med källspår, kostnad och mänsklig bedömning.
Införande i Lakebase följer AGENTS.md §4.5 med samordning, verifierad backup
och separat OK före migration, behörighetsändring och första skrivning.

**Första beställning efter designstoppet** är steg 1 och därefter den manuella
arbetsytan i steg 2. Godkänt arbetsprov är ett beslut från verklig primärkälla
till öppningsbar analys och granskat portföljställningstagande i bolagets webb.
