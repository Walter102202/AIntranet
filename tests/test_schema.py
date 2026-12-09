"""The schema works on MySQL 8.4 with its default sql_mode (ONLY_FULL_GROUP_BY included)."""
import pytest

from database import get_db_connection
from tests.conftest import TEST_DB_NAME

VIEWS = [
    'v_cartera_cliente',
    'v_antiguedad_saldos',
    'v_ml_ultimos_resultados_cliente',
    'v_ml_comparacion_modelos',
    'v_ml_kdd_resumen',
]


def test_views_list_is_complete(client):
    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT TABLE_NAME FROM information_schema.VIEWS WHERE TABLE_SCHEMA = %s", (TEST_DB_NAME,)
        )
        assert {row[0] for row in cursor.fetchall()} == set(VIEWS)
    finally:
        connection.close()


@pytest.mark.parametrize('view', VIEWS)
def test_every_view_can_be_queried(client, view):
    # Query directly (execute_query hides errors as None) so a SQL error fails the test.
    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute('SELECT @@SESSION.sql_mode')
        assert 'ONLY_FULL_GROUP_BY' in cursor.fetchone()[0]
        cursor.execute(f'SELECT COUNT(*) FROM `{view}`')
        assert cursor.fetchone()[0] > 0
    finally:
        connection.close()


def test_model_comparison_has_one_row_per_run(client):
    from models import MLMetricasModelo

    rows = MLMetricasModelo.comparar_modelos([1, 2, 3, 4])

    assert rows, 'comparar_modelos returned nothing'
    assert len({(r['modelo_id'], r['ejecucion_id']) for r in rows}) == len(rows)
