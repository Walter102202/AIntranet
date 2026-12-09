import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from database import execute_query
from modules.chatbot.models import ChatbotAction, ChatbotSession


VACATION_ARGS = {
    'fecha_inicio': '2027-01-10',
    'fecha_fin': '2027-01-14',
    'tipo': 'vacaciones',
}


def vacation_count():
    return execute_query('SELECT COUNT(*) AS total FROM vacaciones')[0]['total']


def action_row(action_id):
    return execute_query(
        'SELECT status, result FROM chatbot_pending_actions WHERE id = %s', (action_id,)
    )[0]


def propose(client, scripted_llm, tool_name='request_vacation', args=VACATION_ARGS):
    scripted_llm.queue_tool_call(tool_name, args)
    scripted_llm.queue_text('Please confirm the request.')
    response = client.post('/chatbot/chat', json={'message': 'Request time off'})
    assert response.status_code == 200
    pending = response.json['pending_actions']
    assert len(pending) == 1
    return pending[0]


def decide(client, action_id, decision='confirm'):
    return client.post(f'/chatbot/actions/{action_id}/{decision}', json={})


@pytest.fixture
def pending(client, login_as, scripted_llm):
    login_as(client, 'employee')
    return propose(client, scripted_llm)


def test_write_tool_creates_pending_action_and_writes_nothing(client, login_as, scripted_llm):
    user = login_as(client, 'employee')
    before = vacation_count()
    action = propose(client, scripted_llm)
    assert action['summary'] == 'Request vacation from 2027-01-10 to 2027-01-14'
    assert vacation_count() == before
    tool_reply = json.loads(scripted_llm.calls[1][-1]['content'])
    assert tool_reply['status'] == 'awaiting_confirmation'
    assert tool_reply['pending_action_id'] == action['id']
    session_id = ChatbotSession.get_active_session(user['id'])['id']
    audit = ChatbotAction.get_by_session(session_id)
    assert [(row['success'], row['error_message']) for row in audit] == [
        (0, 'awaiting confirmation'),
    ]


def test_confirm_executes_once(client, pending):
    before = vacation_count()
    response = decide(client, pending['id'])
    assert response.status_code == 200
    assert response.json['result']['success'] is True
    assert response.json['message'] == f"Done: {pending['summary']}"
    assert vacation_count() == before + 1
    stored = action_row(pending['id'])
    assert stored['status'] == 'confirmed'
    assert json.loads(stored['result']) == response.json['result']
    history = client.get('/chatbot/history').json
    assert history['pending_actions'] == []
    assert any(message['content'] == response.json['message'] for message in history['messages'])


def test_double_confirm_executes_once(app, client, login_as, pending, monkeypatch):
    from modules.chatbot.actions import PendingAction

    before = vacation_count()
    both_read_pending = Barrier(2, timeout=5)
    original_get = PendingAction.get

    def read_then_wait(action_id):
        action = original_get(action_id)
        if action['status'] == 'pending':
            both_read_pending.wait()
        return action

    monkeypatch.setattr(PendingAction, 'get', staticmethod(read_then_wait))
    second_tab = app.test_client()
    login_as(second_tab, 'employee')
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(decide, client, pending['id'])
        second = pool.submit(decide, second_tab, pending['id'])
        assert sorted([first.result().status_code, second.result().status_code]) == [200, 409]
    assert decide(second_tab, pending['id']).status_code == 409
    assert vacation_count() == before + 1


def test_cancel_then_confirm(client, pending):
    before = vacation_count()
    response = decide(client, pending['id'], 'cancel')
    assert response.status_code == 200
    assert response.json == {
        'success': True, 'message': f"Cancelled: {pending['summary']}", 'result': None,
    }
    assert action_row(pending['id'])['status'] == 'cancelled'
    assert decide(client, pending['id']).status_code == 409
    assert vacation_count() == before


@pytest.mark.parametrize('decision', ['confirm', 'cancel'])
def test_other_user_cannot_confirm(client, login_as, pending, decision):
    before = vacation_count()
    login_as(client, 'hr')
    assert decide(client, pending['id'], decision).status_code == 404
    assert action_row(pending['id'])['status'] == 'pending'
    assert vacation_count() == before


@pytest.mark.parametrize('decision', ['confirm', 'cancel'])
def test_expired_action_is_refused(client, pending, decision):
    before = vacation_count()
    execute_query(
        'UPDATE chatbot_pending_actions SET expires_at = NOW() - INTERVAL 1 SECOND WHERE id = %s',
        (pending['id'],), fetch=False,
    )
    assert client.get('/chatbot/history').json['pending_actions'] == []
    assert decide(client, pending['id'], decision).status_code == 410
    assert action_row(pending['id'])['status'] == 'expired'
    assert decide(client, pending['id'], decision).status_code == 410
    assert vacation_count() == before


def test_read_tool_runs_immediately(client, login_as, scripted_llm):
    login_as(client, 'employee')
    scripted_llm.queue_tool_call('get_my_vacations', {})
    scripted_llm.queue_text('Here are your requests.')
    response = client.post('/chatbot/chat', json={'message': 'List vacations'})
    assert response.status_code == 200
    assert response.json['pending_actions'] == []
    tool_reply = json.loads(scripted_llm.calls[1][-1]['content'])
    assert tool_reply['success'] is True
    assert tool_reply['data']


def test_forbidden_write_does_not_create_a_proposal(client, login_as, scripted_llm):
    login_as(client, 'employee')
    scripted_llm.queue_tool_call('approve_vacation', {'vacation_id': 1})
    scripted_llm.queue_text('I cannot approve this request.')

    response = client.post('/chatbot/chat', json={'message': 'Approve request 1'})

    assert response.status_code == 200
    assert response.json['pending_actions'] == []
    assert execute_query('SELECT id FROM chatbot_pending_actions') == []
    assert json.loads(scripted_llm.calls[1][-1]['content']) == {
        'success': False, 'error': 'You do not have permission to use this action.',
    }


@pytest.mark.parametrize('arguments', ['{"titulo":', '["not an object"]', '"oops"', 'null', ''])
def test_invalid_tool_arguments_do_not_lose_the_turn(client, login_as, scripted_llm, monkeypatch, arguments):
    login_as(client, 'employee')
    scripted_llm.queue_tool_call('create_ticket', {})
    scripted_llm.queue_tool_call('get_my_vacations', {})
    scripted_llm.queue_text('Here are your vacation requests.')
    extract = scripted_llm.extract_response

    def extract_with_invalid_arguments(response):
        content, calls = extract(response)
        if calls and calls[0]['function']['name'] == 'create_ticket':
            calls[0]['function']['arguments'] = arguments
        return content, calls

    monkeypatch.setattr(scripted_llm, 'extract_response', extract_with_invalid_arguments)
    response = client.post('/chatbot/chat', json={'message': 'My vacation requests'})

    assert response.status_code == 200
    assert response.json['response'] == 'Here are your vacation requests.'
    assert response.json['pending_actions'] == []
    assert json.loads(scripted_llm.calls[1][-1]['content']) == {
        'success': False, 'error': 'Invalid tool arguments. Expected a JSON object.',
    }
    assert json.loads(scripted_llm.calls[2][-1]['content'])['success'] is True


@pytest.mark.parametrize('extra', [{}, {'password': 'DummyOldPassword9'}], ids=['no-password', 'old-argument'])
def test_create_user_uses_a_private_password_and_directs_admin_to_web_form(
    client, login_as, scripted_llm, monkeypatch, extra,
):
    from models import User
    from modules.auth.routes import validate_password_strength
    from modules.chatbot.tools import ChatbotTools

    admin = login_as(client, 'admin')
    args = {
        'username': 'new-staffer', 'email': 'new-staffer@example.com',
        'nombre_completo': 'New Staffer', 'rol': 'empleado', **extra,
    }
    create = User.create
    generated = []

    def capture_password(**kwargs):
        generated.append(kwargs['password'])
        return create(**kwargs)

    monkeypatch.setattr(User, 'create', staticmethod(capture_password))
    action = propose(client, scripted_llm, 'create_user', args)
    response = decide(client, action['id'])

    assert response.status_code == 200
    assert response.json['result']['success'] is True
    assert 'Set the password in the web user edit form' in response.json['message']
    assert len(generated) == 1
    with client.application.test_request_context():
        assert validate_password_strength(generated[0])[0]
    user = User.get_by_username('new-staffer')
    assert User.verify_password(user, generated[0])
    assert user['password_hash'] != generated[0]

    for secret in [*generated, *extra.values()]:
        assert secret not in json.dumps(scripted_llm.calls)
        assert secret not in response.get_data(as_text=True)
        for table in ('chatbot_pending_actions', 'chatbot_actions', 'chatbot_messages'):
            rows = execute_query(f'SELECT * FROM {table}')
            assert rows and secret not in json.dumps(rows, default=str), table
    schema = next(tool['function']['parameters'] for tool in ChatbotTools(admin).get_available_tools()
                  if tool['function']['name'] == 'create_user')
    assert 'password' not in schema['properties']
    assert 'password' not in schema['required']

    password = 'WebFormChanged9'
    response = client.post(f"/auth/users/{user['id']}/edit", data={
        'email': user['email'], 'nombre_completo': user['nombre_completo'],
        'rol': user['rol'], 'departamento_id': '1', 'cargo': 'Analyst',
        'new_password': password, 'confirm_password': password,
    })
    assert response.status_code == 302
    user = User.get_by_id(user['id'])
    assert User.verify_password(user, password)
    assert not User.verify_password(user, generated[0])


def test_announcement_card_shows_exact_values_and_defaults_in_chat_and_history(client, login_as, scripted_llm):
    login_as(client, 'admin')
    client.get('/lang/es')
    content = "<b>Not markup</b>\n\nSecond paragraph"
    action = propose(client, scripted_llm, 'create_announcement', {
        'titulo': 'Staff notice', 'contenido': content, 'tipo': 'general',
    })

    assert action['summary'] == 'Crear anuncio: Staff notice'
    assert action['details'] == [['Título', 'Staff notice'], ['Contenido', content],
                                 ['Tipo', 'General'], ['Prioridad', 'Media']]
    assert client.get('/chatbot/history').json['pending_actions'] == [action]


def test_all_write_tool_fields_are_visible_on_confirmation_cards(app):
    from modules.chatbot.actions import ACTION_TOOLS, describe_action, pending_action_card
    from modules.chatbot.tools import ChatbotTools

    tools = ChatbotTools({'id': 1, 'rol': 'admin'}).get_available_tools()
    with app.test_request_context():
        for tool in tools:
            function = tool['function']
            name = function['name']
            if name not in ACTION_TOOLS:
                continue
            args = {key: key for key in function['parameters']['properties']}
            card = pending_action_card(1, name, args, describe_action(name, args))

            assert sorted(value for _, value in card['details']) == sorted(args.values()), name


def test_history_returns_open_pending_actions(client, pending):
    response = client.get('/chatbot/history')
    assert response.status_code == 200
    assert response.json['pending_actions'] == [pending]


def test_pending_and_cancel_message_are_translated(client, login_as, scripted_llm):
    login_as(client, 'employee')
    client.get('/lang/es')
    action = propose(client, scripted_llm)
    assert action['summary'] == 'Solicitar vacaciones del 2027-01-10 al 2027-01-14'
    assert decide(client, action['id'], 'cancel').json['message'] == f"Cancelado: {action['summary']}"


def test_clear_history_cancels_open_actions(client, pending):
    before = vacation_count()
    assert client.post('/chatbot/clear-history', json={}).status_code == 200
    assert client.get('/chatbot/history').json['pending_actions'] == []
    assert action_row(pending['id'])['status'] == 'cancelled'
    assert decide(client, pending['id']).status_code == 409
    assert vacation_count() == before


def test_confirm_rechecks_role(client, login_as):
    # Keep HR in the signed-in session, then change the database role before confirming.
    user = login_as(client, 'hr')
    session_id = ChatbotSession.get_or_create_session(user['id'])['id']
    vacation_id = execute_query("SELECT id FROM vacaciones WHERE estado = 'pendiente' LIMIT 1")[0]['id']
    action_id = execute_query(
        """INSERT INTO chatbot_pending_actions
           (session_id, user_id, tool_name, tool_args, summary, expires_at)
           VALUES (%s, %s, 'approve_vacation', %s, 'Approve vacation', NOW() + INTERVAL 10 MINUTE)""",
        (session_id, user['id'], json.dumps({'vacation_id': vacation_id})), fetch=False,
    )
    execute_query("UPDATE usuarios SET rol = 'empleado' WHERE id = %s", (user['id'],), fetch=False)
    response = decide(client, action_id)
    assert response.status_code == 200
    assert response.json['result']['success'] is False
    assert execute_query('SELECT estado FROM vacaciones WHERE id = %s', (vacation_id,))[0]['estado'] == 'pendiente'
    assert response.json['result']['error'] == 'You do not have permission to use this action.'


def test_failed_write_reports_real_tool_result(client, login_as, scripted_llm):
    user = login_as(client, 'employee')
    before = vacation_count()
    args = {**VACATION_ARGS, 'fecha_fin': '2027-01-01'}
    pending = propose(client, scripted_llm, args=args)
    response = decide(client, pending['id'])
    assert response.status_code == 200
    result = response.json['result']
    assert result == {'success': False, 'error': 'The end date must be after the start date'}
    assert response.json['message'] == f"Could not complete: {pending['summary']}. {result['error']}"
    assert json.loads(action_row(pending['id'])['result']) == result
    session_id = ChatbotSession.get_active_session(user['id'])['id']
    audit = ChatbotAction.get_by_session(session_id)
    assert any(
        row['success'] == 0 and row['action_result'] == result and row['error_message'] == result['error']
        for row in audit
    )
    assert vacation_count() == before


@pytest.mark.parametrize('decision, accion, resultado', [
    ('confirm', 'chat_request_vacation', 'exito'),
    ('cancel', 'chat_cancel_request_vacation', 'exito'),
])
def test_decisions_are_written_to_the_audit_log(client, pending, decision, accion, resultado):
    """What the agent does on the user's behalf belongs in the same audit trail as the web app."""
    decide(client, pending['id'], decision)

    rows = execute_query(
        'SELECT accion, recurso, recurso_id, resultado, usuario_id FROM audit_log WHERE accion = %s',
        (accion,), fetch=True,
    )
    assert len(rows) == 1
    assert rows[0]['recurso'] == 'chatbot_pending_action'
    assert rows[0]['recurso_id'] == pending['id']
    assert rows[0]['resultado'] == resultado
    owner = execute_query('SELECT user_id FROM chatbot_pending_actions WHERE id = %s', (pending['id'],))
    assert rows[0]['usuario_id'] == owner[0]['user_id']


def test_card_shows_choice_values_by_their_label(client, login_as, scripted_llm):
    login_as(client, 'employee')
    client.get('/lang/en')
    action = propose(client, scripted_llm, 'create_ticket', {
        'titulo': 'Printer jams', 'descripcion': 'Floor 2', 'categoria': 'ti', 'prioridad': 'alta',
    })

    assert ['Category', 'Information Technology (IT)'] in action['details']
    assert ['Priority', 'High'] in action['details']


def test_audit_log_keeps_only_what_the_card_showed(client, login_as, scripted_llm):
    """Extra arguments the model adds are neither shown nor logged."""
    login_as(client, 'employee')
    action = propose(client, scripted_llm, 'request_vacation', {**VACATION_ARGS, 'password': 'Secret123!'})

    decide(client, action['id'])

    row = execute_query("SELECT detalles FROM audit_log WHERE accion = 'chat_request_vacation'")[0]
    assert 'Secret123!' not in row['detalles']
    assert VACATION_ARGS['fecha_inicio'] in row['detalles']
