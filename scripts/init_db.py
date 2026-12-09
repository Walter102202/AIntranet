"""Initialize a database for real use: schema, departments and one admin user, no demo data.

Usage, from the repository root:

    python -m scripts.init_db

Reads ADMIN_USERNAME (default ``admin``), ADMIN_PASSWORD (required) and
ADMIN_EMAIL (default ``admin@example.com``) from the environment or .env. If
the admin user already exists, its password is reset to ADMIN_PASSWORD.

For a local demo with sample data and one user per role, use
``python -m scripts.bootstrap`` instead.
"""
import os
import sys

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()

from scripts.bootstrap import bootstrap, connect, database_name  # noqa: E402
from scripts.seed_demo import DEPARTMENTS  # noqa: E402


def init_database() -> None:
    username = os.environ.get('ADMIN_USERNAME', 'admin')
    password = os.environ.get('ADMIN_PASSWORD')
    email = os.environ.get('ADMIN_EMAIL', 'admin@example.com')
    if not password:
        sys.exit('Set ADMIN_PASSWORD (in the environment or .env) before running init_db.')

    name = database_name()
    bootstrap(name, demo=False)

    connection = connect(name)
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM departamentos")
        if cursor.fetchone()[0] == 0:
            cursor.executemany("INSERT INTO departamentos (nombre, descripcion) VALUES (%s, %s)", DEPARTMENTS)

        password_hash = generate_password_hash(password)
        cursor.execute("SELECT id FROM usuarios WHERE username = %s", (username,))
        row = cursor.fetchone()
        if row is None:
            cursor.execute(
                """
                INSERT INTO usuarios (username, password_hash, email, nombre_completo, rol, activo)
                VALUES (%s, %s, %s, %s, 'admin', TRUE)
                """,
                (username, password_hash, email, 'Administrator'),
            )
            cursor.execute(
                """
                INSERT INTO empleados (usuario_id, nombre, apellido, email, departamento_id, cargo, activo)
                VALUES (%s, %s, %s, %s, (SELECT MIN(id) FROM departamentos), %s, TRUE)
                """,
                (cursor.lastrowid, 'Admin', 'System', email, 'Systems Administrator'),
            )
            print(f"User '{username}' created.")
        else:
            cursor.execute("UPDATE usuarios SET password_hash = %s WHERE id = %s", (password_hash, row[0]))
            print(f"User '{username}' already existed; password updated.")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    print(f'Database {name} initialized.')


if __name__ == '__main__':
    init_database()
