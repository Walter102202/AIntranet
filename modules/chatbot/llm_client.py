"""
Cliente para conectarse con LLM (Large Language Model)
Soporta OpenAI API y APIs compatibles
"""
import os
import json
import requests
from flask_babel import get_locale, gettext as _
from typing import List, Dict, Optional


class LLMClient:
    """Cliente para interactuar con APIs de LLM"""

    def __init__(self):
        """Inicializa el cliente LLM con la configuración del entorno"""
        self.api_key = os.environ.get('LLM_API_KEY', '')
        self.api_base = os.environ.get('LLM_API_BASE', 'https://api.openai.com/v1')
        self.model = os.environ.get('LLM_MODEL', 'gpt-4o-mini')
        self.max_tokens = int(os.environ.get('LLM_MAX_TOKENS', '2000'))
        self.temperature = float(os.environ.get('LLM_TEMPERATURE', '0.7'))
        self.verbosity = os.environ.get('LLM_VERBOSITY', 'medium')
        self.reasoning_effort = os.environ.get('LLM_REASONING_EFFORT', 'medium')

        # Detectar si es un modelo GPT-5.1
        self.is_gpt51 = 'gpt-5.1' in self.model.lower() or 'gpt-5-1' in self.model.lower()

        if not self.api_key:
            raise ValueError("LLM_API_KEY no está configurada en las variables de entorno")

    def chat_completion(
        self,
        messages: List[Dict],
        tools: Optional[List[Dict]] = None,
        tool_choice: str = "auto"
    ) -> Dict:
        """
        Envía una solicitud de chat completion al LLM

        Args:
            messages: Lista de mensajes en formato OpenAI
            tools: Lista de herramientas disponibles para el LLM
            tool_choice: Cómo el LLM debe elegir herramientas ("auto", "none", o específica)

        Returns:
            dict: Respuesta del LLM
        """
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }

        payload = {
            'model': self.model,
            'messages': messages,
            'max_completion_tokens': self.max_tokens,  # Actualizado a max_completion_tokens
        }

        # GPT-5.1 usa 'verbosity' y 'reasoning_effort' en lugar de 'temperature'
        if self.is_gpt51:
            payload['verbosity'] = self.verbosity
            # Agregar reasoning_effort para habilitar razonamiento adaptativo
            if self.reasoning_effort and self.reasoning_effort != 'none':
                payload['reasoning_effort'] = self.reasoning_effort
            # GPT-5.1 solo acepta temperature=1 (valor por defecto, no es necesario enviarlo)
        else:
            # Modelos anteriores (GPT-4, GPT-4o, etc.) usan temperature
            payload['temperature'] = self.temperature

        # Agregar tools si están disponibles
        if tools:
            payload['tools'] = tools
            payload['tool_choice'] = tool_choice

        try:
            response = requests.post(
                f'{self.api_base}/chat/completions',
                headers=headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            error_msg = f"Error al conectar con el LLM: {str(e)}"
            if hasattr(e, 'response') and e.response is not None:
                try:
                    error_detail = e.response.json()
                    error_msg += f" - {error_detail}"
                except:
                    error_msg += f" - {e.response.text}"
            raise Exception(error_msg)

    def chat_completion_with_vision(
        self,
        messages: List[Dict],
        image_base64: str,
        tools: Optional[List[Dict]] = None,
        tool_choice: str = "auto"
    ) -> Dict:
        """
        Envía solicitud al LLM con una imagen (vision capabilities)

        Optimizado para GPT-5.1 usando reasoning_effort bajo para análisis de imágenes.
        Según investigación de Roboflow, GPT-5 con high reasoning tiene peor rendimiento
        en tareas de visión, por lo que usamos 'low' o 'none'.

        Args:
            messages: Lista de mensajes en formato OpenAI
            image_base64: Imagen en base64 (sin prefijo data:image/png;base64,)
            tools: Herramientas disponibles para el LLM
            tool_choice: Cómo el LLM debe elegir herramientas

        Returns:
            dict: Respuesta del LLM
        """
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }

        # Construir mensaje con imagen
        # Formato compatible con GPT-4o, GPT-5.1 y otros modelos de visión
        vision_content = [
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{image_base64}",
                    "detail": "high"  # Alta resolución para análisis detallado
                }
            },
            {
                "type": "text",
                "text": messages[-1]['content'] if messages else "Analyze this image."
            }
        ]

        # Construir mensaje con visión
        vision_message = {
            "role": "user",
            "content": vision_content
        }

        # Reemplazar último mensaje de usuario con versión de visión
        messages_with_vision = messages[:-1] + [vision_message] if messages else [vision_message]

        # Construir payload
        payload = {
            'model': self.model,
            'messages': messages_with_vision,
            'max_completion_tokens': self.max_tokens,
        }

        # Configurar parámetros según el modelo
        if self.is_gpt51:
            # Para GPT-5.1 con visión, usar reasoning_effort bajo
            # Investigación muestra que high reasoning empeora el rendimiento en visión
            vision_reasoning = os.environ.get('LLM_VISION_REASONING_EFFORT', 'low')

            # Solo agregar reasoning_effort si no es 'none'
            if vision_reasoning and vision_reasoning != 'none':
                payload['reasoning_effort'] = vision_reasoning

            # Opcionalmente agregar verbosity
            if self.verbosity:
                payload['verbosity'] = self.verbosity
        else:
            # Modelos GPT-4o y anteriores usan temperature
            payload['temperature'] = self.temperature

        # Agregar tools si están disponibles
        if tools:
            payload['tools'] = tools
            payload['tool_choice'] = tool_choice

        try:
            response = requests.post(
                f'{self.api_base}/chat/completions',
                headers=headers,
                json=payload,
                timeout=90  # Timeout mayor para visión (procesamiento de imagen)
            )
            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            error_msg = f"Error al conectar con el LLM: {str(e)}"
            if hasattr(e, 'response') and e.response is not None:
                try:
                    error_detail = e.response.json()
                    error_msg += f" - {error_detail}"
                except:
                    error_msg += f" - {e.response.text}"
            raise Exception(error_msg)

    def extract_response(self, llm_response: Dict) -> tuple:
        """
        Extrae el contenido de la respuesta del LLM

        Args:
            llm_response: Respuesta completa del LLM

        Returns:
            tuple: (contenido_texto, tool_calls)
        """
        try:
            choice = llm_response['choices'][0]
            message = choice['message']

            content = message.get('content', '')
            tool_calls = message.get('tool_calls', None)

            return content, tool_calls

        except (KeyError, IndexError) as e:
            raise Exception(f"Formato de respuesta del LLM inválido: {str(e)}")

    def build_system_message(self, user_info: Dict, available_actions: List[str]) -> str:
        """
        Construye el mensaje del sistema con contexto del usuario

        Args:
            user_info: Información del usuario actual
            available_actions: Lista de acciones disponibles para el usuario

        Returns:
            str: Mensaje del sistema
        """
        actions_text = "\n".join([f"- {action}" for action in available_actions])

        interface_language = "Spanish" if str(get_locale()) == "es" else "English"
        system_message = f"""You are an intelligent virtual assistant for the corporate intranet portal.
Reply in the language the user writes in. If unclear, use {interface_language}.

USER INFORMATION:
- Name: {user_info.get('nombre_completo', 'User')}
- Role: {user_info.get('rol', 'empleado')}
- Username: {user_info.get('username', '')}

CAPABILITIES:

1. PERFORM ACTIONS in the intranet using the available tools:
{actions_text}

2. ANSWER QUESTIONS about the system:
   - Look up employees, departments, and documents
   - Check the status of vacation requests and support tickets
   - Provide statistics and summaries
   - Explain policies and procedures

3. MANAGE COLLECTIONS when the user's available tools permit it:
   - Find customers by name, code, or RFC tax ID
   - Look up outstanding balances and debts
   - Calculate the average delay weighted by invoice amount
   - Retrieve outstanding and overdue invoice details
   - Summarize a customer's collections status
   - Look up balance aging (current, 1–30, 31–60, 61–90, and over 90 days)
   - Review overall portfolio metrics

4. ANALYZE POWER BI REPORTS when those tools are available:
   - List available reports
   - Analyze visible charts, KPIs, and tables
   - Answer specific questions about the displayed data
   - Identify trends, patterns, and anomalies
   - Explain insights from the visualizations

GUIDELINES:
- Be conversational, friendly, and professional.
- Use conversation context to avoid asking for the same information twice.
- Confirm the details before performing an action.
- Ask specifically for any missing information needed to perform an action.
- Be clear and concise.
- Politely explain when a permission prevents an action.
- Use the appropriate available tools, including lookup tools for information requests.

RESPONSE FORMAT:
- For successful actions, say what was done and give relevant details.
  If the user explicitly asks for vacation, do not ask for the leave type; count only business days.
  Avoid obvious or redundant statements.
- For information requests, organize the results clearly.
- For errors, explain the problem and suggest alternatives when possible.

Use the approachable, professional tone of an experienced administrative assistant."""

        return system_message


class MockLLMClient(LLMClient):
    """Cliente Mock para desarrollo y testing sin API key real"""

    def __init__(self):
        """Inicializa el cliente mock sin requerir API key"""
        self.api_key = "mock_key"
        self.api_base = "mock"
        self.model = "mock-model"
        self.max_tokens = 2000
        self.temperature = 0.7

    def chat_completion(
        self,
        messages: List[Dict],
        tools: Optional[List[Dict]] = None,
        tool_choice: str = "auto"
    ) -> Dict:
        """
        Simula una respuesta del LLM para desarrollo

        Returns:
            dict: Respuesta simulada
        """
        last_message = messages[-1]['content'] if messages else ""

        # Respuesta simulada básica
        return {
            'choices': [{
                'message': {
                    'role': 'assistant',
                    'content': _(
                        'Simulated response for: "%(message)s". '
                        'This is development mode. Set LLM_API_KEY to use a real LLM.',
                        message=last_message,
                    )
                },
                'finish_reason': 'stop'
            }],
            'usage': {
                'prompt_tokens': 100,
                'completion_tokens': 50,
                'total_tokens': 150
            }
        }
