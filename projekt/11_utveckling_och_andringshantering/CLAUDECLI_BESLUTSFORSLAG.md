# ClaudeCli-adapter och val av inloggning – beslutsförslag

> **Status:** Förslag 2026-12-06. §2–§4 är beslutade som B-060 (2026-12-06). Byggordningens steg 2–4
> är byggda 2026-12-13 inom B-065 AP9, se §8. Steg 1, den korta verifierande körningen, gjordes
> 2026-12-14 med Karls OK, se §8.
> Nivåtrappan i §5 är inte beslutad och ligger i [idélistan](../../02_system/idelista.md).
> **Hör till:** [Projekt 11](PROJEKTPLAN.md), U3 (kodkontraktet) och U6 (sandlådan).
> **Bygger på:** B-023, B-025, B-006, `02_system/harness.md` §10 och
> [utvecklaragenten](../../02_system/agenter/utvecklaragent.md).

## 1. Bakgrund

U3 har ett kodkontrakt (`Coder.propose(task, workspace, timeout) → EditProposal`) och en
första CLI-adapter, `CodexCli` (`src/agents/development_codex.py`). Adaptern är bara
provad mot en processdubbel. Utvecklaragentens rollbeskrivning säger att en mänsklig
kodare, Codex eller Claude Code ska kunna arbeta mot samma kontrakt, men det finns ingen
Claude-adapter. Demoskriptet `scripts/demo/run_development_case.py` kör dessutom bara den
skriptade kodaren.

Operatören vill (a) ha en `ClaudeCli` bredvid `CodexCli`, (b) kunna välja mellan
personlig licens och egna API-nycklar för att demos inte ska behöva kosta pengar, med
riktig modell i båda lägena, och
(c) veta hur långt utvecklaragentens mandat bör sträcka sig.

## 2. Förslag: `ClaudeCli`

Ny modul `src/agents/development_claude.py` som speglar `CodexCli`:

- Samma konstruktor: absolut sökväg till körbart program och en isolerad miljö
  (`isolated_env`) som varken ärver webbprocessens miljö eller `.env`.
- Samma kontrakt in och ut: `CodingTask` som JSON i indata, `EditProposal` som
  schemavaliderad utdata, samma gräns på 128 000 tecken och samma felmeddelande-typ
  (`CodingError`).
- Skillnad mot Codex: kodaren får uppgiftens källfiler i `CodingTask.files` och behöver
  inte läsa arbetsytan. Claude-anropet kan därför köras **utan några verktyg alls**,
  vilket är strängare än Codex läsläge. Ingen filläsning, ingen shell, inga MCP-servrar,
  ingen sessionslagring, en tur.
- Anropet är icke-interaktivt (`claude -p`) med JSON-utdata och schema. Den exakta
  flaggsättningen (verktyg av, ett steg, ingen sessionslagring, inga användarinställningar,
  inga MCP-servrar, schema för utdata) **måste verifieras mot `claude --help` och
  dokumentationen för den installerade versionen innan bygget**. Jag har inte kört
  kommandot här.
- Svaret från CLI:t är ett kuvert med bland annat resultat och användning. Adaptern plockar
  ut förslaget, validerar det mot `EditProposal` och sparar användning och kostnadsuppgift
  i körjournalen (se §4).

Tester: samma mönster som `CodexCli` i `tests/test_web_development.py`, det vill säga en
lokal testdubbel som ersätter processanropet. Dessutom prov som visar att miljön byggs
rätt i båda lägena (§3) och att ingen nyckel hamnar i journal, resultatfil eller logg.
En körning med riktig modell är en separat, manuell åtgärd som kräver operatörens
godkännande och syntetiskt underlag, som U6 redan föreskriver.

## 3. Förslag: ett val mellan personlig licens och API-nyckel

Två inställningar i `.env` (gitignorerad), dokumenterade utan värden i `.env.example`:

| Inställning | Värden | Standard |
|---|---|---|
| `DEVELOPMENT_CODER` | `claude`, `codex` | Ingen. Måste anges |
| `DEVELOPMENT_CODER_AUTH` | `subscription` (personlig Claude Code- eller Codex-licens), `api_key` (egna nycklar hos Anthropic respektive OpenAI) | Ingen. Måste anges |

Båda lägena kör den riktiga modellen. Det finns ingen skriptad kodare som val. Saknas någon
inställning avbryts körningen med ett tydligt besked, så att ingen körning oavsiktligt går
på fel betalväg. Den skriptade kodaren (`ScriptedCoder`) och processdubblarna finns kvar
enbart som testdubblar i testsviten. Demoskriptet, som i dag alltid använder
`ScriptedCoder`, ändras så att det kör den kodare du väljer.

Demoskriptet får motsvarande flaggor (`--coder`, `--auth`) som åsidosätter `.env` för en körning.
En liten fabrik (`src/agents/development_coder.py`) bygger rätt kodare och rätt `isolated_env`.
Webben och skriptet använder samma fabrik.

Reglerna för miljön är det viktiga, eftersom Claude Code och Codex väljer betalväg efter
vilka nycklar de ser:

- **`subscription`:** miljön får *aldrig* innehålla någon leverantörsnyckel, och fabriken
  tar uttryckligen bort sådana variabler. Annars kan en kvarglömd nyckel göra att en
  "gratis" demo debiteras. CLI:t använder den inloggning som operatören själv gjort
  en gång. Förslag: en egen profilmapp för utvecklingskörningar utanför repot (via CLI:ts
  inställning för konfigurationsmapp, att verifiera), så att inloggningen inte blandas med
  din vanliga och så att isoleringen mot ärvd miljö består.
- **`api_key`:** nyckeln hämtas från `ANTHROPIC_API_KEY_UTVECKLING` respektive
  `OPENAI_API_KEY_UTVECKLING`, alltså B-025:s namnkonvention med teamet `utveckling`, och
  läggs bara i barnprocessens miljö. Saknas nyckeln avbryts körningen. Den faller aldrig
  tillbaka på abonnemanget.
- **Ingen tyst växling åt något håll.** Valt läge och leverantör skrivs i körjournalen och
  resultatet (aldrig nyckeln) och visas på ärendet, så att det syns om en körning gick på
  licens eller nyckel.
- **Licensläget gäller operatörens egen användning.** Operatören är bolagets enda användare,
  så ingen annan går via licensen. Det är den användning som leverantörernas villkor
  stöder: Anthropic tillåter abonnemangsinloggning för den som köpt abonnemanget, men inte
  som väg för andra användare eller produkter, och OpenAI rekommenderar API-nyckel för
  obevakad automation men har ingen tydlig villkorstext om skriptad användning med
  ChatGPT-inloggning. Fabriken kräver därför att körningen startas av operatören själv
  (inloggad lokalt) och inte av ett schemalagt eller obevakat jobb. Om bolaget senare får
  fler användare, eller om körningar ska gå obevakat, gäller `api_key`. Se källorna i §7.
  Villkoren ändras, så de bör läsas igen vid det tillfället.

## 4. Beslut som behövs (föreslås, loggas inte)

**Förslag till beslutspost:** *Utvecklingsspåret får köra modeller via leverantörernas CLI:er
utanför `src/ai/`.* Det preciserar B-025 (enda modellväg) och `harness.md` §10, som säger att
en lösning utanför `AIClient` kräver ett uttryckligt arkitekturbeslut. `CodexCli` finns redan
men saknar loggat beslut. Villkor i förslaget:

1. Gäller bara ändringsärenden i projekt 11, inte bolagets övriga team.
2. Underlaget är syntetiskt eller bolagets egen källkod, aldrig personuppgifter (jfr B-006).
3. Allt går via kodkontraktet och U5/U6:s betrodda kontroller. CLI:t föreslår, betrodd kod
   tillämpar, testar och verkställer.
4. Läge (licens eller nyckel), leverantör, modell och användning journalförs per körning.
5. `subscription` kräver att operatören själv startar körningen. Obevakade eller
   schemalagda körningar, och användning av fler än operatören, kräver `api_key`.

Kostnad och användning hamnar utanför `src/ai/`:s kostnadslogg. Adaptern bör därför föra
över CLI:ts egen användningsuppgift till körjournalen så att utvecklingskostnaden syns.
I licensläget är den en beräkning, inte en faktisk debitering.

## 5. Avgränsning: vad får utvecklaragenten ändra i live?

Operatörens fråga var om agenten bara ska röra försäkringssystemet. Ändringsärendet har redan
fältet "berört system", så kontraktet hindrar inte bredare arbete. Det som behövs är en
trappa efter hur stor skada en felaktig ändring kan göra:

| Nivå | Område | Föreslaget mandat |
|---|---|---|
| 1 | Försäkringslogik, beräkningar, tjänstelagrets operationer | Som i projekt 11: granskat läge, ny pensionslogik alltid mänsklig granskning |
| 2 | Plattformen runt: webb/UI, dataflöden, dokumentation, tester, skript | Granskat läge, autonomi först efter egen policy per område (som U6) |
| 3 | **Styrlagret:** `src/agents/` (harness, `ecosystem.yaml`, scope, delegering), `src/ai/`, tjänstelagrets åtkomstregister och godkännandekö, mergepolicy, och utvecklaragentens egen sandlåda och mandat | Agenten får *föreslå och förbereda* ändringen med testbevis, men aldrig autonomt godkännande. Beslut av operatören och en granskare som inte är den agent som skrev ändringen |

Två grundregler för nivå 3 som jag skulle vilja ha uttryckligt beslutade:

- **Ingen självförändring av behörighet.** En körning får inte kunna ändra de regler som
  styr just den körningen: sandlådepolicy, godkännandeväg, åtkomstregister eller kod som
  avgör vad den får göra. Samma princip som "behörighet styrs av kod, inte av prompt",
  tillämpad på utvecklaren själv.
- **Oberoende granskning.** Den modell som skrev en nivå-3-ändring bör inte vara den enda
  som granskar den. Med två adaptrar går det att låta Claude skriva och Codex granska,
  eller tvärtom, utöver den mänskliga granskningen.

Själva trappan är ett eget beslut och byggs inte av adaptern. Adaptern är bara det som gör
det tekniskt möjligt att byta kodare.

## 6. Byggordning om förslaget godkänns

1. Verifiera Claude-CLI:ts flaggor och utdataformat mot installerad version (kort körning
   med syntetiskt underlag, med ditt godkännande).
2. `development_claude.py` och testdubbel, samt fabriken `development_coder.py` med de två
   inställningarna och reglerna i §3.
3. Koppla fabriken till demoskriptet (`--coder`, `--auth`) så att det inte längre
   använder `ScriptedCoder`, och till `.env.example`.
4. Journalföring av läge, leverantör och användning, samt visning på ärendet.
5. Beslutspost enligt §4 och, separat, beslut om nivåtrappan i §5.
6. Uppdatera [utvecklaragenten](../../02_system/agenter/utvecklaragent.md) och U3-avsnittet
   i [projektplanen](PROJEKTPLAN.md) när adaptern är verifierad.

## 7. Källor (kontrollerade 2026-12-06, endast sökträffar)

- [Claude Code: legal and compliance](https://code.claude.com/docs/en/legal-and-compliance)
- [Use the Claude Agent SDK with your Claude plan](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan,) –
  anger att ändringen av hur `claude -p` räknas mot abonnemanget pausades 15 juni. Aktuell
  status ej kontrollerad.
- [OpenAI Codex: CI/CD-autentisering](https://developers.openai.com/codex/auth/ci-cd-auth)
- [OpenAI Codex: icke-interaktivt läge](https://developers.openai.com/codex/noninteractive)

## 8. Byggt 2026-12-13 (B-065 AP9, D7)

- **`ClaudeCli`** (`src/agents/development_claude.py`) anropar
  `claude -p --output-format json --json-schema <EditProposal> --tools "" --no-session-persistence
  --strict-mcp-config --mcp-config {"mcpServers":{}} --setting-sources project --max-budget-usd <rest>`.
  I `api_key` läggs `--bare` till, som bara läser `ANTHROPIC_API_KEY` och aldrig inloggning eller
  nyckelring. Modell kan väljas med `DEVELOPMENT_CLAUDE_MODEL`. Flaggorna är kontrollerade mot
  `claude --help` för version 2.1.81. Kuvertet verifierades 2026-12-14 med en riktig körning av
  demoärendet (licens, tak 1 USD): `is_error` var falskt, förslaget gick att läsa och gav rätt rättelse
  på första försöket, `total_cost_usd` gav 0,0224 USD och `modelUsage` gav `claude-sonnet-4-6`. Om
  förslaget kom ur `structured_output` eller ur `result` sparas inte; adaptern klarar båda.
- **Kostnadstak per ärende (D7):** `DEVELOPMENT_CASE_BUDGET_USD` eller `--budget-usd`, standard 1 USD,
  högst 10 USD. Varje anrop får det som återstår som `--max-budget-usd`. När taket är nått startas
  inget nytt anrop och körningen blir `blocked`. Saknar kuvertet kostnad räknas anropet som att det tog
  resten av taket.
- **Fabriken** (`src/agents/development_coder.py`) kräver `DEVELOPMENT_CODER` och
  `DEVELOPMENT_CODER_AUTH`. Barnprocessen ärver bara systemvariabler, aldrig `.env`. I `subscription`
  får den ingen leverantörsnyckel och använder en egen profilmapp,
  `DEVELOPMENT_CLAUDE_CONFIG_DIR` (standard `~/.artificiellalecta/claude-utveckling`), via
  `CLAUDE_CONFIG_DIR`. Operatören loggar in där en gång:
  `$env:CLAUDE_CONFIG_DIR="<mappen>"; claude auth login`. I `api_key` används bara
  `ANTHROPIC_API_KEY_UTVECKLING` respektive `OPENAI_API_KEY_UTVECKLING`. Licensläget kräver att
  operatören startar körningen. Codex-adaptern har inget kostnadstak.
- **Journal och ärende:** varje anrop ger händelsen `development_coder_usage` med läge, leverantör,
  modell, anrop, kostnad och tak. `result.json` får fältet `coder`, och ärendesidan visar raden
  *Kodare*. I licensläget står kostnaden som beräknad.
- **Demoskriptet** `scripts/demo/run_development_case.py` kör vald kodare (`--coder`, `--auth`,
  `--budget-usd`). Den skriptade kodaren ligger kvar som testdubbel i U6:s policyprov
  (`scripts/demo/run_sandbox_policy.py`), som prövar sandlådan och inte kodaren.
- **Webben** startar ingen kodkörning i dag. Den läser bara körningens resultat.
