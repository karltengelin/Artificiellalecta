# Projekt 12 – intervju med Karl (F2)

> **Underlag till** skisserna (F3) och designstoppet (F4) i [projekt 12](PROJEKTPLAN.md), enligt B-061.
> **Genomförd** i chatten 2026-12-06 i två rundor, efter [inventeringen](INVENTERING.md).
> **Status:** sammanfattningen bekräftad av Karl i chatten 2026-12-06. Inget här är beslutat förrän i designstoppet.

## 1. Roller

Förutom **operatören**, som ser allt, och **handläggaren**, som ser Försäkring, ska fyra roller kunna
logga in med egna konton:

- **aktuarie** (aktuarieteamets yta);
- **kapitalförvaltare** (kapitalförvaltningens yta, projekt 5 hos Codex);
- **compliance** (yta saknas och behöver tas fram);
- **utvecklare** (ändringsärendena i projekt 11).

Varje roll ser bara sina egna ytor och vyer, enligt B-061.

**Datakälla:** alla roller ska som i dag kunna byta mellan Demo, Test och Lakebase, med varning
om osparade ändringar. Bytet ändrar inte vad rollen får se.

## 2. Operatörens dialogyta

- **Runt samtalet:** samtalshistorik i en sidomeny som i Claude och ChatGPT, genvägar till
  arbetsytorna och väntande beslut med antal. Bolagets läge i korthet valdes inte till
  startsidan. Det nås som vy och genom att fråga.
- **Beslut i samtalet:** ja. Ett beslut, till exempel att godkänna en regeltolkning eller en
  parameterändring, visas som ett kort i svaret med underlag och knappar. Det loggas på samma
  sätt som i godkännandekön.
- **Vyer och dashboards:** alla ytor finns i menyn, och svaren i samtalet länkar till rätt vy.
- **Dialogen ska först klara alla fyra frågetyper:**
  - hur saker fungerar, till exempel processer och flöden;
  - bolagets läge: bestånd, premier, obetalda fakturor, ärenden, pensioner och agentkostnader;
  - ekonomi och värdering: FTA, kapitalbuffert, bolagskontot och portföljen;
  - rapporter, presentationer och flödesbilder i Digital klarhet.

Enligt inventeringen klarar orkestratorn i dag bara regel- och villkorsfrågor. Alla fyra
typerna kräver alltså nya förmågor bakom dialogen (inventeringen §4).

## 3. Människor och agenter sida vid sida

Karl behöver se exempel innan frågan avgörs. Hans preliminära bild:

- Varje roll möter en **dialogyta som startsida**, med sitt teams agent, och når sina vyer
  enkelt därifrån.
- När man arbetar i en vy ska samma dialog kunna öppnas som **sidochatt**.
- **Drömläget:** agenten har vyn man tittar på i sin kontext. Frågar man "vad är det för
  graf?" i en vy med en graf ska agenten förstå att det gäller den grafen.

**Att visa i skisserna:** dialogytan som startsida för en teamroll, sidochatten öppen i en vy och
hur vyns innehåll (graf, tabell, ärende) syns som kontext i samtalet.

**Att utreda till designstoppet:** hur vyns innehåll förs till agenten. Det ska ske utan att
personuppgifter eller mer data än rollen får se följer med (harness §5.2). En rimlig väg är att
vyn skickar en beskrivning av vad som visas, till exempel diagrammets id, period, mått och
datakälla, i stället för skärmbilder.

## 4. Ordning före en visning

Karl valde alla fyra som viktiga före en visning:

- operatörens dialogyta;
- roller och inloggning;
- handläggarens yta;
- aktuariens yta.

**Förslag på byggordning** att pröva i designstoppet: först roller och skal, eftersom allt annat
bygger på dem, sedan dialogytan med förmågorna bakom, därefter handläggarens och aktuariens ytor
med sidochatten.

## 5. Till skisserna (F3)

1. Skalet med meny efter roll och en vänlig nekande sida.
2. Operatörens dialogyta: samtal, historik, genvägar, väntande beslut och ett beslutskort i ett svar.
3. Ett svar med rapport och flödesbild, och länkar till underlag och vy.
4. En teamroll (handläggare eller aktuarie) med dialogytan som startsida och sidochatten i en vy
   som har en graf eller tabell i kontexten.
