"""A message with role 'tool' is stored with its metadata (the role ENUM includes 'tool').

Ported from a manual check script written for the 'tool' ENUM migration, now
folded into sql/chatbot_schema.sql.
"""
import json

from database import execute_query
from modules.chatbot.models import ChatbotMessage, ChatbotSession


def test_tool_message_is_stored(client):
    from models import User

    user = User.get_by_username('employee')
    session = ChatbotSession.get_or_create_session(user['id'])

    message_id = ChatbotMessage.create(
        session_id=session['id'],
        role='tool',
        content='{"success": true}',
        metadata={'tool_call_id': 'call_123', 'tool_name': 'get_my_vacations'},
    )

    assert message_id
    row = execute_query(
        "SELECT role, content, metadata FROM chatbot_messages WHERE id = %s", (message_id,), fetch=True
    )[0]
    assert row['role'] == 'tool'
    assert row['content'] == '{"success": true}'
    assert json.loads(row['metadata']) == {'tool_call_id': 'call_123', 'tool_name': 'get_my_vacations'}
