import runpy

import pytest


def test_login_page_renders(client):
    assert client.get('/auth/login').status_code == 200


def test_demo_users_exist(client):
    from models import User
    for name in ('admin', 'hr', 'support', 'employee'):
        assert User.get_by_username(name) is not None  # models.py:9


def test_chat_without_api_key_uses_mock(client, login_as, monkeypatch):
    monkeypatch.delenv('LLM_API_KEY', raising=False)
    login_as(client, 'employee')
    r = client.post('/chatbot/chat', json={'message': 'hello'})
    assert r.status_code == 200 and r.get_json()['success'] is True


@pytest.mark.parametrize('app_host, expected', [(None, '127.0.0.1'), ('0.0.0.0', '0.0.0.0')])
def test_development_server_requires_opt_in_to_bind_all_interfaces(monkeypatch, app_host, expected):
    from flask import Flask
    from config import Config

    monkeypatch.setattr(Config, 'DEBUG', True)
    monkeypatch.setattr(Config, 'UPLOAD_FOLDER', '.')
    if app_host is None:
        monkeypatch.delenv('APP_HOST', raising=False)
    else:
        monkeypatch.setenv('APP_HOST', app_host)
    monkeypatch.setenv('PYTHON_DOTENV_DISABLED', '1')
    options = []
    monkeypatch.setattr(Flask, 'run', lambda self, **kwargs: options.append(kwargs))

    runpy.run_path('app.py', run_name='__main__')

    assert options == [{'debug': True, 'host': expected, 'port': 5000}]
