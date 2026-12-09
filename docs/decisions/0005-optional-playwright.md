# 0005. Playwright is optional: lazy import in screenshot_service.py

Date: 2026-12-09. Status: accepted.

## Context

Power BI vision is optional and off by default, so Playwright moved out of
`requirements.txt` into `requirements-powerbi.txt`. But
`modules/kpis/routes.py` imports
`ScreenshotService` at module level, and `modules/chatbot/screenshot_service.py`
imported Playwright at module level, so without Playwright the whole app
failed to import: Docker and CI would break. At the time, another change in
progress was translating that file's user-facing strings.

## Decision

Move the Playwright import inside `ScreenshotService.capture_powerbi_report`,
its only user, in a separate commit that touches no user-facing string.
Without Playwright that call raises `ImportError`, which both callers already
turn into an error response. Tests check that the app imports with
Playwright blocked. In the same file, a bug the existing tests caught was
fixed in its own commit: empty filters added `&filter=` to the URL.

## Alternatives

- Keep Playwright in `requirements.txt`: Power BI is not really optional, and
  the image keeps a dependency it never uses.
- Make `modules/kpis/routes.py` import lazily instead: two call sites
  (`kpis` and `tools.py`) would need care instead of one.

## Consequences

`pip install -r requirements.txt` is enough to run everything except Power BI
screenshots. Enabling them needs `requirements-powerbi.txt` and
`python -m playwright install chromium`.
