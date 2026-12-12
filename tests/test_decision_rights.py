"""Beslutsrätt per roll (B-065 K11, AP2): förteckningen räknas fram ur registret och får inte bli inaktuell."""

import subprocess
import sys
from pathlib import Path

import yaml

from agents.decision_rights import DEFAULT_PATH, build, render_markdown
from services import AccessRegister, AgentAccess, MemoryEventLog, ServiceLayer

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "documentation" / "list_decision_rights.py"


def _team(rights, team_id):
    return next(team for team in rights.teams if team.team == team_id)


def _tools(agent, kind):
    return {tool.skill: tool for tool in getattr(agent, kind)}


def test_the_listing_in_the_repo_matches_the_register():
    """Faller när registret, körpolicyn, databasrollerna eller webbens roller ändrats utan ny förteckning."""
    expected = render_markdown(build())
    actual = DEFAULT_PATH.read_text(encoding="utf-8")
    assert actual == expected, (
        "02_system/beslutsratt_per_roll.md är inaktuell – kör "
        "`python scripts/documentation/list_decision_rights.py` och committa resultatet"
    )


def test_the_listing_is_deterministic_and_marked_as_generated():
    text = render_markdown(build())
    assert text == render_markdown(build())
    assert "Genererad – ändra inte för hand" in text.split("\n## ")[0]
    assert "tests/test_decision_rights.py" in text


def test_human_only_operations_never_reach_an_agent():
    rights = build()
    human_only = {right.operation for right in rights.human_only}
    assert {"approve_payout_order", "correct_premium_transaction"} <= human_only
    for team in rights.teams:
        for agent in team.agents:
            usable = {tool.operation for tool in agent.executes + agent.proposes}
            assert not usable & human_only, (team.team, agent.agent_id, usable & human_only)


def test_the_case_handler_agent_proposes_salary_reports_and_the_handler_approves():
    rights = build()
    lead = _team(rights, "forsakring").agents[0]
    proposal = _tools(lead, "proposes")["register_salary_report"]
    assert "Handläggare" in proposal.approvers
    assert "Operatör" in proposal.approvers
    assert "register_salary_report" not in _tools(lead, "executes")
    person_tools = [tool for tool in lead.executes if "en person" in tool.condition]
    assert person_tools, "handläggaragentens personverktyg ska visa resursmandatet (B-063)"


def test_every_operation_appears_at_exactly_one_level():
    rights = build()
    service = ServiceLayer(events=MemoryEventLog())
    listed = [right.operation for right in rights.human_only + rights.approval + rights.agent]
    assert sorted(listed) == sorted(op.name for op in service.registry)


def test_a_changed_register_changes_the_listing():
    service = ServiceLayer(events=MemoryEventLog())
    levels = {name: level.value for name, level in service.register.levels.items()}
    assert levels["get_insured_overview"] == AgentAccess.AGENT.value
    levels["get_insured_overview"] = AgentAccess.HUMAN_ONLY.value
    changed = ServiceLayer(register=AccessRegister.from_dict(levels), events=MemoryEventLog())
    rights = build(changed)
    assert "get_insured_overview" in {right.operation for right in rights.human_only}
    lead = _team(rights, "forsakring").agents[0]
    assert "get_insured_overview" not in {tool.operation for tool in lead.executes}
    assert render_markdown(rights) != render_markdown(build())


def test_a_role_without_decisions_approves_nothing():
    roles = yaml.safe_load((REPO_ROOT / "src" / "web" / "roles.yaml").read_text(encoding="utf-8"))["roles"]
    roles["handlaggare"] = {**roles["handlaggare"], "decisions": []}
    rights = build(roles=roles)
    proposal = _tools(_team(rights, "forsakring").agents[0], "proposes")["register_salary_report"]
    assert "Handläggare" not in proposal.approvers


def test_the_script_checks_without_writing(tmp_path):
    stale = tmp_path / "beslutsratt.md"
    stale.write_text("gammal\n", encoding="utf-8")
    result = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "--check", "--output", str(stale)],
                            capture_output=True, text=True, encoding="utf-8", cwd=tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    assert stale.read_text(encoding="utf-8") == "gammal\n"
    result = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "--check"],
                            capture_output=True, text=True, encoding="utf-8", cwd=tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_read_view_lists_the_rights(web):
    response = web.client.get("/central/beslutsratt")
    assert response.status_code == 200, response.text
    assert "Beslutsrätt per roll" in response.text
    assert "approve_payout_order" in response.text
    assert "register_salary_report" in response.text
    assert 'href="/central/beslutsratt"' in response.text
