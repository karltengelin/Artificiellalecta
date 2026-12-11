# Projekt 1: Ärendehantering & handläggar-UI

> Del av programmet "AI-native tjänstepensionsbolag" (MASTER_CONTEXT §4b, B-024).

## Scope

Ett gränssnitt där en handläggare kan se och hantera ärenden, och en backend som gör att handläggningen
faktiskt påverkar systemen och databaserna bakom: policys, förmåner, tillståndsperioder och premier.

## Status

🟡 **Handläggar-UI v1 byggt och verifierat i Lakebase (Fas 4, 2026-10-12)**, lokalt och utan inloggning.
Ärenden och handläggaragent för `salary_report` är byggda (F5-1–4, B-033).
`cases` och agentrollens rättigheter infördes i Lakebase 2026-10-24. Kvar i
F5-5–6: agentförslag och hela ärendeflödet verifierade i Lakebase 2026-11-02.
Ärendedialog och självständig köhandläggning har lokalt stöd sedan 2026-10-31;
tabellerna är införda i Lakebase efter backup och OK samma dag. Ärendefallen är valda i B-043 och policyn verifierad i demo, `svc_test` och Lakebase 2026-11-02; uppgiften i Windows Schemaläggaren skapades 2026-11-03 och kör första gången 2026-11-04. Fler ärendetyper
är fortsatt obygda. Den breda modelloberoende
bolagsdialogen planeras i projekt 10; den är ingen separat Claude-chatt i detta projekt.

Handläggaren kan i v1:
- söka en försäkrad på personnummer eller försäkringsnummer och se översikt, löneunderlag, premiehistorik
  och händelser;
- ansluta en ny anställd och registrera en arbetsgivare;
- ändra aktuell lön och kontaktuppgifter;
- registrera löneunderlag, sätta fribrev och rätta premier;
- godkänna eller avslå agentförslag och läsa händelseloggen.
- registrera ärenden om inrapporterat löneunderlag och låta handläggaragenten pröva dem (Fas 5, B-033; tabellen och agentrollens rättigheter finns i Lakebase sedan 2026-10-24).
- följa premieflödet på sidan *Premier och betalningar* (`/premier`, paket A steg 7, B-046): ta emot och godkänna
  löneunderlagsfiler, fakturera, läsa in bankfiler och fördela inbetalningar. Tabellerna finns i Lakebase sedan 2026-11-08;
- följa uttagsflödet på sidan *Pensioner och utbetalningar* (`/pensioner`, paket B steg 8, B-056, mergad 2026-11-26):
  översikt, pensionsakt, månadsrätter och bolagskonto, bankfiler, dödsfall och månadsstängning. Bankfil, bolagskonto och
  stängning kräver operatörsinloggning, och i Lakebase bokas stängningen bara med skriptet. Sidan visar en notis för
  steg 4–7 tills deras migrationer är körda i Lakebase (tidigast efter 2026-12-01).

Allt går via tjänstelagret och loggas. Beskrivning: `02_system/handläggar-ui.md`.

| Steg | Innehåll | Status |
|---|---|---|
| S1 | Grund, sök, översikt, löneunderlag, premiehistorik | ✅ |
| S2 | Formulär för de befintliga skrivoperationerna | ✅ |
| S3 | Godkännandekö och händelselogg | ✅ |
| S4 | Designstopp: nya operationer, se [OPERATIONER_BESLUTSFORSLAG.md](OPERATIONER_BESLUTSFORSLAG.md) | ✅ Godkänt, B-032 |
| S5 | Anslutning, aktuell lön, kontaktuppgifter, arbetsgivare | ✅ |
| S6 | Skarp verifiering i Lakebase | ✅ Backup `20261012T193537Z`. Verifieringsposten AL-000499 anslöts, fick ändrad lön och löneunderlag och sattes i fribrev. Rader och händelselogg stämmer (ATT_GORA) |
| Paket A steg 7 | Sidan *Premier och betalningar*, se [designstoppet P1-PREMIE-001](PREMIEFLODE_DESIGNSTOPP.md) §8 | ✅ B-046, tabellerna i Lakebase 2026-11-08 |
| Paket B steg 8 | Sidan *Pensioner och utbetalningar*, se [designstoppet P1-PENSION-001](PENSIONSAVRAKNING_DESIGNSTOPP.md) §10.1 | ✅ B-056, mergad 2026-11-26; steg 4–7 ännu inte i Lakebase |

## Beroenden

- **Tjänstelagret (Fas 1f, B-028).** UI:t anropar bara dess operationer. Se `02_system/tjänstelager.md`.
- **Fas 3 (AI-abstraktionslagret, B-009)** ✅ byggdes 2026-10-11 i `src/ai/`.
  - Handläggaragenten använder dessutom harness (Fas 3b), ✅ byggd 2026-10-24
    i `src/agents/` (3b-1–3b-8, röktestet gick igenom hos båda leverantörerna), se `02_system/harness.md`.
- **`cases`-tabellen** och ärendeoperationerna är byggda enligt
  [ARENDEN_BESLUTSFORSLAG.md](ARENDEN_BESLUTSFORSLAG.md), godkänt som B-033.
  Tabellen och agentrollens läsrätt finns i Lakebase; ärendeflödet är verifierat där 2026-11-02 (F5-5–6).

## Befintlig grund i repot

- Kod: `src/web/` (FastAPI + Jinja2 + HTMX) och `src/services/` (tjänstelagret)
- Start: `python scripts/web/start_ui.py`, och `.claude/launch.json` i Claude-appen
- Tester: `tests/test_web_*.py`, plus tjänstelagrets tester
- Beslut: B-020 (handläggar-UI före kundportal), B-017 (människa som fullständig operatör), B-028 (tjänstelager),
  B-030 (de första skrivoperationerna), B-032 (anslutning, stamdata och arbetsgivare)
- Datamodell: `02_system/databasschema.md`, `src/models/`
- AI-lager och agentramverk: `02_system/ai_abstraktion.md`, `02_system/agentekosystem.md` (team `forsakring`)

## Nästa steg

**Byggt lokalt 2026-10-31 på operatörens uppdrag:** ärendebunden dialog med
fria deluppdrag, överlämning, komplettering och övertagande samt varaktig kö,
daglig arbetare och versionsbunden granskningspolicy. Mänsklig granskning
är standard; dagligt urval av arbetsgivarens nya rapporter och rättelser är valt i B-043,
automatisk slutbehandling är avstängd. Tabellerna
är införda i Lakebase efter backup och OK samma dag. Individbunden teamdelegering och extern
komplettering är fortsatt stängda. Se [plan, drift och gränser](../../02_system/arendedialog_och_automation.md).

**Prioriteringsförtydligande 2026-10-27:** fullfölj befintlig verifiering inom
gällande datum och mandat. Nästa samordnade verksamhetsuppdrag att avgränsa
är paket A (V-01–03): löneunderlag → premie/faktura → mottagen betalning och
avstämt underlag till kapital/garanti och ekonomi. Projekt 1 samordnar
försäkringsoperationerna med projekt 4:s regler, [projekt 6:s ekonomikontrakt](../06_avdelningsfunktioner/PROJEKTPLAN.md)
och kassaflödesgränsen mot projekt 5. Avgränsa kontrakt, ansvar och normal-/
avvikelsefall före kod; ingen sådan implementation är startad genom dokumentuppdraget.
*2026-11-07:* [designstoppet P1-PREMIE-001](PREMIEFLODE_DESIGNSTOPP.md) är godkänt
med valen PA1–PA10 av Karl samma dag och loggat som B-046; byggordningen står i §12.

Den närmaste fråge-/rapportkedjan i [projekt 10](../10_operatörscentral/PROJEKTPLAN.md)
är ett separat avgränsat arbetsförlopp. Den utökar inte handläggaragentens
ärendemandat och ersätter inte paket A:s verksamhetsmotorer.

- Följdpunkterna i `ATT_GORA.md` under Fas 4:
  - anställningshistorik
  - lönehistorik
  - namnbyte
  - arbetsgivarens uppgifter och avslut
  - försäkringsbesked
  - interna id:n i adresserna
- Agentförslag och hela ärendeflödet är slutverifierade i F5-5–6 (klart 2026-11-02, se ATT_GORA).
- Verifiera hela verksamhetsflödet med ärendearbetaren från 2026-11-01 enligt [planen](../../02_system/arendedialog_och_automation.md); välj återkommande ärendefall och aktivera därefter F5-7:s schema/policy. Designstopp 2026-11-02: [beslutsunderlaget](SJALVSTANDIGA_ARENDEN_BESLUTSFORSLAG.md) godkänt som B-043. Policyn `case-work-v2` verifierad i demo, `svc_test` och Lakebase samma dag och mergad till main; uppgiften i Windows Schemaläggaren skapades 2026-11-03, och de första körningarna 2026-11-04 och 2026-11-07 gick utan fel med tom kö.
- Samordna modelloberoende bolagsdialog med [projekt 10](../10_operatörscentral/PROJEKTPLAN.md), OC-3, och försäkringsteamets område med OC-8 (B-036).
- *2026-12-11:* [beslutsförslaget om standardflöden på schema](STANDARDFLODEN_BESLUTSFORSLAG.md) är godkänt av Karl samma dag (”Godkänn alla”, SF1–SF10); loggat som B-064 samma dag. Etapp 1 är byggd samma dag men inte införd i Lakebase (migrationen och en vecka med torrkörning kräver Karls OK, tidigast efter 2026-12-16). Paket A:s kedja och en förberedd månadsstängning körs av betrodd kod före ärendearbetaren, och bara undantag blir ärenden.

## Öppna designfrågor

### Underlag för löpande verksamhet och månadssimulering

[Processöversikten](../../01_domän/processer_översikt.md) fångar V-01–03 och V-08–09:
anställningshistorik, lön → faktura → mottagen premie, bredare ärendeintag och besked.
Paket A föreslås samordna dessa led; paket B behöver försäkringsoperationer för pension,
kapital och betalning innan de kan exponeras i UI eller kundportal. Fler agentprofiler
ersätter inte dessa motorer. Bryt ned beroendena vid nästa designstart, inklusive
arbetsgivarfil, systemskapade avvikelser och tidsfristuppföljning efter `salary_report`.

### Befintliga gränssnittsfrågor

Se `ATT_GORA.md` 🔵 och projekt 10 för den breda dialogens historik och verktygsmandat.
Fria fil-/CRUD-rättigheter i den äldre adminutredningen är inte bygginstruktion.

Kvar i detta projekt:
- **Autentisering.** I v1 körs UI:t bara lokalt utan inloggning, och verklig autentisering behövs före
  kundportalen.
- **Delad backend med kundportalen.** Tjänstelagret är redan gemensamt.
