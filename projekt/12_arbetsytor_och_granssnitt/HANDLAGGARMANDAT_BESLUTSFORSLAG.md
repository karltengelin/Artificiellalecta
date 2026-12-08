# Projekt 12 steg 5 – handläggaragentens mandat i dialog och sidochatt

> **Status:** Förslag 2026-12-08. Karl valde förslaget i H1, H3, H6 och H7 i chatten samma dag.
> H2, H4 och H5 och loggningen som beslut väntar på hans OK. Inget är loggat eller byggt.
> **Hör till:** [Projekt 12](PROJEKTPLAN.md), byggsteg 5 i [designstoppet](DESIGNSTOPP.md#3-byggordning).
> **Berör:** B-033 (ärendet som agentens mandat), B-036 (bara teamets egen agent), B-043
> (granskning av varje registrering), B-028 (tjänstelagret) och B-062 G9–G12.

## 1. Bakgrund

B-062 ger varje roll en dialogyta som startsida och en sidochatt i vyerna, där vyns innehåll följer
med som etiketter. För handläggaren kräver det enligt B-062 ett separat beslut, eftersom
handläggaragenten i dag bara får arbeta i ett ärende:

- **Mandatet är ärendet (B-033).** Betrodd kod bygger körningens scope ur ärendet: en försäkrad,
  dess försäkringar och arbetsgivare och högst 24 månader. `get_case` når bara körningens ärende.
- **Verktygen** är podden `kunddata` (översikt, premiehistorik, löneunderlag, ärendet och förslag
  till registrering) och `berakning` (premieförhandsberäkning). Utan scope visas inga PII-verktyg
  (`require_execution_scope_for_pii`).
- **Ärendedialogen finns redan** i ärendevyn (*Agentstöd i detta ärende*): frågor och deluppdrag
  utan skrivverktyg, överlämning av hela ärendet och övertagande.
- **Handläggarnas listor är `HUMAN_ONLY`:** `list_cases`, `list_insured_persons`, `list_invoices`,
  `get_receivables`, `get_pension_status`, `list_approval_requests` med flera.
- **De fyra godkännandena** som handläggarrollen får besluta om (`src/web/roles.yaml`) är
  `enroll_insured_person`, `receive_premium_payment`, `register_salary_report` och
  `set_policy_paid_up`. Av dem kan agenten bara föreslå `register_salary_report`, och bara i ett
  överlämnat ärende. Fribrev nekas i körpolicyn, och anslutning och mottagen betalning är inte
  monterade för agenten.

Skissen *Hej Elin* lovar mer än detta: "Den ser samma bestånd och ärenden som du", med förslag som
"Vilka ärenden väntar på mig i dag?" och "Sammanfatta försäkringen AL-000214".

## 2. Förslag i korthet

Handläggaragenten får **tre lägen**. Inget av dem kräver att en operation i
`src/services/access_register.yaml` ändras.

| Läge | Var | Vad agenten läser | Skriver |
|---|---|---|---|
| **Utan ärende** | Startsidan (dialogen) och listvyerna | Regler, villkor och processbeskrivningar, produktparametrar, premieberäkning och bolagets aggregat för ärenden, fordringar och pensioner. Inga personuppgifter | Inget |
| **Försäkrad** | Sidochatten i en försäkrads vy | Den försäkrade som vyn visar: översikt, premiehistorik och löneunderlag, 24 månader | Inget |
| **Ärende** | Sidochatten i ärendevyn (dagens ärendedialog) | Som i dag enligt B-033 | Förslag till registrering av löneunderlag, bara i ett överlämnat ärende |

## 3. Valen

| Val | Förslag | Alternativ | Följd |
|---|---|---|---|
| **H1 Dialogen utan ärende** | Startsidan är ett samtal med handläggaragenten utan personuppgifter. Den läser regel- och processdokumenten (läsdelen av podden `regelverk`), produktparametrarna, premieförhandsberäkningen och aggregaten `get_case_overview`, `get_receivables_overview` och `get_pension_overview`. Aggregaten läses som hos orkestratorn, med småcellsskydd och utan ärendenummer eller fakturarader. Gäller frågan en person eller ett ärende svarar agenten med en länk till vyn | (a) Ingen dialog: startsidan är Ärenden, och agenten finns bara i ärendet. (b) Bred läsning: agenten får handläggarens listor (`list_cases`, `list_insured_persons`, `list_invoices`) som i skissens text | Skissens text ändras till "Den kan regler, processer och bolagets läge. Om en försäkrad eller ett ärende frågar du i vyn." "Vilka ärenden väntar på mig?" besvaras med antal per typ och status och en länk till Ärenden. Ingen ny databasrättighet för `agent_forsakring` |
| **H2 Personuppgifter i fritext** | Betrodd kod stoppar ett meddelande till dialogen utan ärende som innehåller något som liknar ett personnummer, innan modellen får det. Handläggaren får en hänvisning till sökningen och vyns sidochatt | Maskera numret och skicka resten. Tillåta det, med loggning | Personnumret når aldrig modellen utanför ett scope. Försäkrings- och ärendenummer tillåts, eftersom agenten ändå inte kan läsa dem utan vyns scope |
| **H3 Sidochatten i försäkradvyn** | En ny läsväg: när handläggaren har en försäkrads vy öppen bygger betrodd kod ett scope ur vyns adress (en person, dess försäkringar och arbetsgivare, 24 månader till och med innevarande månad). Bara `get_insured_overview`, `get_premium_history` och `get_salary_reports`. Inga skrivverktyg och inget ärende. Vyns nyckel och handläggarens identitet är scopets referens och loggas vid varje läsning | Ingen sidochatt i försäkradvyn: personuppgifter bara genom ett ärende, som i dag | **Detta är den enda utvidgningen av B-033:** en person kan läsas utan ärende, men bara den person som handläggaren själv har öppnat och bara medan frågan ställs därifrån |
| **H4 Sidochatten i ärendevyn** | Dagens ärendedialog får sidochattens form. Ärendets kontext byggs på servern ur `get_case` med strukturerade fält (typ, status, månad, arbetsgivare, slag, lön och källa), utan motiveringar, anteckningar eller tidigare meddelanden. Frågor och deluppdrag körs utan skrivverktyg. *Lämna över hela ärendet* är fortfarande en egen knapp | Låta agentstödet stå kvar som det är och bara bygga om formen senare | B-033 och B-043 gäller oförändrat: ärendets scope, granskning av varje registrering och övertagande |
| **H5 Listvyerna** | Ärenden, Premier och betalningar och Pensioner får sidochatt med aggregaten som kontext, inte listornas rader, även när handläggaren ser raderna. Sök, Arbetsgivare och Godkännanden får ingen sidochatt | Rader som kontext, till exempel ärendelistan | Vyns etiketter visar exakt det agenten får. Sidochatten i en listvy kan inte bli en väg runt `HUMAN_ONLY` |
| **H6 Godkännandena** | De fyra besluten stannar hos handläggarrollen i `roles.yaml` och avgörs bara av en människa. I ärendets sidochatt visas ett väntande förslag i det ärendet som beslutskort (G11) med underlag och knappar. Kortet anropar samma operation som godkännandekön, med handläggarens session och formulärskydd, och loggas likadant | Bara en länk till godkännandekön, som i dag | Ingen ny beslutsväg. Kön är fortfarande källan för väntande beslut. Agenten får aldrig något godkännandeverktyg |
| **H7 Lagring** | Ärendets sidochatt sparas som i dag (`case_messages`, `case_works`). Dialogen utan ärende och försäkradvyns sidochatt sparas i en ny gemensam samtalsmodell för teamen, två tabeller med team som kolumn, enligt G10:s alternativ "när fler roller får dialog". Aktuariens tabeller ligger kvar | Återanvända aktuariedialogens tabeller. Inga sparade samtal i steg 5 | Två nya tomma tabeller. I Lakebase skapas de först efter backup och ditt separata OK; tills dess visar dialogen en notis där (G3) och fungerar i Demo och Test |

## 4. Vad som aldrig sker utan människa

- Godkänna, avslå eller utföra något av de fyra besluten, eller något annat förslag i kön.
- Skapa, ändra status på eller stänga ett ärende (`create_case`, `update_case_status`, `close_case`).
- Skriva i försäkringssystemet. Det enda agenten kan göra är att föreslå en registrering av
  löneunderlag i ett ärende som handläggaren har lämnat över, och förslaget granskas alltid
  (B-043, `review_required`).
- Läsa en person som handläggaren inte själv har öppnat, eller mer än en person per körning.
- Läsa handläggarens listor, godkännandekön eller händelseloggen.
- Kontakta kund, arbetsgivare eller bank. Inga externa handlingar (MASTER_CONTEXT §3.5).
- Uttag, skatt, konton, bankfiler, dödsfall och månadsstängning, som alla förblir `HUMAN_ONLY`.

## 5. Vad som ändras om förslaget godkänns

- **Åtkomstregistret:** ingenting. Alla operationer behåller sin nivå.
- **Körpolicyn (`ecosystem.yaml`):** försäkringsteamet får montera läsdelen av `regelverk` och
  podden `bolagslage`, och handläggaragenten får de två nya lägena utan ärende och för en försäkrad.
  Teamets tak (0,50 USD och 18 verktygsanrop per körning) gäller.
- **Harness:** ett scope för försäkradvyn byggt av betrodd kod ur vyns adress, med negativa prov
  för en annan person, öppen period och skrivverktyg.
- **Webben:** handläggarens startsida blir dialogen, sidochatten i försäkrad-, ärende- och listvyerna,
  vyns kontext på servern ur vyns nyckel och samma talkontroll som i steg 4.
- **Databasen:** två nya tabeller (H7). Lakebase först efter backup och separat OK.

## 6. Motivering

- Startdialogen ger handläggaren nytta (regler, processer och läget i stort) utan att någon
  personuppgift når modellen utanför ett scope.
- Scopet i försäkradvyn byggs på samma sätt som ärendets: av betrodd kod, ur något handläggaren
  själv har öppnat, en person och 24 månader. Det motsvarar "agenten har vyn man tittar på i sin
  kontext" i intervjun utan att öppna listorna.
- Att inget i åtkomstregistret ändras gör beslutet lätt att granska. Gränserna ligger kvar i
  tjänstelagret och harness.

## 7. Utkast till beslutsloggen

Förs in först efter Karls uttryckliga OK.

> ### B-063 | 2026-12-08 | Projekt 12 steg 5: handläggaragentens mandat i dialog och sidochatt
>
> **Beslut:** Operatören valde förslaget i H1, H3, H6 och H7 i
> [beslutsförslaget](projekt/12_arbetsytor_och_granssnitt/HANDLAGGARMANDAT_BESLUTSFORSLAG.md) i chatten
> 2026-12-08 och godkände H2, H4 och H5 och loggningen [datum och ordalydelse när OK finns].
>
> 1. **Utan ärende (H1, H2, H5).** Handläggarens startsida är ett samtal med handläggaragenten. Agenten
>    läser regel- och processdokument, produktparametrar, premieförhandsberäkning och bolagets aggregat
>    för ärenden, fordringar och pensioner, men inga personuppgifter. Betrodd kod stoppar personnummer i
>    fritext innan modellen får dem. Listvyerna får sidochatt med aggregaten som kontext, aldrig listornas rader.
> 2. **Försäkrad (H3).** I en försäkrads vy får agenten läsa den personen utan ärende: ett scope som betrodd
>    kod bygger ur vyns adress, en person och 24 månader, bara översikt, premiehistorik och löneunderlag,
>    utan skrivverktyg. Det är den enda utvidgningen av B-033.
> 3. **Ärende (H4).** Ärendedialogen blir ärendevyns sidochatt med ärendets strukturerade fält som kontext.
>    B-033 och B-043 gäller oförändrat.
> 4. **Beslut (H6).** De fyra besluten stannar hos handläggarrollen. Ett väntande förslag i ett ärende
>    visas som beslutskort som anropar samma operation som godkännandekön. Agenten får inget
>    godkännandeverktyg.
> 5. **Lagring (H7).** Samtal utan ärende och försäkradvyns sidochatt sparas i en ny gemensam
>    samtalsmodell för teamen. Tabellerna skapas i Lakebase först efter backup och operatörens OK.
>
> **Motivering:** Se förslagets §6. Inget i åtkomstregistret ändras. Gränserna ligger kvar i
> tjänstelagret och harness.
>
> **Övervägda alternativ:** Ingen startdialog, bred läsning av handläggarens listor, personuppgifter
> bara genom ärenden, bara länk till kön och inga sparade samtal (förslagets §3).
>
> **Konsekvenser:** Ändringarna i förslagets §5 byggs i projekt 12 steg 5. Det som aldrig sker utan
> människa står i förslagets §4.
>
> **Preciserar:** B-033, B-036 och B-062 (G9–G12). **Bygger på** B-028 och B-043.
