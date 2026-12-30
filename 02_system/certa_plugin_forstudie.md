# Certa som plugin i kundens egen AI-assistent – förstudie

> **Status:** Förstudie 2026-12-30 på Karls uppdrag. Inget är beslutat eller byggt.
> **Idé:** [idélistan](idelista.md#certa-plugin-i-kundens-egen-ai-assistent).
> **Berör:** B-006, B-024, B-028, B-065 (D13), [agentekosystemet §9](agentekosystem.md),
> [projekt 3](../projekt/03_kundportal/PROJEKTPLAN.md) och [projekt 7](../projekt/07_kundchattbot/PROJEKTPLAN.md).

## 1. Slutsats

Det går att bygga, och samma server fungerar i både ChatGPT och Claude. Båda ansluter till egna
tjänster med protokollet MCP och loggar in användaren med OAuth.

Själva MCP-servern är den lilla delen, eftersom tjänstelagret redan har operationerna. Det som kräver
arbete är kundens identitet, en internetadress med riktig inloggning och data som räcker till de
svårare frågorna. Kundens identitet ska ändå byggas i AP12 för kundportalen. Pluginet blir därför en
tredje ingång till samma kundsida, bredvid portalen och chattboten.

**Rekommendation:** håll pluginet utanför genomgången vecka 8, men utforma AP12 så att det passar
(§7). Bygg därefter i stegen i §6.

I Sverige finns redan två förebilder. Montrose öppnade en MCP-koppling i mars 2026 och Nordnet startade
en betatest den 17 december 2026. Båda stöder assistenter från OpenAI, Anthropic och Google. Hos Montrose
kan assistenten läsa och föreslå, kunden godkänner i Montrose egen app och åtkomsten gäller i 90 dagar.
Det mönstret passar bolagets princip om människa i loopen (MASTER_CONTEXT §3.5). [1][2]

## 2. Så fungerar det

1. Kunden lägger till Certa i sin assistent och loggar in på Certas egen inloggningssida.
2. Kunden ser vad assistenten får läsa och godkänner. Assistenten får en tidsbegränsad nyckel (token)
   och aldrig kundens lösenord.
3. Kunden frågar "Vad är mitt kapital?". Assistenten väljer ett av Certas verktyg.
4. Certas MCP-server kontrollerar nyckeln och tar reda på vilken kund den gäller.
5. Tjänstelagret kör operationen som aktören `customer`, med en databasroll som bara ser kundens rader.
6. Assistenten får ett kort, daterat svar med källa och formulerar det för kunden.

Assistenten får **aldrig fri tillgång till databasen**. Den väljer bland färdiga verktyg med strikta
indata. Kundens identitet kommer alltid från nyckeln och finns inte som argument i något verktyg, så
assistenten kan inte be om någon annans uppgifter.

## 3. Vad kan kunden fråga?

| Fråga | Underlag i dag | Vad som saknas |
|---|---|---|
| Vad är mitt kapital? | Kapitaljournalen, senast stängda månad | En kundläsning ur journalen. **Använd inte `get_insured_overview`:** dess kapital är summan av betalda premier, utan avkastning och avgifter |
| Hur länge har jag tjänat in pension? | ITP1-start, anställningens start och premiehistorik från 2023 | En sammanställning för kunden |
| Vad har min arbetsgivare betalat in? | `get_premium_history` | Kundavgränsning |
| Vad händer om jag tar ut på tio år? | `preview_payout_plan` räknar på en registrerad begäran | En fristående prognos med scenarierna i [PR-ITP1-029](../01_domän/produktregler/PR-ITP1-029-information.md) |
| Får jag pausa min utbetalning? | Försäkringsvillkor och produktregler | Sökning med källhänvisning, delas med chattboten |
| Hur har andra med liknande karriär tagit ut sin pension, och hur gick det? | Räcker inte | Se nedan |

**Jämförelsefrågan kräver nytt underlag.** Datamodellen har en arbetsgivare och en anställning per
person och ingen yrkesuppgift. Beståndet har fyra simulerade pensionärer, och den första utbetalningen
är planerad till 4 januari 2027. Det finns alltså inga avslutade utfall att jämföra med. Vägen dit är:

1. Simulera ett separat jämförelsebestånd med karriärer, uttagsval och färdiga utbetalningar.
   Märk alla svar som simulerade.
2. Låt kod avgöra vilka som liknar kunden, till exempel efter födelsedecennium, löneutveckling och
   antal premieår. Då blir urvalet detsamma varje gång och går att förklara.
3. Visa fördelningar: valt uttagsår, uttagstid, månadsbelopp och total utbetalning.
4. Dölj grupper under tio personer, samma gräns som i dag (`MIN_CELL`). Tillåt bara fasta
   jämförelser, så att upprepade frågor inte kan ringa in en enskild person.
5. Beskriv vad andra gjorde. En personlig rekommendation kan vara rådgivning och kräver
   en egen prövning enligt [distributionsunderlaget](../04_regulatoriskt/02_tvärgående/distribution.md).

## 4. Krav från ChatGPT och Claude

| | ChatGPT | Claude |
|---|---|---|
| Lägga till egen server | På webben, under Plugins. **Planerna är oklara:** OpenAI:s hjälpsida nämner Business, Enterprise och Edu, medan andra guider även anger Plus och Pro [3][4] | Alla planer. Gratisplanen har plats för en egen koppling [5] |
| Mobil | Servern kan bara läggas till på webben [3] | Kopplingen fungerar även i mobilen [5] |
| Nå en server på egen dator | Ja, med Secure MCP Tunnel för test. Inloggningsservern kan ändå behöva vara nåbar från internet [6] | Tunnel finns bara för Enterprise. Annars krävs en publik HTTPS-adress på port 443 [5] |
| Inloggning | OAuth 2.1 med PKCE (S256). Klienten identifieras med CIMD, DCR eller fördefinierad klient [7] | Samma, enligt samma specifikation [8] |
| Paket med instruktioner | Plugin med MCP-server och skills [9] | Plugin med MCP-server och skills [10] |
| Publik katalog | Demoplugin godtas inte, och myndighetsnummer som personnummer räknas som förbjudna uppgifter [9] | Kräver bland annat integritetspolicy och testkonto. Pengaflyttar kräver mänsklig kontroll [11] |

Ett simulerat bolag hör inte hemma i den publika katalogen. Det behövs inte heller: en egen server kan
läggas till direkt i det egna kontot och används då på riktigt i ChatGPT eller Claude.

MCP-specifikationen från 2026-07-28 kräver att servern bara godtar nycklar som är utfärdade för just den.
Servern får inte skicka vidare andra nycklar. DCR är utfasat till förmån för CIMD men finns kvar tills
vidare. Inloggningen får skötas av en separat tjänst. [12] Bägge leverantörernas dokumentation hänvisar
till versionen från 2025-11-25, så stödet för den nya versionen behöver provas.

## 5. Arkitektur och skydd

- **Egen process.** MCP-servern körs skild från Certas webb. Certas interna inloggning är byggd för
  den lokala datorn (`127.0.0.1`) och ska inte öppnas mot internet.
- **Färdig inloggningstjänst.** OAuth-delen är för känslig för egenbygge. Välj en etablerad produkt med
  stöd för CIMD eller DCR, PKCE S256 och nycklar bundna till Certas adress.
- **Eget syntetiskt bestånd.** Första publika versionen läser en isolerad kopia och har ingen
  anslutning till Lakebase i drift. Karl kopplas till en påhittad kund.
- **Kund via assistent är en egen väg.** Loggen visar kund, assistent, verktyg och samtycke.
  En ansluten AI-klient räknas aldrig som en människa ([harness](harness.md)).
- **Läsning först.** Senare kan assistenten lämna en begäran, till exempel om uppskov. Den blir ett ärende
  först när kunden har bekräftat den inne i Certa. Beslut och utbetalningar fattas av handläggaren enligt
  [kundkontraktet Z12](../projekt/01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md).
- **Så lite data som möjligt.** Inga personnummer, kontonummer eller kontaktuppgifter i svaren.
- **Kunden styr åtkomsten.** Portalen visar anslutna assistenter och kan stänga av dem direkt.
  Föreslagen giltighetstid är 90 dagar.
- **Uppgifterna lämnar Certa.** Svaret går till det AI-företag kunden har valt. Det ska stå vid samtycket.
  Med verkliga kunder krävs en egen dataskyddsbedömning före start.
- **Gränser.** Tak för antal anrop per kund, och ingen kundtext eller nyckel i loggen.

Samma server kan användas av en lokal modell på Karls egen dator. Då lämnar uppgifterna inte
hans egna system, förutsatt att även assistenten körs lokalt.

## 6. Byggordning

| Steg | Innehåll | Storlek | Kräver |
|---|---|---|---|
| **P1 Lokal prototyp** | Tre läsverktyg (kapital, intjänande, villkor) mot en fast syntetisk kund. Provas med Claude Code på samma dator | Liten | Kundläsning ur kapitaljournalen |
| **P2 Inloggad åtkomst** | Kundidentitet, avgränsad databasroll, inloggningstjänst och publik adress. Provas i Claude och ChatGPT | Stor | AP12:s kundidentitet, konton som Karl skapar |
| **P3 Prognos och begäran** | Uttagsprognos med scenarier och begäran som kunden bekräftar i Certa | Medel | P2, kundportalen |
| **P4 Jämförelse med andra** | Simulerat jämförelsebestånd, urvalsregler och skydd för små grupper | Stor | Metodbeslut. Kan förberedas separat |
| **P5 Certa-plugin** | Servern paketeras med instruktioner om begrepp, källor och frågor som ska till en människa | Liten | P2 |

**Prov som måste godkännas i P2:** kund A kan inte läsa kund B, en utgången eller återkallad nyckel nekas,
en nyckel utfärdad för en annan tjänst nekas, och kapitalet stämmer på öret med Certas egen sida.

## 7. Val för Karl

1. **När?** Rekommendation: P1 efter genomgången vecka 8. D13 i B-065 säger att kundsidan är sluten, så
   P2 behöver ett nytt beslut.
2. **Vad ska AP12 förbereda nu?** Rekommendation: tre saker som portalen och chattboten också behöver:
   - aktören `customer` med uppgift om ingång (portal, chattbot eller extern assistent)
   - kundläsningar som tar identiteten från inloggningen och aldrig som argument
   - ett kapitalsvar ur journalen, med värdedag
3. **Vilken assistent först?** Rekommendation: Claude, eftersom planen inte är något hinder där.
   Prova sedan om *Add custom MCP server* finns i Karls ChatGPT-konto.
4. **Var ska den publika servern ligga?** Kräver ett externt konto och avgörs inför P2.

## Källor

Lästa 2026-12-30. Reglerna ändras ofta och ska kontrolleras igen före P2.

1. [Nordnets pressmeddelande 2026-12-17](https://www.inderes.dk/en/releases/nordnet-first-in-the-nordics-to-enable-autonomous-stock-trading-via-ai-starts-beta-test-with-customers)
2. [ISK-guiden om Montrose MCP](https://isk-guiden.se/montrose-mcp/) (andrahandskälla)
3. [OpenAI: Connecting custom MCP servers in ChatGPT](https://help.openai.com/en/articles/12584461)
4. [Fastero: ChatGPT MCP](https://fastero.com/blog/chatgpt-mcp) och [Tokenrip: plan limits](https://tokenrip.com/blog/add-mcp-to-chatgpt) (andrahandskällor)
5. [Claude: Custom connectors using remote MCP](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)
6. [OpenAI: Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
7. [OpenAI: Authentication](https://developers.openai.com/apps-sdk/build/auth)
8. [Claude: Connector authentication](https://claude.com/docs/connectors/building/authentication)
9. [OpenAI: Plugin guidelines](https://developers.openai.com/apps-sdk/app-submission-guidelines)
10. [Claude: Plugins reference](https://code.claude.com/docs/en/plugins-reference)
11. [Anthropic Software Directory Policy](https://support.claude.com/en/articles/13145358-anthropic-software-directory-policy)
12. [MCP: Authorization 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
