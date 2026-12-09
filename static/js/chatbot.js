/**
 * Chatbot con IA - Frontend
 * Maneja la interfaz y comunicación con el backend del chatbot
 */

class Chatbot {
    constructor() {
        this.isOpen = false;
        this.isLoading = false;
        this.sessionId = null;
        this.messageHistory = [];

        this.init();
    }

    init() {
        // Crear elementos del DOM
        this.createChatbotElements();

        // Event listeners
        document.getElementById('chatbot-button').addEventListener('click', () => this.toggle());
        document.getElementById('chatbot-close').addEventListener('click', () => this.close());
        document.getElementById('chatbot-send').addEventListener('click', () => this.sendMessage());
        document.getElementById('chatbot-input').addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });

        // Botones de gestión
        const newChatBtn = document.getElementById('chatbot-new');
        if (newChatBtn) {
            newChatBtn.addEventListener('click', () => this.newSession());
        }

        const summaryBtn = document.getElementById('chatbot-summary');
        if (summaryBtn) {
            summaryBtn.addEventListener('click', () => this.showSessionSummary());
        }

        const clearBtn = document.getElementById('chatbot-clear');
        if (clearBtn) {
            clearBtn.addEventListener('click', () => this.clearHistory());
        }

        // Cargar historial al abrir
        this.loadHistory();
    }

    createChatbotElements() {
        // Verificar si ya existe
        if (document.getElementById('chatbot-container')) {
            return;
        }

        const container = document.createElement('div');
        container.id = 'chatbot-container';
        container.innerHTML = `
            <!-- Botón flotante -->
            <button id="chatbot-button" title="${AIntranet.t('openAssistant')}">
                <i class="bi bi-chat-dots-fill"></i>
            </button>

            <!-- Widget del chatbot -->
            <div id="chatbot-widget">
                <!-- Header -->
                <div id="chatbot-header">
                    <h3>
                        <i class="bi bi-robot me-2"></i>
                        ${AIntranet.t('assistant')}
                    </h3>
                    <div class="chatbot-action-btns">
                        <button class="chatbot-action-btn" id="chatbot-summary" title="${AIntranet.t('sessionSummary')}">
                            <i class="bi bi-info-circle"></i>
                        </button>
                        <button class="chatbot-action-btn" id="chatbot-clear" title="${AIntranet.t('clearHistory')}">
                            <i class="bi bi-trash"></i>
                        </button>
                        <button class="chatbot-action-btn" id="chatbot-new" title="${AIntranet.t('newConversation')}">
                            <i class="bi bi-arrow-clockwise"></i>
                        </button>
                        <button class="chatbot-action-btn" id="chatbot-close" title="${AIntranet.t('close')}">
                            <i class="bi bi-x"></i>
                        </button>
                    </div>
                </div>

                <!-- Mensajes -->
                <div id="chatbot-messages">
                    <!-- Los mensajes se agregarán aquí dinámicamente -->
                </div>

                <!-- Input -->
                <div id="chatbot-input-area">
                    <textarea
                        id="chatbot-input"
                        placeholder="${AIntranet.t('writeMessage')}"
                        rows="1"
                    ></textarea>
                    <button id="chatbot-send" aria-label="${AIntranet.t('send')}">
                        <i class="bi bi-send-fill"></i>
                    </button>
                </div>
            </div>
        `;

        document.body.appendChild(container);
    }

    toggle() {
        if (this.isOpen) {
            this.close();
        } else {
            this.open();
        }
    }

    open() {
        this.isOpen = true;
        document.getElementById('chatbot-widget').classList.add('show');
        document.getElementById('chatbot-button').classList.add('active');

        // Si no hay mensajes, mostrar mensaje de bienvenida
        if (this.messageHistory.length === 0) {
            this.showWelcomeMessage();
        }

        // Focus en el input
        document.getElementById('chatbot-input').focus();
    }

    close() {
        this.isOpen = false;
        document.getElementById('chatbot-widget').classList.remove('show');
        document.getElementById('chatbot-button').classList.remove('active');
    }

    showWelcomeMessage() {
        const messagesContainer = document.getElementById('chatbot-messages');
        messagesContainer.innerHTML = `
            <div class="welcome-message">
                <i class="bi bi-robot"></i>
                <h4>${AIntranet.t('welcomeAssistant')}</h4>
                <p>${AIntranet.t('assistantHelp')}</p>
            </div>
            <div class="quick-suggestions">
                <button class="quick-suggestion" data-suggestion="documentsSuggestion">
                    <i class="bi bi-file-earmark-text me-2"></i>
                    ${AIntranet.t('documentsSuggestion')}
                </button>
                <button class="quick-suggestion" data-suggestion="vacationQuestion">
                    <i class="bi bi-calendar-check me-2"></i>
                    ${AIntranet.t('vacationSuggestion')}
                </button>
                <button class="quick-suggestion" data-suggestion="ticketQuestion">
                    <i class="bi bi-ticket-perforated me-2"></i>
                    ${AIntranet.t('ticketSuggestion')}
                </button>
            </div>
        `;
        messagesContainer.querySelectorAll('[data-suggestion]').forEach(button => {
            button.addEventListener('click', () => this.sendQuickMessage(AIntranet.t(button.dataset.suggestion)));
        });
    }

    sendQuickMessage(message) {
        document.getElementById('chatbot-input').value = message;
        this.sendMessage();
    }

    async sendMessage() {
        const input = document.getElementById('chatbot-input');
        const message = input.value.trim();

        if (!message || this.isLoading) {
            return;
        }

        // Limpiar input
        input.value = '';
        input.style.height = 'auto';

        // Agregar mensaje del usuario
        this.addMessage('user', message);

        // Mostrar indicador de carga
        this.showLoading();
        this.isLoading = true;

        try {
            // Enviar al backend
            const response = await window.AIntranet.postJSON('/chatbot/chat', { message });

            const data = await response.json();

            // Ocultar indicador de carga
            this.hideLoading();

            if (data.success) {
                // Agregar respuesta del asistente
                this.addMessage('bot', data.response, data.pending_actions);
                this.sessionId = data.session_id;
            } else {
                // Mostrar error
                this.addMessage('bot', AIntranet.t('chatError', {error: data.error}));
            }

        } catch (error) {
            this.hideLoading();
            this.addMessage('bot', AIntranet.t('chatUnavailable'));
            console.error('Error al enviar mensaje:', error);
        } finally {
            this.isLoading = false;
        }
    }

    addMessage(role, content, pendingActions = []) {
        const messagesContainer = document.getElementById('chatbot-messages');

        // Si es el primer mensaje, limpiar mensaje de bienvenida
        if (messagesContainer.querySelector('.welcome-message')) {
            messagesContainer.innerHTML = '';
        }

        const messageDiv = document.createElement('div');
        messageDiv.className = `chatbot-message ${role}`;

        const avatarIcon = role === 'user' ? 'bi-person-fill' : 'bi-robot';
        const avatarClass = role === 'user' ? 'user-avatar' : 'bot';

        // Construir avatar de forma segura
        const avatarDiv = document.createElement('div');
        avatarDiv.className = `message-avatar ${avatarClass}`;
        const avatarI = document.createElement('i');
        avatarI.className = avatarIcon;
        avatarDiv.appendChild(avatarI);

        // Construir contenido del mensaje de forma segura (previene XSS)
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        this.renderSafeMessage(contentDiv, content);
        pendingActions.forEach(action => this.addPendingAction(contentDiv, action));

        messageDiv.appendChild(avatarDiv);
        messageDiv.appendChild(contentDiv);
        messagesContainer.appendChild(messageDiv);

        // Scroll al final
        messagesContainer.scrollTop = messagesContainer.scrollHeight;

        // Guardar en historial
        this.messageHistory.push({ role, content });
    }

    addPendingAction(container, action) {
        const card = document.createElement('div');
        card.className = 'chatbot-pending-action';

        const summary = document.createElement('div');
        summary.textContent = action.summary;

        const details = document.createElement('dl');
        details.className = 'chatbot-pending-details';
        for (const [label, value] of action.details || []) {
            const term = document.createElement('dt');
            term.textContent = label;
            const description = document.createElement('dd');
            description.textContent = typeof value === 'string' ? value : JSON.stringify(value);
            details.append(term, description);
        }

        const controls = document.createElement('div');
        controls.className = 'chatbot-pending-controls';
        const confirmButton = document.createElement('button');
        confirmButton.type = 'button';
        confirmButton.textContent = AIntranet.t('confirmAction');
        const cancelButton = document.createElement('button');
        cancelButton.type = 'button';
        cancelButton.textContent = AIntranet.t('cancelAction');
        controls.append(confirmButton, cancelButton);

        const status = document.createElement('div');
        status.setAttribute('role', 'status');
        card.append(summary, details, controls, status);
        container.appendChild(card);

        const finish = text => {
            status.textContent = text;
            card.replaceWith(status);
        };
        const decide = async decision => {
            if (confirmButton.disabled) return;
            confirmButton.disabled = cancelButton.disabled = true;
            status.textContent = '';
            try {
                const response = await window.AIntranet.postJSON(`/chatbot/actions/${action.id}/${decision}`, {});
                if (response.status === 409 || response.status === 410) {
                    finish(AIntranet.t(response.status === 409 ? 'actionHandled' : 'actionExpired'));
                    return;
                }
                const data = await response.json();
                if (response.ok && data.success) {
                    finish(data.message);
                    return;
                }
                if (response.status === 404) {
                    finish(data.error);
                    return;
                }
                status.textContent = data.error || AIntranet.t('chatUnavailable');
            } catch {
                status.textContent = AIntranet.t('chatUnavailable');
            }
            confirmButton.disabled = cancelButton.disabled = false;
        };
        confirmButton.addEventListener('click', () => decide('confirm'));
        cancelButton.addEventListener('click', () => decide('cancel'));
    }

    renderSafeMessage(container, content) {
        /**
         * Renderiza contenido de mensaje de forma segura, sin usar innerHTML.
         * Convierte saltos de línea y URLs sin inyectar HTML directamente.
         */
        const urlRegex = /(https?:\/\/[^\s]+)/g;
        const lines = content.split('\n');

        lines.forEach((line, lineIndex) => {
            if (lineIndex > 0) {
                container.appendChild(document.createElement('br'));
            }

            // Separar la línea en segmentos de texto y URLs
            let lastIndex = 0;
            let match;
            const regex = new RegExp(urlRegex.source, 'g');

            while ((match = regex.exec(line)) !== null) {
                // Texto antes de la URL
                if (match.index > lastIndex) {
                    container.appendChild(
                        document.createTextNode(line.substring(lastIndex, match.index))
                    );
                }

                // Crear enlace seguro
                const link = document.createElement('a');
                link.href = match[1];
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                link.textContent = match[1];
                container.appendChild(link);

                lastIndex = regex.lastIndex;
            }

            // Texto restante después de la última URL
            if (lastIndex < line.length) {
                container.appendChild(
                    document.createTextNode(line.substring(lastIndex))
                );
            }
        });
    }

    showLoading() {
        const messagesContainer = document.getElementById('chatbot-messages');
        const loadingDiv = document.createElement('div');
        loadingDiv.className = 'chatbot-message bot loading';
        loadingDiv.id = 'loading-indicator';
        loadingDiv.innerHTML = `
            <div class="message-avatar bot">
                <i class="bi bi-robot"></i>
            </div>
            <div class="message-content">
                <div class="loading-dot"></div>
                <div class="loading-dot"></div>
                <div class="loading-dot"></div>
            </div>
        `;

        messagesContainer.appendChild(loadingDiv);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;

        // Deshabilitar input y botón
        document.getElementById('chatbot-input').disabled = true;
        document.getElementById('chatbot-send').disabled = true;
    }

    hideLoading() {
        const loadingIndicator = document.getElementById('loading-indicator');
        if (loadingIndicator) {
            loadingIndicator.remove();
        }

        // Habilitar input y botón
        document.getElementById('chatbot-input').disabled = false;
        document.getElementById('chatbot-send').disabled = false;
        document.getElementById('chatbot-input').focus();
    }

    async loadHistory() {
        try {
            const response = await fetch('/chatbot/history');
            const data = await response.json();

            if (!data.success) return;
            const pendingActions = data.pending_actions || [];
            const messages = data.messages.filter(msg => msg.role === 'user' || msg.content);
            if (!messages.length && !pendingActions.length) return;

            this.sessionId = data.session_id;
            this.messageHistory = [];
            document.getElementById('chatbot-messages').innerHTML = '';

            const lastAssistant = messages.findLastIndex(msg => msg.role === 'assistant');
            messages.forEach((msg, index) => {
                const role = msg.role === 'assistant' ? 'bot' : msg.role;
                this.addMessage(role, msg.content, index === lastAssistant ? pendingActions : []);
            });
            if (lastAssistant === -1 && pendingActions.length) {
                this.addMessage('bot', '', pendingActions);
            }
        } catch (error) {
            console.error('Error al cargar historial:', error);
        }
    }

    async newSession() {
        if (!confirm(AIntranet.t('newConversationConfirm'))) {
            return;
        }

        try {
            const response = await window.AIntranet.postJSON('/chatbot/new-session', {});

            const data = await response.json();

            if (data.success) {
                // Limpiar historial y UI
                this.messageHistory = [];
                this.sessionId = data.session_id;
                document.getElementById('chatbot-messages').innerHTML = '';
                this.showWelcomeMessage();
            }
        } catch (error) {
            console.error('Error al crear nueva sesión:', error);
            alert(AIntranet.t('newConversationError'));
        }
    }

    async showSessionSummary() {
        /**
         * Muestra un resumen de la sesión actual con estadísticas
         */
        try {
            const response = await fetch('/chatbot/session-summary');
            const data = await response.json();

            if (data.success && data.summary.active) {
                const summary = data.summary;

                // Formatear fechas
                const started = summary.started ? new Date(summary.started).toLocaleString('es-ES') : AIntranet.t('unknown');
                const lastMsg = summary.last_message ? new Date(summary.last_message).toLocaleString('es-ES') : AIntranet.t('unknown');

                // Construir mensaje con resumen
                let summaryText = `📊 **${AIntranet.t('sessionTitle')}**\n\n`;
                summaryText += `**ID:** ${summary.session_id}\n`;
                summaryText += `**${AIntranet.t('sessionStarted')}** ${started}\n`;
                summaryText += `**${AIntranet.t('lastMessage')}** ${lastMsg}\n\n`;
                summaryText += `**${AIntranet.t('statistics')}**\n`;
                summaryText += `• ${AIntranet.t('totalMessages')} ${summary.total_messages}\n`;
                summaryText += `• ${AIntranet.t('userMessages')} ${summary.user_messages}\n`;
                summaryText += `• ${AIntranet.t('assistantMessages')} ${summary.assistant_messages}\n`;
                summaryText += `• ${AIntranet.t('estimatedTokens')} ~${summary.estimated_tokens}\n\n`;

                if (summary.actions_executed && summary.actions_executed.length > 0) {
                    summaryText += `**${AIntranet.t('executedActions')}**\n`;
                    summary.actions_executed.forEach(action => {
                        summaryText += `• ${action.type}: ${AIntranet.t('actionCount', {count: action.count, successful: action.successful})}\n`;
                    });
                } else {
                    summaryText += `**${AIntranet.t('executedActions')}** ${AIntranet.t('none')}\n`;
                }

                this.addMessage('bot', summaryText);
            } else {
                this.addMessage('bot', AIntranet.t('noSessionSummary'));
            }
        } catch (error) {
            console.error('Error al obtener resumen de sesión:', error);
            this.addMessage('bot', AIntranet.t('sessionSummaryError'));
        }
    }

    async clearHistory() {
        /**
         * Limpia el historial de la sesión actual
         */
        if (!confirm(AIntranet.t('clearHistoryConfirm'))) {
            return;
        }

        try {
            const response = await window.AIntranet.postJSON('/chatbot/clear-history', {});

            const data = await response.json();

            if (data.success) {
                // Limpiar mensajes del DOM
                document.getElementById('chatbot-messages').innerHTML = '';
                this.messageHistory = [];

                // Mostrar mensaje de bienvenida
                this.showWelcomeMessage();

                this.addMessage('bot', AIntranet.t('historyCleared'));
            } else {
                this.addMessage('bot', AIntranet.t('clearHistoryDetail', {error: data.error}));
            }
        } catch (error) {
            console.error('Error al limpiar historial:', error);
            this.addMessage('bot', AIntranet.t('clearHistoryError'));
        }
    }
}

// Inicializar chatbot cuando el DOM esté listo
let chatbot;
document.addEventListener('DOMContentLoaded', function() {
    chatbot = new Chatbot();
});
