"""Chat history keeps insertion order when messages share a timestamp.

One chat request stores the user message, the assistant tool call, the tool
result and the answer within the same second. The model needs them in that
order (a tool message must follow its tool call), and so does the chat window.
"""


def test_messages_with_the_same_timestamp_keep_their_order(client, login_as):
    from database import execute_query
    from modules.chatbot.models import ChatbotMessage, ChatbotSession

    user = login_as(client, 'employee')
    session_id = ChatbotSession.create(user['id'])['id']
    roles = ['user', 'assistant', 'tool', 'assistant', 'user', 'assistant']
    for i, role in enumerate(roles):
        ChatbotMessage.create(session_id, role, f'message {i}')
    execute_query(
        "UPDATE chatbot_messages SET timestamp = '2026-12-09 10:00:00' WHERE session_id = %s",
        (session_id,), fetch=False,
    )

    history = ChatbotMessage.get_conversation_history(session_id)

    assert [m['content'] for m in history] == [f'message {i}' for i in range(len(roles))]


def test_history_endpoint_shows_messages_in_order(client, login_as):
    from database import execute_query
    from modules.chatbot.models import ChatbotMessage, ChatbotSession

    user = login_as(client, 'employee')
    session_id = ChatbotSession.get_or_create_session(user["id"])['id']
    for i, role in enumerate(['user', 'assistant', 'user', 'assistant']):
        ChatbotMessage.create(session_id, role, f'message {i}')
    execute_query(
        "UPDATE chatbot_messages SET timestamp = '2026-12-09 10:00:00' WHERE session_id = %s",
        (session_id,), fetch=False,
    )

    messages = client.get('/chatbot/history').json['messages']

    assert [m['content'] for m in messages] == [f'message {i}' for i in range(4)]
