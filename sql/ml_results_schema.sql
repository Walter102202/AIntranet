-- Machine-learning results for the collections module (KDD methodology):
-- models, runs, KDD stages, per-client results, metrics, comparisons,
-- features, and three reporting views.
--
-- Loaded by scripts/bootstrap.py after cobranzas_schema.sql (references clientes).
-- Idempotent: tables use IF NOT EXISTS, their indexes are declared inline
-- (MySQL has no CREATE INDEX IF NOT EXISTS), views use CREATE OR REPLACE.

-- Tabla de modelos ML registrados en el sistema
CREATE TABLE IF NOT EXISTS ml_modelos (
    id INT PRIMARY KEY AUTO_INCREMENT,
    nombre VARCHAR(100) NOT NULL UNIQUE,
    descripcion TEXT,
    tipo_modelo VARCHAR(50) NOT NULL, -- 'clasificacion', 'regresion', 'clustering', 'prediccion'
    algoritmo VARCHAR(100) NOT NULL, -- 'random_forest', 'xgboost', 'neural_network', etc.
    version VARCHAR(20) NOT NULL,
    objetivo TEXT NOT NULL, -- Descripción del objetivo del modelo
    variables_entrada TEXT, -- JSON con lista de variables utilizadas
    activo TINYINT(1) DEFAULT 1,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Tabla de ejecuciones de modelos ML
CREATE TABLE IF NOT EXISTS ml_ejecuciones (
    id INT PRIMARY KEY AUTO_INCREMENT,
    modelo_id INT NOT NULL,
    fecha_ejecucion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_datos_desde DATE,
    fecha_datos_hasta DATE,
    num_registros_procesados INT,
    duracion_segundos DOUBLE,
    estado VARCHAR(20) DEFAULT 'completado', -- 'completado', 'error', 'en_proceso'
    parametros TEXT, -- JSON con parámetros del modelo
    notas TEXT,
    usuario_ejecutor VARCHAR(100),
    FOREIGN KEY (modelo_id) REFERENCES ml_modelos(id),
    INDEX idx_ml_ejecuciones_modelo (modelo_id),
    INDEX idx_ml_ejecuciones_fecha (fecha_ejecucion)
);

-- Proceso KDD tracking por ejecución
CREATE TABLE IF NOT EXISTS ml_kdd_proceso (
    id INT PRIMARY KEY AUTO_INCREMENT,
    ejecucion_id INT NOT NULL,
    etapa VARCHAR(50) NOT NULL, -- 'selection', 'preprocessing', 'transformation', 'data_mining', 'interpretation'
    fecha_inicio TIMESTAMP,
    fecha_fin TIMESTAMP,
    duracion_segundos DOUBLE,
    descripcion TEXT,
    metricas_etapa TEXT, -- JSON con métricas específicas de cada etapa
    estado VARCHAR(20) DEFAULT 'completado',
    detalles TEXT, -- Información adicional de la etapa
    FOREIGN KEY (ejecucion_id) REFERENCES ml_ejecuciones(id),
    INDEX idx_ml_kdd_ejecucion (ejecucion_id),
    INDEX idx_ml_kdd_etapa (etapa)
);

-- Resultados ML por cliente
CREATE TABLE IF NOT EXISTS ml_resultados_cliente (
    id INT PRIMARY KEY AUTO_INCREMENT,
    ejecucion_id INT NOT NULL,
    cliente_codigo VARCHAR(20) NOT NULL,

    -- Predicciones/Resultados principales
    score_prediccion DOUBLE, -- Score general del modelo (0-1 o escala específica)
    clasificacion VARCHAR(50), -- Categoría asignada: 'alto_riesgo', 'medio_riesgo', 'bajo_riesgo', etc.
    probabilidad_pago DOUBLE, -- Probabilidad de pago (0-1)
    dias_pago_predicho INT, -- Días estimados para pago
    monto_recuperable_predicho DOUBLE, -- Monto estimado a recuperar

    -- Factores de decisión
    factores_principales TEXT, -- JSON con top factores que influyeron en la predicción
    confianza_prediccion DOUBLE, -- Nivel de confianza del modelo (0-1)

    -- Segmentación
    segmento_cliente VARCHAR(50), -- Segmento asignado por clustering
    cluster_id INT, -- ID de cluster si aplica

    -- Recomendaciones
    accion_recomendada VARCHAR(100), -- Acción sugerida por el modelo
    prioridad_cobranza VARCHAR(20), -- 'alta', 'media', 'baja'

    -- Metadata
    datos_entrada TEXT, -- JSON con datos del cliente utilizados
    explicacion TEXT, -- Explicación human-readable del resultado

    fecha_generacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (ejecucion_id) REFERENCES ml_ejecuciones(id),
    FOREIGN KEY (cliente_codigo) REFERENCES clientes(codigo),
    INDEX idx_ml_resultados_ejecucion (ejecucion_id),
    INDEX idx_ml_resultados_cliente (cliente_codigo),
    INDEX idx_ml_resultados_clasificacion (clasificacion)
);

-- Métricas de rendimiento de modelos
CREATE TABLE IF NOT EXISTS ml_metricas_modelo (
    id INT PRIMARY KEY AUTO_INCREMENT,
    ejecucion_id INT NOT NULL,

    -- Métricas de clasificación
    accuracy DOUBLE,
    precision_score DOUBLE,
    recall DOUBLE,
    f1_score DOUBLE,
    auc_roc DOUBLE,

    -- Métricas de regresión
    mae DOUBLE, -- Mean Absolute Error
    mse DOUBLE, -- Mean Squared Error
    rmse DOUBLE, -- Root Mean Squared Error
    r2_score DOUBLE, -- R-squared

    -- Métricas de clustering
    silhouette_score DOUBLE,
    davies_bouldin_score DOUBLE,
    calinski_harabasz_score DOUBLE,

    -- Métricas de negocio específicas
    tasa_recuperacion_predicha DOUBLE,
    valor_recuperado_real DOUBLE,
    efectividad_recomendaciones DOUBLE,

    -- Matriz de confusión (para clasificación)
    matriz_confusion TEXT, -- JSON con la matriz

    -- Métricas adicionales
    metricas_custom TEXT, -- JSON con métricas personalizadas

    fecha_calculo TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (ejecucion_id) REFERENCES ml_ejecuciones(id),
    INDEX idx_ml_metricas_ejecucion (ejecucion_id)
);

-- Comparaciones entre modelos
CREATE TABLE IF NOT EXISTS ml_comparaciones (
    id INT PRIMARY KEY AUTO_INCREMENT,
    nombre_comparacion VARCHAR(200) NOT NULL,
    descripcion TEXT,
    fecha_comparacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ejecuciones_comparadas TEXT NOT NULL, -- JSON array con IDs de ejecuciones
    criterio_comparacion VARCHAR(100), -- 'accuracy', 'f1_score', 'recuperacion', etc.
    modelo_ganador_id INT,
    resultados_comparacion TEXT, -- JSON con resultados detallados
    conclusiones TEXT,
    usuario VARCHAR(100),
    FOREIGN KEY (modelo_ganador_id) REFERENCES ml_modelos(id)
);

-- Features/Variables utilizadas en modelos
CREATE TABLE IF NOT EXISTS ml_features (
    id INT PRIMARY KEY AUTO_INCREMENT,
    modelo_id INT NOT NULL,
    nombre_feature VARCHAR(100) NOT NULL,
    descripcion TEXT,
    tipo_dato VARCHAR(50), -- 'numerico', 'categorico', 'booleano', 'fecha'
    fuente_dato VARCHAR(100), -- tabla o cálculo de origen
    transformacion TEXT, -- Descripción de transformación aplicada
    importancia DOUBLE, -- Importancia de la feature (si está disponible)
    estadisticas TEXT, -- JSON con estadísticas de la variable
    FOREIGN KEY (modelo_id) REFERENCES ml_modelos(id),
    INDEX idx_ml_features_modelo (modelo_id)
);


-- Vista consolidada de últimos resultados por cliente
CREATE OR REPLACE VIEW v_ml_ultimos_resultados_cliente AS
SELECT
    rc.cliente_codigo,
    c.razon_social,
    m.nombre as modelo_nombre,
    m.tipo_modelo,
    m.algoritmo,
    e.fecha_ejecucion,
    rc.score_prediccion,
    rc.clasificacion,
    rc.probabilidad_pago,
    rc.dias_pago_predicho,
    rc.monto_recuperable_predicho,
    rc.accion_recomendada,
    rc.prioridad_cobranza,
    rc.confianza_prediccion,
    rc.segmento_cliente,
    met.accuracy,
    met.f1_score,
    met.auc_roc
FROM ml_resultados_cliente rc
JOIN ml_ejecuciones e ON rc.ejecucion_id = e.id
JOIN ml_modelos m ON e.modelo_id = m.id
JOIN clientes c ON rc.cliente_codigo = c.codigo
LEFT JOIN ml_metricas_modelo met ON e.id = met.ejecucion_id
WHERE e.estado = 'completado'
AND m.activo = 1;

-- Vista comparativa de modelos
CREATE OR REPLACE VIEW v_ml_comparacion_modelos AS
SELECT
    m.id as modelo_id,
    m.nombre as modelo_nombre,
    m.algoritmo,
    m.tipo_modelo,
    e.id as ejecucion_id,
    e.fecha_ejecucion,
    COUNT(DISTINCT rc.cliente_codigo) as num_clientes_evaluados,
    AVG(rc.score_prediccion) as score_promedio,
    AVG(rc.probabilidad_pago) as prob_pago_promedio,
    AVG(rc.confianza_prediccion) as confianza_promedio,
    met.accuracy,
    met.precision_score,
    met.recall,
    met.f1_score,
    met.auc_roc,
    met.rmse,
    met.r2_score
FROM ml_modelos m
LEFT JOIN ml_ejecuciones e ON m.id = e.modelo_id
LEFT JOIN ml_resultados_cliente rc ON e.id = rc.ejecucion_id
LEFT JOIN ml_metricas_modelo met ON e.id = met.ejecucion_id
WHERE m.activo = 1
AND e.estado = 'completado'
-- met.id too: each row keeps the metrics of one metrics record (ONLY_FULL_GROUP_BY).
GROUP BY m.id, e.id, met.id;

-- Vista del proceso KDD por ejecución
CREATE OR REPLACE VIEW v_ml_kdd_resumen AS
SELECT
    e.id as ejecucion_id,
    m.nombre as modelo_nombre,
    e.fecha_ejecucion,
    kdd.etapa,
    kdd.duracion_segundos,
    kdd.estado as estado_etapa,
    kdd.descripcion,
    kdd.fecha_inicio,
    kdd.fecha_fin
FROM ml_kdd_proceso kdd
JOIN ml_ejecuciones e ON kdd.ejecucion_id = e.id
JOIN ml_modelos m ON e.modelo_id = m.id
ORDER BY e.fecha_ejecucion DESC,
    CASE kdd.etapa
        WHEN 'selection' THEN 1
        WHEN 'preprocessing' THEN 2
        WHEN 'transformation' THEN 3
        WHEN 'data_mining' THEN 4
        WHEN 'interpretation' THEN 5
    END;
