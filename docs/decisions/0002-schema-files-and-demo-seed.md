# 0002. Schema files hold structure only; demo data seeds only an empty database

Date: 2026-12-09. Status: accepted.

## Context

`scripts.bootstrap.bootstrap()` runs on every start of the Docker app, so it
must be idempotent, and a fresh install should need no migration. Before this change the schema files mixed
structure and rows: `schema.sql` inserted Spanish departments and two
announcements whose author (`autor_id = 1`) did not exist yet,
`cobranzas_schema.sql` inserted two clients, and `ml_results_schema.sql` used
plain `CREATE TABLE`, `CREATE INDEX` and `CREATE VIEW`, so loading the files
twice failed or duplicated rows.

## Decision

- Schema files (`sql/*.sql`) are structure only and idempotent:
  `CREATE TABLE IF NOT EXISTS`, indexes declared inside the table (MySQL has
  no `CREATE INDEX IF NOT EXISTS`), `CREATE OR REPLACE VIEW`, no `USE`.
  Every migration is folded in; `sql/migrations/` keeps the old files for
  databases created before 2026-12-09. Verified with `SHOW CREATE TABLE` /
  `SHOW CREATE VIEW`: all 31 objects match (old files + migrations).
- All rows, departments included, come from `scripts/seed_demo.py`, in
  English, in one transaction.
- `seed_demo()` runs only on a database with no users. That makes it
  idempotent and guarantees it never mixes demo accounts into real data.
- The collections and ML seeds take the caller's cursor and a
  `random.Random(2026)`, so every reset gives the same numbers and tests can
  rely on them.
- `scripts/init_db.py` (non-demo install) requires `ADMIN_PASSWORD`; the old
  hard-coded default admin password is gone.

## Alternatives

- Keep departments in `schema.sql` with `INSERT IGNORE` and fixed ids: they
  are reference data, but then truncating tables in tests would need a second
  source to restore them. One seed function is simpler.
- Re-seed on every start (drop the demo data first): always fresh, but it
  would erase what a visitor did between `docker compose up` runs.
- Upsert each demo user (reset its password every start): handy if
  `DEMO_PASSWORD` changes, but the rest of the seed would still need a
  "seeded already?" check.

## Consequences

`docker compose up` keeps the visitor's changes across restarts. To start
over: `docker compose down -v`. A database that already has users never gets
demo data; use `python -m scripts.seed_cobranzas_data` /
`seed_ml_data` to regenerate those two areas alone.
