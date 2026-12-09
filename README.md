# AIntranet

**Prototype, not production-ready.**

[![tests](https://github.com/Walter102202/AIntranet/actions/workflows/tests.yml/badge.svg)](https://github.com/Walter102202/AIntranet/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

## The problem

Employees lose time finding information and filing requests across separate
tools: the directory in one place, time off in another, IT support in a third.

A chat agent could do this work for them. But an agent that changes company
data brings two risks:

- **It can act alone.** A misread request, an invented tool call or an
  instruction hidden in text the agent reads turns into a change nobody
  approved.
- **It can act beyond the user's role.** The model does not know that an
  employee may not approve vacations or read client debt.

## The solution

AIntranet is a company intranet in English and Spanish with a chat agent. The
agent answers questions and files requests with the user's own permissions,
and asks before every change.

Ask it to "request a vacation from January 11 to 15". It prepares the request
and shows **Confirm** and **Cancel**. Nothing is written until you press
Confirm. An employee's agent is not offered the tools to approve vacations or
look up client debt, and if the model calls one anyway, the server refuses to
run it.

The intranet has an employee directory, vacations, documents, announcements,
support tickets and collections (clients, invoices, balance aging, model
results). Optionally, the agent can read Power BI reports with a vision model.

![Dashboard](screenshots/dashboard.png)

| Employee directory | Vacation requests with approvals |
|---|---|
| ![Employee directory](screenshots/employees.png) | ![Vacation requests](screenshots/vacations.png) |
| **Support tickets** | **The dashboard after switching to Spanish** |
| ![Support tickets](screenshots/tickets.png) | ![Dashboard in Spanish](screenshots/dashboard-es.png) |

<!-- Chat agent shots go here: screenshots/chat-confirm.png (the request and its
Confirm card) and screenshots/chat-done.png (the done message).
`python -m scripts.capture_screenshots` takes them when the app runs with LLM_API_KEY. -->

## Quickstart

You need Docker with Compose 2.24 or later.

```bash
git clone https://github.com/Walter102202/AIntranet.git
cd AIntranet
docker compose up --build
```

Open http://localhost:5050. On first start the app creates the database and
four demo users, one per role:

| User | Role | What the agent can do for this user |
|---|---|---|
| `employee` | Employee | Look up people, departments, documents and announcements; see own vacations and tickets; request a vacation; open a ticket |
| `hr` | HR | Everything `employee` can, plus see, approve and reject all vacations, and look up collections |
| `support` | Support | Everything `employee` can, plus see all tickets, change their status, assign them, and look up collections |
| `admin` | Admin | Everything above, plus create users and announcements, and see system statistics |

The password for all four is `demo1234`, or the value of `DEMO_PASSWORD` in
`.env`. These accounts are for local use only.

**Chat agent.** Without a key the chat runs in mock mode: it answers with a
placeholder and calls no tools. To use a real model, create a `.env` file
next to `docker-compose.yml`:

```bash
LLM_API_KEY=your-key
# Optional. Any OpenAI-compatible endpoint works; the model must support function calling.
LLM_API_BASE=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

Then restart the app with `docker compose up -d --force-recreate app`.
`.env.example` lists every setting.

To start over with a fresh database: `docker compose down -v`. Without
`SECRET_KEY` in `.env`, every restart signs everyone out.

## How the agent stays safe

1. **One role table.** `modules/chatbot/permissions.py` says which roles may
   use each tool. The same table decides which tools the model is offered and
   whether a call may go ahead: the chat loop in `modules/chatbot/routes.py`
   refuses a tool outside the user's role before it shows a Confirm card or
   runs a read tool, and `execute_tool` in `modules/chatbot/tools.py` checks
   again before running anything. The checks inside each tool stay as a
   third line.
2. **Confirmation on the server.** The eight write tools (`ACTION_TOOLS` in
   `modules/chatbot/actions.py`) never run from the model's call. The server
   stores a pending action, and the chat shows a card with every argument and
   Confirm and Cancel. Only the owner's Confirm runs it, within 10 minutes.
   One conditional database update claims the action, so a double click or a
   second tab writes once: the late request gets 409, an expired one 410. The
   role is checked again when the action runs. `create_user` never takes a
   password from the model: the account gets a random one, and an admin sets
   the real one in **Users > Edit**. The confirm and cancel endpoints are in
   `modules/chatbot/routes.py`.
3. **CSRF on every POST.** Flask-WTF protects every POST, the chat API
   included (`app.py` has no exemptions). The browser sends the token with
   `AIntranet.postJSON` (`static/js/http.js`).
4. **An audit log.** Every confirmed or cancelled chat action goes to
   `audit_log` (`audit.py`) as `chat_<tool>` (with its arguments and outcome)
   or `chat_cancel_<tool>`, next to the sign-ins, new users, account
   activations and deactivations, and vacation decisions made in the web
   pages. The chat also keeps every tool call in `chatbot_actions` and every
   pending action's decision in `chatbot_pending_actions`. Clearing a chat
   deletes its `chatbot_actions` rows, not the audit log.

Form posts under `/auth` (sign-in, user admin) are limited to 5 per minute
and chat requests to 30 per minute. Docker publishes both ports on 127.0.0.1
only.

## Tests

```bash
docker compose up -d db
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

Tests run against the MySQL from `docker-compose.yml` (127.0.0.1:3307), in a
database named by `TEST_DB_NAME` (default `intranet_test`) that each run drops
and recreates. The chat tests use a scripted fake model; no test calls a real
one. GitHub Actions runs the same suite on every push and pull request, then
checks the pinned dependencies for known vulnerabilities with `pip-audit`
(`.github/workflows/tests.yml`).

## Known limitations

- MySQL only.
- Microsoft and Google sign-in and Power BI vision are optional and off by
  default. Tests cover their settings and helpers (unconfigured sign-in,
  Microsoft scopes, Power BI filters), not a real sign-in or a real report.
  The sign-in buttons show on the login page even when they are not set up;
  they then say so.
- One company per installation.
- No production hardening: the Docker setup runs Flask's development server
  in debug mode, and there is no HTTPS setup, backups or secrets management.
- Database tables, columns and stored values have Spanish names
  (`vacaciones`, `rol`, `pendiente`). The UI translates them.

## More docs

- [`AGENTS.md`](AGENTS.md): how to work on the code, run the app without
  Docker, and add a tool.
- [`CLAUDE.md`](CLAUDE.md): map of the code.
- [`docs/decisions/`](docs/decisions/): why things are the way they are.
- [`docs/OAUTH_SETUP.md`](docs/OAUTH_SETUP.md),
  [`docs/POWERBI_VISION_README.md`](docs/POWERBI_VISION_README.md),
  [`docs/POWERBI_FILTERS_GUIDE.md`](docs/POWERBI_FILTERS_GUIDE.md):
  Microsoft and Google sign-in, Power BI reports and their filters.

## License

MIT. See [`LICENSE`](LICENSE).
