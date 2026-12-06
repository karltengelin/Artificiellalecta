# Kapitalanalys i rapportuppdrag

Ägare är teamet `kapital`. Domängatewayen binder varje anrop till den
lokala demomiljön, ett aktivt uppdrag, dess låsta källversion och rätt
ledar- eller barnkörning. Verktyget tar aldrig emot mandat eller källversion
som argument. Källornas modellrätt och tillgänglighet prövas vid läsning.

| Skill | Podd och sidoeffekt | Indata | Utdata och gräns |
| --- | --- | --- | --- |
| `read_capital_market` | `marknadsdata`, read | Tomt objekt | Källversion, kursdag, tillåtna källor och antal begränsade källor. Båda rollerna. |
| `calculate_equity_analysis` | `bolagsanalys`, compute | Tomt objekt | Beräkningsreferens, nyckeltal, källställen, prognos och avkastning från uppdragets antaganden. När rapporten är begränsad kan verktyget lämna tillåtna kursmått. Specialist. |
| `save_equity_draft` | `bolagsanalys`, write | Beräknings-id, observation, tes, invändning och bevakningspunkt | Sparad analysversion och utkastkvittens. Kräver full beräkning i specialistens egen körning. |
| `read_capital_portfolio` | `portfolj`, read | Tomt objekt | NAV, kassa, risk och provkalender för orderportföljen samt det egna uppdragets specialistutkast och daterade rapportportfölj. Teamledare. |
| `save_portfolio_draft` | `portfolj`, write | Analys-id, behåll/bevaka, motivering, uppföljning och datum. Vid behov en provorder med datum, ordertyp, motivering och eventuellt fond, sida och kvantitet. | Sparat ställningstagande med utkastkvittens. När en order kan prövas ingår beräknade villkor, risk, kassa och kostnad. Teamledare. |
| `delegate_to_specialist` | `delegering`, read | Tomt objekt | Harness återlämnar specialistens strukturerade svar, status och körreferenser. Start av den betrodda beställningen kräver teamledarens profil. |

Rapportberäkningar använder `capital.analysis`. Orderutkast använder
`CapitalOrders` för samma risk-, likvid- och kostnadskontroller som den
mänskliga beredningen. Endast operatörens beslut i domänen kan godkänna en order.
