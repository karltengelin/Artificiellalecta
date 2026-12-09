# Projekt 12 steg 5 – handläggaragentens mandat i dialog och sidochatt

> **Status:** Version 2 godkänd av Karl 2026-12-08 ("Ja, logga och bygg") och loggad som **B-063**.
> **Historik:** Version 1 (samma dag) gav en försiktig agent som mest svarade på frågor. Karl valde
> där H1, H3, H6 och H7 men tyckte att agenten blev vag. Han vill att den ska kunna avsluta vissa
> ärenden utan mänskligt godkännande och läsa listornas rader, och att personnummer i samtalet är
> godtagbart (berättigat intresse). Han bekräftade att agenten inte får ändra en försäkrad utan ärende.
> Version 2 bygger på det.
> **Hör till:** [Projekt 12](PROJEKTPLAN.md), byggsteg 5 i [designstoppet](DESIGNSTOPP.md#3-byggordning).
> **Berör:** B-033 (ärendet som agentens mandat), B-043 punkt C (granskning av varje registrering),
> B-056 (pensionssidan, Z4), B-028 (tjänstelagret), B-036 och B-062 G9–G12.

## 1. Bakgrund

- **Mandatet är i dag ärendet (B-033).** Betrodd kod bygger körningens scope ur ärendet: en
  försäkrad, dess försäkringar och arbetsgivare och högst 24 månader.
- **Varje registrering granskas (B-043 C).** `review_required: true` i `case_policy.yaml`. Vägen för
  automatisk slutbehandling (`complete_case_automatically`) är byggd men avstängd. B-043 sköt upp den
  tills det fanns en inkommande kanal och betrodda rimlighetskontroller.
- **Kanalen finns nu.** Sedan paket A (B-046) kommer löneunderlag i arbetsgivarens fil. Raderna som
  avviker blir ärenden. Rättelser och dubbletter hos kända personer blir löneunderlagsärenden som
  agenten kan förbereda (`salary_files.py`, källa `employer`).
- **Handläggarnas listor är `HUMAN_ONLY`:** `list_cases`, `list_insured_persons`, `list_invoices`,
  `get_receivables`, `get_pension_status`, `list_payout_parts` och `list_approval_requests`.
- **Handläggarrollens fyra beslut** (`roles.yaml`): `enroll_insured_person`,
  `receive_premium_payment`, `register_salary_report` och `set_policy_paid_up`.

## 2. Förslag i korthet

Handläggaragenten blir en kollega som tar ärenden. Den läser det handläggaren ser i Försäkrings
listor, arbetar i ärenden på uppdrag från samtalet och avslutar själv en avgränsad klass enkla
löneunderlagsärenden. Allt den skriver går genom ett ärende.

| Läge | Var | Läser | Gör |
|---|---|---|---|
| **Samtalet** | Startsidan | Regler och processer, parametrar och beräkning. Listorna över ärenden, bestånd, fakturor och fordringar. En person eller ett ärende som handläggaren nämner | Startar arbete i ärenden när handläggaren ber om det (H8) |
| **Vy** | Sidochatten i listor och i en försäkrads vy | Vyns rader eller personen i vyn | Ingenting skrivs |
| **Ärende** | Sidochatten i ärendevyn | Ärendet enligt B-033 | Föreslår registrering eller avslutar själv enligt H9 |

## 3. Valen

| Val | Förslag | Alternativ | Följd |
|---|---|---|---|
| **H1 Samtalet** | Startsidan är ett samtal med handläggaragenten. Den läser regel- och processdokument, produktparametrar, premieberäkning och listorna i H5. Personnummer, försäkrings- och ärendenummer får skrivas i samtalet | Bara regler och aggregat, som i version 1 | Skissens "Den ser samma bestånd och ärenden som du" stämmer, utom för pensionerna (H5) |
| **H2 En person i samtalet** | Nämner handläggaren en person, en försäkring eller ett ärende bygger betrodd kod ett scope för just det: en person och 24 månader, bara läsning. Modellen kan inte själv välja vem den läser. Den kan bara peka ut någon i en lista, och då bekräftar handläggaren med en knapp | Agenten väljer själv person ur listorna | "Sammanfatta försäkringen AL-000214" fungerar. Scopet bär handläggarens identitet och loggas |
| **H3 Försäkradvyn** | Sidochatten i en försäkrads vy läser den personen, 24 månader, utan ärende och utan skrivverktyg (vald i version 1) | – | Agenten ändrar aldrig en försäkrad utan ärende |
| **H4 Ärendevyn** | Ärendedialogen flyttar in i sidochatten. Etiketterna visar ärendets uppgifter och ett väntande förslag. Handläggarens anteckningar och tidigare meddelanden följer inte med som etiketter (se skissen). B-033 gäller | Låta anteckningarna följa med | Det agenten ser står ovanför inmatningen och kan tas bort |
| **H5 Listornas rader** | Agenten får läsa listorna som handläggaren ser: Ärenden (`list_cases`), Bestånd (`list_insured_persons`), Premier och betalningar (`list_invoices`, `get_receivables`). De går från `HUMAN_ONLY` till `AGENT` men monteras bara för försäkringsteamet. Vyns synliga rader följer med som kontext. **Pensioner och utbetalningar behåller aggregaten**, eftersom paket B uttryckligen gav agenter inga rättigheter där (B-056, W12, X12, Y11) | Rader även för pensionerna, vilket i så fall ändrar de besluten. Bara aggregat, som i version 1 | Fyra rader i åtkomstregistret ändras. `agent_forsakring` behöver läsrätt på fakturor och betalningar i Lakebase |
| **H6 Beslutskort** | Ett väntande förslag i ärendet visas som kort i ärendets sidochatt med Godkänn, Avslå och Öppna i kön. Kortet anropar samma operation som kön och använder handläggarens session (vald i version 1, se skissen) | – | Agenten får aldrig något godkännandeverktyg |
| **H7 Lagring** | Samtalet och vyernas sidochattar sparas i en ny gemensam samtalsmodell för teamen, och ärendets sidochatt som i dag (vald i version 1) | – | Två nya tabeller. I Lakebase först efter backup och ditt OK |
| **H8 Arbete från samtalet** | Ber handläggaren om det ("ta de nya löneunderlagen") startar agenten ett ärendeuppdrag för varje ärende med betrodd kod, som när arbetaren gör sitt dagliga urval. Samma policy och samma tak gäller: 20 försök och 5 USD per dag och ärendetyp. Handläggaren kan återta och ta över som i dag | Bara handläggaren startar uppdrag, ett i taget | Samtalet blir en arbetsväg, inte bara frågor och svar |
| **H9 Avslut utan godkännande** | Löneunderlagsärenden från arbetsgivarens fil avslutas av betrodd kod utan granskning om alla kontroller håller: (a) **dubblett** med samma värden stängs utan åtgärd; (b) **ny rapport** där lönen ligger inom ±20 % av förra registrerade månaden; (c) **rättelse som höjer lönen** med högst 10 %. Dessutom gäller: känd person hos samma arbetsgivare, premiebetalande försäkring, giltiga produktregler och inget annat öppet ärende för samma månad. Varje automatiskt avslut märks `case_automation`, och vart tionde hamnar i en granskning i efterhand | Bara dubbletter. Gränser satta av dig i stället för ±20 % och 10 % | Ersätter B-043 punkt C för dessa fall. Sänkt lön, manuella underlag, okända personer, krockar och allt utanför gränserna går till handläggaren (PR-ITP1-019 och -031: negativa ändringar avgörs av människa) |

## 4. Vad som aldrig sker utan människa

- Ändra en försäkrad, en försäkring eller stamdata utan ärende.
- Skriva något annat än registrering av löneunderlag, och då bara inom H9:s gränser. Fribrev,
  anslutning, mottagen betalning och premierättelser förblir handläggarens beslut.
- Sänka en lön eller fatta något annat negativt beslut för den försäkrade (PR-ITP1-031).
- Godkänna eller avslå ett förslag i kön, eller ändra ärendepolicyn.
- Skapa ärenden, eller stänga ett ärende som inte omfattas av H9.
- Läsa pensioner, utbetalningar, skatt, konton och dödsfall på individnivå.
- Kontakta kund, arbetsgivare eller bank (MASTER_CONTEXT §3.5).

## 5. Vad som ändras om förslaget godkänns

- **Åtkomstregistret:** `list_cases`, `list_insured_persons`, `list_invoices` och `get_receivables`
  går från `HUMAN_ONLY` till `AGENT`. Inget annat ändras.
- **Körpolicyn:** försäkringsteamet får läsdelen av `regelverk`, listorna i `kunddata` och ett
  harnessverktyg för att starta ärendeuppdrag (H8). Teamets tak per körning består.
- **Harness:** scope ur något handläggaren pekat ut (H2, H3), listläsning utan personscope men med
  loggning, och negativa prov för en annan person och för skrivverktyg utan ärende.
- **Ärendepolicyn:** `review_required: false` för de fall som klarar H9:s kontroller, kontrollerna i
  `complete_case_automatically`, ett nytt utfall för dubbletter och stickprovet. Byts bara när inga
  ärendeuppdrag är aktiva i måldatabasen.
- **Databasen:** två tabeller (H7) och läsrätt för `agent_forsakring` på fakturor och betalningar.
  I Lakebase först efter backup och ditt OK.
- **Webben:** startsidan, sidochattarna, kontext ur vyns nyckel och beslutskort.

## 6. Motivering

- Agenten blir användbar på riktigt: den ser samma arbetslistor som handläggaren, kan ta ärenden
  från samtalet och avslutar själv det som är rutin.
- Gränsen för vad den skriver ligger kvar i ärendet. Det som avslutas automatiskt avgörs av betrodd
  kod med fasta kontroller, inte av modellens bedömning, och stickprovet visar om gränserna håller.
- Pensionerna hålls utanför eftersom du redan har beslutat det i paket B. Den frågan bör ändras
  separat om den ska ändras.
