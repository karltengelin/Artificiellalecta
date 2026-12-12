# Agentkarta – ITP1 Administrationsplattform

> Samlad översikt över alla agenter i systemet. Varje agent har en detaljerad MD-fil i `02_system/agenter/`.
> Uppdatera detta dokument när agenter tillkommer, förändras eller tas ur drift.

---

## 1. Agentöversikt

Varje agent tillhör ett team (B-026). Teamets ledande agent är dess orkestrerare; specialister arbetar på uppdrag av den. Teamets verktyg är de skill-poddar som är monterade på teamet. De ingår i teamets harness-konfiguration, och harness ser till att agenten bara når dem – se `agentekosystem.md` §1 (begrepp), §3 och §5.

| Team | Agent | Roll i teamet | Funktionsområde | Status |
|------|-------|---------------|-----------------|--------|
| Försäkring & kund (`forsakring`) | [Handläggaragent](agenter/handlaggaragent.md) | Ledande (orkestrerare) | Kundadministration & ärendehantering | 🟡 Byggd för `salary_report` (F5-1–4); hela ärendeflödet verifierat i Lakebase 2026-11-02 (F5-5–6). Dagligt urval valt i B-043 och verifierat i demo, `svc_test` och Lakebase 2026-11-02; driften schemalagd 2026-11-03 med första körning 2026-11-04. Samtal och sidochattar med handläggaren byggda 2026-12-08 (B-063, [handlaggare_dialog.md](handlaggare_dialog.md)); fler ärendetyper återstår |
| Kommunikation (`kommunikation`) | [Kommunikationsagent](agenter/kommunikationsagent.md) | Ledande (orkestrerare) | Kund- & intressentkommunikation | 🔲 Ej påbörjad |
| Kapitalförvaltning (`kapital`) | [Portföljförvaltningsagent](agenter/portfoljforvaltningsagent.md) | Ledande (orkestrerare) | Kapitalförvaltning | 🟡 Beredning i lokal demo med portföljbedömning och valfritt orderutkast |
| Kapitalförvaltning (`kapital`) | [Aktieanalytikeragent](agenter/aktieanalytikeragent.md) | Specialist | Bolagsanalys | 🟡 Låst rapport- och marknadsanalys på beställning av teamledaren |
| Aktuarie & analys (`aktuarie`) | [Aktuarieagent](agenter/aktuarieagent.md) | Ledande (orkestrerare) | Aktuariell verksamhet | Dialog och analysarbetsbänk tillbyggda 2026-11-02: behöriga data, värderingsscenarier, kassaflöden, utfallsanalys, begränsad dödlighetsmodellering och källbundna diagram/rapporter. Full förändringsanalys, ALM och solvens har kvarstående beroenden; [drift](aktuarie_dialog.md) |
| Aktuarie & analys (`aktuarie`) | [Data scientist-agent](agenter/data-scientist-agent.md) | Specialist | Datahantering & analys | 🔲 Ej påbörjad |
| Regelefterlevnad & rapportering (`compliance`) | [Compliance-agent](agenter/compliance-agent.md) | Ledande (orkestrerare) | Regelefterlevnad | 🟡 Profil, källäsning, utkast och parametertolkning byggda (3c-T); modellverifiering 3c-V och generell regeländringshantering återstår |
| Regelefterlevnad & rapportering (`compliance`) | [Rapporteringsagent](agenter/rapporteringsagent.md) | Specialist | Regulatorisk rapportering | 🔲 Ej påbörjad |
| Ekonomi & inköp (`ekonomi`) | [Ekonomiagent](agenter/ekonomiagent.md) | Ledande (orkestrerare) | Ekonomi & redovisning | 🔲 Ej påbörjad |
| Ekonomi & inköp (`ekonomi`) | [Inköpsagent](agenter/inkopsagent.md) | Specialist | Inköp & avtalsgranskning | 🔲 Ej påbörjad |
| Utveckling & plattform (`utveckling`) | [Utvecklaragent](agenter/utvecklaragent.md) | Ledande (orkestrerare) | IT & dataplattform | 🟡 [U1–U5](../projekt/11_utveckling_och_andringshantering/PROJEKTPLAN.md#prova-u5-i-demo) verifierade i lokal demo med testdubblar. Ordinarie profil och köbevakning återstår |

---

## 2. Mandatbeskrivningar

Mandaten nedan är målbilden. Tabellen ovan och respektive agentinstruktion skiljer
byggt verktygsstöd från planerat arbete. Körpolicyn har profiler för
handläggare, compliance, aktuarie, bolagsorkestratör och kapitalteamets två
agenter. Compliance → aktuarie och portföljledare → aktieanalytiker är
avgränsade delegeringsvägar med egna profiler och delad rotbudget.
[Körpolicy och mandatgränser](harness.md#102-delegeringsregler-för-fas-3c)

**Compliance-agent**
Tolkar lagar, förordningar och föreskrifter och omsätter dem till operativa konsekvenser för bolaget. Ansvarar för styrdokumentsstruktur och tar emot eskaleringar från samtliga agenter i juridiskt tveksamma fall. (B-011)

**Handläggaragent**
Hanterar kundadministration och ärenden för ITP1 ålderspension utan efterlevande-/återbetalningsskydd (B-031). Byggt stöd gäller löneunderlagsärenden; intern routing och överlämning till den planerade Kommunikationsagenten återstår. Förmånstagarändringar ingår inte i produkten.

**Kommunikationsagent**
Äger alla utgående kanaler och kommunikationsmallar. Producerar kundutskick, mailsvar och standardiserade meddelanden på uppdrag av övriga agenter. Alla externa utskick kräver manuellt godkännande (§3.5).

**Data scientist-agent**
Utför statistiska analyser och bygger datamodeller. Levererar analytiska underlag till Aktuarieagenten, Rapporteringsagenten och Portföljförvaltningsagenten. Samarbetar med Utvecklaragenten kring datainfrastruktur.

**Portföljförvaltningsagent**
Beställer specialistanalys, bedömer rapportens betydelse för portföljen och
förbereder ställningstagande och vid behov ett diagnostiskt fondorderutkast.
Operatören granskar och fattar beslut. Projektets placeringsriktlinje är
fortsatt ett beslutsutkast.

**Aktieanalytikeragent**
Jämför rapporter och bereder värdering, avkastning och en källbunden tes med
invändning och bevakningspunkt. Teamledaren beställer analysen inom
kapitaluppdragets låsta källversion.

**Utvecklaragent**
Bygger och underhåller kod, agenter, skills och integrationer (utvecklarroll). Ansvarar för datapipelines och databasens integritet (data engineer-roll). Ingår i regelförändringsflödet.

**Aktuarieagent**
Ska ansvara för aktuariella beräkningar, antaganden och riskanalys. Utöver parameterändringars premieeffekt och A6:s FTA-aggregat finns en dialogbaserad analysarbetsbänk: dataupptäckt, scenarier, kassaflöden, erfarenhet, modellprövning och källbundna diagram/rapporter. Människan fastställer; full förändringsanalys och ALM har kvarstående beroenden. Se [arbetsväg och drift](aktuarie_dialog.md).

**Rapporteringsagent**
Ska samordna tillämplig myndighetsrapportering och intern rapportering till ledning och styrelse. Rapportkontrakt och arbetsdelning för risk- och solvensbedömning återstår i projekt 2/6. Krav på Solvens II/QRT eller en viss ORSA-process antas inte generellt. Alla externa inlämningar kräver manuellt godkännande (§3.5).

**Inköpsagent**
Granskar leverantörsavtal och säkerställer att de är förenliga med bolagets policies och regulatoriska krav (inkl. DORA:s krav på tredjepartshantering). Förbereder avtalsunderlag för manuellt godkännande (§3.5).

**Ekonomiagent**
Ansvarar för bokföring, budget och likviditetsuppföljning. Levererar finansiella underlag till Rapporteringsagenten och samarbetar med Inköpsagenten kring kostnadsuppföljning.

---

## 3. Agentinteraktioner

### Eskaleringsvägar

Alla agenter kan eskalera till **Compliance-agenten** vid juridiskt tveksamma situationer.

### Löpande samarbeten

Pilarna beskriver vilka underlag som flödar mellan agenterna. Arbete mellan **olika team** beställs via mottagarteamets ledande agent – inte direkt hos en specialist (B-026, `agentekosystem.md` §3.2 och §6.1). Inom ett team fördelar den ledande agenten arbetet.

```
Handläggaragent  ──────────────► Kommunikationsagent   (kundkommunikation)
Handläggaragent  ──────────────► Compliance-agent       (eskalering)

Data scientist-agent ──────────► Aktuarieagent          (analytiska underlag)
Data scientist-agent ──────────► Rapporteringsagent     (analytiska underlag)
Data scientist-agent ──────────► Portföljförvaltningsagent (portföljanalys)
Data scientist-agent ◄──────────► Utvecklaragent        (datainfrastruktur)

Aktuarieagent ─────────────────► Rapporteringsagent    (aktuariella underlag)
Aktuarieagent ◄────────────────► Portföljförvaltningsagent (ALM)

Portföljförvaltningsagent ─────► Rapporteringsagent    (portföljdata)
Portföljförvaltningsagent ─────► Compliance-agent       (placeringsriktlinjer)

Inköpsagent ◄──────────────────► Ekonomiagent          (kostnadsuppföljning)
Inköpsagent ───────────────────► Compliance-agent       (avtalsgranskning)

Ekonomiagent ──────────────────► Rapporteringsagent    (finansiella underlag)
Ekonomiagent ◄─────────────────► Portföljförvaltningsagent (värdering)
```

### Regelförändringsflöde (multi-agent)

Ett dedikerat flöde triggas när ett regelverk ändras. Dokumenteras separat i `02_system/Agentsystem/regelförändringsflöde.md`.

```
1. Compliance-agent      → tolkning och konsekvensanalys
2. Utvecklaragent        → identifierar kodpåverkan
3. Kommunikationsagent   → förbereder kundkommunikation (om relevant)
```

---

## 4. Designprinciper för agenter

- **Skills före nya agenter (B-008):** Ny funktion byggs som skill till befintlig agent. Ny agent skapas bara vid distinkt, annorlunda mandat.
- **Delat skillsbibliotek (B-007):** Alla skills ligger centralt i `03_skills/`. Varje agent har en deklarerad lista över vilka skills den får använda.
- **Behörighetsmodell (B-006):** Skills som rör personuppgifter är begränsade till de agenter som faktiskt behöver dem.
- **Människa-i-loopen (§3.5):** Alla externa åtgärder (utskick, rapportinlämningar, transaktioner, avtalssigneringar) kräver manuellt godkännande.
- **Team och skill-poddar (B-026):** Agenterna organiseras i sju team där den ledande agenten är teamets orkestrerare; behörighet ges per skill-pod. Se `agentekosystem.md` §3–5.

---

## 5. Hänvisningar

- Detaljerade agentbeskrivningar: `02_system/agenter/`
- Skillkatalog: `03_skills/skillkatalog.md`
- Regelförändringsflöde: `02_system/Agentsystem/regelförändringsflöde.md`
- Agentekosystem (team, poddar, delegering, modellval, nycklar): `02_system/agentekosystem.md`
- Beslutsrätt per roll och agentteam (genererad ur registret, B-065 K11): `02_system/beslutsratt_per_roll.md`
- Skydden mot agenterna och fallen som prövar dem (B-065 K2): `02_system/guardrailkarta.md`
- AI-lagret som alla agenter anropar modeller via: `02_system/ai_abstraktion.md`
- Arkitekturprinciper: `MASTER_CONTEXT.md §3`
- Beslut om agentarkitektur: B-006, B-007, B-008, B-011
