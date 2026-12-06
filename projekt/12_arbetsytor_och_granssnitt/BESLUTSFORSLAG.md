# Projekt 12 och flytten av OC-8 – beslutsförslag

> **Status:** Förslag 2026-12-06, beslutat och loggat som **B-061** samma dag. Inget är byggt.
> **Hör till:** [Projekt 12](PROJEKTPLAN.md).
> **Berör:** B-024 (delprojekten), B-036 (en plattform med teamområden), B-037 och B-038
> (operatörscentralen, OC-8).

## 1. Bakgrund

Karl tycker att bolagets gränssnitt är för röriga och vill att de ses över inför en visning
och för det fortsatta arbetet. Operatörens ingång ska bli en ren dialogyta mot
bolagsorkestratören. Varje roll ska bara se det den får använda. Dagens webb har två roller,
och det rollen saknar behörighet till ger en ren textsida med 403.

Projekt 10 äger i dag både operatörens förmågor och plattformen med teamområden (OC-8) och
står som ägare av ”VD-upplevelse, navigation”. En översyn av alla ytor och roller sträcker
sig över alla team och passar därför inte inom operatörscentralen.

## 2. Förslag (beslutat som B-061)

1. **Projekt 12 – Arbetsytor och gränssnitt inrättas** med mappen
   `projekt/12_arbetsytor_och_granssnitt/`. Projektet äger rollmodellen i webben, skalet med
   meny, startsidor och sökning, dialogytan som operatörens startsida och utformningen av
   varje arbetsyta.
2. **OC-8 flyttas från projekt 10 till projekt 12.** Projekt 10 behåller bolagsläget,
   agentekonomin, ledningsunderlaget, styrningen och bolagsorkestratörens förmågor (OC-1–OC-7).
   Navigeringen flyttas till projekt 12, och raden ”VD-upplevelse, navigation” i projekt 10:s
   ansvarstabell ändras i enlighet med det.
3. **Principer för gränssnittet:**
   - Operatörens startsida är en dialogyta. *Fråga bolaget* med beställningar, uppdrag och
     körspår ligger bakom samtalet som underlag som går att öppna.
   - Dialogytan är ordinarie ingång till bolaget och ingen demoknapp (B-037).
   - Ber operatören om en rapport, bild eller presentation används bolagets gemensamma förmåga
     i Digital klarhet automatiskt.
   - Det rollen saknar behörighet till visas inte. Servern nekar direktlänkar med en vänlig
     sida eller skickar användaren till startsidan.
   - Operatören når alla arbetsytor, vyer och dashboards. Övriga roller ser bara sina ytor.
4. **B-036 består.** Det blir en plattform med teamområden, och i ett teamområde nås bara
   teamets egen agent.
5. **Detaljerna avgörs i projektets designstopp** (F4) efter inventering, intervju och skisser:
   vilka roller som finns, hur skalet och dialogytan ser ut och i vilken ordning det byggs.

## 3. Motivering

- Gränssnittet går över alla team. Ligger det i projekt 10 blandas operatörens förmågor ihop
  med alla andras ytor.
- När gränssnittet hålls isär från förmågorna bakom kan skalet och dialogytan byggas medan
  källorna fylls på i sin egen takt.
- Principerna i punkt 3 är Karls uttalade riktning 2026-12-06 och styr inventeringen och
  intervjun.

## 4. Övervägda alternativ

- **Bygga ut projekt 10.** Färre projekt, men projekt 10 får då ansvar för handläggarens och
  aktuariens ytor, vilket går emot avgränsningen att specialistytorna ligger utanför centralen.
- **Göra det som backlogg under designsystemet i ATT_GORA.** Det saknar projektplan, ägare och
  acceptans för något som påverkar alla användare.

## 5. Konsekvenser

- MASTER_CONTEXT §4b och §7 får en tolfte rad. ATT_GORA, projekt 10:s plan och README
  hänvisar till projekt 12.
- Inga befogenheter, roller eller tabeller ändras genom beslutet. Rollmodellen byggs först
  efter designstoppet.
- Kapitalförvaltningens ytor anpassas efter samordning med Codex, som driver projekt 5.
