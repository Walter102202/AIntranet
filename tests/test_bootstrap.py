"""scripts/bootstrap.py, scripts/seed_demo.py and the test reset."""
from database import execute_query
from scripts.bootstrap import SQL_DIR, TABLES, bootstrap, connect, split_sql
from tests.conftest import TEST_DB_NAME, reset_db


def _counts():
    return {
        table: execute_query(f"SELECT COUNT(*) AS n FROM `{table}`", fetch=True)[0]['n']
        for table in TABLES
    }


def test_split_sql_ignores_semicolons_in_quotes_and_comments():
    script = """
    -- a comment; with a semicolon
    CREATE TABLE t (a VARCHAR(10) COMMENT 'x;y', b TEXT); # another; comment
    /* block; comment */ INSERT INTO t VALUES ('it''s;', "q\\";");
    SELECT `odd;name` FROM t
    """

    assert split_sql(script) == [
        "CREATE TABLE t (a VARCHAR(10) COMMENT 'x;y', b TEXT)",
        "INSERT INTO t VALUES ('it''s;', \"q\\\";\")",
        "SELECT `odd;name` FROM t",
    ]


def test_legacy_migrations_use_the_selected_database(app):
    with connect(TEST_DB_NAME) as connection, connection.cursor() as cursor:
        # Temporary tables shadow the current schema on this connection only.
        cursor.execute('CREATE TEMPORARY TABLE usuarios (password_hash VARCHAR(255) NOT NULL)')
        cursor.execute("CREATE TEMPORARY TABLE chatbot_messages (role ENUM('user', 'assistant', 'system') NOT NULL)")
        for filename in ('migration_oauth.sql', 'fix_role_enum_add_tool.sql'):
            for statement in split_sql((SQL_DIR / 'migrations' / filename).read_text(encoding='utf-8')):
                cursor.execute(statement)
                if cursor.with_rows:
                    cursor.fetchall()
                cursor.execute('SELECT DATABASE()')
                assert cursor.fetchone() == (TEST_DB_NAME,)
        cursor.execute('SHOW COLUMNS FROM usuarios')
        assert {row[0] for row in cursor.fetchall()} >= {'oauth_provider', 'oauth_id'}
        cursor.execute("INSERT INTO chatbot_messages VALUES ('tool')")


def test_tables_lists_every_base_table_once(app):
    rows = execute_query(
        "SELECT TABLE_NAME AS name FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'",
        (TEST_DB_NAME,),
        fetch=True,
    )

    assert len(TABLES) == len(set(TABLES))
    assert set(TABLES) == {row['name'] for row in rows}


def test_bootstrap_twice_keeps_the_same_state(client):
    before = _counts()

    bootstrap(TEST_DB_NAME, demo=True)  # schema again, demo seed skipped: users exist

    assert _counts() == before


def test_demo_seed_has_one_user_per_role(client):
    rows = execute_query(
        "SELECT u.username, u.rol, e.id AS employee_id FROM usuarios u "
        "LEFT JOIN empleados e ON e.usuario_id = u.id ORDER BY u.id",
        fetch=True,
    )

    assert [(r['username'], r['rol']) for r in rows] == [
        ('admin', 'admin'), ('hr', 'rrhh'), ('support', 'soporte'), ('employee', 'empleado'),
    ]
    assert all(r['employee_id'] for r in rows)


def test_demo_users_log_in_with_the_demo_password(client):
    for username in ('admin', 'hr', 'support', 'employee'):
        response = client.post('/auth/login', data={'username': username, 'password': 'demo1234'})

        assert response.status_code == 302, username
        assert response.headers['Location'].endswith('/dashboard'), username
        assert client.get('/dashboard').status_code == 200, username
        with client.session_transaction() as sess:
            sess.clear()


def test_demo_documents_point_at_existing_files(client):
    import os

    for doc in execute_query("SELECT ruta_archivo FROM documentos", fetch=True):
        assert os.path.isfile(doc['ruta_archivo']), doc['ruta_archivo']


def test_reset_db_restarts_ids(client):
    insert = ("INSERT INTO usuarios (username, email, nombre_completo) "
              "VALUES ('extra', 'extra@example.com', 'Extra User')")
    first_id = execute_query(insert)

    reset_db()

    assert execute_query("SELECT COUNT(*) AS n FROM usuarios WHERE username = 'extra'", fetch=True)[0]['n'] == 0
    assert execute_query(insert) == first_id == 5
