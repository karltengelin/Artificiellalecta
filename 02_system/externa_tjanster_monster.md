# Externa tjänster och verktyg – mönster och MCP-anslutningar

> **Status:** Utkast 2026-12-06. Ett designförslag med ett litet skelett i
> [`src/agents/external_services.py`](../src/agents/external_services.py) (kontrakt, simulator, journal,
> dataklasskontroll och MCP-förteckning; inget nätverk, ingen verklig leverantör). Inget är infört i `BESLUTSLOGG.md`.
> **Syfte:** Kunna förklara hur bolaget skulle ta in ett köpt verktyg (till exempel Legora för juridik och
> compliance) utan att bolagets styrning, behörigheter eller spårbarhet gröps ur. Legora är ett exempel,
> inget val.
> **Bygger på:** B-006 (personuppgifter och biträden), B-008, B-011, B-017 och B-024 (MCP-exponering),
> B-025 (enda modellväg), [harness.md](harness.md) §5.2 (gateways), [agentekosystem.md](agentekosystem.md) §9.

## 1. Grundregeln

Ett köpt verktyg är en **leverantör av en förmåga**, aldrig en del av styrningen. Bolagets källa till
sanning är repot och Lakebase. Leverantören får en härledd kopia och lämnar tillbaka **underlag**, inte beslut.
Allt som går in och ut passerar tjänstelagret eller gatewayen, där mandat, godkännanden och händelselogg gäller.

## 2. Mönstret i sex delar

| Del | Innebörd | Exempel (juridik/compliance) |
|---|---|---|
| **Förmågekontrakt** | Bolaget beskriver vad det behöver, oberoende av leverantör: indata, utdata, vad som är underlag. | `granska_avtal(dokument, playbook) -> avvikelser[]` |
| **Adapter per leverantör** | En tunn modul som översätter kontraktet till leverantörens gränssnitt. Byte av leverantör ändrar bara adaptern. | `legora_adapter`, `internal_adapter` |
| **Simulator** | En adapter som svarar deterministiskt utan nätverk. Används i tester och demos (liksom `FakeProvider` i B-025). | `fake_adapter` |
| **Mandat och dataklass** | Varje förmåga har ett eget mandat i åtkomstregistret och en dataklass som anger vad som får skickas. | Ingen persondata i `granska_avtal` |
| **Journalföring** | Varje anrop loggas med kontrollsumma på det som skickades och det som kom tillbaka, vem som anropade och vilken version av adaptern. | SHA-256 i händelseloggen |
| **Utträdesprov** | Ett test som visar att bolaget klarar sig utan leverantören: exporten fungerar och simulatorn tar över. | Körs vid varje adapterändring |

## 3. Integrationsdjup

| Nivå | Vad som händer | När |
|---|---|---|
| 0 Manuell | Operatören använder verktyget själv och för över resultatet för hand. | Utvärdering, engångsbehov |
| 1 Kontextsynk | Repot är källan. Playbooks, riskaptit och styrdokument exporteras som härledd, stämplad kopia till leverantören. Ändras repot ersätts kopian. | Första verkliga steget |
| 2 Verktygsanrop | En agent anropar förmågan via en gateway som skill-verktyg. | När nivå 1 fungerat |
| 3 Tvåvägshändelser | Leverantören skickar händelser (webhooks) in i bolaget. | Väntar |

Resultat från leverantören är **underlag eller utkast** och kräver mänskligt godkännande där ett beslut fattas.

## 4. Hur playbooks, riskaptit och styrdokument kopplas

- Bolagets egna dokument är källan: regelverkskarta, tolkningar, produktregler och styrdokument
  ([complianceöversynen](../03_skills/regelverk/complianceöversyn.md) kontrollerar att de hänger ihop).
- Det som skickas till leverantören är en **exportpost** med källa, version och kontrollsumma, så att varje
  svar går att knyta till exakt vilken text verktyget hade.
- Leverantörens egna playbooks (till exempel regler för avtalsgranskning) ska genereras från bolagets underlag
  eller godkännas som styrdokument. Annars finns två sanningar.
- Riskaptiten styr tröskeln för vad som går vidare automatiskt och vad som kräver godkännande.

## 5. MCP-anslutningar

MCP är det naturliga sättet att koppla på externa AI-verktyg, i båda riktningarna.

### 5.1 Riktning ut: bolagets förmågor för externa klienter

Redan beslutat i B-017/B-024 och `agentekosystem.md` §9: en pod kan exponeras som MCP-server med samma
skill-implementationer och samma behörighetsklass. Villkor: autentiserad, avgränsad extern aktör med eget
mandat, och en kopplad AI-klient räknas aldrig som human.

### 5.2 Riktning in: leverantörens MCP-server som verktyg för våra agenter

Reglerna för att koppla in en extern MCP-server:

1. **Aldrig monterad rå.** Agenten får inte se leverantörens verktygslista direkt. Varje tillåtet verktyg
   omsluts av ett eget `GatewayTool` med strikt indatamodell (okända fält nekas), så att bolaget bestämmer
   namn, beskrivning, sidoeffekt (`side_effect`) och om persondata ingår (`pii`).
2. **Verktygsbeskrivningar litas inte på.** Text från servern (namn, beskrivningar, svar) är data, inte
   instruktioner. Beskrivningen som agenten ser skrivs av bolaget. Serverns svar behandlas som obetrodd
   text och får inte ändra mandat eller styra nästa steg.
3. **Tillåtelselista.** Bara uttryckligen namngivna verktyg exponeras. Ett nytt verktyg hos leverantören
   syns inte för agenten förrän någon granskat och lagt till det.
4. **Fastlåst version.** Verktygsförteckningen får en kontrollsumma. Ändrar leverantören den stoppas anslutningen
   tills en människa godkänt ändringen (skydd mot att verktyg byts ut i efterhand).
5. **Eget mandat.** Anslutningen har ett eget mandat i `access_register.yaml` och en egen pod. Den ärver
   inget från agenten som anropar.
6. **Dataklass före anrop.** Gatewayen kontrollerar att indata hör till en dataklass som får lämna bolaget
   (se avsnitt 7, ännu ej utformat). Utan godkänd klass sker inget anrop.
7. **Journalföring.** Anrop och svar loggas med kontrollsummor. Svaret lagras som underlag, inte som beslut.
8. **Simulator och utträdesprov.** Varje anslutning har en fake som svarar på samma kontrakt.
9. **Autentisering.** Nycklar per team i `.env` enligt B-025:s namnkonvention, aldrig i repot.

Det skiljer sig inte från hur interna gatewayverktyg fungerar i dag: MCP är bara transporten.

### 5.3 Kontraktet (byggt som skelett, testat i `tests/test_agents_external_services.py`)

```
ExternalCapability      name, version, input_model, output_model, side_effect, pii, data_class
ExternalAdapter         call(capability, arguments) -> result        # en per leverantör
SimulatedAdapter        deterministiskt svar, inget nätverk
McpConnection           server, tillåtelselista, förteckningens kontrollsumma, mandat
```

`ExternalService.tool()` gör en förmåga till ett `GatewayTool`, så att validering, mandat och logg
återanvänds. Skelettet visar att anrop journalförs med kontrollsummor (aldrig innehåll), att en dataklass utan
tillstånd nekas före anrop, att svar utanför kontraktet avvisas, att leverantörsfel inte läcker text och att en
ändrad verktygsförteckning stoppar anslutningen. Kvar: koppling till åtkomstregistret och `ecosystem.yaml`,
lagring av förteckningens kontrollsumma och en verklig MCP-klient.

## 6. Tvärgående krav

- **DORA:** register över IKT-tredjepartsleverantörer, och utträdesplan för kritiska funktioner.
- **GDPR (B-006):** biträdesavtal och behandling inom EU/EES för allt som kan innehålla personuppgifter.
- **AI-förordningen:** bedömning av användningsfallet innan verktyget används i något som påverkar kunder.
- **Kostnad:** räknas mot teamets budget enligt OC-2.
- **Ansvar:** bolaget ansvarar för resultatet även om det kommer från leverantören.

## 7. Senare: dataklasser som får lämna bolaget

Ännu inte utformat. Behövs en struktur som anger vilka dataklasser (till exempel syntetiskt, publikt,
bolagsintern, personuppgift, särskilda kategorier) som får skickas till vilken typ av leverantör, med
vilket avtal och i vilken region. Läggs i idélistan och tas när första verkliga leverantör är aktuell.

## 8. Öppna frågor

- Om Legora eller annan leverantör faktiskt erbjuder API eller MCP (okänt, uppgifter från tredje part).
- Var anslutningarnas tillåtelselistor och kontrollsummor lagras (föreslagen: bredvid `ecosystem.yaml`).
- Om anslutningen är en egen pod eller en gateway inom compliance-podden.
