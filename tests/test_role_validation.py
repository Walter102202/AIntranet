"""ChatbotMessage.create normalizes the role before it reaches the role ENUM column.

Ported from a manual script that re-implemented the normalization and printed
results; these tests exercise the real ChatbotMessage.create on MySQL.
"""
import pytest

from database import execute_query
from modules.chatbot.models import ChatbotMessage, ChatbotSession


@pytest.fixture
def session_id(client):
    from models import User

    user = User.get_by_username('employee')
    return ChatbotSession.get_or_create_session(user['id'])['id']


def _message_count(session_id):
    return execute_query(
        "SELECT COUNT(*) AS n FROM chatbot_messages WHERE session_id = %s", (session_id,), fetch=True
    )[0]['n']


@pytest.mark.parametrize('given, stored', [
    ('user', 'user'),
    ('assistant', 'assistant'),
    ('system', 'system'),
    ('tool', 'tool'),
    ('USER', 'user'),
    ('Assistant', 'assistant'),
    (' system ', 'system'),
    ('  TOOL  ', 'tool'),
    ('function', 'tool'),  # OpenAI's legacy name for a tool result
    ('FUNCTION', 'tool'),
    (None, 'assistant'),
])
def test_valid_roles_are_normalized(session_id, given, stored):
    message_id = ChatbotMessage.create(session_id=session_id, role=given, content='hello')

    row = execute_query("SELECT role FROM chatbot_messages WHERE id = %s", (message_id,), fetch=True)
    assert row[0]['role'] == stored


@pytest.mark.parametrize('given', [
    'admin', 'moderator', 'function_call', 'unknown', '', '   ', 'user123', 'system_admin',
])
def test_invalid_roles_are_rejected_and_nothing_is_written(session_id, given):
    before = _message_count(session_id)

    with pytest.raises(ValueError):
        ChatbotMessage.create(session_id=session_id, role=given, content='hello')

    assert _message_count(session_id) == before


def test_message_write_failure_does_not_log_private_content(session_id, monkeypatch, caplog):
    def fail(*args, **kwargs):
        raise RuntimeError('write failed')

    monkeypatch.setattr('modules.chatbot.models.execute_query', fail)
    caplog.set_level('INFO', logger='modules.chatbot.models')
    content = 'Private conversation text'
    with pytest.raises(RuntimeError, match='write failed'):
        ChatbotMessage.create(session_id, 'user', content)

    assert content not in caplog.text
    assert not [record for record in caplog.records if record.name == 'modules.chatbot.models'
                and record.levelname == 'INFO']
