"""Projekt 12 steg 1 (B-062 G1–G8): rollerna i roles.yaml styr både menyn och servern."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
import yaml
from argon2 import PasswordHasher
from dotenv import dotenv_values
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from web.app import create_app
from web.config import WebConfigError, WebSettings, team_accounts_from
from web.operator_auth import Role
from web.portal import PUBLIC_PATHS
from web.provision_operator import configure_operator, configure_team
from web.roles import CONFIG, load, parse

PASSWORD = "endast-en-syntetisk-testlosenfras"
ORIGIN = {"Origin": "https://testserver"}
ACCOUNTS = {
    Role.OPERATOR: "karl",
    Role.HANDLER: "provhandlaggare",
    Role.ACTUARY: "provaktuarie",
    Role.CAPITAL: "provkapital",
    Role.COMPLIANCE: "provcompliance",
    Role.DEVELOPER: "provutvecklare",
}


@pytest.fixture(scope="module")
def password_hash():
    return PasswordHasher().hash(PASSWORD)


@pytest.fixture
def portal(web, password_hash):
    config = replace(
        web.app.state.settings, portal_login=True, handler_id="legacy-handler",
        operator_password_hash=password_hash, handler_login_id=ACCOUNTS[Role.HANDLER],
        handler_password_hash=password_hash,
        team_accounts=tuple((role.value, ACCOUNTS[role], password_hash)
                            for role in (Role.ACTUARY, Role.CAPITAL, Role.COMPLIANCE, Role.DEVELOPER)),
    )
    app = create_app(service=web.service, settings=config)
    return SimpleNamespace(app=app, service=web.service)


def signed_in(app, role):
    client = TestClient(app, base_url="https://testserver")
    token = client.get("/logga-in", follow_redirects=False).context["session_csrf"]
    response = client.post("/logga-in", headers=ORIGIN, follow_redirects=False,
                           data={"username": ACCOUNTS[role], "password": PASSWORD, "csrf_token": token})
    assert response.status_code == 303, response.text
    return client, response.headers["location"]


def test_configuration_covers_every_role_and_every_address(portal):
    roles = load()
    assert set(roles.roles) == set(Role)
    for route in portal.app.routes:
        if not isinstance(route, APIRoute) or route.path in PUBLIC_PATHS:
            continue
        path = route.path.split("{", 1)[0].rstrip("/") or "/"
        owned = roles.area_for(path) is not None or any(
            path == prefix or path.startswith(prefix + "/") for prefix in roles.common
        )
        assert owned, f"{route.path} hör inte till någon arbetsyta i roles.yaml"


def test_configuration_errors_are_explicit():
    raw = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    broken = {**raw, "roles": {**raw["roles"], "aktuarie": {**raw["roles"]["aktuarie"], "areas": ["finns_inte"]}}}
    with pytest.raises(ValueError, match="okända arbetsytor"):
        parse(broken)
    outside = {**raw, "roles": {**raw["roles"], "aktuarie": {**raw["roles"]["aktuarie"], "start": "/sok"}}}
    with pytest.raises(ValueError, match="startsidan"):
        parse(outside)
    missing = {**raw, "roles": {key: value for key, value in raw["roles"].items() if key != "compliance"}}
    with pytest.raises(ValueError, match="rollerna"):
        parse(missing)


@pytest.mark.parametrize("role", list(Role))
def test_menu_shows_only_allowed_pages_and_server_denies_the_rest(portal, role):
    roles = load()
    client, start = signed_in(portal.app, role)
    with client:
        assert start == roles.role(role).start
        # Utvecklingsytans tabeller finns inte i provdatabasen; menyn syns också på den nekande sidan.
        page = client.get(start) if role != Role.DEVELOPER else client.get("/sok")
        assert page.status_code == (200 if role != Role.DEVELOPER else 403)
        shown = [area.id for area in page.context["menu_areas"]]
        assert shown == [area.id for area in roles.areas_for(role)]
        assert page.context["web_role"].label == roles.role(role).label
        for area in roles.areas:
            for item in area.pages:
                if role == Role.OPERATOR or area.id in roles.role(role).areas:
                    assert roles.allows(role, item.path)
                    continue
                assert f'href="{item.path}"' not in page.text
                denied = client.get(item.path)
                assert denied.status_code == 403, item.path
                assert "Sidan hör till en annan roll" in denied.text
                assert f'href="{start}"' in denied.text
                assert client.post(item.path, headers=ORIGIN).status_code == 403


def test_roles_without_a_workspace_land_on_a_start_page(portal):
    client, start = signed_in(portal.app, Role.COMPLIANCE)
    with client:
        assert start == "/start"
        page = client.get(start)
        assert page.status_code == 200 and "Compliance får en första arbetsyta" in page.text
        assert page.context["menu_areas"] == ()
        assert client.get("/sok").status_code == 403
    operator, _ = signed_in(portal.app, Role.OPERATOR)
    with operator:
        assert operator.get("/start", follow_redirects=False).headers["location"] == "/samtal"


def test_the_shell_is_the_same_in_every_environment(portal, web, password_hash):
    demo, _ = signed_in(portal.app, Role.OPERATOR)
    with demo:
        demo_menu = [area.id for area in demo.get("/central").context["menu_areas"]]
    config = replace(portal.app.state.settings, database="svc_test")
    other = create_app(service=web.service, settings=config)
    client, _ = signed_in(other, Role.OPERATOR)
    with client:
        page = client.get("/central")
        assert [area.id for area in page.context["menu_areas"]] == demo_menu
        assert 'href="/central/utveckling"' in page.text
        # Utvecklingsytan finns i förhandsmiljön sedan B-065 AP9, men inte i Lakebase före migrationen
        assert client.get("/central/utveckling").template.name == "change_requests.html"
    drift = create_app(service=web.service, settings=replace(config, database="lakebase"))
    client, _ = signed_in(drift, Role.OPERATOR)
    with client:
        notice = client.get("/central/utveckling")
        assert notice.template.name == "notice.html"
        assert "Utveckling finns inte i Lakebase" in notice.text and "finns i Demo och Förhandsmiljö" in notice.text


def test_actuary_works_in_its_area_but_decisions_stay_with_the_operator(portal):
    roles = load()
    assert not roles.may_decide(Role.ACTUARY, "adopt_valuation_basis")
    assert not roles.may_decide(Role.ACTUARY, "lock_valuation")
    assert not roles.may_decide(Role.DEVELOPER, "release_change_request")
    assert roles.may_decide(Role.OPERATOR, "lock_valuation")
    assert roles.may_decide(Role.HANDLER, "register_salary_report")
    assert not roles.may_decide(Role.HANDLER, "schedule_product_parameter_change")
    client, start = signed_in(portal.app, Role.ACTUARY)
    with client:
        # Startsidan är samtalet med aktuarien (B-062 G9, projekt 12 steg 4), med notis när dialogen saknas
        assert start == "/team/aktuarie/dialog"
        home = client.get(start)
        assert home.status_code == 200 and "inte anslutna i den här miljön" in home.text
        assert 'class="sidebar__new" href="/team/aktuarie/dialog"' in home.text and ">Översikt<" in home.text
        assert 'href="/samtal"' not in home.text
        page = client.get("/team/aktuarie")
        assert page.status_code == 200 and page.context["area_user"] == ACCOUNTS[Role.ACTUARY]
        csrf = page.context["web_csrf"]
        response = client.post("/team/aktuarie/antaganden/G-TEST/anta", headers=ORIGIN,
                               data={"csrf_token": csrf, "request_token": "x", "checksum": "x"})
        assert response.status_code == 403


def test_team_accounts_come_from_the_environment_with_unique_names(password_hash):
    env = {"AKTUARIE_PASSWORD_HASH": password_hash, "UTVECKLARE_LOGIN_ID": "dev", "UTVECKLARE_PASSWORD_HASH": password_hash,
           "COMPLIANCE_LOGIN_ID": "utan-hash"}
    assert team_accounts_from(env) == (("aktuarie", "aktuarie", password_hash), ("utvecklare", "dev", password_hash))
    with pytest.raises(WebConfigError, match="eget inloggningsnamn"):
        WebSettings(operator_password_hash=password_hash, team_accounts=(("aktuarie", "karl", password_hash),))
    with pytest.raises(WebConfigError, match="AKTUARIE_PASSWORD_HASH"):
        WebSettings(team_accounts=(("aktuarie", "aktuarie", "inte-en-hash"),))


def test_team_provisioning_writes_one_named_account_per_role(tmp_path):
    path = tmp_path / ".env"
    configure_operator(path, "karl", PASSWORD)
    configure_team(path, "aktuarie", "anna", "en-annan-syntetisk-losenfras")
    values = dotenv_values(path)
    assert values["OPERATOR_ID"] == "karl" and values["AKTUARIE_LOGIN_ID"] == "anna"
    assert values["AKTUARIE_PASSWORD_HASH"].startswith("$argon2id$")
    before = path.read_bytes()
    with pytest.raises(WebConfigError, match="eget inloggningsnamn"):
        configure_team(path, "compliance", "anna", "en-tredje-syntetisk-losenfras")
    with pytest.raises(ValueError, match="Okänd roll"):
        configure_team(path, "operator", "ny", "en-tredje-syntetisk-losenfras")
    assert path.read_bytes() == before
