# Samtal med handläggaragenten – arbetsväg och drift

> Projekt 12 steg 5 (B-062 G9, G12), byggt efter beslutet **B-063** 2026-12-08. Mandatet och skälen står i
> [beslutsförslaget](../projekt/12_arbetsytor_och_granssnitt/HANDLAGGARMANDAT_BESLUTSFORSLAG.md).
> Mönstret är detsamma som aktuariens samtal i steg 4 ([aktuarie_dialog.md](aktuarie_dialog.md)).

## Människans arbetsväg

Handläggarens startsida är `/forsakring/samtal`. Handläggaren skriver en fråga eller ett uppdrag. Svaret
visar vilka läsningar det bygger på, ärendeuppdrag som agenten startat och personer eller ärenden att fråga
vidare om. Samtalen listas under *Senaste samtal* i menyn.

- **Listor och regler (H1, H5).** Agenten läser handläggarens arbetslistor (`list_cases`,
  `list_insured_persons`, `list_invoices`, `get_receivables`), produktparametrar, premieberäkning och
  regel- och processdokument.
- **En person i taget (H2).** Personnummer (tolv siffror, bindestreck tillåtet), försäkringsnummer
  `AL-NNNNNN` och ärendenummer `CASE-NNNNNN` får skrivas i samtalet. Nämner handläggaren exakt ett av dem
  bygger betrodd kod ett lässcope för just den personen: en person och 24 månader bakåt från innevarande
  månad. Ett ärende ger ärendets eget scope. En följdfråga utan nytt val behåller samtalets senaste val.
  Nämns flera får agenten inget personscope och ber handläggaren fråga om en i taget. Modellen väljer
  aldrig själv vem den läser, och de personer eller ärenden den pekar ut i `subjects` ska ha lästs i
  körningen.
- **Arbete från samtalet (H8).** Ber handläggaren agenten handlägga ärenden använder agenten
  `start_case_work`. Betrodd kod lägger då ett uppdrag i ärendets egen kö (`mode=handle`), beställt av
  systemaktören `handler_dialogue:<handläggare>`, och kör det efter svaret med ärendets mandat och
  ärendepolicyns tak. Högst fem uppdrag per svar. Registreringar som kräver granskning väntar på
  handläggarens beslut. Avslut utan granskning följer H9 i
  [arendedialog_och_automation.md](arendedialog_och_automation.md#avslut-utan-godkännande-b-063-h9).
- **Aldrig utan människa** (förslagets §4): registreringar som policyn inte släpper, fribrev,
  premierättelser, kundkontakt, pensioner och utbetalningar. Samtalet har inga sådana verktyg.

## Sidochatten i försäkringsvyerna (H3, G12)

Sidochatten finns i den försäkrades översikt (`/forsakrade/<pnr>`), i ärendelistan (`/arenden` med
urvalen aktiva, stängda och alla), i beståndet (första sidan utan urval) och på *Premier och betalningar*
utan urval. Vyns kontext byggs i `web.view_context` (`rebuild_handler`) ur samma läsningar som sidan och
bara ur operationer som försäkringsteamet får läsa (`HANDLER_SOURCES`, prov vaktar). Kontaktuppgifter tas
inte med.

Vyerna har breda tabeller, så sidochatten börjar stängd bakom knappen *Fråga handläggaragenten om vyn*.
Handläggarens val att öppna eller stänga den sparas i webbläsaren för försäkringsvyerna för sig
(`certa-sidochatt-dold-forsakring`), skilt från aktuariens. När chatten är öppen rullar tabellerna i sidled.

- I den försäkrades vy gäller frågan den personen (`subject`) och samtalet får inga skrivverktyg.
- I listvyerna gäller frågan listan, och agenten kan starta ärendeuppdrag om handläggaren ber om det.
- Ärendevyns sidochatt är ärendedialogen som tidigare (lagring i `case_messages`). Etiketterna *Ärendet* och
  *Väntande förslag* bygger servern ur `get_case` och väntande förslag, bara strukturerade fält och aldrig
  anteckningar eller meddelanden. Ett väntande förslag visas som **beslutskort** som postar till samma
  operation som godkännandekön (`/godkannanden/<id>/godkann` och `/avsla`) med handläggarens session (H6).
  Automatiska avslut som valts till stickprov har knappen *Stickprovet är granskat*.

## Arkitektur och data

- **Motor:** `src/agents/handler_dialogue.py` (`HandlerDialogue`). Varje tur körs i harness med
  `target_team=forsakring`, resultatschemat `HandlerAnswer` (talkontroll som aktuariens svar) och ett
  arbetslistmandat (`WorklistMandate`, uppdragets `worklist_ref`). Läsningar och beräkningar är öppna;
  `start_case_work` bara när samtalet får starta arbete.
- **Arbetslistmandatet** ([harness.md](harness.md)) ersätter personscopet för skills med
  `worklist_mandate: true` i podden `arbetslistor` (`src/agents/ecosystem.yaml`). Utan mandat är de dolda.
  En specialist kan inte få mandatet genom delegering.
- **Lagring (H7):** den gemensamma samtalsmodellen `team_conversations` och `team_turns`
  ([databasschema.md](databasschema.md)). Samtalen skrivs av webbens betrodda kod; agentrollerna får inga
  rättigheter på tabellerna.
- **Webben:** `src/web/routes/handler_dialogue.py`, mallen `handler_dialogue.html`, sidochatten
  `partials/side_chat.html` och `web.side_chat` (gemensam för aktuarien och handläggaren, per team).
  Rollen `handlaggare` har ytorna `forsakring_samtal` och `forsakring` i `src/web/roles.yaml`.

## Start och införande

Lokalt (demo) byggs samtalet i `create_app` när handläggaragenten och ärendedialogen finns. Prov:
`tests/test_handler_dialogue.py` (motor, mandat, H9), `tests/test_web_handler_dialogue.py` (webb) och
`tests/test_migration_team_conversations.py` (migration).

**Lakebase, först efter merge, backup och operatörens separata OK för varje punkt (AGENTS.md §4.5):**

1. `scripts/migrations/migrate_team_conversations.py` – torrkörning, därefter `--apply --backup <mapp>`.
   **Införd 2026-12-09** efter backup `backups/20261209T052212Z`: två tomma tabeller med index, övriga
   radantal oförändrade, inga agenträttigheter och en ny körning gör ingenting.
2. `scripts/setup/grant_agent_role.py --team forsakring` (torrkörning, därefter `--apply`) – läsrätt för `agent_forsakring` på
   `invoices`, `bank_events` och `payment_allocations`. **Satt 2026-12-10** efter backup
   `backups/20261210T200656Z`: rollens övriga rättigheter oförändrade; med agentens anslutning går de tre tabellerna
   att läsa medan samtalen och ärendemeddelandena nekas.
3. Ärendepolicyns byte till `review_required: false` för `salary_report` (H9), bara när inga ärendeuppdrag
   är aktiva i Lakebase. **Gjort 2026-12-11** efter Karls OK, utan aktiva uppdrag eller väntande förslag.
