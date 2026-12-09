"""
I733: テストのときだけの設定（core/settings_test.py）が、pytest-xdist の並列のプロセスごとに
Redis の DB を分けること（TC-01・TC-02・docs/tests/open/I733_auto_test.md）。

キャッシュの全消し（django-redis の clear()）は Redis の DB を丸ごと消すので、並列のプロセスが同じ DB を使うと
ほかのプロセスのテストのキャッシュ（ログインの記録など）まで消える（plan_I733.md 調査結果 9・10）。
"""
import os

import pytest
from django.conf import settings

from core.settings_test import worker_redis_location


def test_worker_redis_db():
    """TC-01: 並列のプロセスの中では、全部のキャッシュが Redis の DB N+1 を指す。並列でなければ REDIS_URL のまま"""
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    locations = [cache["LOCATION"] for cache in settings.CACHES.values()]
    if worker:
        db = int(worker.removeprefix("gw")) + 1
        assert all(location.endswith(f"/{db}") for location in locations), locations
    else:
        assert all(location == settings.REDIS_URL for location in locations), locations


def test_worker_redis_location_unit():
    """TC-02: DB の番号の付け替え（gwN → N+1・並列でなければそのまま・Redis の DB 0〜15 を超えたら止める）"""
    assert worker_redis_location("redis://localhost:6379/0", "gw0") == "redis://localhost:6379/1"
    assert worker_redis_location("redis://redis:6379/0", "gw3") == "redis://redis:6379/4"
    assert worker_redis_location("redis://redis:6379/0", None) == "redis://redis:6379/0"
    with pytest.raises(ValueError):
        worker_redis_location("redis://redis:6379/0", "gw15")
