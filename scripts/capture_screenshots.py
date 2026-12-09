"""Capture the README screenshots from a running local app.

Local only, not part of CI. Start the app first (`docker compose up --build`),
then, from the repository root:

    pip install -r requirements-powerbi.txt      # Playwright
    python -m playwright install chromium
    python -m scripts.capture_screenshots

It signs in through the real login form and writes PNG files to screenshots/:
dashboard, employee directory, vacations and tickets in English, and the
dashboard in Spanish after clicking the language switch.

The chat shots (a vacation request, the Confirm card, the done message) need
the app to run with LLM_API_KEY set: mock mode never calls a tool. The script
asks the app (/chatbot/status) and skips them in mock mode. Confirming writes
one real vacation request into the local database.

The login form allows 5 posts per minute per address, so logins are spaced out.
"""

import argparse
import os
import sys
import time
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

VIEWPORT = {'width': 1440, 'height': 900}
LOGIN_SPACING_SECONDS = 15
CHAT_TIMEOUT_MS = 120_000

_last_login = 0.0


def login(page: Page, base_url: str, username: str, password: str) -> None:
    """Sign in with the login form; wait out the rate limit if it answers 429."""
    global _last_login
    for attempt in range(2):
        wait = LOGIN_SPACING_SECONDS - (time.monotonic() - _last_login)
        if wait > 0:
            time.sleep(wait)
        page.goto(f'{base_url}/auth/login')
        page.fill('#username', username)
        page.fill('#password', password)
        with page.expect_response(lambda r: r.url.endswith('/auth/login')
                                  and r.request.method == 'POST') as posted:
            page.click('form button[type=submit]')
        _last_login = time.monotonic()
        if posted.value.status != 429:
            break
        if attempt == 0:
            print('Login rate limit reached; waiting 65 s.')
            time.sleep(65)
    page.wait_for_url('**/dashboard', timeout=15_000)


def shoot(page: Page, out: Path, name: str, path: str | None = None, base_url: str = '') -> None:
    if path is not None:
        page.goto(f'{base_url}{path}')
    page.wait_for_load_state('networkidle')
    target = out / f'{name}.png'
    page.screenshot(path=str(target))
    print(f'saved {target}')


def llm_configured(page: Page, base_url: str) -> bool:
    response = page.request.get(f'{base_url}/chatbot/status')
    return response.ok and response.json().get('llm_config', {}).get('api_configured', False)


def capture_chat(page: Page, base_url: str, out: Path) -> None:
    """Ask for a vacation in the chat, capture the Confirm card, confirm, capture the result."""
    # Start from an empty conversation so the shot shows only this request.
    page.evaluate("() => AIntranet.postJSON('/chatbot/new-session', {})")
    page.reload()
    page.wait_for_load_state('networkidle')

    start = date.today() + timedelta(days=30)
    start += timedelta(days=(7 - start.weekday()) % 7)  # next Monday
    end = start + timedelta(days=4)
    message = (f'Please request a vacation for me from {start.isoformat()} '
               f'to {end.isoformat()}. Reason: family trip.')

    page.click('#chatbot-button')
    page.fill('#chatbot-input', message)
    page.click('#chatbot-send')
    card = page.locator('.chatbot-pending-action').first
    card.wait_for(timeout=CHAT_TIMEOUT_MS)
    page.wait_for_timeout(500)
    shoot(page, out, 'chat-confirm')

    card.locator('.chatbot-pending-controls button').first.click()
    card.wait_for(state='detached', timeout=30_000)
    page.wait_for_timeout(500)
    shoot(page, out, 'chat-done')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--base-url', default='http://localhost:5050')
    parser.add_argument('--out', default='screenshots', type=Path)
    parser.add_argument('--password', default=os.environ.get('DEMO_PASSWORD') or 'demo1234')
    parser.add_argument('--skip-chat', action='store_true', help='never take the chat shots')
    args = parser.parse_args()
    base_url = args.base_url.rstrip('/')
    args.out.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()

        def new_page() -> Page:
            context = browser.new_context(
                viewport=VIEWPORT, locale='en-US',
                extra_http_headers={'Accept-Language': 'en-US,en;q=0.9'},
            )
            return context.new_page()

        # English pages, as admin (sees every menu).
        page = new_page()
        login(page, base_url, 'admin', args.password)
        shoot(page, args.out, 'dashboard', '/dashboard', base_url)
        shoot(page, args.out, 'employees', '/employees/', base_url)
        shoot(page, args.out, 'vacations', '/vacations/', base_url)
        shoot(page, args.out, 'tickets', '/tickets/', base_url)

        # Same dashboard after the language switch in the navbar.
        page.goto(f'{base_url}/dashboard')
        page.click('nav a[hreflang="es"]')
        page.wait_for_url('**/dashboard')
        shoot(page, args.out, 'dashboard-es')
        page.context.close()

        # Chat flow, as an employee asking for time off.
        if args.skip_chat:
            print('Chat shots skipped (--skip-chat).')
        else:
            page = new_page()
            login(page, base_url, 'employee', args.password)
            if llm_configured(page, base_url):
                capture_chat(page, base_url, args.out)
            else:
                print('Chat shots skipped: the app runs in mock mode (no LLM_API_KEY).')
            page.context.close()

        browser.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
