# AGENTS.md

Working rules for anyone changing this repository, human or coding agent.
`CLAUDE.md` maps the code; this file says how to work on it.

## Decision rule

When something is unclear, do not stop to ask the maintainer: decide, then
record the decision in `docs/decisions/NNNN-<slug>.md` (context, decision,
alternatives, consequences). Ask the maintainer only when the answer needs their
credentials, their money, or changes what the product is. See
`docs/decisions/0001-record-decisions.md`.

## Bugs rule

A bug you find in code you touch: fix it without asking, failing test first,
one commit per bug. Never weaken or skip a test to get green.

## Language rule

The UI is available in English and Spanish (Flask-Babel). Source strings are
English; Spanish lives in `translations/es/LC_MESSAGES/messages.po`.

- Wrap every user-facing string in `_()`:
  - Python: `from flask_babel import gettext as _`; use `lazy_gettext` for
    module-level constants.
  - Jinja: `{{ _('Save') }}`.
  - JavaScript: `AIntranet.t('key')`, with the key and its English text in
    `JS_STRINGS` in `i18n.py`.
- Add the Spanish translation of every new string to the `.po` file:
  `pybabel extract -F babel.cfg -o messages.pot .`, then
  `pybabel update -i messages.pot -d translations`, fill the `msgstr`, then
  `pybabel compile -d translations`. Compiled `.mo` files are not committed.
- Templates show database enum values (`rrhh`, `pendiente`, ...) through the
  `label` filter: `{{ user.rol|label }}`.
- Text the model reads (system prompt, tool names and descriptions) is
  English. The system prompt tells the model to reply in the user's language.
- Code identifiers, database tables, columns and enum values stay as they are
  (`vacaciones`, `rol`, `pendiente`). New code and comments are in English.

## Chat agent rules

- **Role table.** `modules/chatbot/permissions.py` decides which tools each
  role is offered and which it may execute (`TOOL_ROLES`, `can_use`). Every
  new tool gets its role set there; `execute_tool` refuses anything
  `can_use` rejects. Keep the per-tool checks inside the tools too.
- **Write tools need confirmation.** Every tool that writes goes into
  `ACTION_TOOLS` in `modules/chatbot/actions.py`, with a one-line summary in
  `describe_action`. The server then stores a pending action and only the
  owner's Confirm, within 10 minutes, executes it, once. Never let a write
  tool run straight from the model's call.
- Power BI tools are offered only when `POWERBI_ENABLED=true`.

## Run the app

```bash
docker compose up --build
```

Open http://localhost:5050. On an empty database the app container creates
the schema and four demo users (local only; password `demo1234`, or
`DEMO_PASSWORD`):

| User | Role |
|---|---|
| `admin` | admin |
| `hr` | rrhh |
| `support` | soporte |
| `employee` | empleado |

Without `LLM_API_KEY` the chat answers in mock mode. To use a model, put
`LLM_API_KEY` (and optionally `LLM_API_BASE`, `LLM_MODEL`) in `.env`.
`docker compose down -v` deletes the database to start over.

Without Docker for the app:

```bash
docker compose up -d db
cp .env.example .env
pip install -r requirements.txt
pybabel compile -d translations   # without it, Spanish silently falls back to English
python -m scripts.bootstrap
python app.py                     # http://127.0.0.1:5000
```

## Run the tests

Tests use a real MySQL and a scripted fake LLM; no test calls a real model.

```bash
docker compose up -d db
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

The database settings default to the compose database (`127.0.0.1:3307`,
`root`/`aintranet`). `TEST_DB_NAME` (default `intranet_test`) picks the test
database; the session drops and recreates it, so its name must contain
`test`. When several people or agents run tests at once, give each its own
`TEST_DB_NAME`.

Fixtures (`tests/conftest.py`): `app`, `client` (database reset to the demo
data), `csrf_client` (CSRF on), `login_as(client, username)`, and
`scripted_llm` (a `ScriptedLLMClient` from `tests/fakes.py`: `queue_text`,
`queue_tool_call`, then read `calls`). CI runs the same suite on every push
and pull request (`.github/workflows/tests.yml`).

## Repository layout

- `scripts/`: command-line scripts, run from the repository root as
  `python -m scripts.<name>` (`bootstrap`, `seed_demo`, `init_db`, ...).
- `sql/`: schema files, structure only and idempotent; `sql/migrations/` for
  databases created before a schema change.
- `tests/`, `docs/` (guides and `docs/decisions/`).

To change the schema: edit the base file in `sql/` (keep it idempotent), add
a migration in `sql/migrations/` for existing databases, and add any new
table to `TABLES` in `scripts/bootstrap.py`.

## Never

- Commit real credentials or `.env`. Demo passwords are for local use only.
- Call a real model from a test.
- Show a database enum value or an English-only string in the UI without
  `_()` / `|label`.
