"""Settings that keep a local run safe."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _secret_key_in_a_fresh_process() -> str:
    env = {k: v for k, v in os.environ.items() if k != 'SECRET_KEY'}
    env['FLASK_ENV'] = 'development'
    out = subprocess.run(
        [sys.executable, '-c', 'from config import Config; print(Config.SECRET_KEY)'],
        cwd=ROOT, env=env, capture_output=True, text=True, check=True,
    )
    return out.stdout.strip()


def test_development_without_secret_key_gets_a_random_one():
    """A constant key in a public repo lets anyone who can reach the app sign a session cookie."""
    first, second = _secret_key_in_a_fresh_process(), _secret_key_in_a_fresh_process()

    assert len(first) >= 32
    assert first != second


def test_csrf_token_lasts_as_long_as_the_session():
    """The chat page stays open for hours; a token that expires after one hour breaks every chat POST."""
    from config import Config

    assert Config.WTF_CSRF_TIME_LIMIT is None
