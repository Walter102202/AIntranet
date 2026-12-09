"""Optional dependencies stay optional (D3): the app runs without Playwright.

Playwright is only in requirements-powerbi.txt; the image and CI install
requirements.txt alone.
"""
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# Makes any `import playwright...` fail, as on a machine without the package.
BLOCK_PLAYWRIGHT = textwrap.dedent('''
    import importlib.abc
    import sys

    class BlockPlaywright(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name == 'playwright' or name.startswith('playwright.'):
                raise ModuleNotFoundError(f'No module named {name!r}', name=name)
            return None

    sys.meta_path.insert(0, BlockPlaywright())
''')


def test_app_imports_without_playwright():
    result = subprocess.run(
        [sys.executable, '-c', BLOCK_PLAYWRIGHT + 'import app\n'],
        cwd=ROOT,
        env=dict(os.environ),
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert result.returncode == 0, result.stderr[-3000:]


def test_screenshot_without_playwright_raises_import_error(monkeypatch):
    from modules.chatbot.screenshot_service import ScreenshotService

    # None in sys.modules makes the import fail, as if Playwright were not installed.
    monkeypatch.setitem(sys.modules, 'playwright', None)
    monkeypatch.setitem(sys.modules, 'playwright.sync_api', None)

    with pytest.raises(ImportError):
        ScreenshotService.capture_powerbi_report('https://example.com/report')
