"""Write tools report the real outcome of their UPDATE."""

import pytest

from database import execute_query
from models import Employee, Vacation


def _user(username):
    from models import User

    return User.get_by_username(username)


def _run(username, tool, args):
    from modules.chatbot.tools import ChatbotTools

    dispatch = ChatbotTools(_user(username)).execute_tool(tool, args)
    assert dispatch['success'] is True, dispatch
    return dispatch['data']


def _first_id(table, where='1=1'):
    from database import execute_query

    rows = execute_query(f'SELECT id FROM {table} WHERE {where} ORDER BY id LIMIT 1', fetch=True)
    assert rows, f'demo data has no row in {table} where {where}'
    return rows[0]['id']


def _status(table, row_id):
    from database import execute_query

    return execute_query(f'SELECT estado FROM {table} WHERE id = %s', (row_id,), fetch=True)[0]['estado']


@pytest.mark.parametrize('tool, args, new_status', [
    ('approve_vacation', {}, 'aprobada'),
    ('reject_vacation', {'comentarios': 'Team coverage'}, 'rechazada'),
])
def test_vacation_decision_reports_success(client, tool, args, new_status):
    vacation_id = _first_id('vacaciones', "estado = 'pendiente'")

    result = _run('hr', tool, {'vacation_id': vacation_id, **args})

    assert result['success'] is True, result
    assert _status('vacaciones', vacation_id) == new_status


def test_ticket_status_update_reports_success(client):
    ticket_id = _first_id('tickets', "estado <> 'resuelto'")
    support_id = _user('support')['id']
    execute_query('UPDATE tickets SET asignado_a = %s WHERE id = %s', (support_id, ticket_id))

    result = _run('support', 'update_ticket_status', {'ticket_id': ticket_id, 'estado': 'resuelto'})

    assert result['success'] is True, result
    assert execute_query('SELECT estado, asignado_a FROM tickets WHERE id = %s', (ticket_id,)) == [
        {'estado': 'resuelto', 'asignado_a': support_id},
    ]


def test_ticket_assignment_reports_success(client):
    ticket_id = _first_id('tickets')
    support_id = _user('support')['id']

    result = _run('admin', 'assign_ticket', {'ticket_id': ticket_id, 'assigned_to': support_id})

    assert result['success'] is True, result
    assert execute_query('SELECT estado, asignado_a FROM tickets WHERE id = %s', (ticket_id,)) == [
        {'estado': 'en_proceso', 'asignado_a': support_id},
    ]


@pytest.mark.parametrize('channel', ['chat', 'web'])
@pytest.mark.parametrize('decision', ['approve', 'reject'])
@pytest.mark.parametrize('blocked_by', ['own-request', 'already-decided'])
def test_vacation_decisions_require_a_pending_request_from_someone_else(
    client, login_as, channel, decision, blocked_by,
):
    if blocked_by == 'own-request':
        employee = Employee.get_by_user_id(_user('hr')['id'])
        vacation_id = Vacation.create(employee['id'], '2027-01-11', '2027-01-12', 2, 'vacaciones', '')
    else:
        vacation_id = _first_id('vacaciones', "estado = 'aprobada'")
    before = execute_query('SELECT * FROM vacaciones WHERE id = %s', (vacation_id,))

    if channel == 'chat':
        result = _run('hr', f'{decision}_vacation', {'vacation_id': vacation_id, 'comentarios': 'Coverage'})
        assert result['success'] is False
    else:
        login_as(client, 'hr')
        response = client.post(f'/vacations/{decision}/{vacation_id}', data={'comentarios': 'Coverage'})
        assert response.status_code == 302
        with client.session_transaction() as session:
            assert session['_flashes'][-1][0] == 'danger'
    assert execute_query('SELECT * FROM vacaciones WHERE id = %s', (vacation_id,)) == before


@pytest.mark.parametrize('channel', ['chat', 'web'])
def test_vacation_requests_count_weekdays_inclusively(client, login_as, channel):
    # Friday through Tuesday includes exactly three weekdays.
    args = {'fecha_inicio': '2027-01-08', 'fecha_fin': '2027-01-12', 'tipo': 'vacaciones'}
    if channel == 'chat':
        result = _run('employee', 'request_vacation', args)
        assert result['success'] is True
        assert result['datos']['dias'] == 3
    else:
        login_as(client, 'employee')
        assert client.post('/vacations/request', data=args).status_code == 302

    assert execute_query('SELECT dias_solicitados FROM vacaciones WHERE fecha_inicio = %s',
                         (args['fecha_inicio'],)) == [{'dias_solicitados': 3}]


@pytest.mark.parametrize('start, error', [
    ('not-a-date', 'Enter valid start and end dates.'),
    ('2027-01-08', 'Could not create the vacation request. Try again or contact support.'),
])
def test_web_vacation_does_not_report_success_on_invalid_input_or_write_failure(
    client, login_as, monkeypatch, start, error,
):
    login_as(client, 'employee')
    monkeypatch.setattr(Vacation, 'create', staticmethod(lambda *args: None))

    response = client.post('/vacations/request', data={
        'fecha_inicio': start, 'fecha_fin': '2027-01-12', 'tipo': 'vacaciones',
    })

    assert response.status_code == 200
    assert error in response.get_data(as_text=True)


def test_decision_on_unknown_vacation_reports_failure(client):
    result = _run('hr', 'approve_vacation', {'vacation_id': 999999})

    assert result['success'] is False


@pytest.mark.parametrize('model, tool, username, args', [
    ('Vacation', 'approve_vacation', 'hr', {'vacation_id': 1}),
    ('Vacation', 'reject_vacation', 'hr', {'vacation_id': 1, 'comentarios': 'No'}),
    ('Ticket', 'update_ticket_status', 'support', {'ticket_id': 1, 'estado': 'resuelto'}),
    ('Ticket', 'assign_ticket', 'admin', {'ticket_id': 1, 'assigned_to': 1}),
])
def test_database_error_is_reported_as_failure(client, monkeypatch, model, tool, username, args):
    import models

    monkeypatch.setattr(getattr(models, model), 'update_status', staticmethod(lambda *a, **k: None))

    result = _run(username, tool, args)

    assert result['success'] is False
