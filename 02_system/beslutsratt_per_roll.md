# Beslutsrätt per roll

> **Genererad – ändra inte för hand.** Skapas med `python scripts/documentation/list_decision_rights.py`
> ur åtkomstregistret (`src/services/access_register.yaml`) med golven i B-028, körpolicyn
> (`src/agents/ecosystem.yaml`), teamens databasroller (`src/utils/agent_roles.py`) och webbens roller
> (`src/web/roles.yaml`). Kontrolleras av `tests/test_decision_rights.py`. Visas också i webben på
> `/central/beslutsratt`. Var skydden sitter och vilket prov som visar att de håller:
> [guardrailkartan](guardrailkarta.md) (B-065 K2 och K11).

Tre nivåer gäller varje operation i tjänstelagret (B-028):

- **Agenten gör själv** (`AGENT`) – inom teamets verktyg och mandat.
- **Agenten föreslår, en människa godkänner** (`APPROVAL`) – förslaget ligger i godkännandekön och
  verkställs först när en människa godkänner det. En agent kan aldrig godkänna.
- **Bara en människa** (`HUMAN_ONLY`) – agenten ser inte verktyget, och tjänstelagret nekar anropet.

Effektiv nivå är den strängaste av registrets nivå och golven: saknas i registret → `HUMAN_ONLY`;
`external` → minst `APPROVAL`; `write`/`external` vars produktregel inte är godkänd och giltig →
`HUMAN_ONLY`. En människa får alltid utföra allt (B-017); webbens roller avgränsar vilka arbetsytor
och vilka förslag varje roll når.

**Regelpaket:** PR-ITP1 v1.0 – infört (B-031, gäller från 2026-11-01).

## Översikt per roll

| Människans roll | Agentteam | Agenten gör själv | Agenten föreslår | Människan godkänner förslag |
|---|---|---|---|---|
| Operatör | `operator_central` (Bolagsorkestratör) | 13 | 0 | alla |
| Handläggare | `forsakring` (Handläggaragent) | 13 | 1 | `enroll_insured_person`, `receive_premium_payment`, `register_salary_report`, `set_policy_paid_up` |
| Aktuarie | `aktuarie` (Aktuarieagent) | 20 | 0 | inga – kräver operatören |
| Kapitalförvaltare | `kapital` (Portföljförvaltningsagent) | 10 | 0 | `approve_capital_order` |
| Compliance¹ | `compliance` (Compliance-agent) | 10 | 0 | inga – kräver operatören |
| Utvecklare | – | – | – | inga – kräver operatören |

¹ Compliance: Compliance får en första arbetsyta i ett senare byggsteg.

## Bara en människa

64 operationer är `HUMAN_ONLY` för alla agenter. De visas aldrig som verktyg, och tjänstelagret nekar anropet och loggar försöket. Skälet är golvet när golvet skärper, annars registrets kommentar.

### Beslut och ändringar (42)

| Operation | Typ | PII | Varför bara människa |
|---|---|---|---|
| `adopt_valuation_basis` | `write` | Nej | antagande med giltighetsdag och beslutsreferens |
| `allocate_unmatched_payment` | `write` | Nej | fördelning från avstämningskontot efter verifierad betalare (B-046) |
| `amend_salary_case` | `write` | Ja | – |
| `approve_payout_order` | `external` | Ja | hashbundet godkännande av bankfilen – den externa handlingen (X7, X12) |
| `approve_premium_month` | `write` | Nej | mänsklig analysgranskning, aldrig baslås |
| `approve_salary_file` | `write` | Ja | hashbundet godkännande: löneunderlag, premieunderlag och avvikelseärenden (B-046) |
| `approve_valuation_close` | `write` | Nej | grinden G2 efter låsningen; binder kontrollsumman och agentens rapport |
| `check_overdue_invoices` | `write` | Nej | daglig bevakning: payment_overdue-ärenden och eskalering (B-046) |
| `close_case` | `write` | Nej | utfall; avslag och manuell prövning motiveras (PR-ITP1-031) |
| `close_policy_month` | `write` | Nej | hashbunden månadsstängning; bara människa i steg 3 (PB12, S7) |
| `close_premium_month` | `write` | Ja | betrodd månadsavräkning och A6-brygga |
| `correct_premium_transaction` | `write` | Ja | rättelse med motpost; negativ ändring avgörs av människa (PR-ITP1-019, -031) |
| `create_case` | `write` | Ja | handläggaren registrerar ärendet (B-033 val B) |
| `create_invoice` | `write` | Nej | faktura, kredit och tillägg per arbetsgivare och premieperiod (B-046) |
| `create_payout_orders` | `write` | Ja | bankfil med skatt per uppdrag (X2, X3, X7); bara människa |
| `create_premium_from_salary_report` | `write` | Ja | premieunderlag ur löneunderlag; nya skrivoperationer i paket A är HUMAN_ONLY (B-046) |
| `decide_payout_plan` | `write` | Ja | hashbunden planversion; bara människa, agenter föreslår inga planer (PB12) |
| `import_bank_file` | `write` | Nej | bankfil: inbetalningar matchas på OCR och betalare i samma transaktion (B-046) |
| `import_death_notices` | `write` | Ja | folkbokföringens avisering som misstänkta besked (Y14); bara människa |
| `import_payout_receipts` | `write` | Ja | bankens kvitton och verifikationen payout_settlement (X8, X9); bara människa |
| `import_salary_file` | `write` | Ja | löneunderlagsfil tas emot och valideras, registrerar inget (B-046) |
| `lock_valuation` | `write` | Nej | fastställer en basvärdering; rättelse blir ny version |
| `open_capital_ledger` | `write` | Nej | journalens ingående läge per 2026-10-31; bara människa (PB12) |
| `open_premium_month` | `write` | Ja | granskat fryst syntetiskt försöksunderlag (P6-MANAD-001) |
| `record_flow_case` | `write` | Nej | standardflödets stoppärenden, skapas av betrodd kod som systemaktör (B-064 SF8) |
| `register_actuarial_dataset` | `write` | Nej | observerat utfall; människa/betrodd dataproducent |
| `register_company_capital` | `write` | Nej | ägarens insättning på bolagskontot (paket B steg 5, PR-ITP1-028, Karls val W7); bara människa |
| `register_death_report` | `write` | Ja | dödsfallsbesked, misstänkt eller verifierat (paket B steg 7, PR-ITP1-010, -031, Karls val Y2, Y11); bara människa |
| `register_employer` | `write` | Ja | ny försäkringstagare = nytt avtal (PR-ITP1-012) |
| `register_estate_authority` | `write` | Ja | dödsboets behörighet och konto (Y10); bara människa |
| `register_payout_account` | `write` | Ja | utbetalningskonto med verifiering (X6); bara människa |
| `register_payout_request` | `write` | Ja | kundens begäran med frist och kanal; skapar ärende (paket B steg 4, Karls val V1–V11) |
| `register_tax_status` | `write` | Ja | skattestatus per person och år (paket B steg 6, PR-ITP1-026, Karls val X5); bara människa |
| `reject_salary_file` | `write` | Nej | avslag av fil med motivering och uppföljningsärende (B-046) |
| `reject_valuation_basis` | `write` | Nej | avslag av ett förslag med anteckning |
| `review_capital_buffer_check` | `write` | Nej | aktuariens granskning G1, binder kontrollsumman |
| `split_payout_part` | `write` | Ja | delning av ej startad del (PR-ITP1-024); bara människa |
| `update_case_status` | `write` | Nej | status, handläggare och senaste agentkörning |
| `update_contact_details` | `write` | Ja | e-post/telefon; byte är en väg till kontokapning – människa verifierar (PR-ITP1-031) |
| `update_current_salary` | `write` | Ja | aktuell lön är stamdata utan produktregel – inte löneunderlag (PR-ITP1-014) |
| `verify_death_report` | `write` | Ja | verifiering, ny dödsdag eller tillbakadragning före avräkningen (Y2); bara människa |
| `withdraw_product_parameter_change` | `write` | Nej | dra tillbaka en kommande version (B-035) |

### Läsningar (22)

| Operation | Typ | PII | Varför bara människa |
|---|---|---|---|
| `count_approval_requests` | `read` | Nej | antal per status, inga personuppgifter |
| `export_premium_month` | `read` | Ja | paket A:s mottagna premier som journalens källpaket; läsning med individrader (B-046) |
| `get_death_settlement` | `read` | Ja | besked, avräkning, återkrav och dödsbo; individrader, agenter får inga rättigheter (Y11) |
| `get_invoice` | `read` | Nej | fakturans rader per förmån; agentläsning prövas vid behov (B-046) |
| `get_month_close` | `read` | Nej | stängd månads versioner; agentmontering prövas när ett uppdrag behöver den |
| `get_operation_events` | `read` | Ja | händelseloggen, personuppgifter (loggas) |
| `get_payout_part` | `read` | Ja | delens planer och begäran; agentmontering prövas när ett uppdrag behöver den |
| `get_payout_person` | `read` | Ja | personens skattestatus och konton i alla versioner, maskerade konton (Z4) |
| `get_pension_status` | `read` | Nej | uttagsflödets läge utan personuppgifter för handläggarsidan (paket B steg 8, B-056, Z4) |
| `get_premium_month` | `read` | Ja | månadsstatus; agenten använder avgränsad analysgateway |
| `get_salary_file` | `read` | Ja | filens individrader; aggregat för agenter prövas vid behov (B-046) |
| `list_approval_requests` | `read` | Ja | förslag med indata och motivering, personuppgifter (loggas) |
| `list_bank_events` | `read` | Nej | inbetalningar, matchning och avstämningskontots poster (B-046, steg 7) |
| `list_payout_orders` | `read` | Ja | bankfiler och maskerade konton; individrader, agenter får inga rättigheter (X12) |
| `list_payout_parts` | `read` | Ja | uttagsdelarna med ägarens namn, läge och plan; individrader, inget personnummer (Z4, Z6) |
| `list_pension_claims` | `read` | Ja | månadsrätter och bolagskonto; individrader, agenter får inga rättigheter (W12) |
| `list_salary_files` | `read` | Nej | filerna med status och sammanställning, inga individrader (B-046, steg 7) |
| `perform_actuarial_analysis` | `compute` | Nej | avgränsad systemarbetare lämnar bara skyddade aggregat |
| `prepare_month_close` | `read` | Nej | granskning av månadsstängning eller rättelse för sparandet (paket B steg 3, B-047) |
| `preview_ledger_opening` | `read` | Nej | granskning av övergången från S-04 till kapitaljournalen (paket B steg 2, B-047) |
| `preview_ledger_premiums` | `read` | Ja | månadens premier ur paket A som journalens tillskott; individrader (PB4) |
| `preview_payout_plan` | `read` | Ja | G, B, M och omräkning med granskningssumma; individrader (PB12) |

## Agenten föreslår, en människa godkänner

| Operation | Typ | PII | Registrets kommentar |
|---|---|---|---|
| `enroll_insured_person` | `write` | Ja | ny anställd: person, försäkring, förmån, premiebetalande (PR-ITP1-012, -013) |
| `prepare_valuation_close` | `write` | Nej | känsligheter och avsättningsunderlag som utkast med kontrollsumma |
| `propose_valuation_basis` | `write` | Nej | ny grund som förslag, gäller inte förrän den antas |
| `receive_premium_payment` | `write` | Ja | idempotent mottagning; inte monterad för handläggaragenten |
| `register_salary_report` | `write` | Ja | löneunderlag per månad, ny rapport eller rättelse (PR-ITP1-014) |
| `run_capital_buffer_check` | `write` | Nej | E_min per stängt månadsslut, utkast med kontrollsummor och aggregat |
| `run_valuation` | `write` | Nej | datautdrag S-04 och FTA/VÅ/U som utkast med kontrollsummor |
| `schedule_customer_tax_rate` | `write` | Nej | årets skattebelastning ur SLR (PR-ITP1-023); agenten föreslår |
| `schedule_product_parameter_change` | `write` | Nej | ny parameterversion från en framtida månad (B-035); agenten föreslår |
| `set_policy_paid_up` | `write` | Ja | avanmälan + fribrev, även under pågående pension (PR-ITP1-013, fall 38) |

## Per team

Varje team visas med det mesta en körning kan få: resursmandat, arbetslistmandat, parametermandat, delegeringsmål och teamets databasroll. En vanlig körning får mindre. Taken kan bara sänkas av uppdraget.

### `aktuarie` – Aktuarie

**Mandat:** Utför aktuariella uppdrag i dialog: välj behörigt underlag och betrodda analysverktyg, pröva antaganden, förklara värderingar och leverera källbundna analyser och förslag. Samverka med compliance inom mandatet; fastställ aldrig grunder eller värderingar.

**Databasroll:** `agent_aktuarie` – SELECT på 12 tabeller, INSERT bara på `operation_events`, ingen UPDATE eller DELETE. Kolumner: policy_benefits (id, policy_id), premium_transactions (benefit_id, transaction_type, status, paid_date, amount_sek).

#### Aktuarieagent (`actuary_agent`)

Tak: 12 modellsteg, 16 verktygsanrop, 1,00 USD och 480 s per körning.

| Agenten gör själv | Typ | Villkor |
|---|---|---|
| `actuarial_workbench` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `calculate_premium_preview` | `compute` | – |
| `create_documentation` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `create_flow_diagram` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `create_presentation` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `estimate_parameter_change_impact` | `read` | godkänt parameterförslag |
| `get_capital_buffer_check` | `read` | – |
| `get_company_metrics` | `read` | – |
| `get_portfolio_snapshot` | `read` | – |
| `get_premium_flows` | `read` | – |
| `get_product_parameters` | `read` | – |
| `get_valuation_basis` | `read` | – |
| `get_valuation_close` | `read` | – |
| `get_valuation_run` | `read` | – |
| `list_regulatory_documents` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `list_valuation_bases` | `read` | – |
| `list_valuation_runs` | `read` | – |
| `read_regulatory_document` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_team_result` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `write_draft` | `write` | gatewayverktyg utan nivå i tjänstelagret |

| Agenten föreslår | Typ | Godkänns av |
|---|---|---|
| – | | |

| Stängt för agenten | Skäl |
|---|---|
| – | |

### `compliance` – Compliance

**Mandat:** Tolka regelverksändringar till produktregler och parametrar med källor, konsekvenser och osäkerheter.

**Databasroll:** `agent_compliance` – SELECT på 2 tabeller, INSERT bara på `operation_events`, ingen UPDATE eller DELETE.

#### Compliance-agent (`compliance_agent`)

Tak: 16 modellsteg, 30 verktygsanrop, 1,50 USD och 600 s per körning.

| Agenten gör själv | Typ | Villkor |
|---|---|---|
| `calculate_premium_preview` | `compute` | – |
| `create_documentation` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `create_flow_diagram` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `create_presentation` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `delegate_to_team` | `read` | delegering inom rotbudgeten |
| `get_product_parameters` | `read` | – |
| `list_regulatory_documents` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_regulatory_document` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_team_result` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `write_draft` | `write` | gatewayverktyg utan nivå i tjänstelagret |

| Agenten föreslår | Typ | Godkänns av |
|---|---|---|
| – | | |

| Stängt för agenten | Skäl |
|---|---|
| `delegate_to_specialist` | uppdraget anger ingen registrerad specialist |

### `forsakring` – Handläggare

**Mandat:** Utred tilldelade ITP1-ärenden och förbered administrativa åtgärder.

**Databasroll:** `agent_forsakring` – SELECT på 15 tabeller, INSERT bara på `approval_requests`, `operation_events`, ingen UPDATE eller DELETE.

#### Handläggaragent (`case_handler`)

Tak: 12 modellsteg, 18 verktygsanrop, 0,50 USD och 180 s per körning.

| Agenten gör själv | Typ | Villkor |
|---|---|---|
| `calculate_premium_preview` | `compute` | – |
| `get_case` | `read` | resursmandat: en person, 24 månader |
| `get_insured_overview` | `read` | resursmandat: en person, 24 månader |
| `get_premium_history` | `read` | resursmandat: en person, 24 månader |
| `get_product_parameters` | `read` | – |
| `get_receivables` | `read` | handläggarens arbetslistmandat |
| `get_salary_reports` | `read` | resursmandat: en person, 24 månader |
| `list_cases` | `read` | handläggarens arbetslistmandat |
| `list_insured_persons` | `read` | handläggarens arbetslistmandat |
| `list_invoices` | `read` | handläggarens arbetslistmandat |
| `list_regulatory_documents` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_regulatory_document` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `start_case_work` | `write` | handläggarens arbetslistmandat; gatewayverktyg utan nivå i tjänstelagret |

| Agenten föreslår | Typ | Godkänns av |
|---|---|---|
| `register_salary_report` | `write` | Operatör, Handläggare |

| Stängt för agenten | Skäl |
|---|---|
| `correct_premium_transaction` | nekad för teamet 'forsakring'; endast handläggare i tjänstelagret (HUMAN_ONLY i åtkomstregistret) |
| `set_policy_paid_up` | nekad för agenten |

### `kapital` – Kapitalförvaltare

**Mandat:** Bered källbunden bolagsanalys, portföljpåverkan och förslag i diagnostisk paper trading.

**Databasroll:** ingen egen roll i `utils.agent_roles` – teamet får inga verktyg med personuppgifter.

#### Portföljförvaltningsagent (`portfolio_manager_agent`)

Tak: 9 modellsteg, 10 verktygsanrop, 0,50 USD och 120 s per körning.

| Agenten gör själv | Typ | Villkor |
|---|---|---|
| `delegate_to_specialist` | `read` | delegering inom rotbudgeten |
| `preview_capital_order` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_capital_approved_period` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_capital_lakebase_status` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_capital_market` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_capital_order` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_capital_portfolio` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_capital_watch` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `save_portfolio_draft` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `search_capital_news` | `read` | gatewayverktyg utan nivå i tjänstelagret |

| Agenten föreslår | Typ | Godkänns av |
|---|---|---|
| – | | |

| Stängt för agenten | Skäl |
|---|---|
| `calculate_equity_analysis` | podden 'bolagsanalys' finns inte i agentens poddar; sidoeffekten compute är inte tillåten för agenten |
| `delegate_to_team` | nekad för agenten; uppdraget anger inga delegeringsmål med aktiv profil (delegation_targets) |
| `save_equity_draft` | podden 'bolagsanalys' finns inte i agentens poddar |

#### Aktieanalytikeragent (`equity_analyst_agent`) – specialist

Tak: 9 modellsteg, 10 verktygsanrop, 0,30 USD och 120 s per körning.

| Agenten gör själv | Typ | Villkor |
|---|---|---|
| `calculate_equity_analysis` | `compute` | gatewayverktyg utan nivå i tjänstelagret |
| `read_capital_market` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `save_equity_draft` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `search_capital_news` | `read` | gatewayverktyg utan nivå i tjänstelagret |

| Agenten föreslår | Typ | Godkänns av |
|---|---|---|
| – | | |

| Stängt för agenten | Skäl |
|---|---|
| `delegate_to_specialist` | podden 'delegering' finns inte i agentens poddar; uppdraget anger ingen registrerad specialist |
| `delegate_to_team` | podden 'delegering' finns inte i agentens poddar; uppdraget anger inga delegeringsmål med aktiv profil (delegation_targets) |
| `preview_capital_order` | podden 'portfolj' finns inte i agentens poddar |
| `read_capital_approved_period` | podden 'portfolj' finns inte i agentens poddar |
| `read_capital_lakebase_status` | podden 'portfolj' finns inte i agentens poddar |
| `read_capital_order` | podden 'portfolj' finns inte i agentens poddar |
| `read_capital_portfolio` | podden 'portfolj' finns inte i agentens poddar |
| `read_capital_watch` | podden 'portfolj' finns inte i agentens poddar |
| `save_portfolio_draft` | podden 'portfolj' finns inte i agentens poddar |

### `operator_central` – Operatör

**Mandat:** Samordna öppna bolagsuppdrag i demo och lämna källbundna svar och granskningsunderlag.

**Databasroll:** ingen egen roll i `utils.agent_roles` – teamet får inga verktyg med personuppgifter.

#### Bolagsorkestratör (`company_orchestrator`)

Tak: 10 modellsteg, 12 verktygsanrop, 0,50 USD och 120 s per körning.

| Agenten gör själv | Typ | Villkor |
|---|---|---|
| `coordinate_company_work` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `create_documentation` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `create_flow_diagram` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `create_presentation` | `write` | gatewayverktyg utan nivå i tjänstelagret |
| `get_capital_buffer_check` | `read` | – |
| `get_case_overview` | `read` | – |
| `get_company_metrics` | `read` | – |
| `get_pension_overview` | `read` | – |
| `get_portfolio_snapshot` | `read` | – |
| `get_premium_flows` | `read` | – |
| `get_receivables_overview` | `read` | – |
| `list_regulatory_documents` | `read` | gatewayverktyg utan nivå i tjänstelagret |
| `read_regulatory_document` | `read` | gatewayverktyg utan nivå i tjänstelagret |

| Agenten föreslår | Typ | Godkänns av |
|---|---|---|
| – | | |

| Stängt för agenten | Skäl |
|---|---|
| `estimate_parameter_change_impact` | nekad för teamet 'operator_central' |
| `get_product_parameters` | nekad för teamet 'operator_central' |
| `get_valuation_close` | nekad för teamet 'operator_central' |
| `get_valuation_run` | nekad för teamet 'operator_central' |
| `list_valuation_runs` | nekad för teamet 'operator_central' |
| `write_draft` | nekad för teamet 'operator_central' |

## Operationer som agenter får utföra

24 operationer har nivån `AGENT`. Ett team når bara dem som finns i dess poddar (se ovan).

| Operation | Typ | PII |
|---|---|---|
| `calculate_premium_preview` | `compute` | Nej |
| `estimate_parameter_change_impact` | `read` | Nej |
| `get_capital_buffer_check` | `read` | Nej |
| `get_case` | `read` | Ja |
| `get_case_overview` | `read` | Nej |
| `get_company_metrics` | `read` | Nej |
| `get_insured_overview` | `read` | Ja |
| `get_pension_overview` | `read` | Nej |
| `get_portfolio_snapshot` | `read` | Nej |
| `get_premium_flows` | `read` | Nej |
| `get_premium_history` | `read` | Ja |
| `get_product_parameters` | `read` | Nej |
| `get_receivables` | `read` | Nej |
| `get_receivables_overview` | `read` | Nej |
| `get_salary_reports` | `read` | Ja |
| `get_valuation_basis` | `read` | Nej |
| `get_valuation_close` | `read` | Nej |
| `get_valuation_run` | `read` | Nej |
| `list_cases` | `read` | Ja |
| `list_employers` | `read` | Nej |
| `list_insured_persons` | `read` | Ja |
| `list_invoices` | `read` | Nej |
| `list_valuation_bases` | `read` | Nej |
| `list_valuation_runs` | `read` | Nej |
