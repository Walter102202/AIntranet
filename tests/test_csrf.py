import re
from pathlib import Path
from unittest.mock import Mock


TEMPLATES = Path(__file__).resolve().parents[1] / 'templates'
FORM = re.compile(r'<form\b([^>]*)>(.*?)</form\s*>', re.IGNORECASE | re.DOTALL)
POST_METHOD = re.compile(r"""\smethod\s*=\s*["']post["']""", re.IGNORECASE)


def csrf_header(client):
    page = client.get('/dashboard')
    assert page.status_code == 200
    meta = re.search(r'<meta name="csrf-token" content="([^"]+)">', page.text)
    assert meta, 'Dashboard did not render a CSRF token'
    return {'X-CSRFToken': meta[1]}


def test_chat_post_without_token_is_rejected(csrf_client, login_as, scripted_llm):
    login_as(csrf_client, 'employee')
    response = csrf_client.post('/chatbot/chat', json={'message': 'hello'})
    assert response.status_code == 400
    assert scripted_llm.calls == []


def test_chat_post_with_token_header_is_accepted(csrf_client, login_as, scripted_llm):
    login_as(csrf_client, 'employee')
    scripted_llm.queue_text('Hello from the scripted assistant')
    response = csrf_client.post(
        '/chatbot/chat', json={'message': 'hello'}, headers=csrf_header(csrf_client),
    )
    assert response.status_code == 200
    assert response.json['success'] is True
    assert len(scripted_llm.calls) == 1


def test_clear_history_without_token_is_rejected(csrf_client, login_as):
    login_as(csrf_client, 'employee')
    response = csrf_client.post('/chatbot/clear-history', json={})
    assert response.status_code == 400


def test_new_session_requires_token(csrf_client, login_as):
    login_as(csrf_client, 'employee')
    assert csrf_client.post('/chatbot/new-session', json={}).status_code == 400

    headers = csrf_header(csrf_client)
    assert csrf_client.post('/chatbot/new-session', json={}, headers=headers).status_code == 200
    response = csrf_client.post('/chatbot/clear-history', json={}, headers=headers)
    assert response.status_code == 200
    assert response.json['success'] is True


def test_every_post_form_has_a_token():
    missing = []
    for path in sorted(TEMPLATES.rglob('*.html')):
        text = path.read_text(encoding='utf-8')
        for form in FORM.finditer(text):
            attrs, body = form.groups()
            if POST_METHOD.search(attrs) and 'csrf_token()' not in body:
                missing.append(f'{path.relative_to(TEMPLATES)}:{text.count(chr(10), 0, form.start()) + 1}')
    assert not missing, f'POST forms missing a CSRF token: {missing}'


def test_ml_compare_endpoint_requires_token(csrf_client, login_as, monkeypatch):
    login_as(csrf_client, 'admin')
    lookup = Mock(return_value=[])
    monkeypatch.setattr('modules.cobranzas.routes.MLResultadoCliente.get_by_cliente', lookup)
    url = '/cobranzas/api/ml-results/comparar'
    body = {'cliente_codigo': 'fixture-customer'}

    assert csrf_client.post(url, json=body).status_code == 400
    lookup.assert_not_called()

    response = csrf_client.post(url, json=body, headers=csrf_header(csrf_client))
    assert response.status_code == 404  # The authorized request found no fixture results.
    lookup.assert_called_once_with('fixture-customer')


def test_chat_csrf_failure_answers_json_the_page_can_show(csrf_client, login_as, scripted_llm):
    """An expired or missing token must reach the chat as a readable JSON error, not an HTML page."""
    login_as(csrf_client, 'employee')

    response = csrf_client.post('/chatbot/chat', json={'message': 'hi'})

    assert response.status_code == 400
    assert response.is_json
    assert response.json['success'] is False
    assert 'reload' in response.json['error'].lower()
