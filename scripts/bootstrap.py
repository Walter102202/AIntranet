"""Create the database, load every schema file and, optionally, the demo data.

Usage, from the repository root:

    python -m scripts.bootstrap            # schema + demo data
    python -m scripts.bootstrap --no-demo  # schema only

Idempotent: running it twice leaves the database in the same state. The schema
files only use CREATE TABLE IF NOT EXISTS and CREATE OR REPLACE VIEW, and the
demo seed skips a database that already has its users.
"""
from __future__ import annotations

import argparse
import logging
import re
import time
from pathlib import Path

import mysql.connector

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / 'sql'

# Load order matters: later files reference tables from earlier ones.
SCHEMA_FILES = (
    'schema.sql',
    'chatbot_schema.sql',
    'cobranzas_schema.sql',
    'ml_results_schema.sql',
    'powerbi_reports.sql',
)

# Every base table (no views), children before parents. Tests truncate them
# in this order with foreign-key checks off. A test checks that this list
# matches the tables the schema files create, so keep it in sync.
TABLES: list[str] = [
    # ml_results_schema.sql
    'ml_resultados_cliente',
    'ml_metricas_modelo',
    'ml_kdd_proceso',
    'ml_comparaciones',
    'ml_features',
    'ml_ejecuciones',
    'ml_modelos',
    # cobranzas_schema.sql
    'cobranza_alertas',
    'cobranza_seguimientos',
    'pago_facturas',
    'pagos',
    'facturas',
    'clientes',
    # chatbot_schema.sql
    'chatbot_pending_actions',
    'chatbot_actions',
    'chatbot_messages',
    'chatbot_sessions',
    # powerbi_reports.sql
    'powerbi_reports',
    # schema.sql
    'ticket_comentarios',
    'tickets',
    'anuncios',
    'documentos',
    'vacaciones',
    'empleados',
    'departamentos',
    'audit_log',
    'usuarios',
]

DB_CHARSET = 'utf8mb4'
DB_COLLATION = 'utf8mb4_unicode_ci'

_DB_NAME = re.compile(r'^[A-Za-z0-9_]{1,64}$')
_RETRYABLE_CONNECT_ERRORS = {2003, 2005, 2006, 2013}

logger = logging.getLogger(__name__)


def split_sql(script: str) -> list[str]:
    """Split a SQL script into statements.

    Splits on ``;`` outside quotes, backticks and comments, and drops the
    comments (``-- ``, ``#`` and ``/* */``). DELIMITER blocks are not supported:
    the schema files have no stored procedures.
    """
    statements: list[str] = []
    current: list[str] = []
    i, n = 0, len(script)
    quote: str | None = None
    while i < n:
        ch = script[i]
        nxt = script[i + 1] if i + 1 < n else ''
        if quote:
            current.append(ch)
            if ch == '\\' and quote != '`':
                if nxt:
                    current.append(nxt)
                i += 2
                continue
            if ch == quote:
                if nxt == quote:  # doubled quote inside a literal
                    current.append(nxt)
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in ("'", '"', '`'):
            quote = ch
            current.append(ch)
        elif ch == '-' and nxt == '-' and (i + 2 >= n or script[i + 2] in ' \t\r\n'):
            end = script.find('\n', i)
            i = n if end == -1 else end
            continue
        elif ch == '#':
            end = script.find('\n', i)
            i = n if end == -1 else end
            continue
        elif ch == '/' and nxt == '*':
            end = script.find('*/', i + 2)
            i = n if end == -1 else end + 2
            current.append(' ')
            continue
        elif ch == ';':
            statement = ''.join(current).strip()
            if statement:
                statements.append(statement)
            current = []
        else:
            current.append(ch)
        i += 1
    statement = ''.join(current).strip()
    if statement:
        statements.append(statement)
    return statements


def connect(database: str | None = None, retries: int = 30, delay: float = 1.0):
    """Open a connection with the app's DB settings, retrying while MySQL starts."""
    from config import Config

    params = dict(Config.DB_CONFIG)
    params.pop('database', None)
    if database:
        params['database'] = database
    params.setdefault('charset', DB_CHARSET)
    params.setdefault('collation', DB_COLLATION)
    for attempt in range(1, retries + 1):
        try:
            return mysql.connector.connect(**params)
        except mysql.connector.Error as exc:
            if exc.errno not in _RETRYABLE_CONNECT_ERRORS or attempt == retries:
                raise
            logger.info('MySQL not reachable yet (%s); retrying in %.0fs', exc.msg, delay)
            time.sleep(delay)
    raise RuntimeError('unreachable')


def database_name(db_name: str | None = None) -> str:
    """The database to use: the argument, else DB_NAME from the config."""
    from config import Config

    name = db_name or Config.DB_CONFIG['database']
    if not _DB_NAME.match(name):
        raise ValueError(f'Invalid database name: {name!r}')
    return name


def load_schema(cursor) -> None:
    """Run every schema file, in order, on the cursor's current database."""
    for filename in SCHEMA_FILES:
        script = (SQL_DIR / filename).read_text(encoding='utf-8')
        for statement in split_sql(script):
            cursor.execute(statement)


def bootstrap(db_name: str | None = None, demo: bool = True) -> None:
    """Create the database if missing, load the schema files and seed the demo data.

    ``db_name`` defaults to DB_NAME. With ``demo=False`` only the schema is loaded.
    """
    name = database_name(db_name)
    connection = connect()
    try:
        cursor = connection.cursor()
        cursor.execute(
            f'CREATE DATABASE IF NOT EXISTS `{name}` '
            f'CHARACTER SET {DB_CHARSET} COLLATE {DB_COLLATION}'
        )
        cursor.execute(f'USE `{name}`')
        load_schema(cursor)
        connection.commit()
        cursor.close()
    finally:
        connection.close()
    logger.info('Schema loaded into %s', name)

    if demo:
        from scripts.seed_demo import seed_demo

        seed_demo(db_name=name)


def main(argv: list[str] | None = None) -> None:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--db-name', help='database to create (default: DB_NAME)')
    parser.add_argument('--no-demo', action='store_true', help='load the schema only, no demo data')
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    bootstrap(db_name=args.db_name, demo=not args.no_demo)
    print(f'Database {database_name(args.db_name)} is ready.')


if __name__ == '__main__':
    main()
