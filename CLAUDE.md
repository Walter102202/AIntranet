# CLAUDE.md

Map of the code for AI assistants. **Read `AGENTS.md` first**: it has the
working rules (decision rule, bugs rule, language rule, chat agent rules) and
how to run the app and the tests.

## Project

AIntranet is a corporate intranet in Flask with a chat agent that acts on the
user's behalf (vacations, tickets, announcements, collections lookups) with
the user's permissions, and can optionally analyze Power BI reports with
vision. It is a prototype, not production-ready. The UI is in English and
Spanish.

## Stack

| Part | Technology |
|---|---|
| Backend | Python 3.12, Flask 3.0 |
| Database | MySQL 8.4 (`utf8mb4_unicode_ci`) |
| UI | Jinja2, vanilla JS, Flask-Babel (English source, Spanish catalog) |
| Chat agent | Any OpenAI-compatible API (function calling); mock mode without a key |
| Auth | Flask sessions; OAuth with Microsoft or Google (optional) |
| Power BI screenshots | Playwright (optional, `requirements-powerbi.txt`) |
| Tests | pytest on a real MySQL, scripted fake LLM; GitHub Actions |
| Local run | Docker Compose (`db` on 127.0.0.1:3307, `app` on 127.0.0.1:5050) |

## Layout

```
app.py                  Flask app: blueprints, CSRF, rate limits, error pages, dashboard
config.py               Settings from the environment (DB_*, LLM_*, OAuth, ...)
database.py             MySQL connection pool, execute_query / execute_many
models.py               Data access, Active Record style with static methods
audit.py                log_action() into audit_log
modules/                One Flask blueprint per area
  auth/                 /auth: login, logout, OAuth, user admin
  employees/            /employees: directory
  vacations/            /vacations: requests and approvals
  documents/            /documents: uploads and downloads
  announcements/        /announcements
  tickets/              /tickets: support tickets and comments
  cobranzas/            /cobranzas: collections and ML results
  kpis/                 /kpis: Power BI reports
  chatbot/              /chatbot: chat API
    routes.py           Chat loop: history, model call, tool calls
    llm_client.py       LLMClient (OpenAI-compatible), MockLLMClient, system prompt
    tools.py            Tool definitions and their execution
    models.py           ChatbotSession, ChatbotMessage, ChatbotAction
    screenshot_service.py  Power BI screenshots (Playwright, imported lazily)
templates/, static/     Jinja templates per module; css and js
scripts/                python -m scripts.<name>: bootstrap, seed_demo, init_db, seeds, legacy migrations
sql/                    Schema files (structure only, idempotent); sql/migrations/ for old databases
tests/                  pytest suite; conftest.py fixtures, fakes.py (ScriptedLLMClient)
docs/                   Guides (OAuth, Power BI) and docs/decisions/
```

## Database

`scripts/bootstrap.py` loads, in order:

- `sql/schema.sql`: `usuarios`, `departamentos`, `empleados`, `vacaciones`,
  `documentos`, `anuncios`, `tickets`, `ticket_comentarios`, `audit_log`.
- `sql/chatbot_schema.sql`: `chatbot_sessions`, `chatbot_messages`
  (role `user`/`assistant`/`system`/`tool`), `chatbot_actions`.
- `sql/cobranzas_schema.sql`: `clientes`, `facturas`, `pagos`,
  `pago_facturas`, `cobranza_seguimientos`, `cobranza_alertas`; views
  `v_cartera_cliente`, `v_antiguedad_saldos`.
- `sql/ml_results_schema.sql`: `ml_modelos`, `ml_ejecuciones`,
  `ml_kdd_proceso`, `ml_resultados_cliente`, `ml_metricas_modelo`,
  `ml_comparaciones`, `ml_features`; three `v_ml_*` views.
- `sql/powerbi_reports.sql`: `powerbi_reports`.

Table, column and enum names are Spanish and stay that way. Demo data comes
from `scripts/seed_demo.py` (English, only into a database with no users).

## Roles

| Role (`usuarios.rol`) | Can |
|---|---|
| `admin` | Everything: users, announcements, statistics |
| `rrhh` | Vacations and employees, collections lookups |
| `soporte` | Tickets, collections lookups |
| `empleado` | Own requests and company information |

## Chat agent

1. The browser posts to `/chatbot/chat`.
2. The route loads or creates the user's chat session and its history.
3. It builds the system prompt with the user's context
   (`LLMClient.build_system_message`) and the tools offered to the user's role.
4. It calls the model; for each tool call it runs the tool (read tools) or
   stores a pending action that the user must confirm (write tools), feeds
   the results back, and repeats, up to 5 rounds.
5. It saves and returns the answer.

The role table in `modules/chatbot/permissions.py` decides which tools a role
is offered and may execute; write tools are listed in `ACTION_TOOLS` in
`modules/chatbot/actions.py`. Tool groups:

- Everyone: read employees, departments, documents, announcements, own
  vacations and tickets; request a vacation; create a ticket.
- `admin`, `rrhh`: all vacations, approve or reject them.
- `admin`, `soporte`: all tickets, update their status, assign them.
- `admin`: create users and announcements, system statistics.
- `admin`, `rrhh`, `soporte`: collections lookups (clients, debt, invoices,
  balance aging, weighted delay, dashboard).
- Power BI (list, analyze with vision, filters): only with
  `POWERBI_ENABLED=true`.

To add a tool: define `_x_tool()` (OpenAI schema) and `_execute_x()` in
`tools.py`, add it to the dispatch in `execute_tool()`, give it a role set in
`permissions.py`, and, if it writes, add it to `ACTION_TOOLS` with a
`describe_action` line.

Model settings (environment): `LLM_API_KEY` (empty: mock mode), `LLM_API_BASE`,
`LLM_MODEL`, `LLM_MAX_TOKENS`, `LLM_TEMPERATURE`, and for GPT-5.1 models
`LLM_VERBOSITY`, `LLM_REASONING_EFFORT`, `LLM_VISION_REASONING_EFFORT`.
See `.env.example`.

## Code conventions

- New code, comments and docstrings in English. Existing Spanish comments
  stay; identifiers and database names stay as they are.
- User-facing strings go through `_()` (see the language rule in AGENTS.md).
- Imports: standard library, third party, local.
- Models: static methods that call `execute_query`; it returns a list of
  dicts for `SELECT`, the last row id for writes, and `None` on a database
  error (logged). Check for `None`.
- Routes: one blueprint per module, `@login_required` from
  `modules.auth.routes` (`modules/chatbot/routes.py` has its own JSON
  version). Every POST needs a CSRF token.
- Tools and JSON APIs return `{'success': bool, 'data' | 'error': ...}`.

## Commands

```bash
docker compose up --build                 # app on http://localhost:5050, demo users
docker compose up -d db                   # only MySQL, for tests or a local app
pybabel compile -d translations           # Spanish catalog (Docker and CI compile it themselves)
python -m scripts.bootstrap               # schema + demo data into DB_NAME
python -m scripts.bootstrap --no-demo     # schema only
python -m scripts.init_db                 # non-demo database with one admin (ADMIN_PASSWORD)
python -m pytest -q                       # tests (see AGENTS.md for the environment)
```

## Further docs

- `README.md`: overview and quickstart.
- `docs/OAUTH_SETUP.md`: Microsoft and Google sign-in.
- `docs/POWERBI_VISION_README.md`, `docs/POWERBI_FILTERS_GUIDE.md`: Power BI vision and filters.
- `docs/decisions/`: why things are the way they are.
