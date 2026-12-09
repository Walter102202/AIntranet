-- Power BI reports shown in the KPIs module and analyzed by the chatbot.
--
-- Loaded by scripts/bootstrap.py after schema.sql (references usuarios).
-- Idempotent: indexes are declared inline (MySQL has no CREATE INDEX IF NOT EXISTS).
--
-- Folded in: sql/migrations/add_powerbi_filters_column.sql (available_filters,
-- embed_type and idx_powerbi_embed_type).
CREATE TABLE IF NOT EXISTS powerbi_reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    titulo VARCHAR(255) NOT NULL,
    descripcion TEXT,
    embed_url TEXT NOT NULL,
    categoria ENUM('general', 'ventas', 'finanzas', 'operaciones', 'rrhh', 'marketing') DEFAULT 'general',
    creado_por INT,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    activo BOOLEAN DEFAULT TRUE,
    -- Example: {"Mes": {"table": "Calendario", "column": "NombreMes", "values": ["Enero", "Febrero"], "type": "string"}}
    available_filters JSON DEFAULT NULL
        COMMENT 'Metadatos de filtros disponibles en formato JSON. Ejemplo: {"Mes": {"table": "Calendario", "column": "NombreMes", "values": ["Enero", "Febrero", "Marzo"]}}',
    embed_type ENUM('public', 'embedded') DEFAULT 'public'
        COMMENT 'Tipo de URL de PowerBI: public (URL pública) o embedded (con token)',
    FOREIGN KEY (creado_por) REFERENCES usuarios(id) ON DELETE SET NULL,
    INDEX idx_powerbi_categoria (categoria),
    INDEX idx_powerbi_activo (activo),
    INDEX idx_powerbi_embed_type (embed_type)
);
