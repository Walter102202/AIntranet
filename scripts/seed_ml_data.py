"""Sample machine-learning results for the collections module (KDD methodology).

Used by scripts/seed_demo.py on its own transaction. Run alone, from the
repository root, to regenerate the ML data of an existing database (it needs
clients, see scripts/seed_cobranzas_data.py):

    python -m scripts.seed_ml_data

Running alone deletes the existing ML data first.

Category values (tipo_modelo, clasificacion, prioridad_cobranza, KDD etapa)
are codes the app and templates read, so they stay as they are; free text is
in English.
"""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta

# Children before parents.
ML_TABLES = [
    'ml_resultados_cliente',
    'ml_metricas_modelo',
    'ml_kdd_proceso',
    'ml_ejecuciones',
    'ml_comparaciones',
    'ml_features',
    'ml_modelos',
]

MODELS = [
    {
        'nombre': 'Payment Risk Classifier',
        'descripcion': 'Classification model that predicts the risk of non-payment from payment history, '
                       'balance aging and client behavior',
        'tipo_modelo': 'clasificacion',
        'algoritmo': 'Random Forest',
        'version': '1.0',
        'objetivo': 'Classify clients into risk levels (high, medium, low) to prioritize collection work',
        'variables_entrada': ['avg_days_to_pay', 'overdue_invoices', 'outstanding_balance', 'credit_limit',
                              'client_age', 'default_rate', 'broken_promises'],
    },
    {
        'nombre': 'Payment Probability Predictor',
        'descripcion': 'Regression model that estimates the probability that a client pays within 30 days',
        'tipo_modelo': 'regresion',
        'algoritmo': 'XGBoost',
        'version': '1.2',
        'objetivo': 'Predict payment probability to focus collection resources',
        'variables_entrada': ['payment_history', 'kept_promises', 'days_late', 'amount_due',
                              'contacts_made', 'seasonality'],
    },
    {
        'nombre': 'Client Segmenter',
        'descripcion': 'Clustering model that groups clients by payment behavior',
        'tipo_modelo': 'clustering',
        'algoritmo': 'K-Means',
        'version': '1.0',
        'objetivo': 'Segment clients for tailored collection strategies',
        'variables_entrada': ['payment_frequency', 'punctuality', 'purchase_volume',
                              'response_to_contact', 'client_age'],
    },
    {
        'nombre': 'Days-to-Payment Estimator',
        'descripcion': 'Predictive model that estimates how many days a client will take to pay',
        'tipo_modelo': 'prediccion',
        'algoritmo': 'Gradient Boosting',
        'version': '1.1',
        'objetivo': 'Estimate recovery time for cash-flow projections',
        'variables_entrada': ['credit_days', 'late_history', 'invoice_amount', 'client_industry', 'season'],
    },
]

KDD_STAGES = [
    ('selection', 'Selected client, invoice and payment data from the last 12 months',
     'Kept records with outstanding invoices and at least 3 transactions'),
    ('preprocessing', 'Data cleaning: outlier removal and missing-value handling',
     'Imputed missing values and dropped 3% of records with anomalies'),
    ('transformation', 'Scaled numeric variables and encoded categorical ones',
     'Applied StandardScaler and OneHotEncoding by variable type'),
    ('data_mining', 'Trained the model with cross-validation',
     'Tuned hyperparameters with GridSearchCV'),
    ('interpretation', 'Evaluated metrics and generated predictions',
     'Computed performance metrics and interpreted the results'),
]

ACTIONS = [
    'Call the client right away',
    'Send an email reminder',
    'Schedule an on-site visit',
    'Offer an early-payment discount',
    'Negotiate a payment plan',
    'Keep regular monitoring',
]
SEGMENTS = ['On-time payer', 'Occasional payer', 'Frequent late payer', 'New client']


def seed_models(cursor) -> list[tuple[int, str]]:
    """Insert the four sample models. Returns (id, tipo_modelo) pairs."""
    models = []
    for model in MODELS:
        cursor.execute(
            """
            INSERT INTO ml_modelos
                (nombre, descripcion, tipo_modelo, algoritmo, version, objetivo, variables_entrada, activo)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 1)
            """,
            (model['nombre'], model['descripcion'], model['tipo_modelo'], model['algoritmo'],
             model['version'], model['objetivo'], json.dumps(model['variables_entrada'])),
        )
        models.append((cursor.lastrowid, model['tipo_modelo']))
    return models


def seed_runs(cursor, rng: random.Random, models: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """2 or 3 completed runs per model in the last 60 days. Returns (run id, tipo_modelo) pairs."""
    runs = []
    parameters = json.dumps({'train_test_split': 0.8, 'cross_validation_folds': 5, 'random_state': 42})
    now = datetime.now()
    for model_id, model_type in models:
        for _ in range(rng.randint(2, 3)):
            ran_at = now - timedelta(days=rng.randint(1, 60))
            cursor.execute(
                """
                INSERT INTO ml_ejecuciones
                    (modelo_id, fecha_ejecucion, fecha_datos_desde, fecha_datos_hasta,
                     num_registros_procesados, duracion_segundos, estado, parametros, usuario_ejecutor)
                VALUES (%s, %s, %s, %s, %s, %s, 'completado', %s, 'admin')
                """,
                (model_id, ran_at, ran_at - timedelta(days=180), ran_at - timedelta(days=1),
                 rng.randint(100, 500), round(rng.uniform(10, 120), 2), parameters),
            )
            runs.append((cursor.lastrowid, model_type))
    return runs


def seed_kdd(cursor, rng: random.Random, runs: list[tuple[int, str]]) -> None:
    """The five KDD stages of every run."""
    rows = []
    now = datetime.now()
    for run_id, _ in runs:
        start = now - timedelta(days=rng.randint(1, 60))
        for stage, description, details in KDD_STAGES:
            duration = rng.uniform(5, 30)
            end = start + timedelta(seconds=duration)
            metrics = json.dumps({
                'records_processed': rng.randint(100, 500),
                'valid_records_pct': rng.randint(95, 100),
                'cpu_seconds': round(duration * 0.8, 2),
            })
            rows.append((run_id, stage, start, end, round(duration, 2), description, metrics, details))
            start = end
    cursor.executemany(
        """
        INSERT INTO ml_kdd_proceso
            (ejecucion_id, etapa, fecha_inicio, fecha_fin, duracion_segundos,
             descripcion, metricas_etapa, estado, detalles)
        VALUES (%s, %s, %s, %s, %s, %s, %s, 'completado', %s)
        """,
        rows,
    )


def seed_metrics(cursor, rng: random.Random, runs: list[tuple[int, str]]) -> None:
    """Performance metrics of every run, by model type."""
    rows = []
    for run_id, model_type in runs:
        classification = model_type == 'clasificacion'
        regression = model_type == 'regresion'

        def metric(low, high, applies):
            return round(rng.uniform(low, high), 4) if applies else None

        rows.append((
            run_id,
            metric(0.75, 0.95, classification),
            metric(0.70, 0.90, classification),
            metric(0.72, 0.92, classification),
            metric(0.73, 0.91, classification),
            metric(0.80, 0.96, classification),
            metric(0.05, 0.15, regression),
            metric(0.10, 0.25, regression),
            metric(0.75, 0.95, regression),
            metric(0.40, 0.70, model_type == 'clustering'),
            round(rng.uniform(0.60, 0.85), 4),
            json.dumps([[45, 5], [3, 47]]) if classification else None,
        ))
    cursor.executemany(
        """
        INSERT INTO ml_metricas_modelo
            (ejecucion_id, accuracy, precision_score, recall, f1_score, auc_roc,
             mae, rmse, r2_score, silhouette_score, tasa_recuperacion_predicha, matriz_confusion)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        rows,
    )


def seed_client_results(cursor, rng: random.Random, runs: list[tuple[int, str]]) -> int:
    """Per-client predictions for 5 to 8 clients of every run."""
    cursor.execute("SELECT codigo FROM clientes ORDER BY id LIMIT 10")
    codes = [row[0] for row in cursor.fetchall()]
    if not codes:
        return 0
    rows = []
    for run_id, _ in runs:
        for code in rng.sample(codes, min(rng.randint(5, 8), len(codes))):
            risk = rng.choice(['alto_riesgo', 'medio_riesgo', 'bajo_riesgo'])
            if risk == 'bajo_riesgo':
                probability, days, priority = rng.uniform(0.75, 0.95), rng.randint(5, 20), 'baja'
            elif risk == 'medio_riesgo':
                probability, days, priority = rng.uniform(0.50, 0.75), rng.randint(15, 45), 'media'
            else:
                probability, days, priority = rng.uniform(0.20, 0.50), rng.randint(30, 90), 'alta'
            factors = json.dumps([
                {'nombre': 'Average days late', 'valor': f'{rng.randint(5, 60)} days', 'importancia': 0.85},
                {'nombre': 'Promise-keeping rate', 'valor': f'{rng.randint(40, 95)}%', 'importancia': 0.78},
                {'nombre': 'Balance age', 'valor': f'{rng.randint(10, 120)} days', 'importancia': 0.72},
                {'nombre': 'Overdue invoices', 'valor': str(rng.randint(1, 10)), 'importancia': 0.65},
            ])
            rows.append((
                run_id, code, round(rng.uniform(0.3, 0.95), 4), risk, round(probability, 4), days,
                round(rng.uniform(5000, 50000), 2), factors, round(rng.uniform(0.75, 0.95), 4),
                rng.choice(SEGMENTS), rng.choice(ACTIONS), priority,
                f'The model gives this client a {int(probability * 100)}% probability of paying '
                f'within {days} days, based on payment history and current behavior.',
            ))
    cursor.executemany(
        """
        INSERT INTO ml_resultados_cliente
            (ejecucion_id, cliente_codigo, score_prediccion, clasificacion,
             probabilidad_pago, dias_pago_predicho, monto_recuperable_predicho,
             factores_principales, confianza_prediccion, segmento_cliente,
             accion_recomendada, prioridad_cobranza, explicacion)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        rows,
    )
    return len(rows)


def seed_ml(cursor, rng: random.Random) -> dict:
    """Models, runs, KDD stages, metrics and per-client results."""
    models = seed_models(cursor)
    runs = seed_runs(cursor, rng, models)
    seed_kdd(cursor, rng, runs)
    seed_metrics(cursor, rng, runs)
    return {'models': len(models), 'runs': len(runs), 'client_results': seed_client_results(cursor, rng, runs)}


def main() -> None:
    from dotenv import load_dotenv

    load_dotenv()
    from scripts.bootstrap import connect, database_name

    connection = connect(database_name())
    try:
        cursor = connection.cursor()
        for table in ML_TABLES:
            cursor.execute(f"DELETE FROM {table}")
        summary = seed_ml(cursor, random.Random())
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    print('ML data created:', ', '.join(f'{k}={v}' for k, v in summary.items()))


if __name__ == '__main__':
    main()
