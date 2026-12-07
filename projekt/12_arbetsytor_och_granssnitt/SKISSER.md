# Projekt 12 – skisser av skalet, dialogytan och sidochatten (F3)

> **Underlag till** designstoppet (F4) i [projekt 12](PROJEKTPLAN.md), enligt B-061 och
> [intervjun](INTERVJU.md). **Status:** första versionen 2026-12-06, godkänd av Karl samma dag ("ser väldigt bra ut").
> **Öppna** [`skisser/index.html`](skisser/index.html) direkt i webbläsaren. Skissväljaren högst upp
> byter mellan de fem vyerna, och flera knappar och länkar i skisserna leder vidare.

Skisserna följer Digital klarhet 1.0 (B-034) med Certas märke. De är fristående HTML utan
koppling till webben, och alla belopp, namn, ärenden och beslut är exempeldata. Inga modeller körs.

## De fem skisserna

| Nr | Skiss | Visar | Att titta på |
|---|---|---|---|
| 1 | Operatörens startsida | Hälsning och inmatningsruta, fyra förslag (en per frågetyp), väntande beslut. Sidomenyn har Nytt samtal, Väntande beslut, arbetsytorna och senaste samtal | Är det rent nog? Saknas något i menyn? |
| 2 | Svar med rapport och beslut | Ett svar på fakturafrågan med körspår, flödesbild, rapportkort och källor. Ett beslutskort för en regeltolkning med Godkänn, Avslå och Fråga om underlaget. Ett ärligt *ej beräknat* för konsolideringen | Hur mycket av underlaget ska synas direkt? Är beslutskortet tydligt nog? |
| 3 | Handläggarens startsida | Samma dialogyta men bara med Försäkrings vyer och handläggaragenten. Inga andra team syns | Passar dialogen som startsida för en handläggare, eller ska vyn Ärenden vara startsidan? |
| 4 | Vy med sidochatt | Aktuariens vy med nyckeltal, diagram och tabell. Sidochatten till höger har diagrammet och tabellen som kontext, markerade som etiketter ovanför inmatningen. Agenten förklarar diagrammet och påpekar att axeln inte börjar på noll. På mindre skärmar krymper menyn till en ikonlist | Är det så du tänkt dig "vad är det för graf?"? |
| 5 | Nekad sida | Vänlig sida när en handläggare öppnar en annan rolls adress, med knapp till startsidan | Räcker det, eller ska man skickas direkt till startsidan? |

## Val som skisserna förutsätter

Följande ska prövas i designstoppet och är inte beslutade:

- **Märket:** gränssnittet heter Certa (med undertiteln Tjänstepension eller rollens yta) i stället
  för ordmärket Artificiellalecta i dagens webb.
- **En sidomeny i stället för toppmenyer:** arbetsytorna och senaste samtal i samma meny, med
  högst två nivåer.
- **Varje roll har dialogen som startsida och sin agent i samtalet.** Operatören pratar med
  orkestratorn, och teamrollerna pratar med sitt teams agent (B-036).
- **Vyns kontext som etiketter:** det agenten ser av vyn visas för användaren och kan tas bort.
  Vyn skickar en beskrivning (mått, period, källa), inte en skärmbild.
- **Beslut som kort i samtalet,** loggade som i godkännandekön.
- **Kostnad och körspår syns i svaret** i kort form, med körspåret ett klick bort.

## Exempelrapport

[`skisser/exempelrapport_fran_faktura_till_kapital.pdf`](skisser/exempelrapport_fran_faktura_till_kapital.pdf)
visar hur rapporten i skiss 2 kan se ut, gjord med bolagets rapportmall i Digital klarhet (sex sidor
med omslag, flödesbild, fakturor, kapitalbrygga och underlag). Siffrorna kommer från simuleringens
period 2026-10 och novembers stängning och stäms av i skriptet
[`build_invoice_to_capital_example.py`](../../scripts/documentation/build_invoice_to_capital_example.py).
Räkneexemplet för en försäkrad är illustrativt. Rapporten är gjord för hand som skiss, inte av agenterna.
