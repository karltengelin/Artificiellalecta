# Beslutslogg – ITP1 Administrationsplattform

> Löpande logg över beslut som fattas i projektet. Varje beslut har en motivering så att framtida Claude (och framtida du) förstår *varför* något bestämdes, inte bara *vad*.
>
> **Format:** Nya beslut läggs överst. Ändra inte gamla poster – om ett beslut ändras, lägg in ett nytt och referera till det gamla.

---

## Beslut

### B-066 | 2026-12-19 | D3: egen podd `team_results` för kontrollerad läsning av andra teams resultat

**Beslut:** Operatören godkände [beslutsförslaget](02_system/oppna_uppdrag_d3_beslutsforslag.md) i chatten
2026-12-19 med följande preciseringar. D1 och D2 godkändes samtidigt för merge till main.

1. **Podd.** Egen podd `team_results` med skillen `read_team_result`. Ägare `operator_central`, monterbar bara på
   `aktuarie` och `compliance`. Skrivskyddad (`read`) och utan personuppgifter.
2. **Läsrätt.** Bara uttryckliga direkta beroenden (`depends_on`) ger läsrätt. Indirekta beroenden påverkar bara aktualiteten.
3. **Gränser.** 1 500 tecken per referens, högst fyra referenser och högst tre beroendeled. Gränserna definieras på ett ställe
   och ändras bara genom granskad ändring. För stora utdrag nekas, de kortas aldrig tyst.
4. **Kapitalförvaltningen** ansluts först genom ett separat beslut.
5. **Fakta, underlag och analys hålls isär.** Verifierade fakta (läsningar och sparade beräkningar), källunderlag
   (läst källtext), agentens analys, begränsningar och frågor märks olika. Ett agentsvar blir aldrig ett verifierat faktum enbart
   genom överföring till ett annat team.
6. **Talkontrollen** (D2) godtar inte tal från metadata, versionsnummer, tekniska identifierare eller okontrollerad text i
   `read_team_result` som stöd för verksamhetspåståenden. Prov både positiva och negativa.
7. **Inaktuella eller ersatta resultat** kräver omprövning och verifiering före fortsatt användning. Ingen undantagsväg för
   godkännande av inaktuella resultat införs.
8. **Teamresultat är underlag.** De ändrar aldrig mottagarens instruktioner, verktyg, mandat, åtkomst eller tillåtna referenser.
9. **Kontroll vid varje läsning** av betrodd kod: behörighet, operatör, uppdrag, miljö, dataset, version, kontrollsumma och aktualitet.

**Ramar för bygget.** D3 får byggas och verifieras på egen gren. Ingen aktivering av öppna bolagsuppdrag före E, inga nya övriga mandat,
inga betalda modellprov och inga ingrepp i Lakebase. Guardrailkontrollerna körs eftersom körpolicyn ändras.

**Motivering.** Teamen behöver kunna bygga på varandras verifierade resultat utan att hela samtal skickas vidare och utan att
ett svar får mer auktoritet än det har. En egen podd ger en tydlig revisionsyta och kan tas bort utan följdeffekter.

---

### B-065 | 2026-12-12 | Driftstart med genomgång vecka 8 2027, kontrollerbara kriterier och tre miljöer

**Beslut:** Operatören godkände [beslutsförslaget](02_system/driftstart_beslutsforslag.md) i chatten
2026-12-12. Valen D1–D3, D6–D8, D10 och D11 gavs i besked ("vi siktar på vecka 8 istället och försöker
verkligen hinna med allt"), och D4, D5, D9, D12 och D13 godkändes enligt rekommendationen: "Ja, logga B-065".

1. **Delmål (D1).** Bolaget går från uppbyggnad till drift. Driftstarten bedöms vid en genomgång av
   verksamheten vecka 8 (2027-02-22–26) i de ordinarie arbetsytorna mot Lakebase. Datumet är ett mål och
   inte en gräns: vid en kontrollpunkt 2027-02-08 beslutar Karl om det håller, och hellre flyttas datumet
   än att omfånget krymps eller en tillfällig lösning byggs.
2. **Omfång och kriterier (D2).** Hela visionen ingår, även kundportal, kundchattbot, utskick,
   standardflödets etapp 2 och ALM med solvens. Kriterierna K1–K22 i förslagets §4 gäller, och alla
   utom K16 (kapitalförvaltningens koppling, som Codex driver) måste vara uppfyllda. Utanför ligger bara
   verkliga externa integrationer och omstruktureringen av repot.
3. **Miljöer (D3).** Drift är Lakebase, förhandsmiljön är `svc_test` med en återställbar kopia av Lakebase,
   och lokal testmiljö är SQLite för automatiska tester och utvecklingsprov. Någon demomiljö finns inte.
   **En förmåga räknas som klar först när den fungerar mot Postgres.** Utvecklaragentens ändringar provas
   av Karl i förhandsmiljön innan de förs in.
4. **Orkestratorn (D4).** `company_missions` flyttas till Lakebase med egen databasroll och samma golv som
   övriga team (AP1).
5. **Register (D5).** AI-registret, behandlingsregistret och IKT-registret förs som Markdown i repot med
   läsvy i compliance-ytan, inte som databastabeller i första versionen.
6. **Styrdokument (D6).** Karl antar som styrelse och VD fyra minimala styrdokument före genomgången:
   styrdokumentshierarkin, AI-policy, policy för informationssäkerhet och kontinuitet och dataskyddspolicy.
7. **Utvecklaragenten (D7).** Kör med Karls Claude-licens via CLI i förhandsmiljön (B-060), med kostnadstak
   per ärende, efter en kort verifierande körning med Karls OK.
8. **Körning utan inloggning (D8).** Ärendearbetaren och standardflödet körs även när Karl inte är
   inloggad. Karl ställer in Windows-uppgiften.
9. **Kodfrys (D9)** 2027-02-15. Därefter bara rättelser.
10. **Kostnadstak (D10).** 50 USD totalt för modellkörningar i bygge och prov fram till genomgången, följt
    i finops-paketet och redovisat vid kontrollpunkten.
11. **Kapitalförvaltningen (D11).** K16 tas upp med Codex. Claude ändrar inte projekt 5. ALM-analysens
    tillgångssida hämtas ur kapitaljournalen tills projekt 5 är kopplat.
12. **Efter genomgången (D12).** Nya behov och regeländringar förs som ändringsärenden i projekt 11.
    Struktureringsplanens fas 1–3 påbörjas i mars 2027.
13. **Kundsidan är sluten (D13).** Syntetiska kunder loggar in med en testidentitet i Certa, utan BankID.
    Utskick går bara till kundens inkorg i portalen och till utskicksloggen, aldrig till verklig e-post
    eller post.

**Motivering:** Kärndriften finns i Lakebase. Det som återstår är att binda ihop bolaget med
orkestrering, tillsyn, spårbarhet och kontrollerad förändring och att bygga kundsidan och ALM. Ett
datum och kontrollerbara kriterier ger delprojekten en gemensam mållinje. Avgränsningen följer B-037:
inget byggs för visningens skull, och den lokala databasen är en testmiljö och inte en visningsmiljö.

**Övervägda alternativ:** Genomgång vecka 4 med kundsidan, etapp 2 och full ALM utanför, och vecka 7 med
etapp 2, utskick och en enkel portal som B-kriterier (förslagets tidigare versioner). Att behålla SQLite
som demomiljö.

**Konsekvenser:**
- Fjorton arbetspaket (AP1–AP14) i förslagets §5 styr prioriteringen i ATT_GORA fram till genomgången.
- Alla Lakebase-ingrepp följer som förut AGENTS.md §4.5 med backup och Karls OK per punkt, och B-064:s
  spärrdatum gäller.
- Certas DEMO-genväg och miljöval mellan Lakebase och lokal övningsdata (README, handläggar-UI §3) ses
  över i AP9 mot miljömodellen i punkt 3.
- MASTER_CONTEXT, README, AGENTS.md §4.5 (förhandsmiljön) och delprojektens planer uppdateras när
  respektive paket byggs.

**Besvarar:** struktureringsplanen §6 punkt 4. **Bygger på:** B-024, B-037, B-060, B-063 och B-064.

---

### B-064 | 2026-12-11 | Standardflöden på schema: paket A:s kedja körs av betrodd kod, undantag blir ärenden

**Beslut:** Operatören godkände valen SF1–SF10 i
[beslutsförslaget](projekt/01_ärendehantering/STANDARDFLODEN_BESLUTSFORSLAG.md) enligt rekommendationerna i
chatten 2026-12-11: ”Godkänn alla”. Loggningen och byggstarten godkändes samma dag:
”Logga och bygg”.

1. **Omfattning (SF1).** Etapp 1 omfattar paket A:s kedja och en förberedd månadsstängning: ta emot
   löneunderlagsfiler, godkänna filer inom gränserna, fakturera, bevaka förfall, läsa in bankfiler och
   stänga påminnelser som blivit betalda, samt granska månadsstängningen och lägga granskningssumman i ett ärende.
2. **Filgodkännande (SF2).** En fil godkänns av betrodd kod när den saknar avvikande och saknade rader och
   rader utan premie, bara har nya rapporter, varje lön ligger inom ±20 % av personens förra registrerade månad,
   lönesumman inom ±20 % av arbetsgivarens förra godkända fil, radantalet är lika med de premiebetalande och
   inget annat underlag eller ärende väntar för arbetsgivaren och perioden. Godkännandet binder granskningssumman.
   Den första och därefter var tionde blir stickprov. Allt annat väntar på handläggaren.
3. **Mottagning (SF3).** Filer landar i en inkorg i huvudkatalogen. Motpartssimulatorn levererar dit enligt en
   egen kalender och skriver aldrig i databasen (PA8).
4. **Körväg (SF4).** `scripts/operations/run_standard_flow.py --once` körs i samma Windows-uppgift som
   ärendearbetaren, före den, vardagar 07.05. Ärendearbetaren körs även om varvet stoppat.
5. **Aktör och spår (SF5).** `Actor.system("standard_flow:<steg>")`, ett `run_id` per varv och en motivering
   med beslut och policyhash. Ingen mänsklig granskare uppfinns.
6. **Policy och stopp (SF6).** Versionsbunden `standard_flow_policy.yaml` med steg och gränser, och en
   spärrfil `drift/PAUS` som stoppar varvet utan merge. Ett affärsstopp gäller objektet och blir ett ärende;
   ett tekniskt fel stoppar varvet med slutkod 1. Ett objekt med öppet stoppärende prövas inte igen.
7. **Lakebase (SF7).** Stående OK för stegen i punkt 1 inom policyn. Varvet tar backup innan det skriver och
   ett lås mot samtidiga körningar. Migrationer och manuella körskript kräver som förut backup och Karls OK,
   och görs med varvet pausat.
8. **Ärenden (SF8).** Befintliga ärendetyper och nya skälkoder (`intake_error`, `file_review`,
   `invoice_skipped`, `sample`), och en ny ärendetyp `flow_exception` utan person och arbetsgivare, införd i
   Lakebase efter backup och Karls OK.
9. **Utbetalningen (SF9).** Bankfil och kvitton för utbetalning blir etapp 2 med eget designstopp efter den
   första skarpa utbetalningen. Godkännandet av bankfilen förblir mänskligt.
10. **Införande (SF10).** Demo och `svc_test` med paket C:s kalender som facit, en vecka `--dry-run` i Lakebase,
    därefter steg för steg efter Karls OK, tidigast efter period 2026-11:s punkt 4 (2026-12-16).

**Motivering:** Alla steg är deterministisk tjänstelagerkod utan modell, med kontrollsummor och idempotens.
Att en människa startar varje steg ger ingen kontroll som koden inte redan gör, men gör bolaget beroende av
handgrepp. Undantagen blir ärenden, där människa och agent arbetar som förut.

**Övervägda alternativ:** Att bara automatisera fakturering och bevakning, att låta handläggaren godkänna
varje fil, att varvet anropar simulatorn direkt, ett steg i ärendearbetaren eller en egen uppgift, och att
ta med utbetalningskedjan nu (förslagets §5).

**Konsekvenser:**
- Inga agentbefogenheter ändras; registret och B-028:s golv består.
- Månadsstängning, AVK, uttagsplaner, bolagskapital, fördelning från avstämningskontot och externa
  handlingar sker aldrig utan människa.
- Windows-uppgiften ändras av operatören efter bygget.
- Tjänstelagret §9.10–9.13 och §9.16, arendedialog_och_automation, handläggar-UI, skriptkatalogen,
  P1-PREMIE-001 §13, MASTER_CONTEXT, ATT_GORA och AGENTS.md §4.5 uppdateras vid bygget.

**Ändrar:** B-046 punkt 2 och 6 och AGENTS.md §4.5 för stegen i punkt 1. **Preciserar:** B-043 punkt 4
och P1-PREMIE-001 §13. **Bygger på:** B-028, B-046, B-047, B-050 och B-063.

---

### B-063 | 2026-12-08 | Projekt 12 steg 5: handläggaragentens mandat i dialog och sidochatt

**Beslut:** Operatören godkände version 2 av
[beslutsförslaget](projekt/12_arbetsytor_och_granssnitt/HANDLAGGARMANDAT_BESLUTSFORSLAG.md) i chatten
2026-12-08 ("Ja, logga och bygg"), efter att ha valt H1, H3, H6 och H7 i version 1 och bett om en
agent som kan avsluta vissa ärenden utan mänskligt godkännande och läsa listornas rader.

1. **Samtalet (H1, H2).** Handläggarens startsida är ett samtal med handläggaragenten. Den läser regel-
   och processdokument, produktparametrar, premieberäkning och listorna i punkt 3. Personnummer,
   försäkrings- och ärendenummer får skrivas i samtalet (berättigat intresse). Nämner handläggaren en
   person, försäkring eller ett ärende bygger betrodd kod ett lässcope för just det: en person och 24
   månader. Modellen väljer aldrig själv vem den läser.
2. **Vyerna (H3, H4).** Sidochatten i en försäkrads vy läser den personen utan ärende och utan
   skrivverktyg. Ärendedialogen blir ärendevyns sidochatt med ärendets uppgifter och ett väntande
   förslag som etiketter, utan handläggarens anteckningar och tidigare meddelanden. B-033 gäller.
3. **Listorna (H5).** `list_cases`, `list_insured_persons`, `list_invoices` och `get_receivables` går
   från `HUMAN_ONLY` till `AGENT` och monteras bara för försäkringsteamet. Pensioner och utbetalningar
   behåller aggregaten (B-056).
4. **Beslutskort (H6).** Ett väntande förslag i ärendet visas som kort i sidochatten och anropar samma
   operation som godkännandekön med handläggarens session. Agenten får inget godkännandeverktyg.
5. **Lagring (H7).** Samtal och vyernas sidochattar sparas i en gemensam samtalsmodell för teamen;
   ärendets sidochatt som i dag. Tabellerna skapas i Lakebase först efter backup och operatörens OK.
6. **Arbete från samtalet (H8).** På handläggarens begäran startar agenten ärendeuppdrag med betrodd
   kod under ärendepolicyns tak.
7. **Avslut utan godkännande (H9).** Löneunderlagsärenden från arbetsgivarens fil avslutas av betrodd
   kod utan granskning när alla kontroller håller: en dubblett med samma värden stängs utan åtgärd, en
   ny rapport registreras om lönen ligger inom ±20 % av förra registrerade månaden och en rättelse om
   den höjer lönen med högst 10 %. Personen ska vara känd hos samma arbetsgivare, försäkringen
   premiebetalande, produktreglerna giltiga och inget annat öppet ärende finnas för samma månad.
   Automatiska avslut märks `case_automation`, och vart tionde granskas i efterhand. Sänkt lön,
   manuella underlag och allt utanför gränserna går till handläggaren.

**Motivering:** Agenten ska vara en kollega som tar ärenden, inte bara svarar på frågor. Det den
skriver går fortfarande genom ett ärende, och det som avslutas automatiskt avgörs av fasta
kontroller i betrodd kod. Inkommande kanal finns sedan paket A (B-046), som B-043 krävde.

**Övervägda alternativ:** Version 1 med bara regler och aggregat, ingen startdialog, rader även för
pensionerna, bara dubbletter som automatiskt avslut och agentens eget val av person (förslagets §3).

**Konsekvenser:**
- Ersätter B-043 punkt C för fallen i punkt 7; övriga löneunderlag granskas som förut.
- Ärendepolicyn byts bara när inga ärendeuppdrag är aktiva i måldatabasen.
- Läsrätt för `agent_forsakring` på fakturor och betalningar och de två nya tabellerna sätts i
  Lakebase först efter backup och operatörens OK (AGENTS.md §4.5).
- Det som aldrig sker utan människa står i förslagets §4.

**Preciserar:** B-033, B-036 och B-062 (G9–G12). **Ändrar:** B-043 punkt C. **Bygger på** B-028 och B-046.

---

### B-062 | 2026-12-06 | Projekt 12: roller, skal och dialogyta enligt designstoppet G1–G14

**Beslut:** Operatören godkände i chatten 2026-12-06 valen G1–G14 i
[designstoppet](projekt/12_arbetsytor_och_granssnitt/DESIGNSTOPP.md) ("jag godkänner dom").

1. **Namn och skal (G1–G3).** Gränssnittet heter Certa, med rollens yta som undertitel. Bolagets
   och projektets namn ändras inte genom detta. En sidomeny med högst två nivåer ersätter
   toppmenyerna och centralens länklistor. Menyn byggs från rollens behörigheter och ändras inte
   mellan miljöerna; en funktion som saknas i miljön visas som notis på sidan.
2. **Roller och behörighet (G4–G8).** Sex roller: operatör, handläggare, aktuarie,
   kapitalförvaltare, compliance och utvecklare. Arbetsytor och godkännandeoperationer per roll
   beskrivs i en granskad konfigurationsfil som server, meny och sökning läser. Ett konto per roll
   i `.env`, sessionerna i serverns minne. En annan rolls sida ger en vänlig felsida med knapp till
   startsidan. Alla roller kan byta datakälla.
3. **Dialogytan (G9–G12).** Varje roll har en dialogyta som startsida, med orkestratorn för
   operatören och teamets ledande agent för teamrollerna. Samtalen sparas i befintliga lagringar.
   Beslutskort i samtalet anropar samma operationer som godkännandekön. Vyer beskriver sitt
   innehåll maskinläsbart, och sidochatten skickar beskrivningen som synliga etiketter, aldrig
   skärmbilder.
4. **Förmågorna bakom (G13–G14).** Orkestratorn får processbeskrivningar i dokumentgatewayen,
   läsverktyg för aggregat utan personuppgifter och öppna frågor till teamens agenter genom
   delegering. `create_documentation`, `create_presentation` och en förmåga för flödesbilder byggs
   som gemensamma skills.
5. **Byggordning:** roller och skal, operatörens dialogyta, förmågorna bakom, aktuariens yta,
   handläggarens yta och övriga roller. Varje steg på egen branch med merge efter operatörens OK.

**Motivering:** Valen bygger på inventeringen, intervjun och de godkända skisserna i projekt 12.
De ger en sammanhållen och rollstyrd webb utan ny frontendteknik och utan databasändring i de två
första stegen, och de gör dialogen till bolagets ordinarie ingång.

**Övervägda alternativ:** Redovisade per val i designstoppet, bland annat att behålla
toppmenyn, en kontotabell i databasen, skärmbilder som vykontext och enbart läsverktyg eller
enbart delegering för orkestratorn.

**Konsekvenser:**
- Bygget börjar med steg 1, roller och skal.
- **Handläggarens yta (steg 5) kräver ett separat beslut** om handläggaragentens mandat. I dag
  får den bara läsa det ärende den körs för (B-033).
- Nya läsoperationer och monteringar för orkestratorn (G13) granskas mot B-008, B-026 och
  harnessens regler när de byggs. Orkestratorns budgettak ses över när delegeringen prövas.
- Kapitalförvaltarens yta anpassas efter samordning med Codex, som driver projekt 5.
- Namnbytet av bolaget och sparandet av rapporter i mappar ligger kvar i idélistan.

**Preciserar:** B-061 och B-036. **Bygger på** B-017, B-034 och B-037.

---

### B-061 | 2026-12-06 | Projekt 12 – Arbetsytor och gränssnitt, med dialogytan som operatörens ingång

**Beslut:** Operatören godkände i chatten 2026-12-06 att
[förslaget](projekt/12_arbetsytor_och_granssnitt/BESLUTSFORSLAG.md) loggas (”Ja, logga B-061”).

1. **Projekt 12 inrättas** med mappen `projekt/12_arbetsytor_och_granssnitt/`. Projektet äger
   rollmodellen i webben, skalet med meny, startsidor och sökning, dialogytan som operatörens
   startsida och utformningen av varje arbetsyta.
2. **OC-8 flyttas från projekt 10 till projekt 12**, och med den navigeringen och skalet.
   Projekt 10 behåller bolagsläget, agentekonomin, ledningsunderlaget, styrningen och
   bolagsorkestratörens förmågor (OC-1–OC-7).
3. **Principer för gränssnittet:**
   - Operatörens startsida är en dialogyta mot bolagsorkestratören. *Fråga bolaget* med
     beställningar, uppdrag och körspår ligger bakom samtalet som underlag som går att öppna.
   - Dialogytan är bolagets ordinarie ingång för operatören och ingen demoknapp (B-037).
   - Ber operatören om en rapport, bild eller presentation används bolagets gemensamma förmåga
     i Digital klarhet automatiskt.
   - Det en roll saknar behörighet till visas inte i meny, sökning, länkar eller knappar. Servern
     nekar direktlänkar med en vänlig sida eller skickar användaren till startsidan.
   - Operatören når alla arbetsytor, vyer och dashboards. Övriga roller ser bara sina ytor.
4. **Detaljerna avgörs i projektets designstopp** efter inventering, intervju och skisser:
   vilka roller som finns, hur skalet och dialogytan ser ut och i vilken ordning det byggs.

**Motivering:** Gränssnitten upplevs som röriga, och en översyn av alla ytor och roller går över
alla team. Den passar därför inte inom operatörscentralen. När gränssnittet hålls isär från
förmågorna bakom kan skalet och dialogytan byggas medan källorna fylls på i sin egen takt.
Principerna är operatörens uttalade riktning 2026-12-06.

**Övervägda alternativ:** Bygga ut projekt 10 (projektet får då ansvar för specialistytorna,
vilket går emot dess avgränsning). Hantera det som backlogg under designsystemet i ATT_GORA
(saknar projektplan, ägare och acceptans för något som berör alla användare).

**Konsekvenser:**
- Projekt 12 börjar med en inventering av sidor, roller och orkestratorns källor, följd av
  intervju, skisser och designstopp ([projektplanen](projekt/12_arbetsytor_och_granssnitt/PROJEKTPLAN.md)).
- Inga befogenheter, roller eller tabeller ändras genom beslutet. Rollmodellen byggs först efter
  designstoppet.
- Kapitalförvaltningens ytor anpassas efter samordning med Codex, som driver projekt 5.

**Preciserar:** B-024 (delprojekten), B-036 (plattformen med teamområden består, och i ett
teamområde nås bara teamets egen agent) och B-038 (OC-8). **Bygger på** B-017, B-034 och B-037.

---

### B-060 | 2026-12-06 | Utvecklingsspåret kör modeller via leverantörernas CLI:er, med val mellan licens och API-nycklar

**Beslut:** Operatören bad i chatten 2026-12-06 att beslutet loggas efter att ha läst
[förslaget](projekt/11_utveckling_och_andringshantering/CLAUDECLI_BESLUTSFORSLAG.md) och
preciserat att båda lägena ska köra riktig modell och att bolaget bara har en användare.

1. **CLI:er utanför `src/ai/`.** Utvecklingsspåret i projekt 11 får köra modeller via
   leverantörernas CLI:er (Codex CLI, Claude Code CLI) som adaptrar bakom kodkontraktet
   (`Coder.propose`). Det preciserar B-025 (enda modellväg) och `harness.md` §10. Villkor:
   - Gäller bara ändringsärenden i projekt 11, inte bolagets övriga team.
   - Underlaget är syntetiskt eller bolagets egen källkod, aldrig personuppgifter (B-006).
   - CLI:t föreslår. Betrodd kod tillämpar, testar och verkställer enligt U5 och U6.
   - Läge, leverantör, modell och användning journalförs per körning, aldrig nyckeln.
2. **Två lägen, ingen skriptad väg.** `DEVELOPMENT_CODER` (`claude` eller `codex`) och
   `DEVELOPMENT_CODER_AUTH` (`subscription` för operatörens personliga licens, `api_key`
   för egna nycklar hos Anthropic och OpenAI) saknar standardvärde. Saknas en inställning
   avbryts körningen. Den skriptade kodaren och processdubblarna är bara testdubblar.
3. **Miljön styr betalvägen.** I `subscription` tas alla leverantörsnycklar bort ur CLI:ts
   miljö. I `api_key` används `ANTHROPIC_API_KEY_UTVECKLING` respektive
   `OPENAI_API_KEY_UTVECKLING` (B-025:s namnkonvention), bara i barnprocessens miljö, och
   saknad nyckel avbryter utan att falla tillbaka på licensen.
4. **Licensläget gäller operatörens egen användning.** `subscription` kräver att operatören
   själv startar körningen. Obevakade eller schemalagda körningar och fler användare än
   operatören kräver `api_key`.

**Motivering:** Utvecklingsarbetet är det som minst behöver bolagets egen agentloop och mest
vinner på färdiga CLI-loopar. Operatören är ensam användare och vill kunna köra demos utan
kostnad. Leverantörernas villkor stöder abonnemangsinloggning för köparens egen användning men
inte som väg för andra, och OpenAI rekommenderar API-nyckel för obevakad automation.
Villkoren ändras och bör läsas igen vid ändrade förutsättningar.

**Övervägda alternativ:** Bara API-nycklar (kostar vid varje demo). En skriptad kodare som
standard (ger inget bevis på riktig modellkörning). Claude Agent SDK som gemensam motor för
alla team (bryter B-025 och passar sämre för bolagsteamen, `harness.md` §10).

**Konsekvenser:**
- Bygget enligt förslagets §6 följer: verifiera Claude-CLI:ts flaggor och utdata, `ClaudeCli`,
  fabrik för kodare och miljö, koppling till demoskriptet, journalföring och visning på ärendet.
- Kostnad och användning ligger utanför `src/ai/`:s kostnadslogg och förs över från CLI:ts
  uppgift till körjournalen. I licensläget är den en beräkning.
- Nivåtrappan för utvecklaragentens mandat är inte beslutad. Den ligger i
  [idélistan](02_system/idelista.md).
- Ingen databasändring, ny roll eller extern tjänst. Operatören loggar in i CLI:erna själv.

**Preciserar:** B-025 och B-026 (utvecklingsteamet). **Bygger på** B-006 och B-023.

---

### B-059 | 2026-11-30 | A8: kapitalbuffert E_min och kvartalsbokslut per 2026-12-31

**Beslut:** Operatören godkände valen A8-1–A8-10 i
[P6-A8-001](projekt/06_avdelningsfunktioner/A8_BUFFERT_OCH_BOKSLUT_DESIGNSTOPP.md) i chatten
2026-11-30: ”Godkänn alla”. Loggningen och byggstarten godkändes samma dag: ”Logga och bygg”.

1. **Garantin på planen (A8-1, A8-2).** Journalutdraget värderar uttagsdelar med beslutad plan på
   deras återstående plan. Det garanterade beloppet är `max(ceil_öre(ΣG_j), bindande golv)`, där golvet
   gäller återstående rättigheter av de första 60 för livsvarig del. Betalningsskulden visas bredvid och
   är inte FTA.
2. **E_min (A8-3, A8-4).** PR-ITP1-028 tillämpas ordagrant per uttagsdel: stressvärdet på varje garantidels
   historiska grund med dödsrisken × 0,80, 0 % ränta och full svans, minus delens kundkapital, plus
   12 × nästa månads ΣM. E_min räknas på journalens stängda läge efter varje månad, första gången per
   2026-11-30.
3. **Bruten buffert (A8-5).** Ett bolagskonto under E_min ger ärendet `capital_buffer` och en varning.
   Inga operationer stoppas automatiskt i v1.
4. **Lagring och flöden (A8-6, A8-8).** Tabellen `actuarial_checks`, flödet `monthly_actuarial_check` med
   aktuariens granskning och flödet `valuation_close` med grindarna G1 (låsning) och G2
   (avsättningsunderlag utan konton).
5. **Första basen (A8-7).** Per 2026-12-31 med journalen som källa och kontraktets känsligheter, utan
   förändringsanalys. Den låsta basen är IB för 2027-03-31.
6. **Avgränsning (A8-9, A8-10).** Rapportunderlaget till compliance väntar på M6. Agenten läser bara
   aggregat. Migrationen och varje skarp körning kräver backup och operatörens OK.

**Motivering:** B-057 Q6 satte in 520 000 kr utan stressgapet, kohorten född 1961–1962 behöver ett
grundat belopp före januaris stängning, och SIM-V gäller från 2026-12-31. Pensionärerna i utbetalning
värderas inte i dag, vilket både FTA och E_min kräver.

**Övervägda alternativ:** Allt i en leverans. Golvet över hela livslängden i FTA. Spärr av nya planbeslut
vid bruten buffert. En informativ brygga från 2026-10-31 för den första basen. M6 före A8.

**Konsekvenser:**
- Avsteget från PR-028 i B-057 Q6 upphör när den första granskade E_min finns.
- Stängningens belopp är oförändrade; texten ”ej beräknat” om stressgapet ersätts.
- En ny tabell i Lakebase efter backup och OK. Inga nya rättigheter utöver läsning av aggregat för
  `agent_aktuarie`.

**Bygger på** B-042, B-047, B-053 (W7) och B-057 Q6. **Preciserar** A1 §2 och §8 och aktuarieteamets
plan §4.4.

**Tillägg 2026-12-01 (grindarna utan flödesmotor):** Karl godkände tillägget i chatten (”logga tillägget”).

- **Punkt 4 (A8-6, A8-8).** Flödesmotorn som A8-6 och A8-8 hänvisar till avvecklades 2026-11-14 (`40c92ee`,
  bolagsorkestratören). Grindarna byggs därför som domänens egna människooperationer, på samma sätt som
  `lock_valuation`: G1 för E_min är `review_capital_buffer_check`, och basens grindar i steg (c) blir
  operationer i `valuation_close`. Varje grind räknar om underlaget och binder dess kontrollsumma. Flödena
  `monthly_actuarial_check` och `valuation_close` i flödesmotorn byggs inte. I övrigt gäller valen
  A8-1–A8-10 oförändrade.

**Tillägg 2026-12-06 (bolagskontot efter den första E_min):** Karl godkände tillägget i chatten (”Ok:a B-059”).

- **Påfyllning.** Bolagskontot fylldes 2026-12-06 på med 10 000 000 kr simulerat ägarkapital
  (`register_company_capital`, verifikation `25303dba…` i december), efter den granskade E_min per 2026-11-30:
  3 071 077,66 kr mot 520 000 kr, en brist på 2 551 077,66 kr. Insättningen hänvisar till kontrollen
  `03f9da88…`.
- **Avsteget upphör.** B-057 Q6:s provisoriska 520 000 kr är inte längre grunden för bolagskontot. Den nya
  E_min per 2026-11-30 (`94e34306…`, version 2, granskad i G1) ger bolagskontot 10 520 000 kr och brist 0 kr.
- **Framåt.** Bolagskontot prövas mot varje månads granskade E_min. Om kohorten född 1961–1962 kräver en ny
  insättning prövas mot E_min före dess standardstart (A8 §5).

---

### B-058 | 2026-11-30 | Testurval inför integration: berörda grupper i stället för hela sviten

**Beslut:** Operatören godkände i chatten 2026-11-30 i efterhand ändringen av testurvalet som
Codex gjorde 2026-11-29 (`5390a04`, mergad till main): ”Logga det”.

1. **Inför integration.** Efter synk med senaste `main` körs det lokala ändringsurvalet
   (`run_tests.py --changed`) med de berörda gruppernas beroenden, inte hela den lokala sviten.
2. **Hela sviten består** vid ändringar i gemensam infrastruktur (gemensamma modeller, conftest,
   testverktyg, projektberoenden) och när påverkan är okänd.
3. **Registrering av nya testfiler.** Om den enda ändringen i `tests/suites.toml` är att nya
   testfiler läggs till i befintliga grupper, körs de grupperna med beroenden. Verktyget jämför
   med katalogen vid förgreningspunkten. Grupper, beroenden, markörer och ändringsregler ska vara
   oförändrade, och varje tillagd fil ska vara ny i katalogen och ingå i ändringen. Annars, och
   när jämförelsen inte kan göras, körs hela sviten.
4. **Efter synk.** Om synken ändrat kodläget körs även relevanta prov för det som tillkom och
   för delarna som det påverkar. Resultat för samma redan verifierade kodläge återanvänds.
5. **Oförändrat:** B-040 – Postgres-prov efter aktivt val, berörda Postgres-prov före leverans
   och `--all --postgres` före migrering eller seed mot Lakebase och som regelbunden kontroll.

**Motivering:** Flera agenter integrerar ofta små, avgränsade ändringar. En helkörning varje
gång kostar tid utan att tillföra mycket när beroendekartan i `tests/suites.toml` redan pekar
ut berörda grupper. De breda fallen, gemensam infrastruktur och okänd påverkan, behåller
helkörningen.

**Övervägda alternativ:** Att behålla hela sviten vid varje integration. Att välja tester
med automatisk täckningsanalys, vilket teststrategin redan avstått från. Att behandla varje
ändring i testkatalogen som en ändring av infrastrukturen, vilket var den tidigare regeln.

**Konsekvenser:**
- Snabbare integration av avgränsade ändringar.
- Beroendekartan är uttrycklig och inte bevisad. En indirekt import eller ett dynamiskt
  register som saknas i kartan fångas inte längre av helkörningen före merge, utan först vid
  nästa breda kontroll enligt B-040 punkt 3. Kartan behöver därför underhållas när koden växer.
- Redovisningen ska fortfarande ange urval, skäl och resultat och skilja bortvalda eller
  överhoppade prov från godkända.
- Ingen databasändring, ny roll eller extern tjänst.

**Ändrar:** `02_system/teststrategi.md` (arbetsgången punkt 3–4 och ändringsreglerna för
testkatalogen) och AGENTS.md §4.7. **Bygger på** B-040.

---

### B-057 | 2026-11-28 | Paket B steg 9: nytt startläge med pensionärer

**Beslut:** Operatören godkände valen Q1–Q10 för byggsteg 9 i paket B
([P1-PENSION-001 §12.1](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#121-val-för-steg-9-nytt-startläge-med-pensionärer))
enligt förslagen i chatten 2026-11-28: ”Godkänn alla”. Loggningen och byggstarten godkändes
samma dag: ”Logga och bygg”.

1. **Bestånd (Q1–Q2).**
   - Den äldre kohorten (B-035 val K, 31 personer) och 4 pensionärer med pågående uttag, varav en är
     David Dahl, läggs till i Lakebase.
   - Alla nya har fribrev, och ingen betalar premie efter 2026-10-31.
   - De 7 födda 1959–1960 har passerat 66 utan val och får var sitt ärende `payout_review`.
2. **Startvärden (Q3).** De nya försäkringarnas kapital, garantier och planer per 2026-10-31 anges
   direkt (`declared_opening`), utan rekonstruerad historik. De 492 befintliga försäkringarna behåller
   sina värden ur S-04.
3. **Nytt ingående läge (Q4).** Journalens ingående läge ersätts innan någon månad har stängts. Den
   första verifikationen bevaras i backup och körlogg.
4. **Ordning i Lakebase (Q5).** Ordningen är:
   1. backup;
   2. migrationerna för steg 4–7;
   3. nya personer och planer;
   4. nytt ingående läge;
   5. novembers AVK och stängning;
   6. bolagsinsättning och decembers AVK;
   7. decembers stängning och bankfil.

   Varje punkt kräver ett separat OK.
5. **Bolagskapital (Q6).** En provisorisk insättning på 24 × decembers månadsbelopp, avrundat uppåt
   till hela 10 000 kr och märkt byggfas. E_min räknas av aktuarien (A8) före live.
6. **Skatt (Q7).** De första utbetalningarna görs med sidoinkomst 30 % eller ett individuellt beslut.
   Huvudinkomst med tabell byggs som ett eget steg med 2026 och 2027 års tabeller, inklusive kolumnen
   för födda 1960.
7. **Dödsbo, agenter och verifiering (Q8–Q10).**
   - Ingen pensionär i startläget är avliden.
   - Agentrollerna får inga nya rättigheter.
   - Steget provas lokalt och i `svc_test` med fyra kontroller innan något görs i Lakebase.

**Motivering:** Bolaget är i byggfas, och bokföringen behöver stämma först vid live. Pensionsflödet i
steg 4–8 behöver pensionärer i Lakebase för att visa konceptet. Ingen stängning bygger ännu på det
första startläget.

**Avviker från** B-047 punkt 2 (S-04 som enda källa till startläget), B-052 och Y12 (migrationerna
efter novembers stängning) och PR-028 (minst E_min, provisoriskt under byggfas). **Bygger på** B-035
val K och B-050–B-056.

**Tillägg 2026-11-28:** Karl justerade Q1 och Q3 i chatten (”Ja, bygg så”), och tillägget loggades efter
Karls OK (”Logga tillägget”).

- **Q1.** Pensionärerna har inga uttag före startläget. Alla fyra begär start i december 2026, och begäran
  togs emot 2026-11-16. Planerna beslutas efter novembers stängning. Karin Sjöberg delar sin del från
  november, med 40 % till del 2 och uttag under 60 månader.
- **Q3.** Startvärdena kommer från en syntetisk premie per försäkring, märkt `declared_opening` och betald
  2026-10-30. S-04 räknar sedan fram C och G. Deklarerade C och G i verifikationen används inte, så
  startläget kommer fortfarande ur S-04.

**Tillägg 2026-11-29 (decembers AVK):** Karl bestämde satsen för decembers AVK i chatten (”Godkänn och
logga”), och tillägget loggades efter Karls OK.

- **Q5 punkt 6.** AVK-SIM-2026-03 är AVK-SIM-2026-02:s serie oförändrad plus december 2026 med en uttryckligen
  syntetisk avkastning på **+0,20 %**, samma som november (S5). Grunden föreslås och antas genom A4 från
  2026-12-01 med Karl som aktör, av `paket_b_steg9/adopt_avk_december.py --rate 0.002`. Det sker tidigast
  2027-01-01, efter backup och Karls separata OK. AVK-SIM-2026-02 avslutas då 2026-11-30.
- *Motivering:* kapitalförvaltningen levererar ingen verklig avkastning för 2026, och satsen påverkar inte
  decembers månadsbelopp. Samma sats som november ger helår 2026 cirka +2,50 % i den syntetiska banan.

---

### B-056 | 2026-11-25 | Paket B steg 8: handläggarsidan Pensioner och utbetalningar

**Beslut:** Operatören godkände valen Z1–Z14 för byggsteg 8 i paket B
([P1-PENSION-001 §10.1](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#101-val-för-steg-8-handläggarsidan-pensioner-och-utbetalningar))
enligt förslagen i chatten 2026-11-25: ”Godkänn alla”. Loggningen och byggstarten godkändes
samma dag: ”Logga och bygg”.

1. **Sidan (Z1–Z2).** `/pensioner` i försäkringsteamets område, med en översikt och sex flöden: begäran
   och plan, månadsrätt och skuld, skatt och konto, bankuppdrag och kvitton, dödsfall och dödsbo, och
   månadsstängningen. Pensionsakten nås per försäkringsnummer.
2. **Operationer (Z3–Z4).** Fjorton befintliga skrivoperationer, alla `HUMAN_ONLY`. Inga nya skrivningar.
   Tre nya läsningar, alla `HUMAN_ONLY`: `get_pension_status` (utan PII), `list_payout_parts` och
   `get_payout_person`. De ligger i en egen modul.
3. **Aktör och kanal (Z5).** Handläggaren registrerar underlag. Stängningen, bankfilens godkännande och
   insättningen på bolagskontot kräver verifierad operatör. Kanalen sätts i servern, och `customer_portal`
   och `chatbot` nekas.
4. **Personuppgifter (Z6–Z8).**
   - Nya adresser innehåller inga personnummer, och kontonummer visas alltid maskerade.
   - Motparternas filer laddas upp som JSON.
   - Varje beslut är bundet till granskningens kontrollsumma.
5. **Delar som saknas (Z9).** En del vars tabeller saknas visar notisen *Inte införd i vald databas*, utan
   formulär. Varje POST dit svarar 409, och ingenting skrivs eller loggas. Stängningens kod ändras inte
   (B-052).
6. **Stängningen i Lakebase (Z10).** Bokningen kan göras från sidan bara i demo och `svc_test`. I Lakebase
   görs den med körskriptet enligt B-050 S6 tills ett eget beslut i steg 9.
7. **Ärenden och kundportalen (Z11–Z12).**
   - Paket B:s ärenden länkar till sidan och har ingen agentstart.
   - Kundportalens kontrakt skrivs som en tabell per operation.
   - Aktörstypen `customer` byggs i projekt 3.
8. **Webbkontroll och merge (Z13–Z14).**
   - Prov även utan steg 4–7:s tabeller.
   - Kontroll i webbläsaren med paket C:s affärsdag och öresfacit.
   - Ingen kontakt med Lakebase i steg 8.
   - `paket_b_steg7/compare_main.py` ska vara identisk med main före merge.
   - Inga nya agenträttigheter.

**Motivering:** Människan ska kunna utföra varje operation i paket B från ett gränssnitt (B-017). Sidan
måste också fungera i Lakebase innan steg 4–7 är införda, utan att stängningen ändras.

**Preciserar** B-047:s konsekvens om handläggarsidan och PB12. **Bygger på** B-046 steg 7 och B-050–B-055.

---

### B-055 | 2026-11-24 | Paket B steg 7: dödsfall och arvsvinst

**Beslut:** Operatören godkände valen Y1–Y14 för byggsteg 7 i paket B
([P1-PENSION-001 §9.1](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#91-val-för-steg-7-dödsfall-och-arvsvinst))
enligt förslagen i chatten 2026-11-24: ”Godkänn alla”. Loggningen och byggstarten godkändes
samma dag: ”Logga och bygg”.

1. **Datamodell (Y1).** Fyra tabeller där rader bara läggs till: `death_reports`,
   `death_settlements`, `pension_claim_reversals` och `estate_authorities`. Anspråket ändras aldrig
   (W1), och delens slut står som `ended` med orsaken `death`.
2. **Besked (Y2–Y3).**
   - Ett besked registreras som misstänkt eller, med handling, som verifierat.
   - Verifieringen sätter personens status till `deceased`.
   - Ett misstänkt besked stoppar bara bankuppdragen.
   - Efter avräkningen kan beskedet inte ändras; en sen ändring blir ett manuellt ärende.
3. **Rätten och anspråken (Y4–Y5).**
   - Rätten gäller till och med dödsmånaden. En pausad del får ingen dödsmånadsrätt, och dödsfall
     på startdagen ger en hel rätt.
   - Obetalda anspråk efter dödsmånaden återförs med motposter.
   - Utförda betalningar efter dödsmånaden ger ärendet `death_recovery`, utan journalpost,
     kvittning eller negativ arvsvinst.
4. **Avräkning och arvsvinst (Y6–Y9).**
   - Avräkningen görs i PR-020 steg 6–7, i verifikationen `month_close`.
   - Återstående C går till poolen (`pool_in`), och G skrivs ned till 0 med orsaken `death`.
   - Poolen fördelas samma månad (`pool_out`) med vikten C_öppning × q/(1 − q) ur SIM-R, i ören.
   - Den nya orsaken är `death_reversal`, och poolen får aldrig bli negativ.
   - En rättelse av en månad med dödsfall blockeras.
   - Kontrollerna *dödsfall* och *arvsvinstpool* tillkommer.
5. **Dödsboet (Y10).** Dödsboet får anspråk till och med dödsmånaden via steg 6:s bankfil, efter
   att behörighet och konto prövats. Skatten är 30 % som engångsbelopp, och gränserna för
   småbelopp tillämpas inte (projekt 4 bekräftar).
6. **Befogenheter, migration och jämförelse (Y11–Y14).**
   - Fem operationer, alla `HUMAN_ONLY`, och tre ärendetyper utanför ärendepolicyn.
   - `migrate_death_reports.py` körs efter steg 6:s migration, var och en med eget OK.
   - `compare_main.py` har sju lägen.
   - Simulatorn får folkbokföringens avisering som misstänkta besked.

**Motivering:** PR-010 och PR-020 lägger avräkningen i stängningen. Med återföring som egen rad
bevaras anspråkskontraktet, och återkrav förblir ett beslut av en människa (PR-019, PR-031).

**Konsekvenser:**
- Steg 5:s och 6:s kod ändras i `month_close`, `outstanding_unfunded`, `_payable` och `build_file`,
  och fem villkor vidgas.
- Utan steg 7:s tabeller ska stängningen vara identisk med main (B-052).

**Preciserar** B-047 punkt 7 och PB9–PB10. **Bygger på** B-053 och B-054.

---

### B-054 | 2026-11-24 | Paket B steg 6: skatt, konto, bankuppdrag och kvitton

**Beslut:** Operatören godkände valen X1–X13 för byggsteg 6 i paket B
([P1-PENSION-001 §8.3](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#83-val-för-steg-6-skatt-konto-bankuppdrag-och-kvitton))
enligt rekommendationerna i chatten 2026-11-24: ”Godkänn alla”. Loggningen och byggstarten
godkändes samma dag: ”Logga och bygg”.

1. **Datamodell (X1).** Sex tabeller där rader bara läggs till och som pekar på `pension_claims`:
   `tax_statuses`, `payout_accounts`, `payout_files`, `payout_orders`, `payout_order_lines` och
   `payout_receipts`. Betalningsläget härleds ur raderna, och anspråket ändras aldrig (W1).
2. **Betalbart anspråk (X2).** Bara ett helt finansierat anspråk utan öppen eller verkställd rad
   betalas, med hela bruttot i en rad (W8).
3. **Skatt (X3–X5).**
   - Skatten räknas per uppdrag (person och betalningsdag) på summan av personens delar, med
     utbetalningsdagens år, i hela kronor och aldrig över bruttot.
   - Gränserna 100 och 1 000 kr är strikt mindre än och gäller A-skatt, inte SINK. Förväntad
     årssumma är det som verkställts i året plus återstående rätter i året enligt planerna.
   - Skattestatus registreras per person och år i en versionskedja. Saknad status ger ett
     ärende `tax_status` och blockerar personens uppdrag.
   - Huvudinkomst registreras men blockerar tills skattetabellen byggs som eget steg, när Karl
     hämtat Skatteverkets tabeller för 2026 och 2027.
4. **Konto och hinder (X6).** Konto per person i en versionskedja med verifiering. Saknat,
   overifierat, avvisat eller återkommet konto ger ett ärende `payout_hindrance`; skulden står
   kvar, och delens läge rörs inte.
5. **Bankfil och kvitton (X7–X8).**
   - Bankfilen per betalningsdag har en kontrollsumma ur innehållet. En ej godkänd fil ersätts
     vid ändrat underlag; en godkänd fil ändras aldrig.
   - Godkännandet binder filens kontrollsumma och är den externa handlingen.
   - Kvitton läses in idempotent. Ett nytt försök använder samma anspråk när ett konto
     verifierats efter kvittot, och okänt utfall avvaktar ett senare kvitto.
6. **Journalen (X9–X10).**
   - Varje kvittofil blir en egen verifikation `payout_settlement` i första öppna månaden:
     skulden minskar med bruttot (`payout`) och skatteskulden ökar med skatten (`withholding`).
     En återkommen betalning ger exakta motposter (`payout_returned`).
   - Skatteskulden blir aldrig negativ, ingår inte i FTA och går till projekt 6.
   - Stängningen räknar in månadens utbetalningar i skulden och får kontrollen *utbetalningar*,
     bara när steg 6:s tabeller finns.
7. **Simulatorn (X11).** Bara bankens utbetalningssida. Dödsfallsbesked kommer i steg 7 och
   kundbegäran senare.
8. **Befogenheter och migration (X12–X13).**
   - Sex nya operationer, alla `HUMAN_ONLY`. Systemaktören och agenterna nekas godkännandet, och
     agentrollerna får inga rättigheter. Ärendetyperna `payout_hindrance` och `tax_status` ligger
     utanför ärendepolicyn.
   - `migrate_payout_orders.py` förutsätter steg 5:s migration. Ordningen i Lakebase är novembers
     stängning och sedan migrationerna för steg 4, 5 och 6, var och en efter separat OK.

**Motivering:**
- Anspråket från steg 5 är kontraktet. Med försök som egna rader ger ett nytt bankförsök aldrig
  en ny rätt eller en ny kapitaldebitering (PR-ITP1-026).
- Skatt på uppdragets summa följer PR-026:s krav att personens delar räknas tillsammans och
  undviker avrundningsfel mellan delarna.
- Att skatteskulden bokas vid verkställd betalning och motbokas vid retur ger en enda
  skatteredovisning även efter avvisning och nytt försök.
- Huvudinkomst kräver en versionsbunden tabell. Lakebase har inga pensioner, så ingenting
  väntar på den.

**Konsekvenser:**
- Ändringar i steg 5:s kod och villkor: skuldens saldo i `month_close._payouts`, kontot
  `tax_liability` blir icke-negativt och villkoren för verifikationens slag, postens orsak och
  ärendetypen vidgas. Utan steg 6:s tabeller ska stängningen vara identisk med main (B-052).
- Dröjsmålsränta, dödsbo, KU och AGI, skatteinbetalning och prognos till projekt 5 ligger
  utanför steg 6.

**Preciserar** B-047 punkt 6 och PB7, PB8 och PB12. **Bygger på** B-053 (anspråket) och B-052
(jämförelsen mot main).

---

### B-053 | 2026-11-23 | Paket B steg 5: månadsrätt, skuld, bolagskonto och bolagsstöd

**Beslut:** Operatören godkände valen W1–W12 för byggsteg 5 i paket B
([P1-PENSION-001 §5.5](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#55-byggt-i-steg-5-månadsrätt-skuld-och-bolagskonto))
enligt rekommendationerna i chatten 2026-11-22: ”Godkänn alla”. Loggningen godkändes
2026-11-23: ”Logga B-053”.

1. **Anspråket (W1).** `pension_claims` har en oföränderlig rad per uttagsdel och
   rättighetsmånad. Raden har plan, beloppsbeslut, löpnummer, brutto, del ur C, bolagsstöd,
   ej finansierat, slutavräkning och betalningsdag (första bankdagen efter månaden). Steg 6
   bygger betalningsförloppet som egna rader som pekar på anspråket.
2. **Beloppsbeslut (W2).** `payout_amounts` har ett beslutat M per del från en månad, med
   orsak `start`, `restart`, `plan_change` eller `january` och med G, B, faktor, golv och
   grund. Planens M gäller i planens ändringsmånad. Annars räknas M om på föregående
   månadsslut vid verklig start (även efter uppskov), vid återstart och i januari.
3. **Standardstart (W3).** 66-månadens stängning sparar standardplanen med
   `origin = 'standard_start'` och den som stänger som beslutsfattare. Samma transaktion
   räknar om G_j, sätter delen i `in_payout`, beslutar M och skuldför första rätten.
4. **Pensionsförloppet (W4).**
   - Stängningen skriver lägena `in_payout`, `paused` och `ended`.
   - Startade och pausade delar får avkastning, avgift och skatt.
   - Paus och förlängning av startade delar bokas.
   - Registrerat dödsfall blockerar till steg 7.
5. **Debitering och bolagsstöd (W5).** Debiteringen ur C är min(M, C efter kostnader),
   fördelad på spåren i ören. Bolagsstödet K = M − debiteringen förs direkt från
   bolagskontot till betalningsskulden, utan att passera C.
6. **Slutavräkning (W6).** Den tidsbegränsade delens sista rätt är max(M, C), med bolagsstöd
   vid brist. Därefter är C = 0 och delen `ended` (PR-ITP1-027). Fall 32 och 33 hör till
   steg 5, fall 34 till steg 6.
7. **Bolagskonto (W7).**
   - `register_company_capital` bokar ägarens dokumenterade insättning som en egen
     verifikation `company_capital`, med en valfri hänvisning till aktuariens E_min.
   - Skuld och bolagskonto blir aldrig negativa.
   - Den första stängningen med en rätt kräver en registrerad insättning (PB11).
   - E_min räknas i projekt 6 (A8).
8. **Ej finansierat (W8).**
   - Räcker bolagskontot inte stängs månaden ändå. Rätten bevaras, och skulden bokas bara
     för den finansierade delen.
   - Verifikationen märks `economic_block`, och ett ärende `company_capital` öppnas eller
     fylls på och eskaleras till operatören.
   - Steg 6 skapar inga bankuppdrag för det ej finansierade.
   - Efter en ny insättning finansieras de äldsta ej finansierade anspråken först
     (`pension_claim_fundings`).
9. **Premie efter start (W9).** En premie på en del som startar eller har startat hålls
   utanför journalen. Delen får ett ärende `payout_review` (`premium_after_start`) en gång.
   Premien bokas när ny försäkring för sådana premier finns.
10. **Rättelse (W10).** En rättelse av en månad med anspråk tillåts bara när varje anspråks
    brutto och del ur C är oförändrade. Ändrad fördelning på spåren bokas som motposter.
11. **Kontrollposter (W11).**
    - *Standardstart* godkänns när planen sparas.
    - *Rätt enligt plan* ersätts av *månadsrätt*.
    - *Förbrukade rätter* och *skuld och bolagskonto* tillkommer, så stängningen har fjorton
      kontroller.
    - Ledger-utdraget och A6 redovisar startade delar och skuld som förut.
12. **Migration och befogenheter (W12).**
    - `migrate_pension_claims.py` förutsätter steg 4:s migration.
    - Båda nya operationerna är `HUMAN_ONLY`, och agentrollerna får inga rättigheter.
    - Ordningen i Lakebase är novembers stängning, steg 4:s migration och sedan steg 5:s,
      var och en efter separat OK.

**Motivering:**
- Anspråket är kontraktet som steg 6 och 7 bygger på. Med ett oföränderligt anspråk ger ett
  nytt bankförsök aldrig en ny rätt eller en ny debitering (PR-ITP1-026).
- Om månaden stängs vid finansieringsbrist bevaras kundens rätt, och resten av kollektivets
  sparande kan fortsätta. Bristen syns och eskaleras, och ingen betalning rapporteras som
  lyckad (PR-ITP1-028).
- Standardplanen och första rätten bokas i samma stängning. Därmed blockerar 66-månaden
  inte längre, och startmånaden flyttas aldrig tyst (PR-ITP1-025).
- Valen är bevisade:
  - lokalt med fall 1, 5, 6, 14 och 35 i stängningen, fall 32–33 som beräkning, PB11, W9,
    W10 och januariomräkningen;
  - mot isolerad Postgres med migrationen och fall 1 och 14;
  - med hela sviten grön, 1 859 tester.
- Utan steg 5:s tabeller är novembers stängning identisk med main:s kod på samma databas
  (B-052). Det gäller utan steg 4:s tabeller och med dem, och med och utan ägare som fyllt 66.

**Konsekvenser:**
- Tre nya tabeller (`payout_amounts`, `pension_claims`, `pension_claim_fundings`).
- Batchtypen och postorsaken `company_capital`, villkoret `ck_ledger_capital_entries_accounts`
  och ärendetypen `company_capital`, som saknar person och arbetsgivare.
- Kapitalposterna får inget `claim_id`. Posterna på skuld och bolagskonto bär del och månad
  och härleder sitt id ur anspråket.
- Slutavräkningen i stängningen är byggd men inte provad hela vägen, eftersom en del når sin
  sista rätt först efter minst 60 bokade rätter.
- Lakebase behöver ingen insättning förrän det första pensionsfallet; Karl bestämmer
  beloppet då.
- Merge till main kräver separat OK och en ny jämförelse mot dåvarande main.

**Preciserar** B-047 punkt 4 och 6 och PB6, PB11 och PB12. **Bygger på** B-050 (stängningen),
B-051 (planerna; V3 och V10 fullföljs här) och B-052 (jämförelsen mot main).

---

### B-052 | 2026-11-22 | Paket B steg 4 får mergas före novembers stängning

**Beslut:** Operatören godkände i chatten 2026-11-22 (”Yes, go ahead”) att steg 4 mergas till main
före novembers stängning, på villkor att stängningen utan steg 4:s migration är identisk med steg 3.
Ordalydelsen godkändes samma dag: ”Yes, write and merge”.

1. **Merge.** Steg 4 får nå main när hela sviten är grön lokalt och mot isolerad Postgres, och
   när stängningens sammanställning utan steg 4:s tabeller är identisk med steg 3:
   - kontrollposten heter *standardstart väntar på steg 4*;
   - premiernas innehåll saknar steg 4:s fält;
   - därmed blir granskningssumman, verifikationen och raderna desamma.
2. **Migrationen.** `migrate_payout_plans.py` förs fortfarande in i Lakebase först när novembers
   stängning är bokad och kontrollerad (tidigast 2026-12-01), med separat OK och samordning enligt
   AGENTS.md §4.5.

**Motivering:**
- En levande branch medan steg 5 byggs ger dubbla underhållsspår och fler konflikter mot main.
- Skälet till väntan var att kontrollens nya namn ändrade sammanställningen. Det är undanröjt.
- Jämförelsen 2026-11-22 gjordes på samma databas utan steg 4, med main:s kod och branchens. Den gav
  samma granskningssumma, verifikation, 20 poster, 8 garantidelar och ärenden, även med två ägare som
  fyllt eller passerat 66. Ett regressionstest låser detta.
- Hela sviten med main inlagd: 1935 godkända lokalt och mot isolerad Postgres.

**Konsekvenser:**
- Novembers stängning körs 2026-12-01 med steg 4-koden på main.
- Jämförelsen är gjord på testbeståndet, inte på Lakebases data.
- Steg 5 byggs från main.

**Ersätter:** B-051 punkt 11 i det som gäller merge. Övriga delar av B-051 kvarstår.

---

### B-051 | 2026-11-21 | Paket B steg 4: begäran, uttagsplan, standardstart och delning

**Beslut:** Operatören godkände valen V1–V11 för byggsteg 4 i paket B
([P1-PENSION-001 §5.4](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#54-byggt-i-steg-4))
enligt rekommendationerna i chatten 2026-11-21: ”Godkänn alla”. Loggningen godkändes
samma dag: ”Yes, log B-051”.

1. **Datamodell (V1).** Tre tabeller:
   - `payout_requests` för begäran;
   - `payout_plans` med en rak versionskedja per uttagsdel;
   - `payout_splits` för delningsbeslut.
   - `ledger_guarantee_parts` får `plan_kind = 'plan'` och `plan_id`. Ärendetyperna
     `payout_request` och `payout_review` tillkommer.
2. **Bokning (V2).** Ett beslut skriver bara beslutet. Ändringsmånadens stängning genomför
   det i steg 1, inom sin kontrollsumma, på värderingen vid föregående månadsslut. Beslutet
   kan bindas när det månadsslutet är täckt och ändringsmånaden är öppen.
3. **Startade delar (V3).** Beslut om start, paus och förlängning tillåts. En månad där en
   del har rätt enligt plan blockerar stängningen tills månadsrätten finns i steg 5.
4. **Standardstart (V4).** För en verifierad ägare som fyller 66 i månaden visar granskningen
   standardplanen livsvarig från 66-månaden, och månaden blockerar enligt V3. Overifierat
   underlag ger ett ärende `payout_review`, och sparandet stängs. Kontrollen heter *standardstart*.
5. **Verifiering (V5).** En registerkontroll i betrodd kod:
   - personen är inte avliden och har en giltig födelsedag;
   - försäkringen är ITP1 med arbetsgivarens avtal `ITP`;
   - inget rekonstruktionsärende är öppet.
6. **Passerat 66 utan plan (V6).** Ett ärende `payout_review` per person, första gången.
   Planen beslutas efter kundens begäran, utan automatiska retroaktiva rätter, och
   startmånaden flyttas inte.
7. **Omräkning och premier (V7).**
   - En ändrad plan räknar om varje G_j värdebevarande på sin historiska grund, som ny
     version med länk till planen.
   - En ny premie på en del med beslutad plan får G_j direkt på planen.
   - Ledger-utdraget redovisar en försäkring med planbaserad garanti som ej beräknad.
8. **Begäran (V8).**
   - Varje begäran sparas med utfallet i tid, sen, ofullständig, stoppad eller blockerad.
   - Kundens bekräftelse av ett förslag är en ny begäran som pekar på den sena.
   - Ett ombud kräver verifierad behörighet.
   - Systemets egna fynd får typen `payout_review`.
9. **Delning (V9).** Bara ej startade delar delas, i ändringsmånadens stängning. Beslutet
   anger en primär premiemottagare med vikt 1 (PR-ITP1-015). Viktad fördelning är ett senare steg.
10. **Belopp (V10).** M = max(round_half_up(max(G, B)), ceil_öre(ΣG_j), golv).
    - Golvet för en livsvarig del under de första 60 rätterna är senast beslutade M.
    - Förbrukade rätter härleds ur kalendern.
    - Januariomräkningen tillämpas i steg 5.
11. **Main och Lakebase (V11).** Ingen merge förrän novembers stängning är bokad och
    kontrollerad, eftersom kontrollens nya namn ändrar sammanställningen. Utan steg 4:s
    tabeller beter sig koden som steg 3. Migrationen införs efter separat OK.

**Motivering:**
- Månadsrätt och skuld byggs först i steg 5. Allt som rör ej startade delar kan därför
  bokas fullt ut nu, medan starter beslutas men blockerar stängningen i stället för att
  bokas ofullständigt.
- Att genomföra besluten i stängningen håller journalen oföränderlig och en enda kontrollsumma
  per månad (B-050).
- Värdebevarande omräkning på varje garantidels historiska grund följer PR-ITP1-008 och
  aktuariell_grund.md §3.
- Valen är bevisade lokalt (fall 1–12) och mot isolerad Postgres (migrationen, uppskov med
  plankopplade garantidelar och delning med kapital).

**Konsekvenser:**
- Fem nya `HUMAN_ONLY`-operationer: `register_payout_request`, `preview_payout_plan`,
  `decide_payout_plan`, `split_payout_part` och `get_payout_part`. Agentrollerna får inga rättigheter.
- Standardplanen sparas inte i steg 4. En ägare som fyller 66 i stängningsmånaden blockerar
  den månaden tills steg 5 finns.
- Migrationen `migrate_payout_plans.py` och körskripten i `scripts/simulation/paket_b_steg4/`
  körs först efter novembers stängning och merge.
- Den nya ärendetypen `payout_review` ligger utanför P1-PENSION-001 §10:s lista;
  `payout_hindrance` för utbetalningshinder byggs i steg 6.

**Preciserar** B-047 punkt 3 och PB3, PB6 och PB12. **Bygger på** B-048 (uttagsdelarna) och B-050 (stängningen).

---

### B-050 | 2026-11-19 | Paket B steg 3: månadsstängningens verifikationer, rättelse och stoppunkt

**Beslut:** Operatören godkände valen S1–S7 för byggsteg 3 i paket B
([P1-PENSION-001 §7](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md#7-månadsstängningen-pb5))
enligt rekommendationerna i chatten 2026-11-19: ”Godkänn alla”. Loggningen godkändes
samma dag: ”Lägg in i beslutsloggen”.

1. **Verifikationer (S1).** `ledger_batches` får slagen `month_close` och `month_correction`
   och kolumnen `supersedes_id`, som pekar på versionen en rättelse ersätter. Villkoren ger
   en stängning per månad och en rak versionskedja.
2. **Rättelse (S2).** En stängd månad ändras aldrig. En rättelse bokar nettodifferensen per
   kapitalspår och orsak mot den gällande versionen som motposter. Ökningar bokas först,
   och oförändrat underlag ger ingen rättelse.
3. **Stoppunkt (S3).** Stängningen tar med det som är registrerat i paket A när den görs.
   - En betalning som registreras efter stängningen, med mottagningsdag i den stängda
     månaden, bokas i nästa öppna månad och redovisas som sen. Den ger ingen rättelse.
   - En rättelse gäller ändrad AVK eller parameter.
   - En ändrad redan bokad allokering i paket A blockerar och prövas manuellt.
   - Bara den senast stängda månaden kan rättas.
   - Månaderna stängs i ordning.
4. **Pensionsförloppet (S4).** En startad, pausad eller avslutad uttagsdel med kapital
   blockerar stängningen, liksom ett registrerat dödsfall, tills steg 5–7 finns.
   - En ej startad del vars ägare fyllt 66 utan plan stängs för sparandet och redovisas i
     kontrollen *standardstart väntar på steg 4*. Startmånaden flyttas inte.
   - En startad del utan kapital i journalen ligger utanför stängningen.
5. **AVK för november (S5).** AVK-SIM-2026-02 har AVK-SIM-2026-01:s historik och november
   +0,20 %, exakt som P6-MANAD-001 D5. Den är uttryckligen syntetisk och antas genom A4 från
   2026-11-01 med operatören som aktör.
6. **Ordning i Lakebase (S6).** Ordningen är backup → torrkörning → migration → AVK →
   granskning → stängning → skrivskyddad kontroll.
   - AVK, granskning och stängning görs tidigast 2026-12-01, efter novembers sista bankfil.
   - Varje skarpt steg kräver operatörens separata OK.
7. **Befogenheter (S7).** `prepare_month_close`, `close_policy_month` och `get_month_close`
   är `HUMAN_ONLY`.
   - Systemaktören nekas stängningen, och agentrollerna får inga rättigheter.
   - Bokningen är bunden till granskningens kontrollsumma.
   - Avgift och skatt som inte kunde tas ut syns bara i sammanställningen.

**Motivering:**
- Journalen är bolagets enda källa för C och G (B-047). Därför får en stängd månad inte
  skrivas om, och varje ändring ska synas som en egen granskad version.
- Nettodifferensen per spår och orsak håller journalens bokningsvillkor och visar exakt vad
  rättelsen ändrade.
- En stoppunkt vid stängningen gör månaden reproducerbar. Sena registreringar i nästa månad
  undviker att rättelser blandar ihop paket A:s fel med ändrade antaganden.
- Steg 3 har ingen månadsrätt eller dödsfallsavräkning. Att blockera i stället för att
  stänga utan dem hindrar att kapital bokas fel för pågående pensioner.
- Kontrollerna och stängningen är bevisade lokalt och mot isolerad Postgres:
  fall 13 och 15–17, och fall 37 i stängningen.

**Konsekvenser:**
- Migrationen `migrate_month_close.py` infördes i Lakebase 2026-11-19 efter backup
  `backups/20261119T201517Z`.
- Novembers AVK och stängning görs med `scripts/simulation/paket_b_steg3/` tidigast 2026-12-01.
- AVK för december 2026 är fortfarande öppen och blockerar decembers stängning tills den finns.
- Steg 4 (begäran, plan och standardstart) bygger vidare på kontrollen för 66 år.

**Preciserar** B-047 punkt 3. **Bygger på** B-042 (A4 och källan `ledger`) och B-046 (paket A).

---

### B-049 | 2026-11-19 | Fråga bolaget behåller den lokala agentloopen

**Beslut:** Bolagsorkestratören i Fråga bolaget fortsätter att köras i
projektets lokala Python-harness vid ordinarie drift. Operatören godkände att
behålla den lokala loopen och logga beslutet i chatten den 19 november 2026.

**Motivering:** Den lokala loopen slutförde det fiktiva parameteruppdraget
med riktig modell, källbundet slutsvar och verifierad schemaläggning efter
omstart. Claude Managed Agents gav samma verifierade verksamhetsutfall i
två försök, men den lokala resultatverifieraren avvisade slutsvaren.
Ett tredje försök stannade före godkännande på en blandad
Compliance-tolkning. Den hostade loopen tog över inferens och
kontexthantering för orkestratören. Verktygsbrygga, spårkoppling och
avstämning behövdes fortfarande i bolagets kod.
[Körprotokoll och jämförelse](02_system/bolagsorkestrator_modellprov.md)

**Konsekvenser:** Den hostade bryggan används i det separata
diagnostikprovet med syntetiska underlag. Uppdragsstatus, mandat,
godkännanden, resultatverifiering och domänkvitton hanteras lokalt.
Ett framtida underlag för byte bör visa upprepade godkända slutsvar,
återupptagning efter processavbrott mitt i ett segment och mindre drift
eller kod att förvalta.

**Bygger på** B-025 och B-026.

---

### B-048 | 2026-11-14 | Paket B steg 1: agentrollernas läsrätt på uttagsdelarna och rekonstruktionsärendet

**Beslut:** Operatören godkände de två förslagen från byggsteg 1 i paket B
([P1-PENSION-001 §4](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md)) i chatten
2026-11-14, direkt efter att de listats tillsammans med Lakebase-migrationen: ”då gör vi dom
grejerna”. Svaret gavs i designstoppets session och förmedlades till byggsessionen.

1. **Läsrätt för agentrollerna.** `agent_forsakring` och `agent_aktuarie` får `SELECT` på
   `payout_parts` och `payout_part_states` (`src/utils/agent_roles.py`). Försäkringsagenten ser
   uttagsdelarnas pensionsförlopp i översikten, och aktuarieagenten får beståndets lägen
   `in_payout`, `payout_paused` och `terminated` räknade ur delarna. `agent_compliance` får
   ingen rätt. Läsningen styrs av rollens rättigheter (`payout_readable`); en roll utan rätten
   redovisar pensionsförloppet som ej läst. Inga skrivrättigheter.
2. **Ärendetypen `payout_reconstruction`.** Övergången till uttagsdelar öppnar ett ärende av
   den nya typen för varje uttag som flyttas från försäkringens läge till uttagsdel 1.
   Ärendet skapas av systemaktören `system:payout_transition` i kanalen `system` och avgörs av
   handläggaren, som rekonstruerar plan och utbetalningshistorik ur underlag. Ingen historik
   konstrueras. Villkoret `ck_cases_type` vidgas av `migrate_payout_parts.py`.

**Motivering:** Designstoppet §12 gav agentrollerna inga rättigheter på de nya tabellerna i
första versionen. Utan läsrätt kan försäkringsagenten inte se att en försäkring betalas ut, och
produktrapportens bestånd tappar uttagslägena, som tidigare lästes i `policy_states`. Läsrätten
återställer det agenterna såg före steg 1 utan att ge mer: delarna har inga belopp eller
personuppgifter utöver försäkringens koppling. Rekonstruktionsärendet gör ett uttag utan plan,
garantidelar och månadsrätter synligt för handläggaren i stället för att historiken gissas.

**Övervägda alternativ:** Att låta agentrollerna sakna rätten tills pensionsoperationerna finns
(steg 4–6), med pensionsförloppet redovisat som ej läst. Att återanvända en befintlig ärendetyp
för rekonstruktionen. Att konstruera David Dahls plan och utbetalningar i demon.

**Konsekvenser:**
- Rättigheterna sätts i Lakebase med `scripts/setup/grant_agent_role.py` efter
  `migrate_payout_parts.py`, med torrkörning först och separat OK (AGENTS.md §4.5).
- Läsningarna i `databasschema.md` §7b och `tjänstelager.md` §9.14 gäller agenterna med rätten.

**Preciserar:** B-047 punkt 2 och designstoppets §12 (agentrollernas rättigheter), B-033 val C
(nya ärendetyper med ny CHECK).

---

### B-047 | 2026-11-14 | Paket B: pensions- och månadsavräkning

**Beslut:** Operatören godkände designstoppet
[P1-PENSION-001](projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) med valen PB1–PB13
enligt rekommendationerna i chatten 2026-11-14: ”Godkänn alla”. Posten loggades efter
operatörens OK samma dag: ”Ja, logga den”.

1. **Omfattning.** Första versionen omfattar start från 66 år: ordinarie livsvarig start,
   uppskov, tidsbegränsad plan med minst 60 rättigheter, paus, återstart, förlängning,
   deluttag i högst tre delar, dödsfall, arvsvinst och slutavräkning. Tidigt uttag före 66,
   återtag av mottagen premie och återbetalning är senare steg.
2. **Tre förlopp.** En ny uttagsdel under förmånen bär pensionsförloppet, och varje
   garantidel, kapitalpost och månadsrätt tillhör exakt en del. `policy_states` bär bara
   premieförloppet. Betalningsförloppet följs per månadsrätt.
3. **Begäran och plan.** Begäran registreras med mottagningsdag och kanal och prövas mot
   fristen. Handläggaren beslutar en versionerad plan hashbundet mot en förhandsberäkning.
   Saknas val vid 66 skapar månadsstängningen standardplanen när livs- och avtalsstatus är
   verifierade, annars blir det ett ärende.
4. **En operativ journal.** En kapital- och garantijournal per post är bolagets enda källa
   för C och G. Ingående läge är S-04 per 2026-10-31, märkt `reconstructed_s04`, och paket A:s
   allokeringar är enda källa för nya premier. P6-MANAD-001 förblir scenarioverktyg och läser
   den operativa journalen. A6 läser journalen som `ledger`.
5. **Månadsstängning.** En körning per månad för hela kollektivet i PR-020:s åtta steg,
   i betrodd kod, granskad och stängd med kontrollsumma. Saknad AVK eller parameter blockerar.
   Rättelse av stängd månad blir en ny version med motposter.
6. **Månadsrätt, skatt och betalning.** Ett bruttoanspråk per del och månad, debiterat C en
   gång. Beloppet är max(G, B) med PR-009:s golv. Preliminär skatt styrs av utbetalningsdagens
   år och registrerad skattestatus; tabellavdrag kräver tabellparameter, annars blockeras
   betalningen med skulden kvar. Bankuppdrag godkänns av människa och bankkvitton läses in idempotent.
7. **Dödsfall och avslut.** Dödsfall, arvsvinst och slutavräkning görs i stängningen.
   `terminate_policy` byggs inte som egen operation; försäkringens avslut härleds.
8. **Bolagskapital.** Journalen får ett bolagskonto med dokumenterad startinsättning.
   Bolagsstöd förs därifrån enligt PR-028; räcker det inte blir anspråket ej finansierat och ärendet eskaleras.
9. **Befogenheter.** Alla nya skrivande operationer är `HUMAN_ONLY`. Operationerna tar kanal
   och verifierad aktör, så att kundportalen senare kan använda dem.
10. **Projekt 5 och Lakebase.** Projekt 5 är fortsatt pausat; aktuarien antar AVK tills en
    avkastningsleverans finns. Pensionsfallen verifieras i demo och `svc_test`. Varje
    Lakebase-ingrepp kräver separat OK.

**Motivering:** Bolaget kan ta emot premier men inte förvalta ett faktiskt kapital eller
betala ut pension. Ett läge per försäkring kan inte uttrycka fribrev under pågående pension
eller flera uttagsdelar, och kapitalet räknas om ur premiehistoriken vid varje värdering.
Paket B återanvänder `close_month`, `roll_origins`, annuitets- och garantifunktionerna,
grundbiblioteket, värderingsmotorn och paket A:s mottagningskontrakt i stället för att
bygga nya motorer.

**Övervägda alternativ:** Att behålla ett läge per försäkring med fler lägesvärden. Att
utöka P6-MANAD-001:s scenariojournal till operativ journal. Att fortsätta rekonstruera S-04
varje månad. Att bygga `terminate_policy` som lägesändring. Att anta 30 % skatt när
skattestatus saknas.

**Konsekvenser:**
- Nya tabeller för uttagsdelar, planer, begäran, garantidelar, kapitalposter,
  månadsstängningar, anspråk, bankuppdrag, kvitton, konton, skattestatus och dödsfallsbesked,
  införda i Lakebase först efter backup och operatörens OK.
- Ny handläggarsida *Pensioner och utbetalningar* och nya ärendetyper utanför ärendepolicyn.
- Befintliga läsare av `in_payout` och `set_policy_paid_up` anpassas i byggsteg 1.
- Byggordningen och verifieringsfallen står i designstoppet §11–12; öppna tillämpningsfrågor i §13.

**Preciserar:** B-022 (lägen), B-027 (garanti), B-028 (tjänstelagret), B-030 p. 2 och 4,
B-031 (PR-002–011 och 020–028), B-042 (källan `ledger`) och B-046 PA7.

---

### B-046 | 2026-11-07 | Paket A: premieflöde från löneunderlag till mottagen nettopremie

**Beslut:** Operatören godkände designstoppet
[P1-PREMIE-001](projekt/01_ärendehantering/PREMIEFLODE_DESIGNSTOPP.md) med valen PA1–PA10
enligt rekommendationerna i chatten 2026-11-07: ”Ja, godkänn alla”. Posten loggades efter
operatörens OK samma dag: ”Ja, logga den”.

1. **Start.** Första operativa premieperiod är 2026-10. Juli–september 2026 redovisas som
   märkt startlucka utan konstruerade premier.
2. **Intag.** Arbetsgivarens löneunderlagsfil valideras i betrodd kod och godkänns av
   handläggaren i ett hashbundet steg. Avvikande och saknade rader blir ärenden.
3. **Premie och faktura.** Premien beräknas en gång per person, arbetsgivare och månad och
   sparas i `premium_transactions` med koppling till löneunderlaget. Varje arbetsgivare och
   period får en faktura med OCR-referens och 30 dagars betaltid till nästa bankdag.
   Rättelser görs med kredit och tillägg.
4. **Mottagning.** Simulerade bankhändelser matchas på OCR och betalare och fördelas med
   största bråkrest. Okänt och överskott hamnar på avstämningskonto. Allokeringarna är
   sanningskällan, och `paid` sätts först vid full betalning.
5. **Gräns.** Paket A slutar vid mottagningskvitto till befintlig månadsjournal
   (P6-MANAD-001). Kapitaljournal, återtag och återbetalning hör till paket B. Projekt 5 är
   fortsatt pausat.
6. **Befogenheter.** Alla nya skrivande operationer är `HUMAN_ONLY` för agenter. Agenten
   arbetar bara i uppkomna ärenden med befintliga verktyg. Avvikelseärenden skapas av betrodd
   kod som systemaktör.
7. **Motparter.** Arbetsgivar- och bankfiler kommer från en separat simulator som aldrig
   skriver i affärstabellerna.

**Motivering:** Bolaget kan registrera löneunderlag men inte fakturera eller ta emot premier.
FTA-månaden räknar på syntetiska mottagningar och ärendearbetaren saknar intag. Flödet
återanvänder premiemotorn, rättelselogiken, mottagningskontraktet och ärendehanteringen i
stället för att bygga nya motorer.

**Övervägda alternativ:** Att fylla juli–september med genererad historik, vilket skulle
ändra den avstämda S-04. Att registrera filrader direkt utan granskning. Ett ärende per
filrad. Att bygga den operativa kapitaljournalen nu.

**Konsekvenser:**
- Fem nya tabeller och två kolumner i `premium_transactions`, införda i Lakebase först efter
  backup och operatörens OK.
- Ny handläggarsida *Premier och betalningar*.
- En systemväg för ärendeskapande granskas vid bygget.
- Byggordningen står i designstoppet §12.

**Preciserar:** B-028 (tjänstelagret), B-031 (PR-ITP1-013–019), B-033 och B-043 (ärenden och
intag). Bygger vidare på P6-MANAD-001.

---

### B-045 | 2026-11-03 | Aktuarieagentens grundförslag via arbetsbänken

**Beslut:** Operatören godkände förslaget i chatten 2026-11-03: ”Ja, logga den”. Posten
skrevs först som B-044 på en separat branch och fick nummer B-045 vid integrationen 2026-11-07,
eftersom B-044 redan användes på `main`.

1. **Förslagsväg.** Aktuarieagenten får lägga förslag till ny grund eller kurva
   (`propose_valuation_basis`, `APPROVAL`) genom dialogarbetsbänkens `propose_basis` i podden
   `analys`. Förslaget kräver ett beräknat analysunderlag och bär analysens referenser och
   kontrollsummor.
2. **Inget eget verktyg.** Operationen monteras inte i podden `antaganden`, som förblir bara
   läsning. Arbetsbänken anropar operationen i betrodd kod med aktuarieagenten som aktör, så
   tjänstelagret prövar agentens nivå och lägger förslaget i godkännandekön.
3. **Inga nya rättigheter.** `agent_aktuarie` behåller bara `SELECT` på `valuation_bases` och får
   inga rättigheter på godkännandekön.
4. **Människan beslutar.** Ett godkänt förslag gäller inte. Antagande och avslag
   (`adopt_valuation_basis`, `reject_valuation_basis`) förblir `HUMAN_ONLY` med giltighetsdag och
   beslutsreferens.

**Motivering:** Förslagsvägen byggdes med dialogarbetsbänken 2026-11-02 utan ett eget beslut,
medan dokumentationen sade att den skulle öppnas först med antagandeöversynen (A9). Beslutet gör
rättigheten spårbar. Risken är låg: ett förslag ändrar ingen gällande grund, två mänskliga steg
krävs innan något gäller, och kravet på analysunderlag håller förslagen bundna till beräkningar i
betrodd kod.

**Övervägda alternativ:** Att stänga arbetsbänkens förslagsväg till A9 och låta människan
registrera agentens utkast. Att montera `propose_valuation_basis` som eget verktyg i podden
`antaganden`, vilket skulle tillåta förslag utan analysunderlag.

**Konsekvenser:**
- `02_system/tjänstelager.md` §9.7, åtkomstregistret, poddkonfigurationen, operationsmodulen,
  aktuarieteamets plan och ATT_GORA beskriver förslagsvägen (rättade 2026-11-03).
- Den schemalagda antagandeöversynen och data scientist-agenten i A9 påverkas inte.

**Preciserar:** B-042 (A4 och A9) och B-028 (godkännandekön). Tidigarelägger den del av A9 som
gäller agentens förslagsväg.

---

### B-044 | 2026-11-03 | Ett rättningsvarv vid underkänt slutsvar

**Beslut:** Operatören godkände i chatten 2026-11-03 alternativ A och B i förslaget om tal i
aktuariens svar ("Bygg A och B") och därefter beslutsposten ("Ja, skriv in B-044").

1. **Rättningsvarv (B).** Ett slutsvar enligt resultatschema som inte stämmer med körningen går
   inte längre direkt till människan. Det gäller oläst källa, oskrivet utkast, saknad beräkning
   och obelagt tal. Modellen får harnessens skäl och ett enda nytt försök inom körningens tak
   (`MAX_RESULT_CORRECTIONS = 1`). Det nya svaret prövas lika strikt. Underkänns det, eller är
   taken nådda, blir körningen `needs_human` med skälen. Avvisningen journalförs som
   `result_rejected` med maskerade skäl.
2. **Talregeln i instruktionen (A).** Aktuariens arbetsinstruktion säger att varje tal i svaret
   måste stå i en leverans som `analysis_refs` pekar på. Egna summor, andelar, skillnader,
   medelvärden och årtal utanför underlaget godtas inte.

**Motivering:** Den första riktiga frågan i aktuariedialogen mot Lakebase gav ett korrekt
underlag, men slutsvaret underkändes eftersom agenten själv hade lagt ihop två celler (452) och
nämnt två årtal. Operatören fick inget svar för 0,25 USD. Agenten kände inte till regeln, och ett
underkänt slutsvar fick ingen rättning, till skillnad från vanliga verktygsfel (harness.md §6.4).

**Övervägda alternativ:** Att låta kontrollen godta alla summor och kvoter av tal i underlaget
avfärdades. Med tillräckligt många tal går nästan vilket tal som helst att skriva som en sådan
summa, och kontrollen skulle i praktiken stängas av. Härledda tal som deterministiska leveranser i
arbetsbänken (alternativ C) behålls som ett möjligt senare byggsteg.

**Konsekvenser:**
- Gäller alla agenter med resultatschema: aktuariedialogen, beståndsöversikten, produktrapporten,
  compliance och beståndsinsikten. Ett rättningsvarv kostar ungefär ett extra modellanrop.
- `harness.md` §6.4, aktuariens instruktion och frågekedjans beslutsunderlag är uppdaterade.
  Ingen ändring i Lakebase.

**Preciserar:** B-041 (val F, inga obelagda tal) och B-042. Kontrollen i sig är oförändrad.

---

### B-043 | 2026-11-02 | Självständiga ärendekörningar för löneunderlag (F5-7)

**Beslut:** Operatören godkände valen A–E i
`projekt/01_ärendehantering/SJALVSTANDIGA_ARENDEN_BESLUTSFORSLAG.md` i chatten 2026-11-02:
”Approve A–E”.

1. **Ärendefall (A).** Det dagliga urvalet omfattar `salary_report` från arbetsgivare, både nya
   rapporter och rättelser. Manuella underlag överlämnas för hand i ärendepanelen.
2. **Urval och budget (B).** Urvalet körs från 07.00 Europe/Stockholm med högst 5 ärenden ur
   schemat. Ärendetypen har totalt högst 20 försök och 5 USD reserverat per verksamhetsdag, så
   att det finns utrymme för manuella överlämningar och deluppdrag.
3. **Granskning (C).** `review_required` förblir `true` för alla fall. Automatisk slutbehandling
   av nya arbetsgivarrapporter prövas bara i demo och `svc_test`. Den föreslås för drift först när
   det finns en verifierad inkommande kanal och betrodda rimlighetskontroller, och då genom ett nytt
   beslut.
4. **Drift (D).** Arbetaren körs som `--once` från Windows Schemaläggaren vardagar 07.05, med en
   loggfil. Operatören följer dagligen upp fel, förslag och uppdrag som behöver handläggare. Arbetaren
   skriver en statusrad, och `/arenden` får ett filter för sådana uppdrag.
5. **Intag (E).** Ärenden registreras av handläggaren tills ett intag av arbetsgivarfiler har
   designats inom paket A.

**Motivering:** Agentens förberedelse ger nytta med låg risk, eftersom varje registrering granskas.
Utan en inkommande kanal skulle automatisk slutbehandling bara bekräfta handläggarens egen
inknappning, utan att någon annan ser den. Ett eget schematak hindrar urvalet från att ta hela
dagsbudgeten.

**Övervägda alternativ:** Att bara välja nya rapporter, eller alla fall, i urvalet. Att höja
dagsbudgeten i stället för att införa ett schematak. Att köra arbetaren med `--serve` i stället
för `--once`. Att tillåta automatisk slutbehandling direkt. Se underlagets §2.

**Konsekvenser:**
- Policyändringen `case-work-v2` med urvalsfilter, schematak, statusrad och listfilter.
  Verifiering i demo och `svc_test` med riktig modell. Därefter Lakebase efter backup,
  operatörens OK och bekräftelse att ingen annan agent kör mot databasen (AGENTS.md §4.5).
- Policyn byts när inga ärendeuppdrag är aktiva i måldatabasen.
- Driften startar först när uppgiften i Schemaläggaren skapas. YAML-ändringen ensam startar ingen
  körning.
- ATT_GORA, arendedialog_och_automation, handläggar-UI, harness, agentkarta och
  handläggaragentens instruktion uppdateras.

**Preciserar:** B-033 (val D, synkrona körningar) och B-036 (punkt 4, självständiga agenter).
B-028:s godkännandegolv består.

---

### B-042 | 2026-10-31 | Aktuarieteamets metod, harness och arbetsyta (A0)

**Beslut:** Operatören godkände valen A–N i
`projekt/06_avdelningsfunktioner/AKTUARIETEAM_BESLUTSFORSLAG.md` i chatten 2026-10-31:
”Godkänn A–N”. Valen bygger på operatörens svar på Q1–Q7 samma dag
(`AKTUARIETEAM_PLAN.md` §9).

1. **Metod (A–D).** FTA beräknas enligt Alecta-modellen. FTA är det prospektiva kapitalvärdet
   av den garanterade pensionen `G` på värderingsgrunden SIM-V, med FI-kurva enligt 4 kap.
   FFFS 2019:21 som versionerad indata, aktsam dödlighet samt kapitalvärdet av driftskostnader
   och avkastningsskatt. Pensionskapitalet `C` är retrospektivt.
   - Överskottet `max(0, C − FTA)` redovisas per försäkring som villkorad återbäring, en egen
     skuldpost.
   - Underskottet `max(0, FTA − C)` bärs av bolagets kapital enligt PR-028.
   - FTA-förändringen förklaras i en fast, versionerad stegordning med FI-radkoppling.
     Oanalyserat över 0,5 % av FTA stoppar för mänsklig granskning.
2. **Underlag (E, F).** Aktuarien levererar bokföringsunderlag på nivån APPROVAL: förändring
   i livförsäkringsavsättning och i villkorad återbäring. Underlaget sparas tills ekonomin har
   en bokföringstjänst. FI-underlag lämnas till compliance enligt bolagets verkliga storlek:
   kvartal C, E och F, år A–K, EU-mallar L–O och årlig kvalitativ sammanfattning. Rapportnivån
   är en parameter.
3. **Ansvar och harness (G–K).** Operatören är ansvarig aktuarie och aktuariefunktion.
   - Granskningen sker med en skill som körs hos en annan leverantör. Ingen ny agent skapas.
     Data scientist byggs i steg A9.
   - Nya poddar: `antaganden`, `aktuariell`, `rapportunderlag`, `ekonomiunderlag` och
     `granskning`, samt nya läsverktyg i `bestand`. Lås av värdering, antagande av grund och
     släpp av rapportunderlag är HUMAN_ONLY.
   - Värderingar, grunder och rapportunderlag är verksamhetsdata i tjänstelagret.
   - Planens guardrails gäller. Flödena `valuation_close`, `assumption_review`,
     `product_report` och `regulatory_basis` körs i flödesmotorn.
4. **Data, yta och rapport (L–N).**
   - Startbeståndet rekonstrueras och märks S-04: `G_j` räknas ur premiehistoriken med
     SIM-HIST-2023-01 och `C` med en deklarerad avkastningsserie. Det ersätts när paket B finns.
   - Arbetsytan blir `/team/aktuarie` inom OC-8 enligt skissen.
   - Produktrapporten följer planens §7, med v0 som första leverans.

**Motivering:** Att efterlikna Alectas metod för premiebestämd traditionell ITP1-försäkring ger
en känd, källbelagd och spårbar metod. Garanti och överskott hålls isär. Arbetet återanvänder
tjänstelagret, flödesmotorn och harness i stället för att bygga en ny körmiljö.

**Övervägda alternativ:**
- FTA = max(C, garantins värde): enklare, men avviker från Alecta och blandar ihop garanti och
  överskott.
- Garantins tidsvärde med stokastisk värdering: kan bli en senare utbyggnad.
- Överskottet i eget kapital som hos Alecta: kräver ömsesidig bolagsform.
- Full FI-rapportering som ett större bolag.
- En egen agent för aktuariefunktionen.
- Att vänta på paket B i stället för att rekonstruera startbeståndet.

Se underlagets §2.

**Konsekvenser:**
- Byggstegen A1–A10 enligt `AKTUARIETEAM_PLAN.md` §8. Först A1, kontraktet för värdering och
  förklaring, och A2, produktrapport v0. ATT_GORA:s prioritering ändras inte.
- Projekt 4 stämmer av begreppen kundkapital och villkorad återbäring i `aktuariell_grund.md`
  §1, PR-ITP1-021 och villkoren §4–6 före FTA-motorn.
- Compliance prövar FI:s ändrade metod för diskonteringsräntan 2026 som källändring och
  kontrollerar FFFS 2019:22:s radkoder mot gällande konsoliderad version.
- Konsolideringsnivån visas som ej beräknad tills kapitalförvaltningen, som är pausad,
  levererar en tillgångssida.
- Beslutet ändrar ingen körkod, databas, produktregel eller behörighet. Migrationer, roller och
  körningar mot Lakebase görs efter backup och operatörens OK (AGENTS.md §4.5).

**Preciserar:** B-027 (garantin), B-028 (tjänstelagret), B-036 (teamområden) och projekt 6:s
kontraktsuppdrag. B-008 och B-026 består.

---

### B-041 | 2026-10-27 | OC-3a: första fråge- och rapportkedjan

**Beslut:** Operatören godkände valen A–L i `02_system/fragekedja_beslutsforslag.md` i chatten
2026-10-27: ”godkänner alla A-L”. Operatören angav samma dag att `get_company_metrics` inte
är känslig och inte behöver vara `HUMAN_ONLY`.

1. **Omfång och mottagare (A, B).** En frågetyp, beståndsöversikt, för en avslutad månad med
   valfri precisering. Aktuarieagenten svarar som teamets ledande agent. Data scientist-agenten
   byggs när en fråga kräver verktyg aktuarien inte ska ha.
2. **Data (C, D).** `get_company_metrics` blir `AGENT` och monteras i `bestand`.
   `agent_aktuarie` får kolumnbegränsad läsrätt för aggregatet, inte lön eller beräkningsunderlag.
3. **Livscykel (E, J).** Flödesmotorn med flödestypen `company_question`: svar, rapport,
   granskning, leverans. Synkron körning fram till granskningen. Ingen ny tabell eller
   bakgrundsarbetare.
4. **Tal och leverans (F, G).** Talen kommer bara från verktyget, och obelagda tal i svaret
   stoppar steget. Leveransen versioneras under `logs/deliveries/` med kontrollsummor som binds
   i flödet. Ett avslag avslutar uppdraget.
5. **Identitet (H, I).** Lokal namngiven operatör enligt B-038 val P, med Argon2id,
   serversession och sessionsbunden CSRF. HTTP på loopback i första kedjan, HTTPS före OC-5
   eller annan bindning. Session krävs för skrivande handlingar på bolagsfrågor. B-036:s
   flöden är oförändrade.
6. **Arbetsvy och ansvar (K, L).** En gemensam läsprojektion för centralen och aktuariens
   teamyta. Claude bygger tjänstelager, roll, harness och flöde. Codex bygger inloggning,
   rendering och vyer. Gränssnitten låses enligt underlagets §10.

**Motivering:** Kedjan är det första hela arbetsförloppet som riktningsgranskningen
efterfrågar. Den återanvänder flödesmotorn, ledningsmåtten, resultatlagret och A4-mallen i
stället för att bygga en ny körmiljö.

**Övervägda alternativ:** Se underlagets §2, bland annat en egen uppdragstabell, full läsrätt
för rollen, försäkringsteamet som mottagare och HTTPS direkt.

**Konsekvenser:**
- `get_company_metrics` syns för aktuarien även i uppdrag som compliance delegerar till den.
- Kolumnrätterna sätts i Lakebase efter backup och operatörens OK (AGENTS.md §4.5).
- OC-0 §4.4 om omarbetning inom samma uppdrag och §7.1 om HTTPS före inloggning genomförs senare.

**Preciserar:** B-038 (OC-3 och val P–Q), B-036 och B-039.

---

### B-040 | 2026-10-27 | Postgres-prov körs efter aktivt val och pekas ut per ändring

**Beslut:** Operatören godkände i chatten 2026-10-27 förslagen B–D efter mätningen av
testsviten: ”Ja, genomför B–D enligt förslaget och formulera beslutsposten för godkännande.”

1. **Aktivt val.** Prov med markören `postgres` körs bara när `RUN_POSTGRES_TESTS=1` är satt
   i skalet eller med `run_tests.py --postgres`. Anslutningsadresser i `.env` räcker inte,
   och valet får inte ligga i `.env`. Det gäller också när pytest körs direkt.
2. **Ändringsstyrt urval.** Postgres-regler i `tests/suites.toml` pekar ut vilka Postgres-prov
   en ändring berör: migreringar och modeller, tjänstelagrets transaktioner och låsning,
   databasroller och åtkomstregister, demobeståndet och testfiler med Postgres-prov.
   Körverktyget varnar när berörda prov inte körts. De ska köras med `--postgres` före leverans.
3. **Bred kontroll.** `--all --postgres` körs före migrering eller seed mot Lakebase och som
   regelbunden kontroll.
4. **Klassificering.** En testfil som skapar scheman i testdatabasen ska ha markören
   `postgres`, och katalogkontrollen stoppar annars.

**Motivering:** Mätningen 2026-10-27 visade att Postgres-proven mot den isolerade
testdatabasen tog 496 av sviten 614 sekunder. Det berodde på nätverksrundor för schema,
DDL och seed, inte på antalet tester. De körde varje gång eftersom adresserna finns i
`.env`, också för ändringar som inte rör databasen. Proven behövs för radlås, roller och
migreringar, så de behålls men körs när de är relevanta.

**Övervägda alternativ:** Att ta bort eller slå ihop Postgres-prov, att bygga fixturer en
gång per session, att köra parallellt med pytest-xdist och att låta verktyget köra berörda
Postgres-prov automatiskt. Det sista valdes bort eftersom körningar mot Lakebase-projektet
samordnas enligt AGENTS.md §4.5.

**Konsekvenser:**
- Den lokala sviten tar cirka 2 minuter i stället för cirka 10.
- Ett grönt lokalt resultat bevisar inte Postgres-beteende. Redovisningen ska skilja
  bortvalda Postgres-prov från godkända, som teststrategin redan kräver.
- Ingen databasändring, ny roll eller extern tjänst.

**Preciserar:** `02_system/teststrategi.md` (infört 2026-10-25) och AGENTS.md §4.4 och §4.5.

---

### B-039 | 2026-10-27 | 3c-1: delegering mellan team

**Beslut:** Operatören godkände rekommendationerna A0 och A–K i
`02_system/delegering_beslutsforslag.md` version 0.1 i chatten 2026-10-27:
”Jag godkänner rekommendationerna A0 och A–K. Logga beslutet och börja bygga.”
Inga avvikelser angavs.

1. **Bygg nu, avgränsat (A0).** Delegeringen är avstängd som standard. Flödets
   regressionstester ska gå gröna före merge, eftersom loopen och dispatchern ändras
   före 3c-V:s körning mot Lakebase.
2. **Första paret (A, K).** Compliance → aktuarie, utan personuppgifter och utan
   förslag som väntar på godkännande. Aktuarieteamets mandat omfattar granskning och
   beräkningsunderlag på beställning av compliance, utan nya poddar eller verktyg.
   Forsakring → compliance (B-011:s eskalering) öppnas i en senare leverans efter F5-6.
3. **Mandat och synlighet (B, C).** Barnet får bara mandat som betrodd kod redan
   utfärdat; modellen skapar inga mandat. Verktyget `delegate_to_team` visas bara när
   det betrodda uppdraget anger tillåtna mål (`delegation_targets`); standard är stängt.
4. **Personuppgifter (D).** En körning med synliga PII-verktyg delegerar inte till ett
   team utan PII-mandat. Par 2 kräver en strukturerad PII-fri fråga som prövas mot
   ärendets kända identifierare.
5. **Körning och budget (E, F).** Synkron och sekventiell körning. Betrodd kod sätter
   barnets tak ur mottagarprofilen och det som återstår av rotbudgeten; förbrukningen
   bokförs i en gemensam budgetbok per rot.
6. **Resultat, idempotens och väntan (G–I).** Föräldern får barnets strukturerade
   resultat, inte dess arbetsyta. `task_id` härleds ur förälderns run-id och call-id och
   ger samma barn vid upprepning. Barnets väntan, stopp och avstämningskrav sprids till
   föräldern; fortsättning genom kedjan byggs när ett par kan vänta.
7. **Spårbarhet (J).** Händelserna `delegation_requested`, `delegation_denied`,
   `delegation_started` och `delegation_returned` i förälderns körjournal; barnets
   journal bär `parent_run_id`, `root_run_id`, `depth` och `task_id`.

**Motivering:** Paret utan personuppgifter och utan väntan prövar hela mekaniken –
identitet, budgetbok, resultat, journal, idempotens och nekanden – med minsta risk.
Den större verksamhetsnyttan (OC-3 och handläggarens regelfrågor) kan sedan öppnas
genom granskad konfiguration i stället för ny motor.

**Övervägda alternativ:** Att vänta på konkret behov i OC-3 eller F5-6, att öppna
båda paren direkt, att låta operatören godkänna nya mandat vid delegering, att visa
verktyget i alla körningar, asynkron körning via bakgrundsarbetaren och att låta
modellen föreslå budget. Se underlagets §2.

**Konsekvenser:**
- Bygget sker i harness (`src/agents/`), utan databasändring, ny databasroll eller extern tjänst.
- Röktest mot riktig modell görs i demo och `svc_test` med befintliga teamroller.
- Kända flerteamprocesser med grindar fortsätter i flödesmotorn.

**Preciserar:** B-016 och B-026:s dynamiska delegering och `harness.md` §10.2.
Avviker från B-035:s byggordning (3c-1 efter 3c-V) genom att bygget börjar före 3c-V:s
körning mot Lakebase, med villkoret i punkt 1. B-038 val M består tills OC-3 använder delegeringen.

---

### B-038 | 2026-10-26 | OC-0: operatörscentralens kontrakt och gemensamma modell-/budgetpolicy

**Beslut:** Operatören godkände rekommendationerna A–X i
`02_system/operatörscentral_beslutsforslag.md` version 0.1 i chatten
2026-10-26: ”jag tycker dina rekommendationer verkar bra. kör på denna planen”.
Inga avvikelser eller uppskjutna val angavs. Underlagets kontrakt och
införandegrindar gäller som design för fortsatt bygge:

1. **Ledningsyta och mått (A–F).** Läsbar överblick införs först. Projekt 2 och
   domänägaren förvaltar gemensamma, versionssatta mått. Observationer binder
   källa, miljö, period, grund och kvalitet; saknat underlag blir inte noll.
   Centralen använder granskade aggregat med skydd mot små personsegment.
2. **Händelser, kostnad och kvalitet (G–J).** Sanerade läsprojektioner har stabila
   originalreferenser och idempotent import. Varje synligt AI-försök räknas en
   gång. Känd kostnad, okänd möjlig debitering och täckning särredovisas utan
   dubbelräkning av rot/barn/fortsättningar. Leverans och godkänd kvalitet skiljs åt.
3. **Ledningseskaleringar (K–L).** Versionerade sandboxtrösklar och egna
   ledningsunderlag används för systematiska avvikelser och inriktningsbeslut,
   med ägare, alternativ, underlagsbindning och uppföljning. Rutinärenden
   stannar hos specialisten. Inriktning ersätter inget domängodkännande.
4. **Frågerouting (M–O).** Första ingången använder ett uttryckligen valt team
   och dess befintliga ledande agent. Betrodd kod binder identitet, miljö,
   period, källor, mandat och budget. Svar är källbundna och visar luckor.
   Obyggda förmågor ger ingen låtsaskörning; automatisk flerteamrouting kräver 3c-1.
5. **Autentisering (P–Q).** Nya bolagsfrågor och styrfunktioner använder en
   verifierad lokal operatörssession, serverkontrollerade rättigheter och
   sessionsbundet formulärskydd enligt underlaget. Styraktivering kräver
   förhandsgranskning och nylig återautentisering. B-036:s befintliga väg
   för flödessteg via FlowConsole och domänkö kvarstår utan krav på OC-5-inloggning.
6. **En policykälla för OC-5 och 3b-9 (R–W).** Harness får ett gemensamt,
   varaktigt PolicyStore med oföränderliga versioner och atomisk aktivering
   per miljö, med Lakebase som lagringsinriktning. Efter kontrollerad migrering
   äger det operativa modellval och körbudgetar; Git-konfiguration äger fortsatt
   befogenheter och modellkatalog. Ingen dold YAML/env-överstyrning tillåts i
   hanterat läge. Exklusiv leverantörspolicy gäller hela modellkedjan; synliga
   teamundantag får inte kringgå den. Rot, barn och fortsättningar behåller
   modell-/budgetversion och förbrukning. Periodbudget är inte aktiverad som
   standard och kräver en gemensam verifierad reservationsbok.
7. **Stegvis införande (X).** OC-1 med en smal OC-2 är nästa byggleverans.
   Senare frågor, styrning, ekonomiska mått och flerteamrouting öppnas först
   när respektive autentisering, verktyg, motor och kontraktsprov verifierats.

**Motivering:** Gemensamma definitioner, stabila bevisreferenser och en enda
styrkälla gör bolagsläge, kostnad och beslut jämförbara och spårbara utan att
centralen bygger parallella domänmotorer eller vidgar agenternas befogenheter.

**Övervägda alternativ:** Alternativen per val A–X finns i underlagets §1.
Bland annat övervägdes enbart Git/YAML för driftval, enbart nya loggar med
försöks-id, manuella ledningseskaleringar och att vänta ut alla körningar
före policybyte. Rekommendationerna valdes i samtliga fall.

**Konsekvenser:**
- OC-0:s dokument- och designleverans är klar. OC-1–8 och 3b-9 är fortsatt byggarbete med underlagets beroenden och acceptansfall.
- Ingen kod, migration, extern tjänst, databasroll eller runtimepolicy aktiveras genom beslutet. Dagens YAML/env gäller tills övergången är implementerad och verifierad.
- Måttadaptrar och kontrollregler verifieras av respektive ägare. Beslutet inför inga rättsliga trösklar eller löften om exakta kostnadshårdtak.
- Dokumentstatus och hänvisningar samordnas i projektplan, MASTER_CONTEXT, README, ATT_GORA, harness-, AI-, team- och BI-underlag. Ingen merge till main godkänns genom designbeslutet.

**Preciserar:** B-025:s roll-/reservpolicy, B-026:s körpolicy och teamingångar,
B-029:s gemensamma analysunderlag samt B-036:s operatörscentral. B-017/B-028:s
domänvägar och B-037:s verksamhetsdrivna byggordning består.

---

### B-037 | 2026-10-25 | Verksamhetsdrivet AI-native tjänstepensionsföretag

**Beslut:** Operatören godkände beslutstexten i `02_system/bolagsvision_beslutsforslag.md` i chatten 2026-10-25. Följande gäller för fortsatt arbete:

1. **Verksamheten styr.** Arkitektur, datamodeller, gränssnitt och prioriteringar
   utgår från företagets verksamhetsbehov, sammanhängande processer och kontroller.
   Agentteam utför arbete genom gemensamma verktyg, med tydliga mandat, spårbarhet
   och mänskliga beslut där det krävs. Produktscope ITP1 ålderspension och sandbox
   med fiktiva kunder och kapital består.
2. **Generell regeländringsförmåga.** Företaget ska kunna upptäcka och tolka
   relevanta lag-, föreskrifts- och avtalsändringar, bedöma konsekvenser och
   förbereda, genomföra och följa upp godkända åtgärder. Bedömningen kan omfatta
   produktregler, villkor, bestånd, beräkningar, system, processer, styrdokument,
   rapportering och kommunikation. Den aktuella ändringen avgör vilka delar
   som berörs. En parameterändring täcker bara en del av denna förmåga.
3. **Demonstrationer visar byggda förmågor.** Regeländringsscenariot är ett av
   flera möjliga exempel att visa när företagets förmågor finns. Ett bestämt
   scenario får inte styra företagets utformning eller ges egen prioritet i
   byggordningen. Ingen hårdkodad demo-knapp eller förutbestämd demoberättelse
   ska byggas in i ordinarie arbetsytor. Vanliga åtgärder för att starta och
   följa verksamhetsuppdrag och flöden ska finnas enligt respektive mandat.
4. **Test och visning avgränsas.** Fiktiva scenariokällor, särskilda testbestånd,
   skriptade modeller och visningsmanus hålls avgränsade från verksamhetslogiken.
   Återanvändbar infrastruktur från tidigare arbete behålls. Byggda funktioner
   verifieras löpande på relevanta normal- och avvikelsefall; en lyckad visning
   bevisar inte att hela verksamhetsförmågan är färdig.

**Motivering:** Ett hypotetiskt fungerande företag behöver kunna hantera löpande
arbete och varierande händelser. Ett utvalt exempel kan visa resultatet men
ger inte ett tillräckligt underlag för företagets arkitektur eller prioritering.

**Relation till tidigare beslut:** Preciserar B-024:s programvision och B-035:s
roll som avgränsad första implementation. B-035:s tidigare demo som första mål
ska inte styra fortsatt bolagsbygge. B-036:s gemensamma plattform och teamområden
består och används för ordinarie verksamhet. Tidigare beslut bevaras i loggen.

**Konsekvenser:**
- MASTER_CONTEXT §1 och berörda planer utgår från verksamhetsbehov; ett visningsscenario har ingen egen prioritet i byggordningen.
- Verifiering av byggda funktioner skiljs från senare visningsmanus. Scenariobundet teststöd behöver avgränsas före integration i ordinarie arbetsytor.
- Beslutet ändrar ingen körkod, databas, produktregel, behörighet eller godkännandegräns. Tidigare beslut bevaras i loggen.

---

### B-036 | 2026-10-25 | En plattform med teamområden och operatörscentralen som nav

**Beslut:** Operatören godkände inriktningen i chatten 2026-10-25 och bad om att beslutet loggas.

1. **En plattform.** Bolagets gränssnitt är en gemensam webbplattform med operatörscentralen som startsida och ett område per team, inte en app per team.
2. **Bara teamets egen agent.** I ett teamområde nås bara teamets egen agent. Handläggar-UI:t är försäkringsteamets område, med handläggaragenten.
3. **Flöden från centralen.** Flöden över flera team, först regeländringsflödet, och produktparametrarna startas och drivs från operatörscentralen. `/floden` och `/parametrar` i handläggar-UI:t är tillfälliga. Flödena når motorn genom adaptern `FlowConsole` och behöver inte styrvägens autentisering.
4. **Självständiga agenter.** Agenter får ta uppdrag självständigt, till exempel handläggaragenten när ett ärende registreras. Mandat och budget är desamma som när en människa startar dem, och skrivningar godkänns i kön.

**Motivering:**
- Ett gränssnitt per verksamhetsområde ger tydliga behörighetsgränser.
- En regeländring är ett bolagsbeslut på ledningsnivå och kör compliance och aktuarie, inte handläggaragenten.
- En plattform undviker dubblerad inloggning, design och drift.

**Övervägda alternativ:** *Separata appar per team* – hårdare gränser, men dubblerad inloggning, design och drift. Avvisat. *Flöden kvar i handläggar-UI:t* – fungerar tekniskt, men blandar handläggning av enskilda försäkrade med bolagsbeslut och andra teams agenter. Avvisat.

**Konsekvenser:**
- OC-7 (flöden och produktparametrar) och OC-8 (plattform och teamområden) i projekt 10.
- F5-7 (självständiga ärendekörningar) och en bakgrundsarbetare för agentkörningar i harness.
- `/floden` och `/parametrar` flyttar från handläggar-UI:t till centralen.
- Uppdaterat: `projekt/10_operatörscentral/PROJEKTPLAN.md`, `operatörscentral.md`, `handläggar-ui.md`, `agentekosystem.md`, `flaggskeppsflöde.md` och ATT_GORA.

**Preciserar:** B-017 (människa som fullständig operatör), B-026 (agentekosystemet), B-033 (val D, synkrona körningar, kompletteras med självständiga) och B-035 (UI-sidorna `/floden` och `/parametrar`).

---

### B-035 | 2026-10-25 | Fas 3c: flödesmotor, parametrar som data och en minimal flaggskeppsdemo

**Beslut:** Operatören godkände beslutsförslaget `02_system/flaggskeppsflöde.md` i chatten 2026-10-25, med valen A–L enligt rekommendationerna, och bad om att beslutet loggas. Fas 3c byggs med en minimal flaggskeppsdemo som första mål:

1. **Scenario:** en fiktiv ändring där ordinarie ITP1-premie betalas till och med månaden före 67 år i stället för 66, för premiemånader från 2027-01-01 (val A). Källan är en märkt simuleringskälla, `K-SIM-ITP-2027`, i källregistret och `04_regulatoriskt/03_bevakning/` (val L).
2. **Parametrar som versionerad data:** värden som styr premieberäkningen (premieålder, premiesatser, brytpunkter) lagras i tabellen `product_parameters` med giltighetsintervall, produktregel, källa och beslut. Premiemotorn tar parametrarna som indata och tjänstelagret slår upp dem per premiemånad. Ändringar görs med `schedule_product_parameter_change` (`APPROVAL`) och dras tillbaka med `withdraw_product_parameter_change` (`HUMAN_ONLY`); läsning med `get_product_parameters` (`AGENT`) (val B).
3. **Aktiveringen** läggs av flödesmotorn som förslag under compliance-agentens identitet, länkat till tolkningskörningen, och godkänns i `/godkannanden` (val C).
4. **Ordning:** tolkning → grind → beståndsinsikt → grind (regelbeslut) → operatören för in regeltexten → aktivering → verifiering i systemet (val D). Compliance skriver bara utkast; operatören för in regeltexten (val H).
5. **Flödesmotorn** får egna tabeller i harness – `flows`, `flow_steps` och `flow_gate_decisions` – utanför försäkringstjänstelagret. Grindar binder hashen av det underlag som godkänts (val E). Agentsteg körs synkront när operatören klickar (val F). Körjournalen förblir JSONL och länkas via `run_id` (val J).
6. **Team och poddar:** `compliance` och `aktuarie` med gatewayerna `regelverk` (läsning), `dokument` (utkast) och `bestand` (aggregat i betrodd kod med undertryckning av celler under 10).
7. **Data:** aggregattjänsten provas först i demo och `svc_test` med simulerad roll; operatören skapar `agent_aktuarie` före skarp demo i Lakebase (val I). Demobeståndet utökas med en fiktiv äldre kohort födda 1959–1962, först i demo och `svc_test`, i Lakebase efter backup och OK (val K).
8. **Delegering mellan team (3c-1)** byggs efter demon (val G). Utvecklings- och kommunikationsteamen ingår inte i demon.

**Motivering:**
- Den kortaste vägen till ett visbart flöde från regelverksändring till produktion med människa i loopen.
- Premieåldern och satserna är i dag konstanter i koden, så en antagen regeländring kan bara nå produktion genom en kodändring. Parametrar som data stänger den luckan utan att agenter får ändra kod eller gällande dokument.
- Grindar som binder underlaget gör varje mänskligt beslut spårbart till exakt det som granskades.

**Övervägda alternativ:**

*IBB 2027 som demo* (förslaget i `kallandringar.md`) – minst bygge, men ingen produktregel ändras. *Höjd premiesats under brytpunkten* – berör alla aktiva direkt men är ett avtalsval snarare än nationellt regelverk. Båda kan köras i samma flöde senare.

*Behåll konstanterna och låt utvecklingsteamet ändra koden* – det fullständiga flaggskeppet, men kräver isolerad patch- och releasemiljö. Senare.

*Flödesoperationer i tjänstelagret* – en logg, men blandar verksamhetsområden (`harness.md` §4.3). Avvisat.

*Bygga delegering före demon* – byggordningen i `agentekosystem.md` §12, men demon behöver bara team i följd. Senare.

**Konsekvenser:**
- Byggsteg 3c-P1, 3c-P2, 3c-G, 3c-B, 3c-T, 3c-2, 3c-3 och 3c-V enligt förslagets §11, därefter 3c-1.
- Nya tabeller med migrationer mot Lakebase först efter backup och operatörens OK (AGENTS.md §4.5).
- `databasschema.md`, `tjänstelager.md`, `harness.md`, `agentekosystem.md`, `handläggar-ui.md`, skillkatalogen och operationsförteckningen uppdateras när respektive steg byggs.

**Preciserar:** B-016 (flöden), B-026 (agentekosystemet) och B-028 (tjänstelagret).

---

### B-034 | 2026-10-24 | Digital klarhet som bolagets gemensamma grafiska design

**Beslut:** Operatören valde i chatten 2026-10-24 förslaget **Digital klarhet**
efter en jämförelse av fyra grafiska riktningar och bad uttryckligen att
designspråket sparas i projektet och valet förs in i beslutsloggen.

1. Digital klarhet är bolagets gemensamma grafiska riktning för hemsidor,
   kundportal, handläggargränssnitt, rapporter, dokumentation och presentationer.
2. Uttrycket bygger på indigo, ljusa innehållsytor, DM Sans, tydlig typografisk
   hierarki och mjukare former. Mörka indigoytor kan användas i presentationer.
3. Designgrunden dokumenteras i `06_design/designsprak.md`, med den valda
   visuella referensen i `06_design/digital_klarhet.html`. Första gemensamma
   designvärden finns i `src/design/digital_clarity.tokens.json`.
4. Kommande mallar och gemensamma dokument-/presentationsskills återanvänder
   samma grund oavsett team. Innehåll och detaljnivå anpassas till uppgiften.
5. Införandet sker stegvis. Befintliga gränssnitt anpassas när de vidareutvecklas;
   teknisk webbarkitektur och övrig byggordning består.

**Motivering:**
- Operatören föredrog Digital klarhet bland Nordisk precision, Redaktionell
  elegans, Digital klarhet och Arkitektonisk minimalism.
- Bolaget behöver ett professionellt, modernt och sammanhållet uttryck i alla
  kanaler, även när olika människor eller agenter producerar materialet.
- En dokumenterad grund med gemensamma designvärden minskar risken att varje
  gränssnitt, rapport och presentation får egna stilar.

**Konsekvenser:**
- Designspecifikation v1.0, tokenfil och visuell referens sparas i repot.
- MASTER_CONTEXT, README, agentekosystemets dokumentationsförmåga och ATT_GORA
  hänvisar till den valda grunden.
- Produktionsmallar, gemensamma skills, fullständigt logotyppaket och införande
  i befintliga ytor återstår. Referensen innehåller endast exempeldata.
- B-012 (Markdown som arbetsformat), B-015 (mappstruktur), B-026 (delade poddar)
  och B-029 (Databricks-dashboard) kvarstår; inga externa publiceringar eller
  ändringar i det aktiva handläggargränssnittet görs genom detta beslut.

---

### B-033 | 2026-10-24 | Ärenden (`cases`) som handläggaragentens arbetsenhet och mandat (Fas 5)

**Beslut:** Operatören godkände beslutsförslaget `projekt/01_ärendehantering/ARENDEN_BESLUTSFORSLAG.md` i chatten 2026-10-24, med valen A–H enligt rekommendationerna, och bad om att beslutet loggas. Ärenden införs i försäkringssystemet:

1. **Tabellen `cases`** med typ, status (`open`, `in_progress`, `waiting_approval`, `waiting_info`, `closed`), utfall (`approved`, `rejected`, `supplement_requested`, `manual_review`, `no_action`), berörd försäkrad, försäkring och arbetsgivare, period, kanal, mottagningsdag, referens, tidsfrist och typens uppgifter. Ärendenumret `CASE-NNNNNN` är det som står i `case_id` i tjänstelagrets kontext, godkännandekö och händelselogg.
2. **Historiken** står i `operation_events` via `case_id`; ingen separat händelsetabell (val A).
3. **Typens uppgifter** lagras i `details` (JSONB) och valideras mot en Pydantic-modell per typ (val F). Första och enda typen i v1 är `salary_report` (val C).
4. **Operationer i tjänstelagret:** `create_case`, `list_cases`, `update_case_status` och `close_case` är `HUMAN_ONLY`; handläggaren skapar ärenden i UI:t (val B). `get_case` är `AGENT` och når bara körningens ärende (val G). Agenten kan inte skapa, ändra eller stänga ärenden; harness skriver status efter en körning som systemaktör.
5. **Ärendet är agentens mandat.** Resursmandatet byggs ur ärendet (`scope_for_case`): dess person, försäkringar och arbetsgivare och högst 24 månader. En körning gäller ett ärende.
6. **Första flödet, nytt löneunderlag:** handläggaren registrerar ärendet och startar agenten med en knapp; körningen går synkront i UI:t (val D). Agenten läser, räknar och föreslår registrering. Handläggaren godkänner i kön och stänger ärendet; agentens sammanfattning efter beslutet är en valfri fortsättning (val E).
7. **Demoläget.** Agenten får köras mot UI:ts demobestånd med simulerad databasroll, tydligt märkt (val H).

**Motivering:**
- Agenten behöver en avgränsad arbetsenhet med strukturerade uppgifter i stället för fri text, och handläggningen behöver status och utfall.
- Mandatet ur ärendet gör kundscopet spårbart till ett registrerat underlag.
- Spåren finns redan (`case_id` i kö och logg), så bara tabellen och operationerna tillkommer.
- Utfallen följer regelpaketets ingång (godkänd, avslagen med regelgrund, komplettering, manuell prövning), och avslag och negativa beslut avgörs av handläggaren (PR-ITP1-031).

**Övervägda alternativ:**

*Egen tabell `case_events`* – mer läsbar historik i UI:t, men en andra logg att hålla i synk med `operation_events`. Avvisat i v1.

*Agenten skapar ärenden som förslag, eller automatisk import av arbetsgivarfil* – kräver filformat och inkommande kanal. Senare.

*Agenten startas automatiskt eller i en bakgrundsarbetare* – behövs för flera användare och för att kunna avbryta pågående modellanrop (`harness.md` §6.3). Senare.

*Egna kolumner eller tabell per ärendetyp* – starkare databaskontroll men en schemaändring per ny typ. Avvisat.

*Ärendets uppgifter i uppdragstexten i stället för verktyget `get_case`* – uppgifterna skulle bli fri text i stället för strukturerat verktygssvar. Avvisat.

**Konsekvenser:**
- Byggsteg F5-1–F5-6 enligt förslagets §7: tabell och migration, operationer, harness (`scope_for_case`, `case_number` i resurskontrollen, uppdragsmall), UI-sidor `/arenden`, rättigheter för `agent_forsakring` på `cases` och skarp verifiering i Lakebase, röktest av hela flödet.
- Schemaändringen körs mot Lakebase först efter backup och operatörens OK (AGENTS.md §4.5).
- `databasschema.md`, `tjänstelager.md`, `harness.md`, `handläggar-ui.md`, skillkatalogen och operationsförteckningen uppdateras när respektive steg byggs.
- Ärendetyperna `complaint` och `general`, inkommande kanaler, regelstyrda ärenden (PR-ITP1-017), bakgrundsarbetare, besked till kund och lagringspolicy för ärendenas uppgifter läggs i ATT_GORA.

**Preciserar:** B-020 (handläggar-UI före kundportal), B-026 (handläggaragenten) och B-028 (tjänstelagret).

---

### B-032 | 2026-10-12 | Tjänstelagrets operationer för anslutning, stamdata och arbetsgivare (Fas 4)

**Beslut:** Operatören godkände beslutsförslaget `projekt/01_ärendehantering/OPERATIONER_BESLUTSFORSLAG.md` i chatten 2026-10-12. Modellvalen A–D följde rekommendationerna, och operatören bad om att beslutet loggas. Tjänstelagret (B-028) utökas för handläggar-UI:t (Fas 4) med följande operationer:

1. **`enroll_insured_person`** (`write`, PR-ITP1-012/013, `APPROVAL`). Ansluter en ny anställd. Den försäkrade, en försäkring, förmånen ålderspension och läget `premium_paying` skapas i en transaktion. Försäkringens `signed_date` och `start_date` sätts till den dokumenterade ITP1-tillhörighetsdagen. En person under 25 år ansluts med `premium_paying` från tillhörighetens start, och ordinarie premie börjar i 25-årsmånaden (val A). Anslutningen skapar ingen premie och skickar inget försäkringsbesked.
2. **`update_current_salary`** (`write`, ingen produktregel, `HUMAN_ONLY`). Aktuell lön på personen är stamdata och hålls isär från pensionsmedförande lön (PR-ITP1-014, B-030). Ändringen skapar varken löneunderlag eller premie (val C).
3. **`update_contact_details`** (`write`, PR-ITP1-031, `HUMAN_ONLY`). Gäller e-post och telefon. Namn och personnummer ändras inte här.
4. **`register_employer`** (`write`, PR-ITP1-012, `HUMAN_ONLY`) och **`list_employers`** (`read`, `AGENT`, utan kontaktpersoner). Ändring av arbetsgivarens uppgifter skjuts upp (val D).
5. **Blockeras med skäl och regel** (val B):
   - återanställning och arbetsgivarbyte, eftersom anställningshistorik saknas;
   - anslutning av VD, ägare, utlandsanställd eller den som avstått, som kräver uttryckligt beslut;
   - framtida datum;
   - anslutning från 66 år (PR-ITP1-016).
6. **Ingen schemaändring.**

**Motivering:**
- Handläggar-UI:t får bara anropa tjänstelagret (B-028), och de här åtgärderna behövs för vardaglig handläggning.
- Modellen bär operationerna utan schemaändring. Det som kräver anställnings- eller lönehistorik blockeras i stället för att skriva över data.
- Om aktuell lön blandades ihop med pensionsmedförande lön skulle premieunderlaget bli fel, och det avvisade B-030 redan.
- Byte av kontaktuppgifter och nya försäkringstagare är känsliga respektive avtalsmässiga. De avgörs av en människa tills det finns verklig autentisering och en produktregel.

**Övervägda alternativ:**

*Blockera anslutning under 25 år, eller införa ett nytt läge före premieåldern* – den första varianten strider mot PR-ITP1-012, där avtal får registreras före premieåldern. Den andra kräver schemaändring utan motsvarande nytta, eftersom premiemotorns åldersfönster redan ger noll premie. Avvisat.

*Skriva över arbetsgivare och datum vid återanställning* – historiken skulle tappas. Avvisat.

*Ge aktuell lön en egen regel så att agenter kan uppdatera den* – kräver en dataregel från delprojekt 4. Avvaktar.

**Konsekvenser:**
- Åtkomstregistret har fått fem rader och förteckningen `tjänstelager_operationer.md` är genererad om. Stödda och blockerade fall står i `02_system/tjänstelager.md` §9.2 och sidorna i `02_system/handläggar-ui.md`.
- **Verifierat 2026-10-12.** Testat mot SQLite och mot den isolerade Postgres-databasen `svc_test`, inklusive samtidiga anslutningar. Därefter skarpt i Lakebase efter backup `backups/20261012T193537Z`, med verifieringsposten AL-000499.
- **Läsoperationer för kön och loggen.** I samma leverans byggdes `list_approval_requests`, `count_approval_requests` och `get_operation_events`, alla `HUMAN_ONLY`. Det skedde inom ramen för Fas 4: listor och sökningar i UI:t ska vara läsoperationer med rad i registret.
- **Följdpunkter i ATT_GORA:**
  - anställningshistorik
  - lönehistorik för aktuell lön
  - namnbyte
  - ändring och avslut av arbetsgivare
  - försäkringsbesked vid anslutning
- Genomfört i commits `7f6cb34`–`244d58a` på branch `claude/handlaggare-ui-v1-1fa1e7`.

**Preciserar:** B-028 (tjänstelagrets operationer och registret) och B-030 (skillnaden mellan aktuell lön och löneunderlag).

---

### B-031 | 2026-10-12 | Produktpaket PR-ITP1 v1.0 infört, gäller från 2026-11-01

**Beslut:** Operatören antog i chatten 2026-10-12 det samlade införandeförslaget i `projekt/04_produktregelverk/PAKET_BESLUTSFORSLAG.md` (”ja”). Artificiellalectas produktunderlag för traditionell ITP1 ålderspension fastställs som produktpaket PR-ITP1 v1.0:

1. **Innehåll:** produktregler PR-ITP1-001–034, försäkringsvillkor v2.0, aktuariell grund v1.0 och parameterregistret. Endast ålderspension utan efterlevande- eller återbetalningsskydd erbjuds. B-002, B-003, B-021, B-022 och B-027 består.
2. **Grunder:** SIM-G-2026-01 (garanti), SIM-B-2026-01 (utbetalning) och SIM-R-2026-01 (arvsvinst): SCB:s dödsrisker 2025, unisex 50/50, 1,5 % årlig förbättring, 20 % extra livslängdsmarginal för garanti och utbetalning, noll nettoränta och explicit oändlig högålderssvans. Grunderna är bestämda simuleringsantaganden, inte professionellt kalibrerade marknadstariffer.
3. **Produktval:** de val som listas i paketförslagets tabell, bland annat tidigaste uttag månaden efter 55 år med pensioneringsprövning före 66, minst 60 månaders tidsbegränsad utbetalning, högst tre deluttag, paus i hela månader utan avgift, utbetalning första bankdagen efter pensionsmånaden, arvsvinst bara av faktiskt frigjort kapital, och att bolaget finansierar garantiunderskott med separat bokfört eget kapital.
4. **Giltighet:** paketet gäller nya produktbeslut och händelser i simuleringen från **2026-11-01**. Till dess är reglerna *kommande*. Äldre transaktioner skrivs inte om; importerad rätt behåller sin ursprungsgrund. SIM-HIST används bara vid separat, uttryckligt beslutad omgenerering av ett märkt syntetiskt scenario.
5. **Registrering:** raden `**Införandebeslut:** B-031 | **Gäller från:** 2026-11-01` i `01_domän/produktregler/README.md`. Tjänstelagret (`services/rules.py`) läser raden, så att inga PR-filer behöver godkännas separat.

**Motivering:**
- Paketet är ett sammanhängande kontrakt; att anta det som helhet undviker motsägelser mellan delvis godkända regler (PR-ITP1-032).
- Tjänstelagret kräver godkända och giltiga produktregler innan agenter får röra skrivande operationer (B-028). Utan införande hade skrivoperationerna förblivit *endast handläggare* för agenter oavsett registret.
- 2026-11-01 är den dag villkor v2.0, aktuariell grund och leveranskontrollens räkneexempel utgår från. Ett datum framåt ger en tydlig gräns mot den genererade historiken 2023–2026.

**Övervägda alternativ:**

*Gälla från beslutsdagen* – snabbare, men bryter mot dokumentens datum och räkneexemplen. Avvisat.

*Godkänna regel för regel* – reglerna förutsätter varandra (bland annat premie-, pensions- och betalningsförlopp), och delvis godkända paket kan ge motsägelser. Avvisat.

**Konsekvenser:**
- Från 2026-11-01 gäller registrets nivåer för agenter: `register_salary_report` och `set_policy_paid_up` blir `APPROVAL`, `correct_premium_transaction` förblir `HUMAN_ONLY`. Före dess är reglerna *kommande* och skrivningarna *endast handläggare* för agenter. Handläggare påverkas inte (B-017). Inga agenter är byggda än, så ändringen märks först med harness (Fas 3b).
- Händelseloggen anger från och med nu att paketet är infört genom B-031.
- Beslutet ändrar ingen kod, inget databasschema och inga befintliga data. Regelstyrda operationer (uttag, paus, garanti, pensionsbelopp, avslut) är fortfarande obyggda; reglerna är nu godkända specifikationer för det bygget.
- Ingen verklig produkt lanseras. Professionell tariff-, bestånds- och solvensvalidering och verkligt tillstånd hör till separata verksamhetsprocesser.
- Den genererade förteckningen `02_system/tjänstelager_operationer.md` beror på dagens datum och genereras om 2026-11-01 (ATT_GORA).
- Status är uppdaterad i paketets README, villkoren, den aktuariella grunden, paketförslaget, delprojekt 4:s plan, MASTER_CONTEXT, ATT_GORA och tjänstelagrets dokumentation.

**Preciserar:** B-027 (garantimodellen, vars tariff och införande nu är beslutade genom SIM-G-2026-01) och B-028 (regelgolvet för agentåtkomst). B-021:s villkor v1.0 ersätts av v2.0 från 2026-11-01; B-021:s förenklingar består.

---

### B-030 | 2026-10-11 | Tjänstelagrets första skrivoperationer: löneunderlag, fribrev och premierättelse (Fas 1f T3)

**Beslut:** Operatören valde modell och avgränsning för de första skrivoperationerna i tjänstelagret (B-028) i chatten 2026-10-11 och bad att beslutet loggas.

1. **Löneunderlag.** `register_salary_report` ersätter den planerade `register_salary_change` och skriver till en ny tabell `salary_reports`. Tabellen innehåller pensionsmedförande lön (PR-ITP1-014) per person, arbetsgivare och utbetalningsmånad. Den är append-only och versionerad: en rättelse är en ny version som pekar på den den ersätter. En uttryckligen rapporterad noll skiljs från en saknad rapport. Underlaget hålls isär från aktuell lön på personen och från premien. Registreringen skapar ingen premie och räknar inte om gamla premier.
2. **Fribrev.** `set_policy_paid_up` registrerar arbetsgivarens avanmälan (anställningens sista dag) och fribrev från dagen efter, i samma transaktion och i befintlig `policy_states`. Operationen gäller bara försäkringar vars pension inte har startat, och den tillåter ingen framtidsdatering.
3. **Premierättelse.** `correct_premium_transaction` bevarar ursprungsraden och skapar en länkad `adjustment`-rad via den nya kolumnen `premium_transactions.corrects_transaction_id`. Premien räknas om med premiemånadens IBB. Operationen stöder ej mottagen premie och tillägg på mottagen premie. Minskning av redan mottagen premie blockeras tills kapitalandel och historisk garantidel spåras. Operationen är *endast handläggare* (`HUMAN_ONLY`).
4. **`terminate_policy` skjuts upp.** Slutavräkning (PR-ITP1-027) och dödsfallsavräkning (PR-ITP1-010) byggs med pensions- och betalningsmotorn, inte som en lägesändring.
5. **Verifiering.** Postgres-specifika tester körs mot en isolerad testdatabas, `svc_test`, i Lakebase-projektet. Migrationen mot Lakebase körs efter granskning. Inget skrivprov görs mot beståndet.

I åtkomstregistret är `register_salary_report` och `set_policy_paid_up` `APPROVAL`. Genom B-028:s golv är de ändå `HUMAN_ONLY` för agenter tills PR-ITP1 v1.0 är infört.

**Motivering:**
- PR-ITP1-014 avser faktiskt utbetald lön per månad. En avtalad lön från ett visst datum är inte pensionsmedförande underlag, och PR-ITP1-014/017 kräver versioner och uttrycklig noll.
- Fribrev utan registrerat anställningsslut skulle ge motsägande data. Ett läge per försäkring kan inte uttrycka fribrev under pågående pension (UTTAG_GEMENSAMT), så avgränsningen hindrar att pensionsrätten skrivs över.
- En kolumn ger en uttrycklig länk mellan rättelse och ursprung som databasen kan säkra, och den skyddar mot dubbel rättelse. Återtag av mottagen premie kräver underlag som modellen saknar (PR-ITP1-019 p.3, PR-ITP1-020). Det är bättre att blockera än att gissa en andel av dagens kapital.
- Ett avslut genom att sätta läget `terminated` skulle kunna dölja kapital och uppkomna anspråk.

**Övervägda alternativ:**

*Bara aktuell lön på personen* – det är inte underlag enligt PR-ITP1-014, och utan produktregel hade operationen blivit `HUMAN_ONLY`. Avvisat.

*Bara lägesändring för fribrev* – anställningen hade sett ut att fortsätta. Avvisat.

*Separat premieläge nu* – korrekt, men hör ihop med uttagsmodellen och tas där.

*Länk bara i `calculation_basis`* – ingen schemaändring, men länken kan inte säkras i databasen. Avvisat.

**Konsekvenser:**
- `databasschema.md` §8 och §8b och `tjänstelager.md` §6.1 och §9.1 (stödda och blockerade fall) är uppdaterade. Den genererade förteckningen `tjänstelager_operationer.md` visar effektiv agentnivå per operation.
- Migrerat i Lakebase 2026-10-11 efter backup `20261011T151353Z`. Det gjordes med det kontrollerade skriptet `scripts/migrate_t3_schema.py` och inte med Alembic, som `databasschema.md` §12 planerade. Alembic föreslås som ett eget steg.
- Godkännandets transaktionsgräns rättades i samma leverans: en transaktion per anrop, utan schemaändring.
- ATT_GORA följer upp separat premieläge, premie ur löneunderlag, `terminate_policy` och ett godkännandegränssnitt för handläggaren.
- Genomfört i commits `a17a174`–`4419bb4` på branch `claude/service-layer-write-ops-7c7602` och mergat till main.

**Preciserar:** B-028 (T3:s operationer). B-022:s försäkringsmodell kvarstår.

---

### B-029 | 2026-10-11 | Databricks AI/BI-dashboard med gemensamma mått och Genie för insikter

**Beslut:** Operatören godkände inriktningen i chatten 2026-10-11 och bad att den sparas i beslutsloggen.

1. Bolagets dashboard byggs i Databricks AI/BI. Den används först direkt i Databricks och kan senare bäddas in som en flik i operatörsgränssnittet.
2. Ett gemensamt, granskat analysunderlag med definierade vyer och mått försörjer dashboarden, Genie/agentfrågor och kontrollerade rapporteringsunderlag. Definitionerna ska versionshanteras och vara spårbara till källa, datum/period och beräkningsgrund.
3. Försäkringssystemet levererar bestånd och betalningar, kapitalförvaltningen levererar kapitalvärden och aktuariella beräkningar levererar bland annat FTA, åtaganden och riskmått. Dashboardens frågor och uppdateringar läser dessa underlag; de ersätter inte beräkningsmotorerna.
4. Genie används för följdfrågor, undersökning och förklaring över det definierade underlaget. Bolagets agenter använder en behörighetsstyrd integration enligt tjänste-/skillarkitekturen. Genie Code kan hjälpa att föreslå vyer och dashboards; gemensamma definitioner granskas före publicering.
5. Scenarioverktyg beräknar och sparar resultat med antaganden och version, varefter dashboarden kan jämföra bas och scenario och Genie hjälpa till att förklara effekten. Regeländring är ett av flera användningsfall för denna förmåga.
6. Formell rapportering använder kontrollerat underlag för en bestämd period och mottagare. Granskning och operatörens godkännande krävs före extern inlämning enligt befintliga regler.

**Motivering:**
- En gemensam grund ger samma betydelse åt nyckeltal i dashboard, agentsvar och rapporter.
- Databricks kan hantera analysfrågor och visualiseringar, så projektet kan fokusera på datakvalitet, beräkningar och användbara insikter.
- Genie ger möjlighet att undersöka förändringar och ställa följdfrågor utöver fördefinierade diagram.
- Återanvändbar analys och rapportering stödjer bolagsvisionen bättre än fristående verktyg för enskilda regelscenarier.

**Konsekvenser och kvarstående frågor:**
- Projekt 2 äger BI-inriktningen; detaljerade dashboardmått beskrivs som förslag i `projekt/02_bi_insikter/DASHBOARD_DESIGN.md`.
- Funktioner, behörigheter, kostnader, SQL Warehouse och Genie-stöd verifieras i den faktiska Databricks-miljön före implementation. Beslutet skapar inga konton eller resurser.
- Direkt läsning kontra historiska ögonblicksbilder, datamodell, metric views, uppdateringsfrekvens, agentintegration och inbäddningslösning preciseras i fortsatt design. B-009/B-025 och B-028 kvarstår; teknisk Genie-integration ska hantera relationen till dessa principer.
- FTA-/riskgrunder, tillämpliga kapitalkrav, konsolideringsmodell, rapportmottagare och leveransformat beslutas separat. Saknade beräkningar visas som ej beräknade, inte som noll.
- Det befintliga IBB-verktyget är ett avgränsat scenarioexempel, inte hela BI-arkitekturen. Ingen Databricks-dashboard eller Genie-integration är driftsatt genom detta beslut.

**Preciserar:** Den öppna BI-arkitekturfrågan i B-024. Produktscope och byggordning ändras inte.

---

### B-028 | 2026-10-11 | Byggordning och tjänstelager: försäkringssystem före agentlager, en väg in för människor och agenter

**Beslut:**
1. Byggordningen blir: försäkringssystemets kärna (Fas 1 inkl. tjänstelagret, Fas 1f) → handläggar-UI (Fas 4) → agentlagret (harness, Fas 3b, därefter handläggaragenten, Fas 5) → delegering och flöden (Fas 3c). Kapitalförvaltningen (Fas 2) går parallellt. Fasnumren behålls.
2. Alla operationer mot försäkringssystemet går via ett gemensamt tjänstelager (`src/services/`) som används av handläggar-UI:t, agenter (via skills i harness) och skript. Varje operation deklarerar indatamodell, typ (`read`/`compute`/`write`/`external`), produktregler den implementerar och PII.
3. Agentåtkomst per operation i tre nivåer: `AGENT` (agent får utföra), `APPROVAL` (agent får föreslå, handläggare godkänner) och `HUMAN_ONLY` (endast handläggare). Nivåerna anges i **ett centralt register** (`src/services/access_register.yaml`) så att de kan ändras på ett ställe utan att röra operationskoden; ändringar går via commit och merge. Effektiv nivå är den strängaste av registrets nivå och tre golv: operation som saknas i registret → `HUMAN_ONLY`; `external` → minst `APPROVAL`; `write`/`external` vars produktregler inte har granskningsstatus `godkänd` → `HUMAN_ONLY`. Verkställs i tjänstelagret vid varje anrop och i harness (`HUMAN_ONLY` visas aldrig som verktyg).
4. Godkännandekön och en append-only händelselogg (aktör, förslagsställare, godkännande, produktregler, motivering) ligger i tjänstelagret. Det justerar B-026, där harness skapade godkännandeärenden.
5. Tjänstelagret byggs i den tvärgående chatten; Codex fortsätter med produktreglerna i delprojekt 4. Regelspecifika operationer byggs när reglerna är godkända.

**Motivering:**
- Agentverktyg ska kapsla in operationer som redan finns och används av människor, inte gissade kontrakt – en harness byggd först hade bara haft premiemotorn att koppla in
- B-017: allt en agent kan göra ska handläggaren kunna göra – operationerna behöver finnas för människan först, och samma väg in ger samma spår
- Behörighet i strukturen: flaggan *endast handläggare* verkställs i tjänstelagret oavsett hur anropet kommer, inte bara i harness eller prompt
- Ett centralt register gör agentgränserna lätta att överblicka och ändra vid ett senare tillfälle, utan att leta i koden
- Kopplingen till regelstatus gör att agenter bara rör det som vilar på en godkänd produktregel – arbetet i delprojekt 4 styr direkt vad agenter får göra
- En implementation per affärsregel, spårbar till produktregel-id – grunden för flaggskeppsflödet regel → kod
- Händelseloggen ger BI (delprojekt 2) historik att analysera

**Övervägda alternativ:**

*Harness först (Fas 3b direkt efter AI-lagret)* – avvisat: bygger verktygskontrakt utan riktiga operationer.

*Flaggan bara i harness eller `ecosystem.yaml`* – avvisat: skyddar bara agentvägen; en felkopplad skill eller ett skript kunde kringgå den.

*Nivån i koden vid varje operation* – avvisat: spritt över många filer, svårare att överblicka och ändra.

*Två nivåer (tillåten/förbjuden)* – avvisat: förslag med godkännande behövs för vardagsärenden (t.ex. lönändring) så att agenter kan förbereda arbete utan att utföra det.

**Konsekvenser:**
- `02_system/tjänstelager.md`, ny sektion Fas 1f i `ATT_GORA.md` (T1–T4), fasplanen och `agentekosystem.md` §12 uppdaterade; ny designprincip MASTER_CONTEXT §3.8
- Handläggare får utföra alla operationer (B-017); registret kan senare utökas med handläggarroller om bolaget får fler personer
- Tjänstelagret läser produktreglernas granskningsstatus (`utkast`/`godkänd`/`ersatt`) ur `01_domän/produktregler/` – formatet ägs av delprojekt 4 och bör inte ändras utan att tjänstelagret anpassas
- Nya tabeller `operation_events` och `approval_requests` – dokumenteras i `databasschema.md` innan de skapas (AGENTS.md §4.5)
- Punkt 3 (registret och regelgolvet) tillkom vid operatörens godkännande av förslaget

---

### B-027 | 2026-10-11 | Premiebaserad garanti för traditionell ITP1-pension

**Beslut:** Operatören godkände garantiförslaget i chatten 2026-10-11 (”vi går på ditt förslag”). Den traditionella ITP1-produkten ska ha en intjänad pensionsgaranti. Hela den mottagna nettopremien är garantigrundande med 0 % nettoränta i garantitariffen. Garantin avser pensionsförmånen för avtalad plan, inte ett oföränderligt kontosaldo eller återbetalning till efterlevande.

Varje garantidel behåller sina ursprungliga antaganden. Ändrad uttagsplan ska ge en spårbar omräkning enligt en granskad aktuariell metod. Kapital, garanterad pension och möjligt rörligt pensionstillägg hålls åtskilda. Automatisk garantiförstärkning ingår inte i första modellen. Kapitalavgiften enligt B-021 och produktscope enligt B-002/B-022 kvarstår.

**Motivering:**
- Premiebestämdhet anger hur premien bestäms och utesluter inte en garanti i traditionell försäkring.
- En garantigrund på hela nettopremien ger ett begripligt produktval för simuleringen; nivån är bolagets val, inte ett här fastställt universellt ITP-krav.
- Versionsspårade garantidelar skyddar tidigare intjänande när antaganden för nya premier ändras.

**Konsekvenser:**
- Produktinriktningen är beslutad; `01_domän/aktuariell_grund.md` och PR-ITP1-008/009 är fortfarande modell-/regelutkast som kräver parameter- och riskgranskning före införande.
- Unisexdödlighet, livslängdsmarginal, högåldersmodell, utbetalningsgrund, kostnad/skatt, dödsfall/arvsvinster och underskottsfinansiering återstår.
- Giltighetsdag och behandling av befintlig mockhistorik beslutas separat. Beslutet skapar inte garantier retroaktivt och godkänner ingen databasändring eller driftsättning.
- §2.3 i villkorsversion 1.0 ska ersättas när en ny villkorsversion införs. Villkorstext och kvarstående införandekrav finns i `projekt/04_produktregelverk/GARANTI_BESLUTSFORSLAG.md`; ingen ny villkorsversion träder i kraft genom detta beslut.

**Förtydligar:** B-021:s traditionella sparform. Övriga produktavgränsningar och avgifter ändras inte.

---

### B-026 | 2026-10-11 | Agentekosystem: team med ledande agent som orkestrerare, skill-poddar som behörighetsenhet

**Beslut:**
1. Agenter organiseras i team per funktionsområde. Teamets orkestrerare är dess ledande agent – inga separata chefsagenter. Andra team och flöden når ett team via den ledande agenten; eskalering till compliance är alltid tillåten (B-011). Teamindelning: sju team (`forsakring`, `kommunikation`, `kapital`, `aktuarie`, `compliance`, `ekonomi`, `utveckling`) för de tio befintliga agenterna.
2. Skills paketeras i skill-poddar som är behörighetsenheten i körning: gemensam dataåtkomst, PII-klass, högsta sidoeffektsklass och ägarteam. Agenter får poddar, inte enskilda skills.
3. Varje skill deklarerar sidoeffektsklass (`read`/`compute`/`write`/`external`). `external` körs aldrig direkt av en agent utan blir ett godkännandeärende (§3.5).
4. Samverkan sker genom strukturerad delegering mellan ledande agenter och deterministiska flöden med persisterat tillstånd och godkännandesteg (B-016).
5. Modellval via roller per agent och flödessteg; nycklar per team via AI-lagret (B-025); poddar kan exponeras som MCP-servrar för operatören och externa AI-verktyg (B-017, B-024).

**Motivering:**
- Speglar avdelningar i ett riktigt bolag utan att bryta B-008 – ledande agent som orkestrerare ger ingen extra agent och ingen extra överlämning
- Behörighet ligger i struktur (monterade poddar, databasroller), inte i prompt (B-006/B-007)
- Spårbarhet och mänsklig kontroll: körjournal per körning, externa handlingar godkänns av operatören (B-016, §3.5)
- Samma förmågor för operatören och externa AI-agenter genom MCP-exponering (B-017, B-024)

**Övervägda alternativ:**

*Separat chefsagent per team* – fördubblar antalet agenter, lägger en överlämning med kontextförlust framför varje uppgift och bryter B-008. Avvisat.

*Behörighet per enskild skill* – tio agenter × alla skills blir ohanterligt att granska. Avvisat till förmån för poddar (enskilda skills kan fortfarande nekas).

*Kommunikationsagenten under `forsakring`* – tvingar andra team att gå via handläggaragenten för att nå utgående kanaler. Avvisat; kommunikation blir eget enagentsteam och bolagets enda väg ut.

**Konsekvenser:**
- Ramverket beskrivs i `02_system/agentekosystem.md`
- Byggordning: Fas 3b (agent-runtime v1: `ecosystem.yaml`, skill-register, poddar, agentloop, körjournal, godkännandekö) före Fas 5; Fas 3c (delegering + flödesmotor med persisterat tillstånd) inför flaggskeppsscenariot
- Skillkatalogen får en pod-kolumn när runtime byggs
- En egen Lakebase-roll för PII-poddar sätts upp av operatören när den första sådana podden byggs
- Öppna frågor (internrevision som eget team, lagring av journal och godkännandekö, format för agentdefinitioner) listas i `agentekosystem.md` §13
- Genomfört i commits `5de60bc` och `cdc1021` på branch `claude/ai-abstraktionslager-b69434`

---

### B-025 | 2026-10-11 | AI-abstraktionslager: egen tunn wrapper ovanpå officiella SDK:er

**Beslut:** AI-abstraktionslagret (B-009) byggs som en egen tunn wrapper i `src/ai/` ovanpå leverantörernas officiella SDK:er – Anthropic (Messages API) och OpenAI (Responses API). Agent- och skillkod anropar bara `ai`-paketet och väljer modellroll (`fast`/`standard`/`deep`), aldrig modell-ID. Rollerna mappas till modeller i `src/ai/ai_config.yaml`, var och en med reservmodell hos den andra leverantören. API-nycklar följer konventionen `<NYCKELVARIABEL>_<TEAM>` med den gemensamma nyckeln som reserv.

**Motivering:**
- LiteLLM: stort beroendeträd och en supply chain-incident på PyPI i mars 2026 (versioner som stal hemligheter) – lagret hanterar per definition våra API-nycklar. OpenAI-formatet som minsta gemensamma nämnare läcker Anthropic-specifika parametrar till anropande kod
- OpenRouter: tredje part i dataflödet för alla promptar (biträde, jfr B-006), avgift, ersätter direkta leverantörsnycklar
- Egen wrapper: ca 1 000 rader, bara officiella SDK:er som beroenden, nativa funktioner per leverantör, testbar med fejkleverantör, bygger vidare på agent-factory
- Två leverantörer motiverar inte ett bredare ramverk

**Övervägda alternativ:**

*LiteLLM (SDK eller proxyserver)* och *OpenRouter* – avvisade enligt ovan. Båda kan läggas till senare som adapter bakom samma gränssnitt utan att agentkod påverkas.

**Konsekvenser:**
- `src/ai/` med kanoniska typer, adaptrar, konfiguration, anropslogg (`logs/ai_calls.jsonl`) och 81 tester; specifikation och utvärdering i `02_system/ai_abstraktion.md`
- Beroenden `anthropic>=1.13,<2`, `openai>=3.28,<4`, `pydantic`, `pyyaml`; SDK:erna får bara importeras i `src/ai/providers/`
- Röktest mot riktiga API:er (`scripts/smoke_test_ai.py`) godkänt 2026-10-11: båda leverantörerna, strukturerade svar, verktygsloop och fortsättning hos andra leverantören mitt i en verktygsloop (kostnad ca 0,02 USD)
- Omprövas om fler än 3–4 leverantörer behövs eller om nycklar ska delas centralt av många användare
- Genomfört i commits `b9f1cac` och `37d4623` på branch `claude/ai-abstraktionslager-b69434`

---

### B-024 | 2026-10-11 | Programvision utökad till AI-native bolag + delprojektstruktur

**Beslut:**
1. Projektets vision utökas från att bara bygga produkten (ålderspension ITP1, B-002 oförändrat som produktscope) till att också bygga och visa upp ett **AI-native tjänstepensionsbolag** – en organisation där agentteam utför avdelningarnas löpande arbete, med ett **flaggskeppsscenario**: en regelverksändring tolkas till produktregler, produktregler produktionssätts i försäkringssystemet, och agenter tar fram en business insight om hur ändringen påverkar det befintliga beståndet.
2. Arbetet struktureras i åtta namngivna delprojekt (ärendehantering, BI & insikter, kundportal, produktregelverk, kapitalförvaltning, avdelningsfunktioner, kundchattbot, företagsöversikt – se `MASTER_CONTEXT.md` §4b). Agentekosystem-design (orkestrerare, skill-poddar, modellval/nycklar) är inte ett nionde delprojekt utan ett tvärgående arkitekturramverk alla delprojekt ska byggas enligt.
3. Delprojekt får en fysisk projektmapp i repo-roten (`projekt/<nr>_<namn>/`) med egen `PROJEKTPLAN.md` (scope, status, beroenden, öppna frågor). Redan påbörjade delprojekt (1 ärendehantering, 4 produktregelverk, 5 kapitalförvaltning) flyttar inte redan byggd dokumentation/kod dit – projektmappen pekar bara till var den befintliga grunden ligger. Ny kod för alla delprojekt läggs ändå i det centrala `src/`-trädet (B-015), inte i egna per-projekt-src-mappar.

**Motivering:**
- Karl vill kunna demonstrera ett strömlinjeformat, säkert flöde från nationell regelverksändring till produktionssatt systemändring och affärsinsikt – det kräver att fler funktionsområden (BI, kundportal, kapitalförvaltningsanalys, avdelningsfunktioner) faktiskt byggs, inte bara premiemotorn
- Fysisk mappisolering per delprojekt ger ett avgränsat uppdrag som kan ges till Codex eller en egen Claude Code-session utan att den behöver känna till hela repot
- Att inte flytta redan byggd kod/dokumentation undviker att riva upp fungerande Fas 1/Fas 2/regelverksarbete bara för att passa en ny mappkonvention
- Att göra agentekosystem-design till ett tvärgående ramverk istället för ett nionde delprojekt undviker cirkularitet (vem bygger det åt sig själv)
- Kod kvar i det centrala `src/`-trädet bevarar B-015:s princip om en enda importerbar paketrot – annars hade projektmapparna brutit mot den separationen

**Övervägda alternativ:**

*Bara dokumentera i ATT_GORA, ingen ny mappstruktur* – enklast, men ger inget fysiskt avgränsat uppdrag att lämna över till Codex/Claude Code. Avvisat.

*Flytta all befintlig kod/dokumentation in i de nya projektmapparna direkt* – mest konsekvent mappstruktur, men stor omstrukturering utan tillräcklig nytta just nu för redan fungerande delar (Fas 1/Fas 2). Kan omprövas senare om projektmapparna visar sig behöva äga mer än bara planeringsdokument.

**Konsekvenser:**
- `MASTER_CONTEXT.md` uppdaterat: ny programvision + flaggskeppsscenario (§1), ny delprojektöversikt (§4b), ny mappstruktur-post för `projekt/` (§7)
- `ATT_GORA.md` kompletterat med en mappning mellan befintlig fasplan och de nya delprojekten, utan att prioritetslistorna i övrigt ändrats
- Ny mapp `projekt/` med en `PROJEKTPLAN.md` per delprojekt (1–8)
- BI-arkitektur (delprojekt 2), kapitalförvaltningens analysgränssnitt (delprojekt 5) och agentekosystem-designen (ramverket) är uttryckligen öppna frågor som inte löses av detta beslut – de tas i kommande sessioner
- Redan genomfört i commit `9bbbc48` på branch `claude/att-gora-lista-innehal-da0702`

---

### B-023 | 2026-10-11 | Parallellt arbete mellan Claude Code och Codex + git-skrivningar tillåtna för agenter

**Beslut:**
1. En gemensam regelfil `AGENTS.md` införs för parallellt arbete mellan flera AI-verktyg (Claude Code/Cowork och Codex) i samma repo. Filen innehåller Codex-specifika arbetsregler (motsvarande `CLAUDE.md`) samt ett gemensamt avsnitt (§4) med regler för: branch per uppgift, uppdelning av arbete efter beroenden (inte bara filer/mappar), hantering av delade dokument (MASTER_CONTEXT/BESLUTSLOGG/ATT_GORA), synk mot main innan beroende uppgifter, databaskoordinering mot Lakebase, och integration till main. `CLAUDE.md` hänvisar till `AGENTS.md` i sin läslista (§1).
2. Regeln "inga git-skrivningar från Cowork-sandboxen" tas bort. Claude Code och Codex får köra `add`/`commit`/`push` på sin egen arbetsbranch utan att vänta på godkännande i förväg, och mergea in i `main` själva – men bara efter ett explicit muntligt OK från operatören i chatten för den specifika mergen. Force-push och historieomskrivning kräver fortfarande explicit instruktion per åtgärd.

**Motivering:**
- Karl vill jobba parallellt med Claude Code och Codex utan att de krockar, och utan att manuellt klippa-och-klistra git-kommandon för varje ändring – det bromsar ett projekt där målet är att vara snabbfotad
- Den gamla git-skrivningsregeln byggde på ett specifikt tekniskt problem i Cowork-sandboxens Linux-mount (stale lockfiler). Det är inte visat att samma begränsning gäller i andra miljöer, och ett verifieringsförsök i den aktuella Claude Code-miljön (commit + push + merge + push till main) visade inga problem
- Sandbox-scope (B-003) gör risken av en felaktig commit/merge låg jämfört med ett produktionssystem med verkliga konsekvenser
- Mänsklig kontroll bevaras där det är viktigast: main-merge kräver fortsatt explicit muntligt godkännande, destruktiva git-operationer kräver fortsatt explicit instruktion per åtgärd

**Övervägda alternativ:**

*Full autonomi även till main* – agenten hade mergat utan godkännande alls. Snabbast, men ingen mänsklig kontrollpunkt innan en ändring når main. Avvisat.

*Fortsatt manuell klipp-och-klistra för alla git-kommandon* – säkrast, men för långsamt med två parallella AI-verktyg.

**Konsekvenser:**
- `CLAUDE.md` och `AGENTS.md` uppdaterade och mergade till main (commit `ecefc17`)
- Codex-worktreen måste själv hämta in senaste main för att få de nya reglerna (se instruktion given till Codex samma dag)
- Om stale lockfiler eller korrupt index trots allt dyker upp i en specifik miljö: agenten stoppar omedelbart och flaggar, återställer inte den gamla regeln på eget bevåg

---

### B-022 | 2026-07-12 | Försäkringsmodell med förmåner och tillståndsperioder

**Beslut:** Försäkringsdatamodellen struktureras i tre nivåer med en parallell tidslinje:

1. **`policies` (försäkringar):** en person kan ha **flera** försäkringar. Tabellen bär identitet (försäkringsnummer, produktkod, tecknings- och ikraftträdandedatum) – **ingen statuskolumn**.
2. **`policy_benefits` (förmåner):** försäkringens innehåll modelleras som förmåner med egna start-/slutdatum, typspecifika parametrar (JSONB) och **egna premietransaktioner** (`premium_transactions.benefit_id`). I nuläget endast premiebestämd ålderspension (`retirement_dc`); TGL och familjeskydd är förberedda som typer.
3. **`policy_states` (lägen):** försäkringens läge över tid som tillståndsperioder (`premium_paying`, `paid_up`, `in_payout`, `payout_paused`, `terminated`) med `valid_from`/`valid_to`. Öppen rad = nuläge.

**Motivering:**
- Speglar hur verkliga försäkringssystem modellerar: försäkring → förmåner → tillstånd. När TGL/familjeskydd läggs till krävs ingen schemaändring, och deras premier blandas inte med pensionspremier
- Tillståndsperioder svarar direkt på "vilket läge hade försäkringen vid tidpunkt T?" – krav för handläggning, revision och kundhistorik
- Ingen statuskolumn på `policies` eliminerar risken för dubbla sanningar (status som motsäger lägeshistoriken)
- Uppslagskedjan person → försäkringar → förmåner → premier är rena FK-joins – handläggar-UI:t (B-020) kan bygga vyer utan specialfall

**Övervägda alternativ:**

*Händelselogg i stället för tillståndsperioder* – mer granulär revision, men läget vid en tidpunkt måste härledas ur händelsekedjan. Kan införas senare som komplement (t.ex. i samband med `cases`).

*Premier kvar på försäkringsnivå* – enklare nu, men skulle kräva ombyggnad när fler förmånstyper tillkommer.

**Konsekvenser:**
- Tabellerna byggdes om via `scripts/rebuild_insurance_tables.py`; genererad data återskapas med `scripts/generate_premium_history.py`
- Integritetsregler: max ett öppet läge per försäkring, max en pågående förmån per typ och försäkring, max en ordinarie premie per förmån och månad (partiella unika index). Överlappande lägesperioder valideras på applikationsnivå
- Förmånens kapital = summan av dess betalda transaktioner; försäkringens = summan över förmåner; personens = summan över försäkringar

**Ersätter:** B-021:s regel om ett avtal per försäkrad (UNIQUE på `insured_person_id`). Övriga delar av B-021 (endast traditionell förvaltning, kapitalavgift 0,20 %, ingen flytträtt/efterlevandeskydd i v1.0) kvarstår oförändrade.

---

### B-021 | 2026-07-12 | Produktförenklingar i försäkringsvillkor version 1.0

**Beslut:** Bolagets försäkringsvillkor för ålderspension ITP1 (`01_domän/försäkringsvillkor.md` v1.0) gör tre medvetna förenklingar gentemot det verkliga ITP1-systemet:

1. **Endast traditionell förvaltning** – inget fondval, ingen valcentral. Allt pensionskapital förvaltas kollektivt enligt bolagets placeringsriktlinje.
2. **Kapitalavgift 0,20 % per år** (debiteras månadsvis med 1/12), ingen fast avgift.
3. **Ingen flytträtt och inget efterlevandeskydd** i version 1.0.

**Motivering:**
- Kollektiv traditionell förvaltning gör Fas 2 (paper trading, B-019) till *en* portfölj att förvalta i stället för individuella val – premieinflödet kan kopplas direkt till portföljen utan valcentralslogik
- I verkligheten ligger dessa roller dessutom hos skilda aktörer (Collectum som valcentral, flera valbara bolag) – att simulera hela den strukturen tillför komplexitet utan motsvarande lärvärde i detta skede
- En kapitalavgift ger bolaget en intäktsström, vilket behövs för att ekonomiagenten (framtida fas) ska ha något att bokföra; 0,20 % ligger i paritet med verkliga ITP1-upphandlade bolag
- Efterlevandeskydd är redan utanför scope (B-002); flytträtt kräver motpartslogik som saknar mening i en simulering med ett enda bolag

**Konsekvenser:**
- `policies`-tabellen (Fas 1b) behöver inte kolumner för sparform eller fondval i första versionen
- Avgiftsuttag ska implementeras när kapitalberäkning byggs (kapitalavgift som månatlig transaktion)
- Fondval, valcentralsroll och flytträtt är kandidater för senare versioner – återinförs i så fall genom nytt beslut och ny villkorsversion
- Villkorens ändringslogg och detta beslut ska hållas i synk vid framtida versioner

---

### B-020 | 2026-07-12 | Handläggar-UI byggs före kundportalen

**Beslut:** Av de två planerade webbgränssnitten byggs **handläggargränssnittet först** (admin-UI enligt utredningen i ATT_GORA: FastAPI-backend, tabellvyer mot Lakebase, inbyggd Claude-agent). Kundportalen (se pensionssaldo, pausa uttag m.m.) byggs senare, ovanpå samma FastAPI-backend.

**Motivering:**
- Utredningen för admin-UI:t är redan gjord (ATT_GORA 🔵) – arkitektur, komponenter och designfrågor är kartlagda
- Handläggar-UI:t kräver ingen kundautentisering – för en sandbox räcker enkelt skydd, medan en kundportal väcker autentiserings- och behörighetsfrågor som inte behöver lösas nu
- Kundportalens kärnfunktioner (t.ex. pausa uttag) kräver uttags-/utbetalningslogik som inte finns än – handläggar-UI:t behöver bara läsa och redigera data som redan finns i databasen
- Operatörsprincipen (B-017) gynnas direkt: handläggar-UI:t blir operatörens gränssnitt mot bolaget
- Gemensam backend gör att kundportalen sedan blir ett frontend-tillägg, inte ett nytt systembygge

**Övervägda alternativ:**

*Alternativ 1: Kundportalen först* – mer synligt demoresultat, men blockeras av saknad uttagslogik och autentiseringsfrågor.

*Alternativ 2: Båda parallellt* – enhetlig arkitektur från start men mest arbete och delad fokus; avvisat i detta skede.

**Konsekvenser:**
- Fas 4 i ATT_GORA:s fasplan avser handläggar-UI:t; kundportalen läggs som senare fas
- Backenden designas från start för två klienter (handläggare, kund) – API:t ska inte anta att anroparen är intern
- Utestående designfrågor i ATT_GORA-utredningen (sessionshistorik, filrättigheter, autentisering) beslutas när Fas 4 påbörjas

---

### B-019 | 2026-07-12 | Kapitalförvaltning som paper trading – inget riktigt kapital

**Beslut:** Kapitalförvaltningen byggs som **paper trading**: en simulerad wallet/portfölj i databasen (startkassa t.ex. 1 000 kr, simulerade), riktiga marknadsdata via gratis-API (t.ex. yfinance), och förvaltningslogik som placerar enligt en intern placeringsriktlinje i `05_styrdokument/` – skriven som om ett verkligt tjänstepensionsbolag investerade. Inget riktigt kapital används.

**Motivering:**
- Bekräftar B-003 (sandbox, inget riktigt kapital) – helautomatisk AI-handel med riktiga pengar hade rivit upp den principen
- §3.5 (människa-i-loopen) kräver ändå manuellt godkännande av transaktioner – helautomatisk exekvering med riktiga pengar vore dubbelt oförenlig med befintliga principer
- Läroeffekten är nästan identisk: portföljlogik, riktlinjeefterlevnad, rebalansering och beslutsloggning byggs och testas lika väl mot simulerad kassa med riktiga kurser
- Slipper mäklar-API, depåavtal och regulatorisk gråzon kring automatiserad handel
- Premieinflödet från försäkringssystemet (Fas 1) kan kopplas som insättningar till portföljen – bolaget hänger ihop end-to-end utan externa beroenden

**Övervägda alternativ:**

*Alternativ 1: Riktiga 1 000 kr, operatören exekverar* – agenten föreslår ordrar, operatören lägger dem manuellt hos mäklare. Förenligt med §3.5 men manuellt arbete per order och kräver depå; ger marginellt mervärde över paper trading. Kan omprövas senare när förvaltningslogiken är beprövad.

*Alternativ 2: Helautomatisk handel med riktigt kapital* – avvisat: bryter B-003 och §3.5.

**Konsekvenser:**
- Fasplanens Fas 2 i ATT_GORA: styrdokumentshierarki (minimal) + placeringsriktlinje, tabellerna `portfolios`/`portfolio_holdings`/`trades`, marknadsdata-skill, regelstyrd förvaltningslogik
- Första versionen av förvaltningslogiken är regelstyrd kod (ingen LLM) – agentautonomi införs efter att AI-abstraktionslagret (B-009, Fas 3) är byggt
- Varje förvaltningsbeslut loggas med motivering (spårbarhetskrav, jfr B-016)
- Om riktigt kapital någonsin införs krävs ett nytt beslut som uttryckligen ersätter både detta och B-003

---

### B-018 | 2026-07-08 | Databricks Lakebase ersätter Supabase som databas

**Beslut:** Som databas används **Databricks Lakebase** (serverless Postgres, Free Edition) istället för Supabase. All databasåtkomst i Python sker fortfarande via **SQLAlchemy** – ingen ändring av ORM-lagret eftersom Lakebase är Postgres-kompatibel över standardprotokollet.

**Motivering:**
- Projektet är ett PoC för en "AI-first"-strategi i tjänstepensionsbranschen – Databricks ekosystem (BI, analys, framtida ML/aktuariella modeller) passar den ambitionen bättre än Supabase, som bara är en databas
- Karl har befintlig vana vid Databricks, vilket sänker tröskeln för att bygga vidare på analys-/rapporteringssidan
- Lakebase är Postgres-kompatibel "under huven" – SQLAlchemy-modellerna som redan är skrivna (`employers`, `insured_persons`) kräver ingen omskrivning, till skillnad från klassiska Databricks Delta-tabeller (som saknar riktig auto-increment, CHECK-constraints, Enum-stöd)
- Free Edition är gratis (icke-kommersiellt bruk), i linje med B-003 (sandbox/simulering) och B-014:s ursprungliga kostnadsresonemang

**Övervägda alternativ:**

*Alternativ 1: Behåll Supabase (B-014 oförändrat)*
Fördelar: redan uppsatt, väldokumenterat, inga öppna frågor kvar. Nackdelar: inget naturligt BI/analyslager, mindre i linje med AI-first-ambitionen.

*Alternativ 2: Klassiskt Databricks (Delta Lake + SQL Warehouse)*
Fördelar: helt Databricks-nativt. Nackdelar: SQLAlchemy-dialekten saknar stöd för centrala OLTP-mönster (auto-increment, constraints) – dåligt pass för transaktionella tabeller som `premium_transactions` och `cases`.

**Konsekvenser:**
- `DATABASE_URL` i `.env` byts från Supabase pooler-URI till Lakebase-instansens Postgres-anslutningssträng (`postgresql://...@ep-....databricks.com/databricks_postgres?sslmode=require`)
- ATT_GÖRA:s hög-prioritetspunkt om Supabase connection pooler görs om till motsvarande Lakebase-uppgift (skapa instans, hämta connection string, kör `seed_supabase.py` – döps eventuellt om)
- **Öppen riskpunkt att verifiera praktiskt innan seed körs:** (1) om extern SQLAlchemy-anslutning med enkel användarnamn/lösenord fungerar i Free Edition utan kontonivå-service principal, (2) om fair-use-kvoten i Free Edition kan stänga av en aktiv databasinstans mitt i drift
- MASTER_CONTEXT §5 (teknisk stack) uppdateras: raden "Databas" ändras från "Supabase (managed PostgreSQL)" till "Databricks Lakebase (serverless Postgres, Free Edition)"

**Ersätter:** B-014

---

### B-017 | 2026-05-16 | Människa som fullständig operatör

**Beslut:** Systemet designas för dual-mode: agenter kör normalt på autopilot, men operatören kan när som helst ta manuell kontroll och utföra samma åtgärder direkt – via Cowork, MCP-kopplingar eller annat gränssnitt. Ingen åtgärd ska vara agentexklusiv.

**Motivering:**
- Sänker tröskeln för att komma igång – operatören kan agera manuellt tidigt medan automatiseringen byggs upp stegvis
- Möjliggör undantag och krissituationer utan att behöva vänta på att en agent triggas
- Cowork + Supabase MCP ger operatören ett naturligt gränssnitt för direkta databasoperationer, utan att skriva kod
- Speglar hur verkliga bolag fungerar: system och människor agerar parallellt, inte i serie

**Konsekvenser:**
- MCP-koppling till Supabase prioriteras även för operatörens direkta bruk, inte bara för agentdrift
- Gränssnitt och behörigheter designas så att manuella och automatiserade åtgärder lämnar samma spår i databasen (samma tabeller, samma loggning)
- Dokumenterat i MASTER_CONTEXT §3.7 som stående designprincip

---

### B-016 | 2026-05-15 | Hybrid orchestration som agentarkitektur

**Beslut:** Agentsamverkan i systemet struktureras som en hybrid mellan två mönster:

- **Dynamisk samverkan** – agenter känner till varandras gränssnitt och kan anlita varandra ad hoc för ostrukturerade, oförutsägbara uppgifter i vardagsarbetet.
- **Orkestrerade flöden** – fördefinierade, sekventiella workflows för kända processer med tydliga triggers. Dokumenteras i `02_system/Agentsystem/`, en MD-fil per flöde.

Orkestrerade flöden används när processen (a) involverar flera agenter i en känd ordning, (b) är compliance-kritisk och måste vara granskningsbar, eller (c) kräver manuellt godkännande vid varje etapp.

**Motivering:**
- Regelverksförändringar, ORSA-processen och rapporteringscykler måste vara deterministiska och fullt spårbara – en tillsynsmyndighet ska kunna följa exakt vad som hände i vilken ordning. Det utesluter ren dynamisk samverkan för dessa processer.
- Dynamisk samverkan är tillräcklig och mer flexibel för ad hoc-uppgifter där utfallet inte är förutsägbart i förväg.
- Hybrid-modellen är etablerad best practice i multi-agent-system (jfr LangGraph, Autogen, CrewAI) och kombinerar spårbarhet med flexibilitet.

**Övervägda alternativ:**

*Alternativ 1: Ren dynamisk samverkan*
Agenter har kopplingar och avgör själva när och hur de anlitar varandra. Fördelar: flexibelt, hanterar oförutsedda situationer bra. Nackdelar: svårt att granska i efterhand, oförutsägbart beteende i compliance-kritiska processer, svårare att felsöka.

*Alternativ 2: Ren orkestrering*
Alla agentinteraktioner definieras i förväg som strukturerade flöden. Fördelar: maximalt spårbart och deterministiskt. Nackdelar: orimlig overhead för vardagsarbete, skalerar dåligt – varje ny interaktionstyp kräver ett nytt dokumenterat flöde.

**Konsekvenser:**
- `02_system/Agentsystem/` skapas för orkestrerade flöden (en MD-fil per flöde)
- Kända kandidater för orkestrerade flöden: regelförändringsflödet, ORSA-processen, rapporteringscykeln
- Varje orkestrerat flöde dokumenterar trigger, inblandade agenter, godkännandesteg och spårbarhetskrav

---

### B-015 | 2026-05-14 | Mappstruktur: dokumentation och kod separerade

**Beslut:** Projektets mappstruktur separerar dokumentation (svenska namn, numrerade mappar i roten) från Python-kod (i `src/`, engelska namn).

- **Dokumentation:** `01_domän/`, `02_system/`, `03_skills/`, `04_regulatoriskt/`, `05_styrdokument/` – svenska namn OK
- **Kod:** `src/agents/`, `src/skills/`, `src/models/`, `src/ai/`, `src/utils/` – engelska namn
- **Övrigt:** `tests/`, `data/`, `scripts/` på rotnivå

För skills och agenter används mönstret att *instruktion (MD)* ligger i dokumentationsmappen och *implementation (Python)* ligger i `src/`. En skill identifieras alltså av två filer:

- `03_skills/data/hämta-kunddata.md` (instruktion)
- `src/skills/data/get_customer_data.py` (implementation)

**Motivering:**
- Pythons modulnamn klarar inte svenska tecken (`å`, `ä`, `ö`) – `import skills.beräkning` är ogiltigt
- Att bygga ihop instruktion och kod i samma mapp (alternativ "skill = en mapp") fungerar inte med svenska kategorinamn
- Separationen bevarar svensk dokumentationsestetik utan att kompromissa med kodens importerbarhet
- Mappning mellan svenska och engelska kategorinamn dokumenteras i MASTER_CONTEXT §7

**Mappning skill-kategorier:**
| Dokumentation (sv) | Kod (en) |
|--------------------|----------|
| `03_skills/data/` | `src/skills/data/` |
| `03_skills/beräkning/` | `src/skills/calculation/` |
| `03_skills/kommunikation/` | `src/skills/communication/` |
| `03_skills/regelverk/` | `src/skills/regulatory/` |

**Konsekvenser:**
- `pyproject.toml` pekar på `src/` som paketrot
- `__init__.py` finns i alla Python-paket
- Skillkatalogen (`03_skills/skillkatalog.md`) listar både MD- och Python-filens sökväg per skill

---

### B-014 | 2026-05-14 | Supabase + SQLAlchemy som databaslager

**Beslut:** Som databas används **Supabase** (managed PostgreSQL i molnet). All databasåtkomst i Python sker via **SQLAlchemy** som ORM/abstraktionslager. Tabeller definieras som Python-klasser, inte som rå SQL.

**Motivering:**
- **Supabase free-tier** räcker för sandbox-skala (500 MB databas, 50 000 MAUs, obegränsade API-anrop) och kostar 0 kr
- Riktig PostgreSQL → projektmiljön speglar verkligheten (i linje med projektets simuleringssyfte)
- Inget Docker eller lokal serveruppsättning krävs
- Webb-UI för att kika på data direkt – bra för debugging och inspektion under utveckling
- **SQLAlchemy** abstraherar bort databasleverantören: schemat följer med vid byte. Samma princip som vår modellagnostiska AI-arkitektur (B-009)
- Schema-versionering via Alembic blir naturlig nästa steg

**Konsekvenser:**
- Skapa Supabase-konto och projekt (se ATT_GORA)
- Spara connection string och API-nycklar säkert – aldrig i Git (skäl till att `.gitignore` är prioriterat)
- All ny kod som rör data skrivs mot SQLAlchemy-modeller, inte direkt SQL
- Backup-strategi behövs på sikt (free-tier saknar automatisk backup)
- **Notera:** Projekt på free-tier pausas efter 7 dagars inaktivitet men kan startas manuellt igen utan dataförlust

---

### B-013 | 2026-05-14 | Git + GitHub som versionskontroll

**Beslut:** Git används som versionskontrollsystem. Hela projektets kodbas och dokumentation lagras i GitHub-repot [Artificiellalecta](https://github.com/karltengelin/Artificiellalecta.git). Cowork kopplas till repot via GitHub-connector.

**Motivering:**
- Git är de facto-standard – stort ekosystem, väl integrerat med Cowork och alla större verktyg
- GitHub ger versionshistorik, ändringsspårning och möjlighet till samarbete på sikt
- Markdown-filer (B-012) diffas bra i Git – passar perfekt med vår dokumentstrategi
- Cowork har inbyggd connector som möjliggör att agenter och utvecklare jobbar mot samma repo

**Konsekvenser:**
- All kod och alla dokument (inkl. MASTER_CONTEXT, beslutslogg, styrdokument, regelverk) versioneras i samma repo
- `.gitignore` måste sättas upp för att exkludera API-nycklar, `.env`-filer, databasfiler etc. (tas vid behov, separat post i ATT_GORA)
- Behöver besluta om branch-strategi senare (main + feature branches? Eller direkt mot main i tidigt skede?)

---

### B-012 | 2026-05-14 | Markdown som primärt informationsformat

**Beslut:** All information i projektet sparas i första hand som Markdown-filer. PDF (eller andra format) genereras från Markdown vid behov – när en människa ska läsa formella beslut, rapporter eller utskick.

**Motivering:**
- Markdown är ren text och därmed lätt för LLM att läsa och tolka, till skillnad från PDF som ofta har komplex struktur
- Markdown är versionskontrollerbart (fungerar väl med Git, diffar är läsbara)
- Markdown är mänskligt läsbart även i råform – ingen specialprogramvara krävs
- Markdown konverteras enkelt till PDF, HTML, DOCX vid behov (Pandoc, WeasyPrint m.fl.)
- PDF låser fast layout men förlorar semantisk struktur – passar leverans, inte arbete

**Konsekvenser:**
- Styrdokument, processbeskrivningar, regelverkstolkningar, agentinstruktioner, beslut, journalanteckningar skrivs alltid som Markdown
- En md→PDF-pipeline ska sättas upp för formell dokumentgenerering
- Mallar (styrdokumentsmallar etc.) skrivs som Markdown med metadata-block i toppen

---

### B-011 | 2026-05-14 | Compliance-agent äger både regelverk och styrdokument

**Beslut:** En enda compliance-agent ansvarar för både regelverkskunskap och styrdokumentsstruktur. Ingen separat styrdokuments-agent skapas.

**Motivering:**
- Regelverk och styrdokument är tätt sammankopplade – ändras en regel kan styrdokument behöva uppdateras, och vice versa
- Att splittra ansvaret skulle skapa agent-till-agent-kommunikation som vi vill undvika (se B-008)
- Skillsbiblioteket räcker för att täcka olika operationer (slå upp regelverk, granska styrdokument, kontrollera efterlevnad etc.)

**Konsekvenser:**
- Compliance-agenten får skills för både regelverksuppslag och styrdokumentshantering
- Andra agenter kan eskalera till compliance-agenten vid juridiskt tveksamma fall – ett av undantagen från B-008

---

### B-010 | 2026-05-14 | Fyrlagermodell för regelefterlevnad

**Beslut:** Regelefterlevnad i projektet struktureras i fyra lager:
1. **Regelverkskällor** (`04_regulatoriskt/`) – ursprungliga lagar, förordningar, föreskrifter
2. **Tolkningar** – översättning av regelverk till operativa konsekvenser för bolaget
3. **Styrdokument** (`05_styrdokument/`) – interna policies, riktlinjer, processer
4. **Operativt arbete** – det dagliga arbetet som agenter och människor utför

Styrdokument ska alltid referera tillbaka till de regelverk de implementerar.

**Motivering:**
- Speglar hur verkliga tjänstepensionsbolag arbetar (LTF/FFFS 2019:21 förutsätter denna struktur)
- Möjliggör spårbarhet – varje regel går att följa till sitt ursprung
- Skiljer på "vad lagen säger" och "vad vi har bestämt" – båda måste vara dokumenterade men inte i samma fil
- Förenklar uppdatering vid regelverksförändringar – tydligt vad som måste revideras

**Konsekvenser:**
- Två separata mappstrukturer i projektet: `04_regulatoriskt/` och `05_styrdokument/`
- Varje styrdokument ska ha standardiserad metadata i toppen (syfte, ägare, beslutas av, refererade regelverk, versionshistorik)

---

### B-009 | 2026-05-14 | Modellagnostisk arkitektur via abstraktionslager

**Beslut:** All kod som anropar AI-modeller ska gå via ett abstraktionslager, inte direkt mot en specifik leverantörs SDK. Det ska gå att byta modell eller leverantör (OpenAI ↔ Anthropic ↔ andra) genom konfiguration, utan att ändra agentkod eller skills.

**Motivering:**
- Undviker inlåsning hos en enskild leverantör
- Modeller utvecklas snabbt – nya, bättre eller billigare modeller kommer löpande
- Olika modeller passar olika uppgifter (en agent kan använda en kraftfull modell, en annan en billigare för enklare uppgifter)
- API-priser och tillgänglighet ändras över tid
- Möjliggör jämförande utvärdering av modellers prestanda inom projektet

**Konsekvenser:**
- Inga direktanrop till `openai.ChatCompletion` eller `anthropic.messages.create` i agent- eller skillkod
- Modellval, API-nyckel och provider hanteras via konfigurationsfil eller miljövariabler
- Prompter skrivs så generiskt som möjligt – leverantörsspecifika finesser kapslas in i abstraktionslagret
- Behöver utvärdera färdiga lösningar (LiteLLM, OpenRouter) eller bygga egen wrapper
- Lägg till `02_system/ai_abstraktion.md` för att specificera lagret

---

### B-008 | 2026-05-14 | Arkitekturprincip: hellre fler skills än fler agenter

**Beslut:** När en ny funktion ska byggas, default är att skapa en eller flera skills som en befintlig agent får tillgång till. Skapa inte en ny agent om det inte krävs ett distinkt mandat eller ansvar.

**Motivering:**
- Agent-till-agent-kommunikation riskerar att tappa kontext vid varje överlämning
- Multi-agent-flöden innebär fler LLM-anrop, vilket är dyrare och långsammare
- Färre agenter = enklare felsökning (tydligt vem som fattade vilket beslut)
- Skills är återanvändbara mellan agenter; en ny agent är en helt ny enhet att underhålla

**Undantag:** Multi-agent är motiverat när olika delar av arbetet kräver fundamentalt olika mandat (t.ex. handläggare som eskalerar till compliance), när parallellt arbete är meningsfullt, eller när det finns behörighetsskillnader.

---

### B-007 | 2026-05-14 | Delat skillsbibliotek med behörighetsmodell

**Beslut:** Alla skills ligger i ett centralt bibliotek (`03_skills/`). Varje agent har en deklarerad lista över vilka skills den får använda – inte alla agenter får tillgång till alla skills.

**Motivering:**
- Delat bibliotek undviker duplicering – en uppdatering slår igenom överallt
- Centralt index gör skills upptäckbara, så samma funktion inte byggs två gånger
- Behörighetsmodellen behövs för GDPR-efterlevnad och säkerhetshygien (se B-006)
- Tydlig agentdefinition: man ser direkt vad varje agent har för verktygslåda

---

### B-006 | 2026-05-14 | Skills med kunddataåtkomst ska ha begränsad behörighet

**Beslut:** Skills som hämtar, ändrar eller exponerar personuppgifter får inte vara tillgängliga för alla agenter. Varje sådan skill ska ha en uttrycklig lista över vilka agenter som är behöriga.

**Motivering:**
- GDPR: dataminimeringsprincipen kräver att endast den som faktiskt behöver data får åtkomst
- Exempel: Kapitalförvaltningsagenten behöver aggregerade portfölj­data, inte enskilda kunders personuppgifter
- Säkerhetshygien: minskar attackytan om en agent kompromiteras eller får felaktiga instruktioner
- Internrevision/spårbarhet: tydligt vem som hade rätt att se vad

---

### B-005 | 2026-05-14 | Hybrid dataarkitektur: databas + dokumentlager

**Beslut:** Strukturerad data (kunder, policys, transaktioner) lagras i en databas. Regler, processer, villkor och instruktioner lagras som textfiler.

**Motivering:**
- Speglar hur verkliga bolag arbetar
- Databas ger frågbarhet och dataintegritet för operativa flöden
- Dokumentlager ger versionerbara, läsbara regelverk som både människor och AI kan tolka

---

### B-004 | 2026-05-14 | Python som primärt programspråk

**Beslut:** All kod skrivs i Python där inte annat motiveras.

**Motivering:**
- Bred ekosystem för dataanalys, aktuariella beräkningar, API-integrationer
- Användarens preferens
- God Claude-kompetens i språket

---

### B-003 | 2026-05-14 | Sandbox/simulering, inga riktiga kunder

**Beslut:** Plattformen byggs som ett simulerat bolag med fiktiv data. Inga riktiga kunder eller riktigt kapital hanteras.

**Motivering:**
- Möjliggör experiment och felsteg utan reglerings- eller skaderisk
- Kringgår tillståndskrav från Finansinspektionen
- Möjliggör utveckling av processer som speglar verkligheten

---

### B-002 | 2026-05-14 | Scope begränsat till ITP1 ålderspension

**Beslut:** Endast ålderspension inom kollektivavtalet ITP1 ingår. Sjukpension, familjepension, ITPK, andra kollektivavtal och individuella lösningar är utanför scope.

**Motivering:**
- Begränsar komplexitet till en hanterbar nivå
- Möjliggör djupare detaljerings­grad inom ett tydligt avgränsat område
- ITP1 är en välanvänd och väldokumenterad produkt – bra för simulering

---

### B-001 | 2026-05-14 | Master-kontextdokument som projektets fundament

**Beslut:** `MASTER_CONTEXT.md` är det dokument som alla Claude-sessioner och agenter ska läsa först. Det innehåller vision, scope, arkitektur och status.

**Motivering:**
- Garanterar att varje ny session har samma utgångspunkt
- Förebygger drift och inkonsekvenser mellan sessioner
- Fungerar som onboardingdokument för framtida agenter

---

## Mall för nya beslut

```
### B-XXX | YYYY-MM-DD | [Kort titel]

**Beslut:** [Vad bestämdes]

**Motivering:**
- [Varför]
- [Varför]

**Konsekvenser:** [Vad det innebär praktiskt, om relevant]

**Ersätter:** [Referens till tidigare beslut om det är en ändring]
```
