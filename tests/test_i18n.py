import json
import os
import re
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pytest
from babel.messages.extract import extract_from_dir
from babel.messages.mofile import write_mo
from babel.messages.pofile import read_po
from flask import get_flashed_messages
from jinja2 import Environment, FileSystemLoader
from werkzeug.exceptions import TooManyRequests


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
PO = ROOT / "translations/es/LC_MESSAGES/messages.po"
SPANISH = re.compile(
    r"\b(Solicitar|Guardar|Cancelar|Cerrar sesión|Bienvenid[oa]|Vacaciones|Anuncios|"
    r"Empleados|Aprobar|Rechazar|Pendiente|Usuario|Contraseña|Buscar|Inicio|Nuevo|"
    r"Nueva|Editar|Eliminar|Volver|Enviar|Descripción|Fecha)\b"
)


def test_all_templates_parse():
    env = Environment(loader=FileSystemLoader(TEMPLATES))
    for path in sorted(TEMPLATES.rglob("*.html")):
        env.parse(path.read_text(encoding="utf-8"), filename=str(path))


def test_source_text_is_english():
    scripts = ROOT / "static/js"
    for path in [*TEMPLATES.rglob("*.html"), *scripts.rglob("*.js")]:
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"<!--.*?-->|\{#.*?#\}|/\*.*?\*/", "", text, flags=re.S)
        text = re.sub(r"(?m)^\s*//[^\n]*|(?<!:)\s+//[^\n]*", "", text)
        assert not (match := SPANISH.search(text)), (path, match.group())


def test_spanish_catalog_is_complete():
    with PO.open("rb") as source:
        catalog = read_po(source, locale="es", abort_invalid=True)
    assert [m.id for m in catalog if m.id and (not m.string or m.fuzzy)] == []


def test_every_source_string_is_in_the_catalog():
    from babel.messages.frontend import parse_mapping_cfg

    with (ROOT / "babel.cfg").open() as config:
        methods, options = parse_mapping_cfg(config)
    with PO.open("rb") as source:
        catalog = read_po(source)
    extracted = list(extract_from_dir(ROOT, methods, options))
    assert extracted
    assert [(path, line, msgid) for path, line, msgid, *_ in extracted if msgid not in catalog] == []


@pytest.fixture(scope="module")
def app_under_test():
    # Compile outside the source tree; exercise the real app without the DB-backed
    # fixtures in tests/conftest.py.
    with (
        TemporaryDirectory(prefix="aintranet-i18n-") as directory,
        patch.dict("os.environ", {
            "SECRET_KEY": os.environ.get("SECRET_KEY", "i18n-test-only"),
            "DB_NAME": os.environ.get("TEST_DB_NAME", "intranet_test"),
        }),
        patch("mysql.connector.pooling.MySQLConnectionPool", side_effect=AssertionError("Unexpected MySQL access")),
    ):
        from app import app, limiter
        if PO.exists():
            mo = Path(directory) / "es/LC_MESSAGES/messages.mo"
            mo.parent.mkdir(parents=True)
            with PO.open("rb") as source, mo.open("wb") as target:
                write_mo(target, read_po(source, locale="es", abort_invalid=True))
        extension = app.extensions.get("babel")
        directories = extension.translation_directories if extension else None
        if extension:
            extension.translation_directories = [str(directory)]
            with app.app_context():
                domain = extension.instance.domain_instance
            domain.cache.clear()
        try:
            with patch.object(limiter, "enabled", False):
                yield app
        finally:
            if extension:
                extension.translation_directories = directories
                domain.cache.clear()


@pytest.fixture
def locale_client(app_under_test):
    return app_under_test.test_client()


@pytest.mark.parametrize(("accept", "language", "heading"), [
    ("en", "en", "Sign In"),
    ("es-CL, en;q=0.5", "es", "Iniciar Sesión"),
    ("fr", "en", "Sign In"),
])
def test_login_page_follows_accept_language(locale_client, accept, language, heading):
    response = locale_client.get("/auth/login", headers={"Accept-Language": accept})
    assert response.status_code == 200
    assert f'<html lang="{language}">' in response.text
    assert heading in response.text
    assert 'href="/lang/en"' in response.text and 'href="/lang/es"' in response.text


def test_language_switch_persists(locale_client):
    response = locale_client.get("/lang/es", headers={
        "Referer": "http://localhost/auth/login?example=1",
    })
    assert response.location == "/auth/login?example=1"
    assert "Iniciar Sesión" in locale_client.get(
        "/auth/login", headers={"Accept-Language": "en"},
    ).text
    assert locale_client.get("/lang/xx").status_code == 404


@pytest.mark.parametrize("referrer", [
    "https://example.com/auth/login",
    "http://localhost@other.example/",
    "http://localhost//other.example/",
    r"http://localhost/\other.example/",
    "http://[invalid",
])
def test_language_switch_rejects_unsafe_referrers(locale_client, referrer):
    assert locale_client.get("/lang/es", headers={"Referer": referrer}).location == "/"


def test_label_translates_and_passes_unknown(app_under_test):
    from i18n import label

    for language, translated in (("en", "HR"), ("es", "RRHH")):
        with app_under_test.test_request_context(headers={"Accept-Language": language}):
            assert label("rrhh") == translated
            assert label("unrecognized") == "unrecognized"
            assert label(None) == ""


def test_logout_retains_locale_but_clears_identity(locale_client):
    with locale_client.session_transaction() as session:
        session.update(lang="es", user_id=1, rol="admin")
    response = locale_client.get("/auth/logout", follow_redirects=True)
    assert "Has cerrado sesión exitosamente" in response.text
    assert "Iniciar Sesión" in response.text
    with locale_client.session_transaction() as session:
        assert session.get("lang") == "es"
        assert "user_id" not in session and "rol" not in session


@pytest.mark.parametrize(("path", "expected"), [
    ("/auth/login", "Has excedido el límite de peticiones."),
    ("/chatbot/chat", "Demasiadas peticiones."),
])
def test_rate_limit_handler_returns_translated_message(app_under_test, path, expected):
    with app_under_test.test_request_context(path, headers={"Accept-Language": "es"}):
        response = app_under_test.make_response(app_under_test.handle_http_exception(
            TooManyRequests(),
        ))
        assert response.status_code == 429
        message = response.json["error"] if response.is_json else get_flashed_messages()[0]
        assert message.startswith(expected)


@pytest.mark.parametrize(("path", "fields"), [
    ("/auth/users/create", ("password", "confirm_password")),
    ("/auth/users/9/edit", ("new_password", "confirm_password")),
])
def test_admin_password_fields_match_server_minimum(locale_client, path, fields):
    with locale_client.session_transaction() as session:
        session.update(user_id=1, rol="admin")
    user = {"id": 9, "username": "example", "rol": "empleado"}
    with (
        patch("modules.auth.routes.User.get_by_id", return_value=user),
        patch("modules.auth.routes.Employee.get_by_user_id", return_value=None),
        patch("modules.auth.routes.Department.get_all", return_value=[]),
    ):
        response = locale_client.get(path)
    assert response.status_code == 200
    for field in fields:
        tag = re.search(rf'<input[^>]+id="{field}"[^>]*>', response.text)[0]
        assert 'minlength="8"' in tag


def test_collections_permission_error_renders_in_spanish(locale_client):
    with locale_client.session_transaction() as session:
        session.update(user_id=1, rol="empleado", lang="es")
    response = locale_client.get("/cobranzas/")
    assert response.status_code == 403
    assert "No tienes permisos para acceder a este módulo" in response.text


@pytest.mark.parametrize("path", ["/cobranzas/", "/cobranzas/ml-results"])
def test_collections_ml_pages_render_available_model_count(locale_client, path):
    with locale_client.session_transaction() as session:
        session.update(user_id=1, rol="admin")
    with (
        patch("modules.cobranzas.routes.MLModelo.get_all_activos", return_value=[{"id": 1}]),
        patch("modules.cobranzas.routes.Cobranza.get_dashboard_cobranzas", return_value=None),
        patch("modules.cobranzas.routes.Cliente.get_all", return_value=[]),
        patch("modules.cobranzas.routes.MLResultadoCliente.get_clientes_con_resultados", return_value=[]),
        patch("modules.cobranzas.routes.MLEjecucion.get_ultimas_ejecuciones", return_value=[]),
    ):
        response = locale_client.get(path)
    assert response.status_code == 200
    assert 'id="clienteSelector"' in response.text
    assert "ML Results" in response.text
    assert '<h3 class="text-primary">1</h3>' in response.text


@pytest.mark.parametrize(("language", "fallback", "mock_text"), [
    ("en", "English", 'Simulated response for: "hello".'),
    ("es", "Spanish", 'Respuesta simulada para: "hello".'),
])
def test_chat_prompt_stays_english_and_mock_follows_locale(app_under_test, language, fallback, mock_text):
    from modules.chatbot.llm_client import MockLLMClient
    from modules.chatbot.tools import ChatbotTools

    client = MockLLMClient()
    with app_under_test.test_request_context(headers={"Accept-Language": language}):
        prompt = client.build_system_message({}, ["request_vacation"])
        assert f"Reply in the language the user writes in. If unclear, use {fallback}." in prompt
        assert "request_vacation" in prompt and "USER INFORMATION" in prompt
        response = client.chat_completion([{"role": "user", "content": "hello"}])
        assert client.extract_response(response)[0].startswith(mock_text)
        tools = ChatbotTools({"id": 1, "rol": "admin"}).get_available_tools()
        request_vacation = next(tool["function"] for tool in tools if tool["function"]["name"] == "request_vacation")
        assert request_vacation["description"].startswith("Requests")
        assert "YYYY-MM-DD" in request_vacation["parameters"]["properties"]["fecha_inicio"]["description"]


def test_chat_history_error_does_not_expose_internal_details(locale_client):
    with locale_client.session_transaction() as session:
        session.update(user_id=1, rol="empleado", lang="es")
    with patch("modules.chatbot.routes.ChatbotSession.get_active_session",
               side_effect=RuntimeError("internal fixture detail")):
        response = locale_client.get("/chatbot/history")
    assert response.status_code == 500
    assert "internal fixture detail" not in response.text
    assert response.json["error"] == "No se pudo completar la solicitud del asistente. Intenta de nuevo."


@pytest.mark.parametrize(("language", "role", "status", "assistant"), [
    ("en", "Employee", "In Progress", "Virtual Assistant"),
    ("es", "Empleado", "En Proceso", "Asistente Virtual"),
])
def test_authenticated_page_renders_labels_and_js_catalog(locale_client, language, role, status, assistant):
    with locale_client.session_transaction() as session:
        session.update(user_id=1, rol="empleado", lang=language)
    ticket = {
        "id": 1, "titulo": "Fixture ticket", "categoria": "ti", "prioridad": "alta",
        "estado": "en_proceso", "fecha_creacion": date(2026, 12, 9),
    }
    with patch("modules.tickets.routes.Ticket.get_by_user", return_value=[ticket]):
        response = locale_client.get("/tickets/")
    assert response.status_code == 200
    assert f'<html lang="{language}">' in response.text
    assert f"{role}</small>" in response.text
    assert re.search(r">\s*" + re.escape(status) + r"\s*</span>", response.text)
    assert "09/12/2026" in response.text
    catalog = re.search(r"AIntranet\.i18n = (\{.*?\});", response.text)
    assert json.loads(catalog[1])["assistant"] == assistant
    assert catalog.start() < response.text.index('/static/js/chatbot.js')


def test_create_user_does_not_report_success_if_insert_fails(locale_client):
    with locale_client.session_transaction() as session:
        session.update(user_id=1, rol="admin")
    with (
        patch("modules.auth.routes.Department.get_all", return_value=[]),
        patch("modules.auth.routes.User.get_by_username", return_value=None),
        patch("modules.auth.routes.User.create", return_value=None),
        patch("modules.auth.routes.log_action") as audit,
    ):
        page = locale_client.get("/auth/users/create")
        token = re.search(r'name="csrf_token" value="([^"]+)"', page.text)[1]
        page = locale_client.post("/auth/users/create", data={
            "csrf_token": token, "username": "fixture", "password": "Fixture123",
            "confirm_password": "Fixture123", "email": "fixture@example.invalid",
            "nombre_completo": "Fixture User", "rol": "empleado",
            "departamento_id": "1", "cargo": "Fixture Job",
        })
    assert page.status_code == 200
    assert "Could not create the user account" in page.text
    audit.assert_not_called()


def test_create_user_does_not_promise_an_email(locale_client):
    with locale_client.session_transaction() as session:
        session.update(user_id=1, rol="admin")
    with patch("modules.auth.routes.Department.get_all", return_value=[]):
        page = locale_client.get("/auth/users/create")
    assert "Share the sign-in credentials with the user securely." in page.text


@pytest.mark.parametrize(("language", "expected"), [("en", "Unknown error"), ("es", "Error desconocido")])
def test_oauth_denial_without_provider_description_uses_locale(locale_client, language, expected):
    with locale_client.session_transaction() as session:
        session.update(oauth_state="fixture", lang=language)
    response = locale_client.get(
        "/auth/microsoft/callback?state=fixture&error=access_denied", follow_redirects=True,
    )
    assert response.status_code == 200
    assert expected in response.text


def test_vision_prompt_fallback_is_english():
    from modules.chatbot.llm_client import LLMClient

    with (
        patch.dict("os.environ", {"LLM_API_KEY": "fixture"}),
        patch("modules.chatbot.llm_client.requests.post") as post,
    ):
        LLMClient().chat_completion_with_vision([], image_base64="")
    messages = post.call_args.kwargs["json"]["messages"]
    assert messages[0]["content"][1]["text"] == "Analyze this image."


def test_app_compiles_a_missing_or_stale_catalog(tmp_path):
    """Without Docker nobody runs pybabel compile; Spanish must still load instead of silently showing English."""
    import shutil
    import time

    from i18n import compile_catalogs

    po = ROOT / 'translations' / 'es' / 'LC_MESSAGES' / 'messages.po'
    target = tmp_path / 'translations' / 'es' / 'LC_MESSAGES'
    target.mkdir(parents=True)
    shutil.copy(po, target / 'messages.po')

    compile_catalogs(tmp_path / 'translations')
    mo = target / 'messages.mo'
    assert mo.exists()

    first = mo.stat().st_mtime
    time.sleep(0.05)
    compile_catalogs(tmp_path / 'translations')
    assert mo.stat().st_mtime == first  # up to date: not rebuilt

    (target / 'messages.po').touch()
    compile_catalogs(tmp_path / 'translations')
    assert mo.stat().st_mtime > first  # .po newer: rebuilt
