# 0008. Test the real app without MySQL

Date: 2026-12-09. Status: accepted.

## Context

The translation tests (`tests/test_i18n.py`) were written before the
database test fixtures (`tests/conftest.py`) existed, and they need no
database. The real app imports without connecting to MySQL if given a test
secret. Both kinds of tests must still run together in one pytest process.

## Decision

Import the real app under a guard that fails if the MySQL pool is constructed.
Use local stubs only where an actual request would query data; exercise real
routing, CSRF, sessions, Flask-Babel, and rendering. Compile the catalog into
a temporary test directory and restore the extension's original catalog
configuration afterward. Match the test database name of `tests/conftest.py`
at first import so the two suites do not select different databases.

## Alternatives

- Recreate the Flask app and route registration by hand.
- Use the database-backed fixtures of `tests/conftest.py`, or depend on an
  existing .mo file.

## Consequences

The targeted suite runs on a clean checkout without MySQL or Docker and
catches wiring defects, but cannot replace the integrated DB and browser smoke
tests. No generated catalog is committed.
