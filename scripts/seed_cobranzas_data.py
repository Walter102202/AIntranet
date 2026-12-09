"""Sample collections (cobranzas) data: clients, invoices, payments, follow-ups, alerts.

Used by scripts/seed_demo.py on its own transaction. Run alone, from the
repository root, to regenerate the collections data of an existing database:

    python -m scripts.seed_cobranzas_data

Running alone deletes the existing invoices, payments, follow-ups and alerts
first, keeps the clients, and adds the sample clients when there are none.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

# Sample clients. Codes are stable so the ML seed can reference them.
DEMO_CLIENTS = [
    # (codigo, razon_social, rfc, email, telefono, contacto_nombre, limite_credito, dias_credito)
    ('CLI001', 'Example Industries S.A. de C.V.', 'EEJ123456ABC', 'billing@example-industries.test',
     '555-123-4567', 'Laura Gomez', 50000.00, 30),
    ('CLI002', 'North Distribution S.A.', 'CNO789012DEF', 'payments@north-distribution.test',
     '555-987-6543', 'Mark Rivera', 100000.00, 45),
    ('CLI003', 'Blue Harbor Logistics', 'BHL240115GH1', 'ap@blueharbor.test',
     '555-222-1100', 'Nina Park', 75000.00, 30),
    ('CLI004', 'Summit Foods', 'SFO190320JK2', 'finance@summitfoods.test',
     '555-333-4400', 'Omar Haddad', 40000.00, 15),
    ('CLI005', 'Green Valley Retail', 'GVR210707LM3', 'accounts@greenvalley.test',
     '555-444-5500', 'Grace Liu', 120000.00, 60),
]

# Children before parents.
COLLECTIONS_TABLES = ['cobranza_alertas', 'cobranza_seguimientos', 'pago_facturas', 'pagos', 'facturas']


def seed_clients(cursor) -> None:
    """Insert the sample clients."""
    cursor.executemany(
        """
        INSERT INTO clientes
            (codigo, razon_social, rfc, email, telefono, contacto_nombre, limite_credito, dias_credito)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        DEMO_CLIENTS,
    )


def get_clients(cursor) -> list[dict]:
    cursor.execute("SELECT id, codigo, razon_social FROM clientes WHERE activo = 1 ORDER BY id")
    return [dict(zip(('id', 'codigo', 'razon_social'), row)) for row in cursor.fetchall()]


def seed_invoices(cursor, rng: random.Random, clients: list[dict]) -> list[dict]:
    """5 to 10 invoices per client, issued in the last 180 days, due 30 days later."""
    invoices = []
    statuses = ['pendiente', 'parcial', 'pagada', 'vencida']
    now = datetime.now()
    for client in clients:
        for i in range(rng.randint(5, 10)):
            number = f"FAC-{client['codigo']}-{now.year}-{i + 1:04d}"
            issued = now - timedelta(days=rng.randint(1, 180))
            due = issued + timedelta(days=30)
            subtotal = round(rng.uniform(5000, 100000), 2)
            tax = round(subtotal * 0.16, 2)
            total = round(subtotal + tax, 2)
            status = rng.choice(statuses)
            if status == 'pagada':
                balance = 0
            elif status == 'parcial':
                balance = round(total * rng.uniform(0.3, 0.7), 2)
            else:
                balance = total
            # A pending or partly paid invoice past its due date is overdue.
            if due < now and status in ('pendiente', 'parcial'):
                status = 'vencida'
            cursor.execute(
                """
                INSERT INTO facturas
                    (numero_factura, cliente_id, fecha_emision, fecha_vencimiento,
                     subtotal, iva, total, saldo_pendiente, estado, moneda)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'MXN')
                """,
                (number, client['id'], issued.date(), due.date(), subtotal, tax, total, balance, status),
            )
            invoices.append({
                'id': cursor.lastrowid,
                'numero': number,
                'cliente_id': client['id'],
                'total': total,
                'saldo_pendiente': balance,
                'estado': status,
            })
    return invoices


def _by_client(invoices: list[dict]) -> dict[int, list[dict]]:
    grouped: dict[int, list[dict]] = {}
    for invoice in invoices:
        grouped.setdefault(invoice['cliente_id'], []).append(invoice)
    return grouped


def seed_payments(cursor, rng: random.Random, clients: list[dict], invoices: list[dict]) -> int:
    """2 to 5 payments per client in the last 120 days, each applied to 1 to 3 invoices."""
    methods = ['efectivo', 'transferencia', 'cheque', 'tarjeta']
    by_client = _by_client(invoices)
    now = datetime.now()
    count = 0
    applications = []
    for client in clients:
        client_invoices = by_client.get(client['id'])
        if not client_invoices:
            continue
        for i in range(rng.randint(2, 5)):
            number = f"PAG-{client['codigo']}-{now.year}-{i + 1:04d}"
            amount = round(rng.uniform(10000, 80000), 2)
            cursor.execute(
                """
                INSERT INTO pagos (numero_pago, cliente_id, fecha_pago, monto, metodo_pago, referencia)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (number, client['id'], (now - timedelta(days=rng.randint(1, 120))).date(), amount,
                 rng.choice(methods), f"REF-{rng.randint(100000, 999999)}"),
            )
            payment_id = cursor.lastrowid
            count += 1
            remaining = amount
            for invoice in rng.sample(client_invoices, min(rng.randint(1, 3), len(client_invoices))):
                if remaining <= 0:
                    break
                applied = min(remaining, invoice['saldo_pendiente'])
                applications.append((payment_id, invoice['id'], applied))
                remaining -= applied
    if applications:
        cursor.executemany(
            "INSERT INTO pago_facturas (pago_id, factura_id, monto_aplicado) VALUES (%s, %s, %s)",
            applications,
        )
    return count


def seed_follow_ups(cursor, rng: random.Random, clients: list[dict], invoices: list[dict], user_id: int) -> int:
    """3 to 8 collection follow-ups per client in the last 90 days, done by ``user_id``."""
    contact_types = ['llamada', 'email', 'whatsapp', 'visita']
    outcomes = ['contactado', 'no_contesta', 'promesa_pago', 'rechaza_pago', 'pago_realizado']
    outcome_notes = {
        'contactado': 'Reached the contact',
        'no_contesta': 'No answer',
        'promesa_pago': 'Promised to pay',
        'rechaza_pago': 'Refused to pay',
        'pago_realizado': 'Payment made',
    }
    by_client = _by_client(invoices)
    now = datetime.now()
    rows = []
    for client in clients:
        client_invoices = by_client.get(client['id'])
        if not client_invoices:
            continue
        for i in range(rng.randint(3, 8)):
            outcome = rng.choice(outcomes)
            promise_date = promised_amount = None
            if outcome == 'promesa_pago':
                promise_date = (now + timedelta(days=rng.randint(5, 30))).date()
                promised_amount = round(rng.uniform(10000, 50000), 2)
            rows.append((
                client['id'],
                rng.choice(client_invoices)['id'],
                rng.choice(contact_types),
                now - timedelta(days=rng.randint(1, 90)),
                outcome,
                promise_date,
                promised_amount,
                (now + timedelta(days=rng.randint(3, 15))).date(),
                user_id,
                f"Follow-up {i + 1}: {outcome_notes[outcome]}",
            ))
    if rows:
        cursor.executemany(
            """
            INSERT INTO cobranza_seguimientos
                (cliente_id, factura_id, tipo_contacto, fecha_contacto, resultado,
                 fecha_promesa_pago, monto_prometido, proximo_seguimiento, realizado_por, notas)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            rows,
        )
    return len(rows)


def seed_alerts(cursor, rng: random.Random, invoices: list[dict]) -> int:
    """One alert for each of up to 10 overdue invoices."""
    overdue = [invoice for invoice in invoices if invoice['estado'] == 'vencida']
    rows = [
        (invoice['cliente_id'], invoice['id'], 'vencida',
         f"Invoice {invoice['numero']} is overdue with a balance of ${invoice['saldo_pendiente']:,.2f}",
         rng.choice([True, False]), True)
        for invoice in rng.sample(overdue, min(10, len(overdue)))
    ]
    if rows:
        cursor.executemany(
            """
            INSERT INTO cobranza_alertas (cliente_id, factura_id, tipo_alerta, mensaje, leida, activa)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            rows,
        )
    return len(rows)


def seed_collections(cursor, rng: random.Random, user_id: int) -> dict:
    """Invoices, payments, follow-ups and alerts for every active client."""
    clients = get_clients(cursor)
    invoices = seed_invoices(cursor, rng, clients)
    return {
        'clients': len(clients),
        'invoices': len(invoices),
        'payments': seed_payments(cursor, rng, clients, invoices),
        'follow_ups': seed_follow_ups(cursor, rng, clients, invoices, user_id),
        'alerts': seed_alerts(cursor, rng, invoices),
    }


def main() -> None:
    from dotenv import load_dotenv

    load_dotenv()
    from scripts.bootstrap import connect, database_name

    connection = connect(database_name())
    try:
        cursor = connection.cursor()
        for table in COLLECTIONS_TABLES:
            cursor.execute(f"DELETE FROM {table}")
        cursor.execute("SELECT COUNT(*) FROM clientes")
        if cursor.fetchone()[0] == 0:
            seed_clients(cursor)
        cursor.execute("SELECT id FROM usuarios ORDER BY id LIMIT 1")
        row = cursor.fetchone()
        if row is None:
            raise SystemExit('No users in the database: run python -m scripts.bootstrap first.')
        summary = seed_collections(cursor, random.Random(), row[0])
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    print('Collections data created:', ', '.join(f'{k}={v}' for k, v in summary.items()))


if __name__ == '__main__':
    main()
