import pytest

from config import Config
from database import execute_query
from modules.chatbot.tools import ChatbotTools


OFFERED_BY_ROLE = {
    'admin': (
        'get_employees_info', 'get_departments_info', 'get_documents_info',
        'get_my_vacations', 'get_my_tickets', 'get_announcements',
        'request_vacation', 'create_ticket',
        'get_all_vacations', 'approve_vacation', 'reject_vacation',
        'get_all_tickets', 'update_ticket_status', 'assign_ticket',
        'create_user', 'create_announcement', 'get_system_stats',
        'buscar_cliente', 'get_deuda_cliente', 'get_atraso_promedio_ponderado',
        'get_facturas_cliente', 'get_resumen_cliente', 'get_antiguedad_saldos',
        'get_dashboard_cobranzas',
    ),
    'rrhh': (
        'get_employees_info', 'get_departments_info', 'get_documents_info',
        'get_my_vacations', 'get_my_tickets', 'get_announcements',
        'request_vacation', 'create_ticket',
        'get_all_vacations', 'approve_vacation', 'reject_vacation',
        'buscar_cliente', 'get_deuda_cliente', 'get_atraso_promedio_ponderado',
        'get_facturas_cliente', 'get_resumen_cliente', 'get_antiguedad_saldos',
        'get_dashboard_cobranzas',
    ),
    'soporte': (
        'get_employees_info', 'get_departments_info', 'get_documents_info',
        'get_my_vacations', 'get_my_tickets', 'get_announcements',
        'request_vacation', 'create_ticket',
        'get_all_tickets', 'update_ticket_status', 'assign_ticket',
        'buscar_cliente', 'get_deuda_cliente', 'get_atraso_promedio_ponderado',
        'get_facturas_cliente', 'get_resumen_cliente', 'get_antiguedad_saldos',
        'get_dashboard_cobranzas',
    ),
    'empleado': (
        'get_employees_info', 'get_departments_info', 'get_documents_info',
        'get_my_vacations', 'get_my_tickets', 'get_announcements',
        'request_vacation', 'create_ticket',
    ),
}
POWERBI_NAMES = (
    'list_powerbi_reports', 'analyze_powerbi_report', 'get_powerbi_report_filters',
)
DENIED_PAIRS = [
    (role, tool)
    for role, offered in OFFERED_BY_ROLE.items()
    for tool in (*OFFERED_BY_ROLE['admin'], *POWERBI_NAMES)
    if tool not in offered
]


def offered_tools(chatbot):
    return tuple(tool['function']['name'] for tool in chatbot.get_available_tools())


def write_table_counts():
    return execute_query("""
        SELECT (SELECT COUNT(*) FROM vacaciones) AS vacations,
               (SELECT COUNT(*) FROM tickets) AS tickets,
               (SELECT COUNT(*) FROM usuarios) AS users,
               (SELECT COUNT(*) FROM anuncios) AS announcements
    """, fetch=True)[0]


@pytest.mark.parametrize(('role', 'expected'), OFFERED_BY_ROLE.items())
def test_offered_tools_per_role(role, expected, monkeypatch):
    monkeypatch.setattr(Config, 'POWERBI_ENABLED', False, raising=False)
    assert offered_tools(ChatbotTools({'id': 1, 'rol': role})) == expected


@pytest.mark.parametrize('role', OFFERED_BY_ROLE)
def test_powerbi_tools_only_when_enabled(role, app, monkeypatch):
    chatbot = ChatbotTools({'id': 1, 'rol': role})
    expected = OFFERED_BY_ROLE[role]
    monkeypatch.setattr(Config, 'POWERBI_ENABLED', False, raising=False)
    assert offered_tools(chatbot) == expected

    monkeypatch.setattr(Config, 'POWERBI_ENABLED', True, raising=False)
    assert offered_tools(chatbot) == (*expected[:6], *POWERBI_NAMES, *expected[6:])
    for name in POWERBI_NAMES:
        # Prove the dispatch gate opens without starting Power BI or a real model.
        monkeypatch.setattr(chatbot, f'_execute_{name}', lambda args: {})
        assert chatbot.execute_tool(name, {})['success'] is True


@pytest.mark.parametrize(('role', 'tool'), DENIED_PAIRS)
def test_execute_refuses_tools_outside_role(role, tool, app, monkeypatch):
    monkeypatch.setattr(Config, 'POWERBI_ENABLED', False, raising=False)
    chatbot = ChatbotTools({'id': 1, 'rol': role})

    def must_not_dispatch(args):
        pytest.fail('A denied tool reached its handler')

    monkeypatch.setattr(chatbot, f'_execute_{tool}', must_not_dispatch)
    before = write_table_counts()
    with app.test_request_context():
        result = chatbot.execute_tool(tool, {})
    assert write_table_counts() == before
    assert result == {
        'success': False, 'error': 'You do not have permission to use this action.',
    }


def test_unknown_tool_is_refused(app):
    chatbot = ChatbotTools({'id': 1, 'rol': 'admin'})
    with app.test_request_context():
        assert chatbot.execute_tool('unknown_tool', {}) == {
            'success': False, 'error': 'You do not have permission to use this action.',
        }


def test_unknown_role_has_no_tools(app):
    chatbot = ChatbotTools({'id': 1, 'rol': 'unknown'})
    assert offered_tools(chatbot) == ()
    with app.test_request_context():
        assert chatbot.execute_tool('get_my_vacations', {})['success'] is False
