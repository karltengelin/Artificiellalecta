# Designstopp – A8: kapitalbuffert E_min och kvartalsbokslut per 2026-12-31

> **ID:** P6-A8-001 | **Version:** 0.1 | **Datum:** 2026-11-30
> **Status:** valen A8-1–A8-10 godkända av Karl i chatten 2026-11-30: ”Godkänn alla”, loggade som **B-059** efter
> ”Logga och bygg” samma dag. **Steg (a)** – garantin på beslutad plan i journalutdraget – byggt 2026-11-30
> (`services/payout_valuation.py`, `tests/test_payout_valuation.py`). **Steg (b)** – månadskontrollen E_min – byggt
> 2026-12-01 (`services/capital_buffer.py`, tabellen `actuarial_checks`, `tests/test_capital_buffer.py`). **Steg (c)** – kvartalsbokslutet med känsligheter, avsättningsunderlag och G2 – byggt
> 2026-12-01 (`services/valuation_close.py`, tabellen `valuation_closings`, `tests/test_valuation_close.py`).
> Migrationen och novemberkontrollen kördes i Lakebase 2026-12-06. Se §10. **Avvikelse, godkänd och loggad i B-059 2026-12-01:** flödesmotorn som A8-6 och A8-8 bygger på
> avvecklades 2026-11-14 (bolagsorkestratören); G1 för E_min är därför en egen människooperation
> (`review_capital_buffer_check`), som `lock_valuation`. Se §8.
> **Uppdrag:** Karl 2026-11-30 (”Ja, ta A8”), efter att startinsättningen 520 000 kr enligt B-057 Q6 bekräftats.
> **Utgångspunkt:** `main` vid `c2477f4`, arbetsbranch `claude/nasta-pa-tur-22aac7`.
> **Underlag:** [PR-ITP1-028](../../01_domän/produktregler/PR-ITP1-028-garantifinansiering.md),
> [värderingskontraktet A1](VARDERINGSKONTRAKT.md), [aktuarieteamets plan](AKTUARIETEAM_PLAN.md) §2.2, §3.2–3.3 och §4.4,
> [P1-PENSION-001](../01_ärendehantering/PENSIONSAVRAKNING_DESIGNSTOPP.md) §9 och B-057 Q6.

## 1. Varför nu

- **B-057 Q6 är ett uttalat avsteg.** Bolagskontot får 520 000 kr (24 × decembers ΣM) utan stressgapet i
  PR-028. E_min ska räknas av aktuarien före live.
- **Kohorten född 1961–1962** får standardstart från februari 2027. Det behövs ett grundat belopp för nästa
  insättning före januaris stängning (tidigast 2027-02-01).
- **Den första basvärderingen saknas.** SIM-V gäller från 2026-12-31. Decembers stängning (tidigast 2027-01-01)
  ger journalens läge och avkastning till och med december, och då kan den första kvartalsbasen låsas.
- **Pensionärerna värderas inte i dag.** Journalutdraget märker uttagsdelar med beslutad plan som *ej beräknat*
  (`NOT_CALCULATED["payout_plan"]`). Från december har fyra pensionärer fem delar i utbetalning. Både FTA och
  E_min behöver värdera garantin på den beslutade planen.

## 2. Vad som redan finns

| Del | Var | Räcker för A8? |
|---|---|---|
| Dödlighet, svans och annuitetsfaktor med livsvarig och tidsbegränsad plan och pauser | `skills/calculation/actuarial_annuity.py` | Ja. `MortalityBasis.scaled(0.80)` finns redan för PR-028:s stress, och svansens ankare räknas om från den lägre q100 |
| FTA, VÅ och U per försäkring på SIM-V | `skills/calculation/fta_valuation.py`, `services/valuation.py` | Delvis: alla delar antas ha referensplanen livsvarigt från 66 |
| Journalutdrag (`source="ledger"`) | `services/ledger_extract.py` | Delvis: delar med beslutad plan blir *ej beräknade*. *Steg (a) byggt 2026-11-30: värderas per del* |
| Kundkapital per uttagsdel, G_j per del och beslutade M | journalen, `payout_plans`, `payout_amounts` | Ja |
| Likviditetsdelen 12 × ΣM och stressgapet ”ej beräknat” | `services/month_close.py`, `services/pension_claims.py` | Ersätts av A8:s resultat |
| `run_valuation`, `lock_valuation`, värderingssidorna | tjänstelagret, `/team/aktuarie/varderingar` | Ja |
| Flödesmotor med grindar som binder underlagets hash | `agents/flows` | *Rättat 2026-12-01:* avvecklad 2026-11-14 och ersatt av bolagsorkestratören; domänerna har egna beslutsvägar (se §8) |

## 3. Förslag att godkänna

| Val | Förslag | Alternativ |
|---|---|---|
| **A8-1 Uppdelning** | Tre steg i ordning: **(a)** värdering av garantin på beslutad plan, gemensam för FTA och E_min; **(b)** månadskontrollen E_min; **(c)** kvartalsbokslutet per 2026-12-31. Rapportunderlaget till compliance ingår inte (A8-9) | Allt i en leverans |
| **A8-2 Garantin på planen** | Journalutdraget tar med delar med beslutad plan. Varje del värderas från första månaden efter värderingsdagen på sin återstående plan: livsvarig, eller tidsbegränsad med återstående rättigheter, med pauser. Det garanterade månadsbeloppet är `max(ceil_öre(ΣG_j), bindande golv)`. Golvet gäller bara återstående rättigheter av de första 60 för livsvarig del (PR-009); därefter `ceil_öre(ΣG_j)`. Obetalda anspråk och betalningsskuld är inte FTA; de visas bredvid som journalens skuld | Golvet över hela livslängden (enklare och mer försiktigt) |
| **A8-3 E_min-formeln** | PR-028 ordagrant, per uttagsdel i. `V_stress_i = Σ_j G_j × A_j_stress + (ceil_öre(ΣG_j) − ΣG_j) × max_j A_j_stress`, och minst `golv × max_j A_j_stress` om ett bindande golv är högre. Varje G_j räknas på sin historiska garantigrund (SIM-HIST eller SIM-G) med dödsrisken × 0,80, 0 % ränta och full svans. Ej startad del värderas på sin beslutade plan, annars på referensplanen livsvarigt från 66. `E_min = Σ_i max(0, V_stress_i − C_i) + 12 × ΣM_nästa månad` | – (regeln är godkänd i PR-ITP1 v1.0) |
| **A8-4 Tidpunkt och källa** | Beräknas på journalens stängda läge per månadsslut t för månad t+1, efter stängningen och efter månadens planbeslut. Källan är bara journalen. Första körningen görs per 2026-11-30, efter novembers stängning och `pensioners.py --phase start`, så att 520 000 kr kan prövas mot E_min före decembers stängning | Bara vid kvartalsslut |
| **A8-5 Bruten buffert** | Om bolagskontot efter stängningen understiger E_min: ett ärende `capital_buffer` till operatören, och en varning i stängningens och centralens sammanställning med bristen i kronor. Inga operationer stoppas automatiskt i v1, eftersom produkten saknar en operation för *nya produktutfästelser* att stoppa. Gapet dokumenteras | Spärra nya planbeslut tills kapital tillförts |
| **A8-6 Lagring och flöde** | En ny tabell `actuarial_checks` (period, slag, underlagets kontrollsumma, resultat och aggregat per orsak, status). Operationerna `run_capital_buffer_check` (system, `write`) och `get_capital_buffer_check` (agenten läser aggregat). Flödet `monthly_actuarial_check` i flödesmotorn: beräkning → kontroller → aktuariens granskning (G1, människa) som binder kontrollsumman. Stängningens text ”ej beräknat” ersätts av en hänvisning till senaste granskade E_min. `register_company_capital` får hänvisa till kontrollens id (`emin_reference` finns redan) | Ingen tabell: räkna vid läsning |
| **A8-7 Första basen** | Basvärdering per 2026-12-31 med journalen som källa (det ”egna beslut” som P1-PENSION-001 §10 nämner), efter decembers stängning. Ingen förändringsanalys för den första basen, eftersom det saknas en låst IB. Den låsta basen blir IB för 2027-03-31. Känsligheterna i kontraktet §8 räknas: kurvan ±50 och ±100 bp, dödsrisken −10 % och −20 %, driftkostnaden +10 % och en avkastningschock på C | En informativ brygga från journalens ingående läge 2026-10-31 som scenario |
| **A8-8 Flödet `valuation_close`** | Datautdrag → kvalitetskontroll → värdering → känsligheter → agentens kommentar och utkast → **G1** aktuarien granskar och låser (`lock_valuation`) → avsättningsunderlag → **G2** människa godkänner underlaget. Avsättningsunderlaget är verifikationsförslag utan konton: FTA (livförsäkringsavsättning), villkorad återbäring och underskott U, med period, belopp och källkörningens kontrollsumma. För den första basen är beloppen ingående balanser | Utan agentkommentar i v1 |
| **A8-9 Compliance** | Rapportunderlaget till compliance (FI-rader) väntar tills M6 är gjord: compliance kontrollerar radkoderna mot gällande FFFS 2019:22 (kontraktet §12). Flödet slutar efter G2 | Gör M6 först och ta med rapportunderlaget |
| **A8-10 Behörigheter, prov och Lakebase** | `agent_aktuarie` får läsa kontrollens aggregat, inga individrader. Prov lokalt och mot `svc_test`. I Lakebase: migrationen för `actuarial_checks` efter backup, torrkörning och Karls OK; varje skarp körning (E_min per månad, basen och låsningen) efter Karls separata OK | – |

## 4. Acceptansfall

1. **Kontrollfall för V_stress.** En ej startad del med G_j på SIM-G och samma del på SIM-HIST: A_j_stress
   räknas med risk × 0,80 × 0,80 respektive grundens faktor × 0,80, och svansens ankare flyttas med den lägre q100.
   Facit räknas i provet, utanför koden.
2. **Öresgolv och beloppsgolv.** ΣG_j = 1 234,561 ger tillägget 0,009 × max A_j_stress. Ett bindande golv
   på 1 300 kr ger minst 1 300 × max A_j_stress.
3. **Startad del.** En livsvarig del med 24 utförda rättigheter värderas med golvet för de 36 återstående
   av de första 60 och därefter ΣG_j (A8-2). En tidsbegränsad del med 120 rättigheter och 10 utförda värderas på 110.
4. **C täcker.** När C_i ≥ V_stress_i bidrar delen med 0 kr till stressdelen.
5. **Likviditetsdelen** är 12 × ΣM för nästa månads beslutade belopp. Med dagens fyra pensionärer blir den
   12 × 21 664,63 = 259 975,56 kr.
6. **Bruten buffert.** Ett bolagskonto under E_min ger ärendet `capital_buffer` och en varning, men inga
   operationer stoppas.
7. **Idempotens.** Samma stängda läge och grunder ger samma kontrollsumma och ingen ny rad.
8. **Basvärderingen** per 2026-12-31 värderar alla delar inklusive pensionärernas. K10 (VÅ − U = ΣC − FTA)
   stämmer på öret, och inga delar med plan är *ej beräknade* (skälet `payout_plan` togs bort i steg a).
9. **Grindarna.** Utan G1 kan ingen bas låsas, och utan G2 finns inget godkänt avsättningsunderlag. Ändrat
   underlag efter granskningen kräver ny granskning.
10. **Paket B och main.** Stängningens belopp är oförändrade. Bara texten om stressgapet ändras, och
    jämförelsen med main enligt B-052 är identisk i övrigt.

## 5. Datum och spärrar

| Steg | Tidigast | Villkor |
|---|---|---|
| Bygge (a)–(c) | nu | Godkända val |
| Migrationen för `actuarial_checks` i Lakebase | efter mergen | Backup, torrkörning och Karls OK |
| Första E_min per 2026-11-30 | efter novembers stängning (2026-12-01) och `--phase start` | Karls OK |
| Bas per 2026-12-31, G1 och G2 | efter decembers stängning (2027-01-01 och efter paket A:s bankdel 2026-12-16) | Karls OK per grind |
| E_min per 2027-01-31 och insättningen för kohorten 1961–1962 | efter januaris stängning, före februaris utbetalning | Karls OK |

## 6. Utanför A8

Rapportunderlaget till compliance och FI (A8-9), solvens och kapitalkrav (A10), ALM och tillgångssida
(projekt 5, Codex), konsolideringsnivån, förändringsanalysen för perioder utan låst IB, optionsjustering (M5)
och 2027 års skattesats (`customer_tax_rate`), som läggs in när SLR publicerats.

## 7. Föreslagen beslutsloggspost

Efter Karls besked: en post B-059 som beskriver valen A8-1–A8-10 och avsteget från PR-028 i B-057 Q6 som
upphör när den första granskade E_min finns. Posten förs in först efter Karls OK.

## 8. Byggt i steg (b) och avvikelse från A8-6 (2026-12-01)

- **E_min** räknas enligt A8-3 i `skills/calculation/capital_buffer.py` (ren beräkning) och
  `services/capital_buffer.py` (journalen, planerna, golvet och kapitalet per uttagsdel ur steg a). Golvet
  värderas som PR-028 säger: minst `golv × max A_j_stress` över hela livslängden när det är högre än
  `ceil_öre(ΣG_j)`.
- **Lagring:** `actuarial_checks` (databasschema §9m) med bara aggregat och småcellsskydd. Ärendet
  `capital_buffer` utan person vid brist. Migrationen `migrate_actuarial_checks.py` kräver paket B steg 1–7.
- **Operationer:** `run_capital_buffer_check` (systemsteg; agenter nekas), `get_capital_buffer_check` (agent,
  aggregat) och `review_capital_buffer_check` (människa, G1).
- **Avvikelse:** A8-6 nämner flödet `monthly_actuarial_check` i flödesmotorn. Flödesmotorn avvecklades
  2026-11-14 (commit `40c92ee`, bolagsorkestratören), och domänytorna har egna beslutsvägar. G1 är därför en
  människooperation som binder kontrollsumman efter att underlaget räknats om, som `lock_valuation`. Samma
  fråga gäller `valuation_close` i A8-8 för steg (c). Karl godkände avvikelsen 2026-12-01, loggad som
  tillägg i B-059.
- **Stängningens text:** den senast granskade E_min före månaden ersätter "ej beräknat" i stängningens och
  bolagskontots sammanställning. Utan granskad kontroll och utan tabellen är texten som förut (acceptansfall 10).

## 9. Byggt i steg (c) (2026-12-01)

- **Ordningen** enligt A8-8, med grindarna som operationer (tillägget i B-059): `run_valuation` med
  `source="ledger"` per kvartalsslut → `prepare_valuation_close` (känsligheter och avsättningsunderlag) →
  aktuarieagentens rapport i arbetsbänken → **G1** `lock_valuation` → **G2** `approve_valuation_close`.
- **Känsligheterna** enligt kontraktet A1 §8 (`skills/calculation/valuation_sensitivity.py`): räntekurvan ±50 och
  ±100 bp, dödsrisken −10 % och −20 % (`MortalityBasis.scaled`, som PR-028:s stress), driftkostnaderna +10 %.
  ΔFTA, ΔVÅ och ΔU per kohort med småcellsskydd. *Karls val 2026-12-01:* avkastningschocken på C är ej beräknad
  tills tillgångssidan ger aktieandelen.
- **Avsättningsunderlaget:** FTA (livförsäkringsavsättning), villkorad återbäring och underskott utan konton, med
  period, belopp och källkörningens kontrollsumma. För den första basen är beloppen ingående balanser; senare
  baser visar IB ur den låsta basen före och förändringen.
- **Agentens kommentar** (*Karls val 2026-12-01*): aktuarieagenten läser underlaget (`get_valuation_close`, podden
  `aktuariell` och arbetsbänken) och skriver en rapport. Aktuarien kan binda rapporten i G2; den ska bygga på en
  läsning av just detta underlag. Inga nya skrivrättigheter för agenten.
- **Lagring:** `valuation_closings` (databasschema §9n), i samma migration som `actuarial_checks`
  (`migrate_actuarial_checks.py`), som ännu inte körts i Lakebase.
- **Utanför:** förändringsanalysen för den första basen (A8-7), rapportunderlaget till compliance (A8-9),
  bokföring och en sida i teamytan för bokslutet.

## 10. Införande i Lakebase 2026-12-06

Migrationen skapade `actuarial_checks` och `valuation_closings` efter backup
`backups/20261206T083530Z` och en skrivskyddad torrkörning. Befintliga tabellernas
radantal var oförändrade. `agent_aktuarie` fick SELECT på båda tabellerna och
läste sedan novemberutkastet med rollens egen anslutning.

Novemberkontrollen sparades efter backup `backups/20261206T083806Z` och godkända
underlagskontroller. Utkastet `03f9da88-950b-45d3-9e4a-78a79cb4977d` väntar på G1.
Granskningssumma `ec226afde61166f89acc64358fb98b4800293a4fb2f36b5ca6c7239778fb772e`.

| Per 2026-11-30 | Kr |
|---|---:|
| Stressgap | 2 811 102,10 |
| Likviditet för tolv månader | 259 975,56 |
| E_min | 3 071 077,66 |
| Bokfört bolagskapital | 520 000,00 |
| Brist | 2 551 077,66 |

Senare samma dag, var och en efter Karls OK och med egen backup (`scripts/simulation/paket_b_steg9/company_capital.py`):

- **G1** för utkastet `03f9da88…` (backup `backups/20261206T094439Z`), med Karl som granskare.
- **Påfyllning** av bolagskontot med 10 000 000,00 kr simulerat ägarkapital (`register_company_capital`, verifikation
  `25303dba…` i december, `emin_reference` till den granskade kontrollen; backup `backups/20261206T094721Z`).
- **Ny kontroll** per 2026-11-30, utkastet `94e34306-aced-4aa3-bd5a-2f57d4b91ddf` version 2 (backup
  `backups/20261206T095005Z`): E_min oförändrat 3 071 077,66 kr, bolagskontot 10 520 000,00 kr och brist 0,00 kr.

Version 2 granskades i G1 av Karl samma dag (backup `backups/20261206T095444Z`) och ersatte version 1. CASE-000029
stängdes med utfallet `no_action` (backup `backups/20261206T100231Z`), och påfyllningen är loggad som tillägg till
B-059. Kvartalsbasen
kan köras efter decembers stängning, tidigast 2027-01-01.
