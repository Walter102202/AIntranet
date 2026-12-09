-- Core intranet tables: users, departments, employee directory, vacations,
-- documents, announcements, support tickets and the audit log.
--
-- Loaded by scripts/bootstrap.py into the database named by DB_NAME.
-- Structure only: demo rows come from scripts/seed_demo.py.
-- Idempotent: safe to run on a database that already has these tables.
--
-- Folded in (a fresh install needs no migration):
--   sql/migrations/migration_oauth.sql       (usuarios: oauth_provider, oauth_id)
--   sql/migrations/add_audit_log_table.sql   (audit_log)

-- Users
CREATE TABLE IF NOT EXISTS usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    -- NULL for users who only sign in with OAuth
    password_hash VARCHAR(255) NULL,
    -- OAuth provider (microsoft, google), NULL for username/password login
    oauth_provider ENUM('microsoft', 'google') NULL DEFAULT NULL,
    -- User id at the OAuth provider
    oauth_id VARCHAR(255) NULL DEFAULT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    nombre_completo VARCHAR(100) NOT NULL,
    rol ENUM('admin', 'empleado', 'rrhh', 'soporte') DEFAULT 'empleado',
    activo BOOLEAN DEFAULT TRUE,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ultimo_acceso TIMESTAMP NULL,
    INDEX idx_username (username),
    INDEX idx_email (email),
    INDEX idx_oauth (oauth_provider, oauth_id),
    CONSTRAINT unique_oauth_user UNIQUE (oauth_provider, oauth_id)
);

-- Departments
CREATE TABLE IF NOT EXISTS departamentos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    descripcion TEXT,
    activo BOOLEAN DEFAULT TRUE,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Employee directory
CREATE TABLE IF NOT EXISTS empleados (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT,
    nombre VARCHAR(100) NOT NULL,
    apellido VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL,
    telefono VARCHAR(20),
    extension VARCHAR(10),
    departamento_id INT,
    cargo VARCHAR(100),
    fecha_ingreso DATE,
    foto_url VARCHAR(255),
    activo BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL,
    FOREIGN KEY (departamento_id) REFERENCES departamentos(id) ON DELETE SET NULL,
    INDEX idx_departamento (departamento_id),
    INDEX idx_nombre (nombre, apellido)
);

-- Vacation and leave requests
CREATE TABLE IF NOT EXISTS vacaciones (
    id INT AUTO_INCREMENT PRIMARY KEY,
    empleado_id INT NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    dias_solicitados INT NOT NULL,
    tipo ENUM('vacaciones', 'permiso', 'licencia_medica', 'otro') DEFAULT 'vacaciones',
    motivo TEXT,
    estado ENUM('pendiente', 'aprobada', 'rechazada', 'cancelada') DEFAULT 'pendiente',
    aprobador_id INT,
    fecha_solicitud TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_respuesta TIMESTAMP NULL,
    comentarios_aprobador TEXT,
    FOREIGN KEY (empleado_id) REFERENCES empleados(id) ON DELETE CASCADE,
    FOREIGN KEY (aprobador_id) REFERENCES usuarios(id) ON DELETE SET NULL,
    INDEX idx_empleado (empleado_id),
    INDEX idx_estado (estado),
    INDEX idx_fechas (fecha_inicio, fecha_fin)
);

-- Company documents
CREATE TABLE IF NOT EXISTS documentos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    titulo VARCHAR(200) NOT NULL,
    descripcion TEXT,
    categoria ENUM('politicas', 'procedimientos', 'manuales', 'formularios', 'otros') DEFAULT 'otros',
    nombre_archivo VARCHAR(255) NOT NULL,
    ruta_archivo VARCHAR(500) NOT NULL,
    tamanio INT,
    tipo_archivo VARCHAR(50),
    subido_por INT NOT NULL,
    fecha_subida TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TIMESTAMP NULL,
    descargas INT DEFAULT 0,
    activo BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (subido_por) REFERENCES usuarios(id) ON DELETE CASCADE,
    INDEX idx_categoria (categoria),
    INDEX idx_fecha (fecha_subida)
);

-- Announcements and news
CREATE TABLE IF NOT EXISTS anuncios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    titulo VARCHAR(200) NOT NULL,
    contenido TEXT NOT NULL,
    tipo ENUM('general', 'urgente', 'evento', 'comunicado') DEFAULT 'general',
    prioridad ENUM('baja', 'media', 'alta') DEFAULT 'media',
    autor_id INT NOT NULL,
    fecha_publicacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_expiracion DATE NULL,
    imagen_url VARCHAR(255),
    vistas INT DEFAULT 0,
    activo BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (autor_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    INDEX idx_tipo (tipo),
    INDEX idx_fecha (fecha_publicacion),
    INDEX idx_activo (activo)
);

-- Support tickets
CREATE TABLE IF NOT EXISTS tickets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    titulo VARCHAR(200) NOT NULL,
    descripcion TEXT NOT NULL,
    categoria ENUM('ti', 'rrhh', 'mantenimiento', 'administrativo', 'otro') DEFAULT 'otro',
    prioridad ENUM('baja', 'media', 'alta', 'urgente') DEFAULT 'media',
    estado ENUM('abierto', 'en_proceso', 'resuelto', 'cerrado') DEFAULT 'abierto',
    solicitante_id INT NOT NULL,
    asignado_a INT,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TIMESTAMP NULL,
    fecha_resolucion TIMESTAMP NULL,
    solucion TEXT,
    FOREIGN KEY (solicitante_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    FOREIGN KEY (asignado_a) REFERENCES usuarios(id) ON DELETE SET NULL,
    INDEX idx_estado (estado),
    INDEX idx_prioridad (prioridad),
    INDEX idx_categoria (categoria),
    INDEX idx_solicitante (solicitante_id)
);

-- Ticket comments
CREATE TABLE IF NOT EXISTS ticket_comentarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id INT NOT NULL,
    usuario_id INT NOT NULL,
    comentario TEXT NOT NULL,
    fecha_comentario TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ticket_id) REFERENCES tickets(id) ON DELETE CASCADE,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    INDEX idx_ticket (ticket_id)
);

-- Audit log of important user and system actions (written by audit.py)
CREATE TABLE IF NOT EXISTS audit_log (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NULL,
    usuario_nombre VARCHAR(255) NULL,
    accion VARCHAR(100) NOT NULL COMMENT 'Tipo de acción: login, create_user, approve_vacation, etc.',
    recurso VARCHAR(100) NULL COMMENT 'Tipo de recurso afectado: usuario, vacacion, ticket, etc.',
    recurso_id INT NULL COMMENT 'ID del recurso afectado',
    detalles JSON NULL COMMENT 'Detalles adicionales de la acción',
    ip_address VARCHAR(45) NULL,
    user_agent VARCHAR(500) NULL,
    resultado ENUM('exito', 'error', 'denegado') DEFAULT 'exito',
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_usuario (usuario_id),
    INDEX idx_accion (accion),
    INDEX idx_recurso (recurso, recurso_id),
    INDEX idx_fecha (fecha_creacion)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
