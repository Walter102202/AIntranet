"""Shared fixtures. Tests run against a real MySQL (prod parity) with a scripted fake LLM.

Database settings come from the environment, defaulting to the `db` service of
docker-compose.yml (127.0.0.1:3307, root/aintranet). Each run or worktree picks
its own database with TEST_DB_NAME (default ``intranet_test``); the session
drops and recreates it, so its name must contain ``test``.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# --- Environment, set before anything imports config.py or app.py -----------
TEST_DB_NAME = os.environ.get('TEST_DB_NAME', 'intranet_test')
if 'test' not in TEST_DB_NAME.lower():
    raise pytest.UsageError(
        f'TEST_DB_NAME={TEST_DB_NAME!r}: the test session drops this database, '
        'so its name must contain "test".'
    )
os.environ['DB_NAME'] = TEST_DB_NAME
os.environ.setdefault('DB_HOST', '127.0.0.1')
os.environ.setdefault('DB_PORT', '3307')
os.environ.setdefault('DB_USER', 'root')
os.environ.setdefault('DB_PASSWORD', 'aintranet')
os.environ.setdefault('SECRET_KEY', 'test-secret-key')
# app.py calls load_dotenv(), which never overrides a variable that is already
# set: an empty key here keeps a developer's .env key out of the tests.
os.environ['LLM_API_KEY'] = ''


def compile_translations() -> None:
    """Compile translations/*.po to .mo when the catalog exists (the .mo files are git-ignored)."""
    if not (ROOT / 'translations').is_dir():
        return
    from babel.messages.frontend import CommandLineInterface

    CommandLineInterface().run(['pybabel', '-q', 'compile', '-d', str(ROOT / 'translations')])


def reset_db() -> None:
    """Empty every table in ``TABLES`` and restart its ids at 1, then load the demo data.

    Same end state as TRUNCATE, about 2.5 times faster: DELETE every row, then
    reset AUTO_INCREMENT only where it moved (TRUNCATE rebuilds every table).
    """
    from scripts.bootstrap import TABLES, connect
    from scripts.seed_demo import seed_into

    connection = connect(TEST_DB_NAME)
    try:
        cursor = connection.cursor()
        # Read live AUTO_INCREMENT values, not the cached statistics.
        cursor.execute('SET SESSION information_schema_stats_expiry = 0')
        cursor.execute('SET FOREIGN_KEY_CHECKS = 0')
        for table in TABLES:
            cursor.execute(f'DELETE FROM `{table}`')
        placeholders = ', '.join(['%s'] * len(TABLES))
        cursor.execute(
            'SELECT TABLE_NAME, AUTO_INCREMENT FROM information_schema.TABLES '
            f'WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ({placeholders})',
            TABLES,
        )
        for table, next_id in cursor.fetchall():
            if next_id not in (None, 1):
                cursor.execute(f'ALTER TABLE `{table}` AUTO_INCREMENT = 1')
        cursor.execute('SET FOREIGN_KEY_CHECKS = 1')
        seed_into(cursor)
        connection.commit()
    finally:
        connection.close()


@pytest.fixture(scope='session')
def app():
    """The Flask app, on a freshly created test database (schema only; see ``client``)."""
    from config import Config
    from database import reset_pool
    from scripts.bootstrap import bootstrap, connect

    Config.DB_CONFIG['database'] = TEST_DB_NAME
    compile_translations()

    # Start from an empty database so its schema always matches the files.
    connection = connect()
    try:
        connection.cursor().execute(f'DROP DATABASE IF EXISTS `{TEST_DB_NAME}`')
    finally:
        connection.close()
    bootstrap(TEST_DB_NAME, demo=False)
    reset_pool()

    from app import app as flask_app

    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    yield flask_app


@pytest.fixture
def client(app):
    """A test client on a database reset to the demo data."""
    from app import limiter

    reset_db()
    limiter.reset()
    return app.test_client()


@pytest.fixture
def csrf_client(app, client):
    """Like ``client``, with CSRF protection on (as in production)."""
    app.config['WTF_CSRF_ENABLED'] = True
    yield client
    app.config['WTF_CSRF_ENABLED'] = False


@pytest.fixture
def login_as():
    """``login(client, username) -> dict``: log ``client`` in as a user without the login form.

    Sets the same session keys the real login sets (modules/auth/routes.py) and
    returns the user's row.
    """
    def login(client, username: str) -> dict:
        from models import User

        user = User.get_by_username(username)
        assert user is not None, f'no user {username!r} in the test database'
        with client.session_transaction() as sess:
            sess['user_id'] = user['id']
            sess['username'] = user['username']
            sess['nombre_completo'] = user['nombre_completo']
            sess['rol'] = user['rol']
        return user

    return login


@pytest.fixture
def scripted_llm(monkeypatch):
    """A ``ScriptedLLMClient`` that the chat routes use instead of any real or mock client."""
    from tests.fakes import ScriptedLLMClient

    fake = ScriptedLLMClient()
    monkeypatch.setattr('modules.chatbot.routes.LLMClient', lambda: fake)
    monkeypatch.setattr('modules.chatbot.routes.MockLLMClient', lambda: fake)
    return fake


@pytest.fixture(autouse=True)
def _no_real_llm(monkeypatch):
    """Fail loudly if any test reaches a real model API (D7).

    The guard sits on the HTTP call, not on the client methods, so a test can
    still build a request and inspect its payload by patching
    ``requests.post`` itself. ``pytest.fail`` raises a BaseException, so the
    client's ``except`` blocks cannot swallow it.
    """
    from modules.chatbot import llm_client

    def refuse(*args, **kwargs):
        pytest.fail('A test tried to call a real LLM API; use the scripted_llm fixture.')

    monkeypatch.setattr(llm_client.requests, 'post', refuse)
