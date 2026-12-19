# Skillkatalog

> Centralt index över skills (B-007). Ren beräkningskod finns i `src/skills/<category>/` med instruktioner i `03_skills/<kategori>/` (B-015). Agentverktyg registreras i harness och återanvänder tjänstelagrets operationer eller domängateways; varje verktyg behöver inte en separat implementation i `src/skills/`. Körpolicyn styr tillgängliga poddar och begränsningar.
>
> **Uppdatera detta dokument när en skill skapas, ändras eller tas bort.** Skills med PII-åtkomst ska ha uttrycklig behörighetslista (B-006).

---

## Skills

| Skill | Kategori | Podd | Syfte | PII | Behöriga agenter | Status |
|---|---|---|---|---|---|---|
| [beräkna-itp1-premie](beräkning/beräkna-itp1-premie.md) | beräkning | `berakning` (som `calculate_premium_preview`) | Premiemotor: ITP1-premie ur lön + IBB enligt premietrappan | Nej | Alla | 🟢 Implementerad |
| [aktuariell-annuitet](beräkning/aktuariell-annuitet.md) | beräkning | – (betrodd kod i datautdraget och värderingen) | Dödsrisk, annuitetsfaktor och garantidelar enligt aktuariell grund, mot leveranskontrollens facit; diskontering med kurva och skatteavdrag sedan A6 | Nej | Betrodd kod | 🟢 Implementerad som ren beräkning (A5, kurvan A6) |
| [kapitalavrakning](beräkning/kapitalavrakning.md) | beräkning | – (betrodd kod i `run_valuation`) | Pensionskapitalets månadsavräkning (PR-020–023) och datautdraget S-04 med `G_j` och `C` per försäkring | Ja, i betrodd kod; utdraget har inga personuppgifter | Betrodd kod | 🟢 Implementerad (A5 del 2) |
| [fta-vardering](beräkning/fta-vardering.md) | beräkning | `aktuariell` (läsning: `list_valuation_runs`, `get_valuation_run`); körningen `run_valuation` är systemsteg | FTA, villkorad återbäring och underskott per försäkring på värderingsgrunden SIM-V, med kontrollfallen K1–K10 och låsbara körningar | Nej för agenten (aggregat); utdraget läses bara i betrodd kod | actuary_agent (läsning) | 🟢 Implementerad lokalt (A6) |
| [aktuariell-analys](beräkning/aktuariell-analys.md) | beräkning/analys | `analys` | Dialogstyrd dataupptäckt, scenarier, kassaflöden, erfarenhet, dödlighetsmodellering och källbundna diagram/rapporter | Bara skyddade aggregat | actuary_agent | Byggd 2026-11-02; införande/verifiering i `02_system/aktuarie_dialog.md` |

**Kategori och podd är olika saker** (`02_system/agentekosystem.md` §5.1): kategorin styr var dokumentationen ligger, podden styr behörigheten i körning. Agenter når premiemotorn genom tjänstelagrets operation `calculate_premium_preview`, inte genom funktionen direkt.

## Skills i körpolicyn (harness)

Skills som agenter kan få som verktyg, enligt `src/agents/ecosystem.yaml`. Varje skill är ett tunt omslag runt en operation i tjänstelagret eller, sedan 3c-T, ett gatewayverktyg (`regelverk`, `dokument`, `harness.md` §5.2), och hör till exakt en podd. Gatewayverktyg har ingen nivå i åtkomstregistret; gatewayen verkställer sin egen policy. **Åtkomstregistret** visar registrets nivå; effektiv nivå per dag står i `02_system/tjänstelager_operationer.md`. Verktyg med personuppgifter visas först med resursmandat och teamets databasroll (`02_system/harness.md` §5.1). Effektiv profil för en agent: `python scripts/documentation/show_agent_profile.py`.

<!-- list_skills.py: start – genererad, ändra inte för hand -->
| Skill | Podd | Operation eller verktyg | Typ | PII | Åtkomstregistret | Behöriga agenter |
|---|---|---|---|---|---|---|
| `actuarial_workbench` | `analys` | gateway `actuarial_workbench` | write | Nej | – (gatewayens policy) | actuary_agent (Aktuarieagent) |
| `calculate_equity_analysis` | `bolagsanalys` | gateway `calculate_equity_analysis` | compute | Nej | – (gatewayens policy) | equity_analyst_agent (Aktieanalytikeragent) |
| `calculate_premium_preview` | `berakning` | `calculate_premium_preview` | compute | Nej | AGENT | actuary_agent (Aktuarieagent), case_handler (Handläggaragent), compliance_agent (Compliance-agent) |
| `coordinate_company_work` | `coordination` | gateway `coordinate_company_work` | write | Nej | – (gatewayens policy) | company_orchestrator (Bolagsorkestratör) |
| `correct_premium_transaction` | `kunddata` | `correct_premium_transaction` | write | Ja | HUMAN_ONLY | – |
| `create_documentation` | `dokument` | gateway `create_documentation` | write | Nej | – (gatewayens policy) | actuary_agent (Aktuarieagent), company_orchestrator (Bolagsorkestratör), compliance_agent (Compliance-agent) |
| `create_flow_diagram` | `dokument` | gateway `create_flow_diagram` | write | Nej | – (gatewayens policy) | actuary_agent (Aktuarieagent), company_orchestrator (Bolagsorkestratör), compliance_agent (Compliance-agent) |
| `create_presentation` | `dokument` | gateway `create_presentation` | write | Nej | – (gatewayens policy) | actuary_agent (Aktuarieagent), company_orchestrator (Bolagsorkestratör), compliance_agent (Compliance-agent) |
| `delegate_to_specialist` | `delegering` | harness `delegate_to_specialist` | read | Nej | – (registrerad specialist och uppdragets `specialist_target`) | portfolio_manager_agent (Portföljförvaltningsagent) |
| `delegate_to_team` | `delegering` | harness `delegate_to_team` | read | Nej | – (körpolicyns delegeringsmål och uppdragets `delegation_targets`) | compliance_agent (Compliance-agent) |
| `estimate_parameter_change_impact` | `bestand` | `estimate_parameter_change_impact` | read | Nej | AGENT, kräver godkänt parameterförslag | actuary_agent (Aktuarieagent) |
| `get_capital_buffer_check` | `aktuariell` | `get_capital_buffer_check` | read | Nej | AGENT | actuary_agent (Aktuarieagent), company_orchestrator (Bolagsorkestratör) |
| `get_case` | `kunddata` | `get_case` | read | Ja | AGENT | case_handler (Handläggaragent) |
| `get_case_overview` | `bolagslage` | `get_case_overview` | read | Nej | AGENT | company_orchestrator (Bolagsorkestratör) |
| `get_company_metrics` | `bestand` | `get_company_metrics` | read | Nej | AGENT | actuary_agent (Aktuarieagent), company_orchestrator (Bolagsorkestratör) |
| `get_insured_overview` | `kunddata` | `get_insured_overview` | read | Ja | AGENT | case_handler (Handläggaragent) |
| `get_pension_overview` | `bolagslage` | `get_pension_overview` | read | Nej | AGENT | company_orchestrator (Bolagsorkestratör) |
| `get_portfolio_snapshot` | `bestand` | `get_portfolio_snapshot` | read | Nej | AGENT | actuary_agent (Aktuarieagent), company_orchestrator (Bolagsorkestratör) |
| `get_premium_flows` | `bestand` | `get_premium_flows` | read | Nej | AGENT | actuary_agent (Aktuarieagent), company_orchestrator (Bolagsorkestratör) |
| `get_premium_history` | `kunddata` | `get_premium_history` | read | Ja | AGENT | case_handler (Handläggaragent) |
| `get_product_parameters` | `regelverk` | `get_product_parameters` | read | Nej | AGENT | actuary_agent (Aktuarieagent), case_handler (Handläggaragent), compliance_agent (Compliance-agent) |
| `get_receivables` | `arbetslistor` | `get_receivables` | read | Nej | AGENT, kräver handläggarens arbetslistmandat (B-063) | case_handler (Handläggaragent) |
| `get_receivables_overview` | `bolagslage` | `get_receivables_overview` | read | Nej | AGENT | company_orchestrator (Bolagsorkestratör) |
| `get_salary_reports` | `kunddata` | `get_salary_reports` | read | Ja | AGENT | case_handler (Handläggaragent) |
| `get_valuation_basis` | `antaganden` | `get_valuation_basis` | read | Nej | AGENT | actuary_agent (Aktuarieagent) |
| `get_valuation_close` | `aktuariell` | `get_valuation_close` | read | Nej | AGENT | actuary_agent (Aktuarieagent) |
| `get_valuation_run` | `aktuariell` | `get_valuation_run` | read | Nej | AGENT | actuary_agent (Aktuarieagent) |
| `list_cases` | `arbetslistor` | `list_cases` | read | Ja | AGENT, kräver handläggarens arbetslistmandat (B-063) | case_handler (Handläggaragent) |
| `list_insured_persons` | `arbetslistor` | `list_insured_persons` | read | Ja | AGENT, kräver handläggarens arbetslistmandat (B-063) | case_handler (Handläggaragent) |
| `list_invoices` | `arbetslistor` | `list_invoices` | read | Nej | AGENT, kräver handläggarens arbetslistmandat (B-063) | case_handler (Handläggaragent) |
| `list_regulatory_documents` | `regelverk` | gateway `list_regulatory_documents` | read | Nej | – (gatewayens policy) | actuary_agent (Aktuarieagent), case_handler (Handläggaragent), company_orchestrator (Bolagsorkestratör), compliance_agent (Compliance-agent) |
| `list_valuation_bases` | `antaganden` | `list_valuation_bases` | read | Nej | AGENT | actuary_agent (Aktuarieagent) |
| `list_valuation_runs` | `aktuariell` | `list_valuation_runs` | read | Nej | AGENT | actuary_agent (Aktuarieagent) |
| `preview_capital_order` | `portfolj` | gateway `preview_capital_order` | read | Nej | – (gatewayens policy) | portfolio_manager_agent (Portföljförvaltningsagent) |
| `read_capital_approved_period` | `portfolj` | gateway `read_capital_approved_period` | read | Nej | – (gatewayens policy) | portfolio_manager_agent (Portföljförvaltningsagent) |
| `read_capital_lakebase_status` | `portfolj` | gateway `read_capital_lakebase_status` | read | Nej | – (gatewayens policy) | portfolio_manager_agent (Portföljförvaltningsagent) |
| `read_capital_market` | `marknadsdata` | gateway `read_capital_market` | read | Nej | – (gatewayens policy) | equity_analyst_agent (Aktieanalytikeragent), portfolio_manager_agent (Portföljförvaltningsagent) |
| `read_capital_order` | `portfolj` | gateway `read_capital_order` | read | Nej | – (gatewayens policy) | portfolio_manager_agent (Portföljförvaltningsagent) |
| `read_capital_portfolio` | `portfolj` | gateway `read_capital_portfolio` | read | Nej | – (gatewayens policy) | portfolio_manager_agent (Portföljförvaltningsagent) |
| `read_capital_watch` | `portfolj` | gateway `read_capital_watch` | read | Nej | – (gatewayens policy) | portfolio_manager_agent (Portföljförvaltningsagent) |
| `read_regulatory_document` | `regelverk` | gateway `read_regulatory_document` | read | Nej | – (gatewayens policy) | actuary_agent (Aktuarieagent), case_handler (Handläggaragent), company_orchestrator (Bolagsorkestratör), compliance_agent (Compliance-agent) |
| `read_team_result` | `team_results` | gateway `read_team_result` | read | Nej | – (gatewayens policy) | actuary_agent (Aktuarieagent), compliance_agent (Compliance-agent) |
| `register_salary_report` | `kunddata` | `register_salary_report` | write | Ja | APPROVAL | case_handler (Handläggaragent) |
| `save_equity_draft` | `bolagsanalys` | gateway `save_equity_draft` | write | Nej | – (gatewayens policy) | equity_analyst_agent (Aktieanalytikeragent) |
| `save_portfolio_draft` | `portfolj` | gateway `save_portfolio_draft` | write | Nej | – (gatewayens policy) | portfolio_manager_agent (Portföljförvaltningsagent) |
| `search_capital_news` | `marknadsdata` | gateway `search_capital_news` | read | Nej | – (gatewayens policy) | equity_analyst_agent (Aktieanalytikeragent), portfolio_manager_agent (Portföljförvaltningsagent) |
| `set_policy_paid_up` | `kunddata` | `set_policy_paid_up` | write | Ja | APPROVAL | – |
| `start_case_work` | `arbetslistor` | gateway `start_case_work` | write | Ja | – (gatewayens policy), kräver handläggarens arbetslistmandat (B-063) | case_handler (Handläggaragent) |
| `write_draft` | `dokument` | gateway `write_draft` | write | Nej | – (gatewayens policy) | actuary_agent (Aktuarieagent), compliance_agent (Compliance-agent) |

Operationer utan poddmappning – stängda för alla agenter: `adopt_valuation_basis`, `allocate_unmatched_payment`, `amend_salary_case`, `approve_payout_order`, `approve_premium_month`, `approve_salary_file`, `approve_valuation_close`, `check_overdue_invoices`, `close_case`, `close_policy_month`, `close_premium_month`, `count_approval_requests`, `create_case`, `create_invoice`, `create_payout_orders`, `create_premium_from_salary_report`, `decide_payout_plan`, `enroll_insured_person`, `export_premium_month`, `get_death_settlement`, `get_invoice`, `get_month_close`, `get_operation_events`, `get_payout_part`, `get_payout_person`, `get_pension_status`, `get_premium_month`, `get_salary_file`, `import_bank_file`, `import_death_notices`, `import_payout_receipts`, `import_salary_file`, `list_approval_requests`, `list_bank_events`, `list_employers`, `list_payout_orders`, `list_payout_parts`, `list_pension_claims`, `list_salary_files`, `lock_valuation`, `open_capital_ledger`, `open_premium_month`, `perform_actuarial_analysis`, `prepare_month_close`, `prepare_valuation_close`, `preview_ledger_opening`, `preview_ledger_premiums`, `preview_payout_plan`, `propose_valuation_basis`, `receive_premium_payment`, `record_flow_case`, `register_actuarial_dataset`, `register_company_capital`, `register_death_report`, `register_employer`, `register_estate_authority`, `register_payout_account`, `register_payout_request`, `register_tax_status`, `reject_salary_file`, `reject_valuation_basis`, `review_capital_buffer_check`, `run_capital_buffer_check`, `run_valuation`, `schedule_customer_tax_rate`, `schedule_product_parameter_change`, `split_payout_part`, `update_case_status`, `update_contact_details`, `update_current_salary`, `verify_death_report`, `withdraw_product_parameter_change`.
<!-- list_skills.py: slut -->

## Planerade skills (ur ATT_GORA)

| Skill | Kategori | Kommentar |
|---|---|---|
| hämta-kunddata | data | PII – kräver behörighetslista (B-006). *Delvis täckt av läsoperationerna i podden `kunddata` ovan* |
| skriv-kundmail | kommunikation | Utskick kräver manuellt godkännande (§3.5) |
| tolka-itp1-fråga | regelverk | Bygger på `01_domän/ITP1_regelverk.md`; podden `regelverk` har en läsgateway sedan 3c-G (`list_regulatory_documents`, `read_regulatory_document`, `harness.md` §5.2), monterad på compliance och aktuarie sedan 3c-T |
| [complianceöversyn](regelverk/complianceöversyn.md) | regelverk | Byggd och testad lokalt 2026-12-06 (`src/skills/regulatory/compliance_review.py`, `scripts/compliance/compliance_review.py`): deterministisk kontroll av spårbarheten mellan regelverk, källregister, tolkningar, produktregler och styrdokument. Inte kopplad som agentverktyg (kräver ändrad körpolicy och beslut om mandat) |
| marknadsdata | data | Fas 2d (B-019): kurser via gratis-API |
| skapa-dokumentation (`create_documentation`) | kommunikation | Byggd 2026-12-07 (projekt 12 steg 3, B-062 G14): gatewayverktyg i podden `dokument` (`src/agents/gateways/documents.py`). Markdown enligt rapportmallen ritas som PDF i Digital klarhet med Certas märke; flödesbilder från samma körning tas med som `chart:namn`. Utan PII, ingen överskrivning, talen kontrolleras mot körningens underlag. Monterad hos orkestratorn, compliance och aktuarien |
| skapa-presentation (`create_presentation`) | kommunikation | Byggd 2026-12-07 (B-062 G14): samma podd och gränser; presentationsmallens grammatik (`06_design/presentationsmall.md`) ritas som 16:9-PDF. Ingen utskicks- eller publiceringsbehörighet. Flödesbilder görs med `create_flow_diagram` (noder och pilar som data) |

## Hänvisningar

- **B-006** – behörighetsmodell för PII-skills
- **B-007** – delat skillsbibliotek
- **B-008** – skills före nya agenter
- Agenternas skill-listor: `02_system/agenter/<agent>.md`
- Skill-kontrakt och skill-poddar (behörighetsenhet i körning, B-026): `02_system/agentekosystem.md` §5
- Körpolicy och skill-register: `src/agents/ecosystem.yaml`, `src/agents/skills.py`, `02_system/harness.md` §3–4

## Aktuariens domänarbetsbänk

Den genererade listans omappade operationer är stängda för direkta skillanrop.
`actuarial_workbench` kapslar uttryckliga domänkontrakt: agentens läsningar prövas
mot aktuell profil, tunga analyser körs av en avgränsad systemarbetare och ett
grundförslag går genom tjänstelagrets ordinarie APPROVAL-kö. Arbetsbänken kan
aldrig anta en grund eller fastställa en värdering. Se [aktuariell analys](beräkning/aktuariell-analys.md).

## Kapitalets rapportuppdrag

[Verktyg, källrätt och mandat för kapitalanalys](data/kapitalanalys.md).
