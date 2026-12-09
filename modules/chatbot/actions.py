"""User-owned proposals for write tools."""

import json
from datetime import timedelta

from flask_babel import gettext as _

from database import execute_query, get_db_connection
from i18n import label
from modules.chatbot.models import convert_datetime_to_str


ACTION_TOOLS = frozenset({
    'request_vacation', 'create_ticket', 'approve_vacation', 'reject_vacation',
    'update_ticket_status', 'assign_ticket', 'create_user', 'create_announcement',
})
PENDING_TTL = timedelta(minutes=10)


def describe_action(tool_name: str, args: dict) -> str:
    if tool_name == 'request_vacation':
        summary = _('Request vacation from %(start)s to %(end)s',
                    start=args.get('fecha_inicio', ''), end=args.get('fecha_fin', ''))
    elif tool_name == 'create_ticket':
        summary = _('Create support ticket: %(title)s', title=args.get('titulo', ''))
    elif tool_name == 'approve_vacation':
        summary = _('Approve vacation request #%(id)s', id=args.get('vacation_id', ''))
    elif tool_name == 'reject_vacation':
        summary = _('Reject vacation request #%(id)s', id=args.get('vacation_id', ''))
    elif tool_name == 'update_ticket_status':
        summary = _('Set ticket #%(id)s status to %(status)s',
                    id=args.get('ticket_id', ''), status=label(str(args.get('estado', ''))))
    elif tool_name == 'assign_ticket':
        summary = _('Assign ticket #%(id)s to user #%(user_id)s',
                    id=args.get('ticket_id', ''), user_id=args.get('assigned_to', ''))
    elif tool_name == 'create_user':
        summary = _('Create user %(username)s with role %(role)s',
                    username=args.get('username', ''), role=label(str(args.get('rol', ''))))
    elif tool_name == 'create_announcement':
        summary = _('Create announcement: %(title)s', title=args.get('titulo', ''))
    else:
        raise ValueError(f'Not a write tool: {tool_name}')
    summary = ' '.join(summary.splitlines())
    return summary if len(summary) <= 500 else summary[:499] + '…'


def pending_action_card(action_id: int, tool_name: str, args: dict, summary: str) -> dict:
    fields = {
        'request_vacation': (
            ('fecha_inicio', _('Start Date')), ('fecha_fin', _('End Date')),
            ('tipo', _('Type')), ('motivo', _('Reason'), ''),
        ),
        'create_ticket': (
            ('titulo', _('Title')), ('descripcion', _('Description')),
            ('categoria', _('Category')), ('prioridad', _('Priority'), 'media'),
        ),
        'approve_vacation': (('vacation_id', _('Vacation Request ID')), ('comentarios', _('Comments'), '')),
        'reject_vacation': (('vacation_id', _('Vacation Request ID')), ('comentarios', _('Comments'))),
        'update_ticket_status': (('ticket_id', _('Ticket ID')), ('estado', _('Status'))),
        'assign_ticket': (('ticket_id', _('Ticket ID')), ('assigned_to', _('Assignee User ID'))),
        'create_user': (
            ('username', _('Username')), ('email', _('Email')), ('nombre_completo', _('Full Name')),
            ('rol', _('Role')),
        ),
        'create_announcement': (
            ('titulo', _('Title')), ('contenido', _('Content')), ('tipo', _('Type')),
            ('prioridad', _('Priority'), 'media'),
        ),
    }
    choice_keys = {'tipo', 'categoria', 'prioridad', 'estado', 'rol'}

    def shown(key, value):
        # Choice fields hold stored codes (e.g. 'alta'); show them as the UI does.
        return label(value) if key in choice_keys and isinstance(value, str) else value

    details = [[name, shown(key, args.get(key, *default))] for key, name, *default in fields[tool_name]]
    return {'id': action_id, 'summary': summary, 'details': details}


class PendingAction:
    @staticmethod
    def create(session_id: int, user_id: int, tool_name: str, args: dict, summary: str) -> int:
        action_id = execute_query(
            """INSERT INTO chatbot_pending_actions
               (session_id, user_id, tool_name, tool_args, summary, expires_at)
               VALUES (%s, %s, %s, %s, %s, NOW() + INTERVAL %s SECOND)""",
            (session_id, user_id, tool_name, json.dumps(args), summary, int(PENDING_TTL.total_seconds())),
            fetch=False,
        )
        if not action_id:
            raise RuntimeError('Could not save pending action')
        return action_id

    @staticmethod
    def get(action_id: int) -> dict | None:
        rows = execute_query('SELECT * FROM chatbot_pending_actions WHERE id = %s', (action_id,))
        if rows is None:
            raise RuntimeError('Could not load pending action')
        if not rows:
            return None
        action = rows[0]
        action['tool_args'] = json.loads(action['tool_args'])
        if action['result'] is not None:
            action['result'] = json.loads(action['result'])
        return action

    @staticmethod
    def open_for_session(session_id: int) -> list[dict]:
        actions = execute_query(
            """SELECT id, tool_name, tool_args, summary FROM chatbot_pending_actions
               WHERE session_id = %s AND status = 'pending' AND expires_at > NOW()
               ORDER BY id""",
            (session_id,),
        )
        if actions is None:
            raise RuntimeError('Could not load pending actions')
        return [
            pending_action_card(row['id'], row['tool_name'], json.loads(row['tool_args']), row['summary'])
            for row in actions
        ]

    @staticmethod
    def claim(action_id: int, user_id: int, new_status: str) -> bool:
        if new_status not in {'confirmed', 'cancelled'}:
            raise ValueError(f'Invalid decision: {new_status}')
        # execute_query returns lastrowid, not the affected row count.
        connection = get_db_connection()
        if connection is None:
            raise RuntimeError('Could not connect to claim pending action')
        with connection, connection.cursor() as cursor:
            cursor.execute(
                """UPDATE chatbot_pending_actions SET status = %s, decided_at = NOW()
                   WHERE id = %s AND user_id = %s AND status = 'pending' AND expires_at > NOW()""",
                (new_status, action_id, user_id),
            )
            claimed = cursor.rowcount == 1
            connection.commit()
            return claimed

    @staticmethod
    def set_result(action_id: int, result: dict) -> None:
        updated = execute_query(
            "UPDATE chatbot_pending_actions SET result = %s WHERE id = %s AND status = 'confirmed'",
            (json.dumps(convert_datetime_to_str(result)), action_id), fetch=False,
        )
        if updated is None:
            raise RuntimeError('Could not save confirmed action result')

    @staticmethod
    def expire(action_id: int) -> None:
        updated = execute_query(
            """UPDATE chatbot_pending_actions SET status = 'expired', decided_at = NOW()
               WHERE id = %s AND status = 'pending' AND expires_at <= NOW()""",
            (action_id,), fetch=False,
        )
        if updated is None:
            raise RuntimeError('Could not expire pending action')

    @staticmethod
    def cancel_for_session(session_id: int, user_id: int) -> None:
        updated = execute_query(
            """UPDATE chatbot_pending_actions SET status = 'cancelled', decided_at = NOW()
               WHERE session_id = %s AND user_id = %s AND status = 'pending' AND expires_at > NOW()""",
            (session_id, user_id), fetch=False,
        )
        if updated is None:
            raise RuntimeError('Could not cancel open actions for the session')
