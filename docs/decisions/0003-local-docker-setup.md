# 0003. Local Docker setup: localhost-only ports, shared MySQL, non-root image

Date: 2026-12-09. Status: accepted.

## Context

`docker compose up` starts MySQL on host port 3307 and the app on 5050. The app runs Flask in development mode inside the
container, which enables the Werkzeug debugger (it can run code). Several
clones of the repository, worked on in parallel, share one MySQL container.

## Decision

- Publish both ports on `127.0.0.1` only (`127.0.0.1:3307`, `127.0.0.1:5050`),
  so neither the debugger nor the local root password is reachable from the
  network.
- Name the compose project `aintranet` (`name:` in `docker-compose.yml`), so
  `docker compose up -d db` from any clone reuses the same container and
  volume instead of starting a second MySQL on the same port.
- The image runs as a non-root user, installs `requirements.txt` only, and
  leaves `.env`, `.git`, tests and docs out (`.dockerignore`).
- `.env` is optional (`env_file` with `required: false`); the database
  settings always come from the compose file, so a `.env` written for running
  outside Docker cannot break the container.
- `.env.example` leaves `LLM_API_KEY` empty: the old placeholder value was
  non-empty, which turned off mock mode and made the chat fail on a fresh copy.

## Alternatives

- `5050:5000`, with no host address: binds to all interfaces.
- Per-clone project names (the default): each clone would try to start its
  own MySQL on port 3307.

## Consequences

The demo is reachable only from the machine running it. To reach it from
another device, change the port mapping deliberately.
