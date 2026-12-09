"""Test doubles. No test ever calls a real model (plan decision D7)."""
from __future__ import annotations

import copy
import json
from collections import deque

from modules.chatbot.llm_client import MockLLMClient

NO_MORE_RESPONSES = '(scripted: no more responses)'


class ScriptedLLMClient(MockLLMClient):
    """An LLM client that answers from a queue the test fills in advance.

    Same contract as ``LLMClient``: ``chat_completion(messages, tools=None,
    tool_choice="auto") -> dict`` returns an OpenAI-style response and
    ``extract_response(resp) -> (content, tool_calls)`` reads it (inherited).
    ``build_system_message`` is the real one, inherited too.

    Each queued item is the answer to one ``chat_completion`` call, in order.
    When the queue is empty the answer is the text ``NO_MORE_RESPONSES``.
    """

    def __init__(self) -> None:
        super().__init__()
        self._queue: deque[dict] = deque()
        self._call_ids = 0
        # The ``messages`` of every call, copied at call time.
        self.calls: list[list[dict]] = []
        # The tool names offered on every call, in order.
        self.offered_tools: list[list[str]] = []

    def queue_text(self, text: str) -> None:
        """Answer the next call with a plain text message."""
        self._queue.append({'role': 'assistant', 'content': text})

    def queue_tool_call(self, name: str, args: dict) -> None:
        """Answer the next call by calling one tool."""
        self.queue_tool_calls([(name, args)])

    def queue_tool_calls(self, calls: list[tuple[str, dict]]) -> None:
        """Answer the next call by calling several tools at once."""
        tool_calls = []
        for name, args in calls:
            self._call_ids += 1
            tool_calls.append({
                'id': f'call_{self._call_ids}',
                'type': 'function',
                'function': {'name': name, 'arguments': json.dumps(args)},
            })
        self._queue.append({'role': 'assistant', 'content': None, 'tool_calls': tool_calls})

    @property
    def pending(self) -> int:
        """Responses still queued."""
        return len(self._queue)

    def chat_completion(self, messages, tools=None, tool_choice='auto') -> dict:
        self.calls.append(copy.deepcopy(messages))
        self.offered_tools.append([tool['function']['name'] for tool in tools or []])
        if self._queue:
            message = copy.deepcopy(self._queue.popleft())
        else:
            message = {'role': 'assistant', 'content': NO_MORE_RESPONSES}
        return {
            'choices': [{
                'message': message,
                'finish_reason': 'tool_calls' if message.get('tool_calls') else 'stop',
            }],
            'usage': {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0},
        }

    def chat_completion_with_vision(self, *args, **kwargs):
        raise AssertionError('ScriptedLLMClient does not script vision calls')
