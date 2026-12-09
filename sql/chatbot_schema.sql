-- AI chatbot tables: sessions, messages, and pending and executed actions.
--
-- Loaded by scripts/bootstrap.py after schema.sql (references usuarios).
-- Idempotent: safe to run on a database that already has these tables.
--
-- Folded in: sql/migrations/fix_role_enum_add_tool.sql (chatbot_messages.role
-- already includes 'tool').

-- Tabla de sesiones de chatbot
-- Almacena las sesiones de conversación de cada usuario
CREATE TABLE IF NOT EXISTS chatbot_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    session_key VARCHAR(100) UNIQUE NOT NULL,
    fecha_inicio TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_ultimo_mensaje TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    activa BOOLEAN DEFAULT TRUE,
    metadata JSON,  -- Para almacenar contexto adicional de la sesión
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    INDEX idx_usuario (usuario_id),
    INDEX idx_session_key (session_key),
    INDEX idx_activa (activa),
    INDEX idx_fecha_ultimo (fecha_ultimo_mensaje)
);

-- Tabla de mensajes del chatbot
-- Almacena el historial completo de conversaciones
CREATE TABLE IF NOT EXISTS chatbot_messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    role ENUM('user', 'assistant', 'system', 'tool') NOT NULL,
    content TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    tool_calls JSON,  -- Almacena las llamadas a herramientas/acciones ejecutadas
    metadata JSON,  -- Información adicional del mensaje
    FOREIGN KEY (session_id) REFERENCES chatbot_sessions(id) ON DELETE CASCADE,
    INDEX idx_session (session_id),
    INDEX idx_timestamp (timestamp),
    INDEX idx_role (role)
);

-- Tabla de acciones ejecutadas por el chatbot
-- Registra todas las acciones que el chatbot ha ejecutado
CREATE TABLE IF NOT EXISTS chatbot_actions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    message_id INT NOT NULL,
    action_type VARCHAR(100) NOT NULL,  -- Ej: 'create_vacation', 'upload_document', etc.
    action_params JSON,  -- Parámetros de la acción
    action_result JSON,  -- Resultado de la acción
    success BOOLEAN DEFAULT FALSE,
    error_message TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES chatbot_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (message_id) REFERENCES chatbot_messages(id) ON DELETE CASCADE,
    INDEX idx_session (session_id),
    INDEX idx_action_type (action_type),
    INDEX idx_timestamp (timestamp)
);

-- Write proposals that must be claimed by their owner before dispatch.
CREATE TABLE IF NOT EXISTS chatbot_pending_actions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    user_id INT NOT NULL,
    tool_name VARCHAR(64) NOT NULL,
    tool_args JSON NOT NULL,
    summary VARCHAR(500) NOT NULL,
    status ENUM('pending', 'confirmed', 'cancelled', 'expired') NOT NULL DEFAULT 'pending',
    result JSON NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME NOT NULL,
    decided_at DATETIME NULL,
    FOREIGN KEY (session_id) REFERENCES chatbot_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    INDEX idx_pending_owner_status (user_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
