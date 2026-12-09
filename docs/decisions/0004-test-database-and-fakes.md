# 0004. Test database lifecycle and the no-real-model guard

Date: 2026-12-09. Status: accepted.

## Context

Tests run against a real MySQL, the engine the app uses, with one database
per parallel run (`TEST_DB_NAME`), and every test starts from the demo data. Resetting with
`TRUNCATE` on 26 tables took 0.65 to 0.95 s per test on Docker Desktop. Two
root scripts moved into `tests/` printed results instead of asserting.

## Decision

- The test session drops and recreates `TEST_DB_NAME`, then loads the schema,
  so the test schema always matches the files. To protect real data, the name
  must contain `test`, otherwise pytest stops before touching anything.
- `reset_db()` deletes every row, restarts `AUTO_INCREMENT` at 1 only where
  it moved, and reseeds on the same connection: same end state as
  `TRUNCATE` plus `seed_demo()`, about 0.33 s instead of 0.8 to 1.1 s.
- Database settings default to the compose database (`127.0.0.1:3307`,
  `root`/`aintranet`); explicit environment variables win.
- `LLM_API_KEY` is blanked for the session and an autouse fixture makes any
  call to `LLMClient.chat_completion` / `chat_completion_with_vision` fail
  the test, so no test can reach a real model even with a key in `.env`.
- The two moved root scripts are rewritten as real tests of
  `ChatbotMessage.create` on MySQL instead of being deleted: the behavior
  they described (role normalization, the `tool` role) is worth keeping.

## Alternatives

- Wrap each test in a transaction and roll back: the app commits on its own
  pooled connections, so this would need deep changes to `database.py`.
- Keep `TRUNCATE`: simplest, about 2.5 times slower across the suite.

## Consequences

A test can rely on ids (admin is user 1, hr 2, support 3, employee 4) and on
the seeded numbers. Adding a table means adding it to
`scripts.bootstrap.TABLES`; `test_tables_lists_every_base_table_once` fails
until you do.
