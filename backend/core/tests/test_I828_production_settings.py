"""
I828: 本番（DEBUG=False）の設定の読み込み（TC-01・TC-02・docs/tests の I828_auto_test.md）。

DEBUG・SECRET_KEY は settings.py の読み込みのときに決まるので、別のプロセスで読み込んで確かめる
（override_settings では、読み込みのときの判定を通らない）。
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.utils.crypto import get_random_string

BACKEND_DIR = Path(__file__).resolve().parents[2]
LOAD_SETTINGS = "import core.settings"
# http の要求を 2 つ、https への転送を行う SecurityMiddleware に通す（DB は使わない）
REDIRECT_PROBE = """
import django
django.setup()
from django.http import HttpResponse
from django.middleware.security import SecurityMiddleware
from django.test import RequestFactory
probe = SecurityMiddleware(lambda request: HttpResponse())
forwarded = RequestFactory().get('/api/', HTTP_X_FORWARDED_PROTO='https')
print(probe(forwarded).status_code, probe(RequestFactory().get('/api/')).status_code)
"""

WEAK_KEYS = {
    "empty": "",
    "django_default_prefix": "django-insecure-" + "x" * 44,
    "env_example": "your-secret-key-here",
    "49_chars": "k" * 49,
}


def _run(code: str, *, debug: str, secret_key: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "core.settings", "DEBUG": debug, "SECRET_KEY": secret_key,
           "ALLOWED_HOSTS": "testserver"}
    return subprocess.run([sys.executable, "-c", code], cwd=BACKEND_DIR, env=env,
                          capture_output=True, text=True, timeout=60)


@pytest.mark.parametrize("secret_key", WEAK_KEYS.values(), ids=WEAK_KEYS.keys())
def test_weak_secret_key_stops_production(secret_key):
    """TC-01: DEBUG=False では弱い SECRET_KEY で起動せず、値も出さない。DEBUG=True なら起動する"""
    result = _run(LOAD_SETTINGS, debug="False", secret_key=secret_key)
    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr
    if secret_key:
        assert secret_key not in result.stderr

    development = _run(LOAD_SETTINGS, debug="True", secret_key=secret_key)
    assert development.returncode == 0, development.stderr


def test_production_trusts_forwarded_proto():
    """TC-02: nginx が付ける X-Forwarded-Proto: https の要求は転送せず、無い要求は https へ転送する"""
    result = _run(REDIRECT_PROBE, debug="False", secret_key=get_random_string(50))
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["200", "301"]
