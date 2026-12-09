"""Demo data for a local run: four users (one per role) and a small company around them.

Usage, from the repository root (scripts/bootstrap.py calls it for you):

    python -m scripts.seed_demo

Seeds only a database with no users, so it never touches real data and
running it twice changes nothing. Everything goes in one transaction.

The demo password comes from DEMO_PASSWORD (default ``demo1234``). It is for
a local demo only; never use these accounts on a reachable server.
"""
from __future__ import annotations

import functools
import logging
import os
import random
from datetime import date, timedelta
from pathlib import Path

from werkzeug.security import generate_password_hash

from scripts.seed_cobranzas_data import seed_clients, seed_collections
from scripts.seed_ml_data import seed_ml
from vacation_dates import business_days

DEFAULT_DEMO_PASSWORD = 'demo1234'
# Fixed seed so every reset gives the same collections and ML numbers.
RANDOM_SEED = 2026

ROOT = Path(__file__).resolve().parent.parent
DEMO_FILES = Path(__file__).resolve().parent / 'demo_files'

# Same order as the original data, so ids 1-5 keep their meaning
# (scripts/sincronizar_usuarios_empleados.py maps roles to these ids).
DEPARTMENTS = [
    ('Technology', 'Information technology and internal systems'),
    ('Human Resources', 'People, hiring and talent'),
    ('Administration', 'Finance and administration'),
    ('Operations', 'Operations and logistics'),
    ('Management', 'Executive management'),
]

# username, role, full name, department, job title, phone, extension, start date
DEMO_USERS = [
    ('admin', 'admin', 'Alex Morgan', 'Technology', 'Systems Administrator', '555-0101', '101', date(2021, 3, 1)),
    ('hr', 'rrhh', 'Hannah Reed', 'Human Resources', 'HR Manager', '555-0102', '102', date(2022, 1, 10)),
    ('support', 'soporte', 'Sam Patel', 'Technology', 'IT Support Specialist', '555-0103', '103', date(2023, 6, 5)),
    ('employee', 'empleado', 'Emma Lopez', 'Operations', 'Operations Analyst', '555-0104', '104', date(2024, 2, 19)),
]

# Directory entries without a login: first name, last name, department, job title, phone, extension, start date
DIRECTORY_ONLY = [
    ('Priya', 'Shah', 'Management', 'Chief Operating Officer', '555-0110', '110', date(2019, 9, 2)),
    ('Daniel', 'Kim', 'Administration', 'Accountant', '555-0111', '111', date(2020, 11, 16)),
    ('Olivia', 'Chen', 'Technology', 'Software Engineer', '555-0112', '112', date(2023, 4, 3)),
    ('Lucas', 'Martin', 'Operations', 'Logistics Coordinator', '555-0113', '113', date(2024, 8, 26)),
]

DEMO_DOCUMENTS = [
    # title, description, category, file name, uploaded by
    ('Remote Work Policy', 'When and how to work remotely.', 'politicas', 'remote-work-policy.txt', 'hr'),
    ('Expense Reimbursement Procedure', 'Steps to get business expenses paid back.', 'procedimientos',
     'expense-reimbursement-procedure.txt', 'admin'),
    ('Employee Handbook', 'Everything a new employee needs in the first weeks.', 'manuales',
     'employee-handbook.txt', 'hr'),
]

logger = logging.getLogger(__name__)


def demo_password() -> str:
    return os.environ.get('DEMO_PASSWORD') or DEFAULT_DEMO_PASSWORD


@functools.lru_cache(maxsize=4)
def _password_hash(password: str) -> str:
    # Hashing is deliberately slow; tests reseed often, so hash once per process.
    return generate_password_hash(password)


def _next_monday(day: date) -> date:
    return day + timedelta(days=(7 - day.weekday()) % 7 or 7)


def _seed_departments(cursor) -> dict[str, int]:
    ids = {}
    for name, description in DEPARTMENTS:
        cursor.execute("INSERT INTO departamentos (nombre, descripcion) VALUES (%s, %s)", (name, description))
        ids[name] = cursor.lastrowid
    return ids


def _seed_people(cursor, departments: dict[str, int]) -> tuple[dict[str, int], dict[str, int]]:
    """Users with their employee records, then directory-only employees.

    Returns (user id by username, employee id by username).
    """
    password_hash = _password_hash(demo_password())
    users, employees = {}, {}
    for username, role, full_name, department, title, phone, extension, started in DEMO_USERS:
        email = f'{username}@example.com'
        cursor.execute(
            """
            INSERT INTO usuarios (username, password_hash, email, nombre_completo, rol, activo)
            VALUES (%s, %s, %s, %s, %s, TRUE)
            """,
            (username, password_hash, email, full_name, role),
        )
        users[username] = cursor.lastrowid
        first, last = full_name.split(' ', 1)
        cursor.execute(
            """
            INSERT INTO empleados (usuario_id, nombre, apellido, email, telefono, extension,
                                   departamento_id, cargo, fecha_ingreso, activo)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
            """,
            (users[username], first, last, email, phone, extension, departments[department], title, started),
        )
        employees[username] = cursor.lastrowid
    cursor.executemany(
        """
        INSERT INTO empleados (nombre, apellido, email, telefono, extension,
                               departamento_id, cargo, fecha_ingreso, activo)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE)
        """,
        [
            (first, last, f'{first.lower()}.{last.lower()}@example.com', phone, extension,
             departments[department], title, started)
            for first, last, department, title, phone, extension, started in DIRECTORY_ONLY
        ],
    )
    return users, employees


def _seed_vacations(cursor, users: dict[str, int], employees: dict[str, int], today: date) -> None:
    past_start = _next_monday(today - timedelta(days=70))
    past_end = past_start + timedelta(days=4)
    next_start = _next_monday(today + timedelta(days=30))
    next_end = next_start + timedelta(days=4)
    appointment = _next_monday(today + timedelta(days=10)) + timedelta(days=2)
    rows = [
        # employee, start, end, type, reason, status, approver, approver comment
        ('employee', past_start, past_end, 'vacaciones', 'Family trip', 'aprobada', 'hr', 'Enjoy your trip!'),
        ('employee', next_start, next_end, 'vacaciones', 'Summer holidays', 'pendiente', None, None),
        ('support', appointment, appointment, 'permiso', 'Medical appointment', 'pendiente', None, None),
        ('hr', past_start + timedelta(days=14), past_start + timedelta(days=15), 'vacaciones',
         'Long weekend', 'rechazada', 'admin', 'Overlaps with the payroll close; please pick other dates.'),
    ]
    for username, start, end, kind, reason, status, approver, comment in rows:
        decided = status != 'pendiente'
        cursor.execute(
            """
            INSERT INTO vacaciones (empleado_id, fecha_inicio, fecha_fin, dias_solicitados, tipo, motivo,
                                    estado, aprobador_id, fecha_respuesta, comentarios_aprobador)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, IF(%s, NOW(), NULL), %s)
            """,
            (employees[username], start, end, business_days(start, end), kind, reason, status,
             users[approver] if approver else None, decided, comment),
        )


def _seed_tickets(cursor, users: dict[str, int]) -> None:
    rows = [
        # title, description, category, priority, status, requester, assignee, solution
        ('Laptop battery drains quickly',
         'My laptop battery lasts about an hour since last week. Could it be replaced?',
         'ti', 'media', 'abierto', 'employee', None, None),
        ('VPN disconnects every hour',
         'The VPN drops roughly every hour and I lose my remote session.',
         'ti', 'alta', 'en_proceso', 'employee', 'support', None),
        ('Update the onboarding checklist form',
         'The onboarding checklist in Documents still lists the old badge process.',
         'administrativo', 'baja', 'resuelto', 'hr', 'support',
         'Form updated in the Documents section.'),
        ('Air conditioning on the third floor',
         'The meeting room on the third floor is too warm in the afternoons.',
         'mantenimiento', 'media', 'abierto', 'admin', None, None),
    ]
    ticket_ids = {}
    for title, description, category, priority, status, requester, assignee, solution in rows:
        resolved = status in ('resuelto', 'cerrado')
        cursor.execute(
            """
            INSERT INTO tickets (titulo, descripcion, categoria, prioridad, estado, solicitante_id,
                                 asignado_a, fecha_actualizacion, fecha_resolucion, solucion)
            VALUES (%s, %s, %s, %s, %s, %s, %s, IF(%s, NOW(), NULL), IF(%s, NOW(), NULL), %s)
            """,
            (title, description, category, priority, status, users[requester],
             users[assignee] if assignee else None, status != 'abierto', resolved, solution),
        )
        ticket_ids[title] = cursor.lastrowid
    vpn = ticket_ids['VPN disconnects every hour']
    cursor.executemany(
        "INSERT INTO ticket_comentarios (ticket_id, usuario_id, comentario) VALUES (%s, %s, %s)",
        [
            (vpn, users['support'], 'I am checking the VPN logs. Which client version do you have?'),
            (vpn, users['employee'], 'Version 5.2.1, on Windows 11.'),
        ],
    )


def _seed_announcements(cursor, users: dict[str, int], today: date) -> None:
    rows = [
        # title, content, type, priority, author, days until it expires
        ('Welcome to the new intranet',
         'This portal brings together the employee directory, documents, vacation requests, support '
         'tickets and an assistant that can do most of it for you. Ask it in English or Spanish.',
         'general', 'alta', 'admin', 30),
        ('Scheduled maintenance this weekend',
         'The intranet will be offline on Saturday from 22:00 to 02:00 for maintenance.',
         'comunicado', 'media', 'admin', 7),
        ('Year-end team lunch',
         'Join us for the year-end lunch in the main cafeteria. Please confirm with HR by Friday.',
         'evento', 'media', 'hr', 20),
        ('Plan your January time off',
         'Please submit vacation requests for January before the 20th so teams can plan coverage.',
         'general', 'baja', 'hr', 25),
    ]
    cursor.executemany(
        """
        INSERT INTO anuncios (titulo, contenido, tipo, prioridad, autor_id, fecha_expiracion)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        [(title, content, kind, priority, users[author], today + timedelta(days=days))
         for title, content, kind, priority, author, days in rows],
    )


def _seed_documents(cursor, users: dict[str, int]) -> None:
    rows = []
    for title, description, category, filename, uploader in DEMO_DOCUMENTS:
        path = DEMO_FILES / filename
        # Stored relative to the repository root, like uploads (static/uploads/...).
        rows.append((title, description, category, filename, path.relative_to(ROOT).as_posix(),
                     path.stat().st_size, 'txt', users[uploader]))
    cursor.executemany(
        """
        INSERT INTO documentos (titulo, descripcion, categoria, nombre_archivo, ruta_archivo,
                                tamanio, tipo_archivo, subido_por)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        rows,
    )


def seed_into(cursor) -> bool:
    """Seed the demo data with ``cursor``, without committing. False if the database has users."""
    cursor.execute("SELECT EXISTS(SELECT 1 FROM usuarios)")
    if cursor.fetchone()[0]:
        return False
    today = date.today()
    rng = random.Random(RANDOM_SEED)
    departments = _seed_departments(cursor)
    users, employees = _seed_people(cursor, departments)
    _seed_vacations(cursor, users, employees, today)
    _seed_tickets(cursor, users)
    _seed_announcements(cursor, users, today)
    _seed_documents(cursor, users)
    seed_clients(cursor)
    seed_collections(cursor, rng, users['admin'])
    seed_ml(cursor, rng)
    return True


def seed_demo(db_name: str | None = None) -> None:
    """Load the demo data into ``db_name`` (default DB_NAME) when it has no users yet."""
    from scripts.bootstrap import connect, database_name

    name = database_name(db_name)
    connection = connect(name)
    try:
        seeded = seed_into(connection.cursor())
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    if seeded:
        logger.info('Demo data loaded into %s (users: %s)', name, ', '.join(u[0] for u in DEMO_USERS))
    else:
        logger.info('Demo data skipped: %s already has users', name)


if __name__ == '__main__':
    from dotenv import load_dotenv

    load_dotenv()
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    seed_demo()
