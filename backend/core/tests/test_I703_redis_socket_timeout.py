"""
I703: Redis が接続を受け付けたまま返事をしないとき、Celery の結果の保存先とキャッシュが
上限の時間（結果の保存先は 5 秒・settings.REDIS_SOCKET_TIMEOUT_SECONDS、キャッシュは 0.5 秒・
settings.REDIS_CACHE_SOCKET_TIMEOUT_SECONDS）で失敗に変わり、止まり続けない。
sessions 以外のキャッシュは失敗を無視してキャッシュ無しで続け（無視した失敗はログに残す）、
sessions（管理画面）はエラーにする（TC-01〜TC-03・docs/tests/open/I703_auto_test.md）。

返事をしない相手は core/tests/silent_redis.py の待ち受け。上限の値はテストの中で差し替えず、
本物の設定（app の設定・settings.CACHES の OPTIONS）を使い、接続先（LOCATION）だけを待ち受けに替える。
キャッシュは settings.CACHES の全部を見る（キャッシュを足して上限を書き忘れると落ちる）。
"""
import logging

import pytest
from celery.backends.redis import RedisBackend
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.db import connection
from django.test import override_settings
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from core.celery import app
from core.tests.silent_redis import run_with_limit, silent_redis
from problems.models import Subject
from problems.tests.i466_data import make_problem

User = get_user_model()

# 結果の保存先の上限（5 秒）に余裕を足した、待つ時間の上限。上限が無い（celery の既定は 120 秒）と超える
WAIT_LIMIT_SECONDS = 30
# キャッシュの読み書き（get・set の 2 回×0.5 秒。default は再試行〔retry_on_timeout〕で約 2 秒）に
# 余裕を足した上限。上限を書き忘れて部品の既定（redis-py 8 は 5 秒）になると超える
CACHE_WAIT_LIMIT_SECONDS = 4
# 問題の一覧は、1 回の要求でキャッシュを何度も読み書きする（problems の get・set と監視の記録の default）。
# 障害の間も、画面の通信の打ち切り（frontend/src/services/api.ts の既定 10 秒）より短く返す
API_WAIT_LIMIT_SECONDS = 10
# 失敗を無視しないキャッシュ（管理画面のログイン。無視するとログインの状態を取り違える）
RAISING_ALIASES = {"sessions"}


def _caches_pointing_to(url: str, aliases: list[str]) -> dict:
    """settings.CACHES の写しで、指定したキャッシュの接続先だけを url に替えたもの（OPTIONS は本物のまま）"""
    return {
        alias: ({**params, "LOCATION": url} if alias in aliases else params)
        for alias, params in settings.CACHES.items()
    }


def _not_finished_message(what: str, limit: int) -> str:
    return f"{what}が {limit} 秒たっても終わらない（上限が無いか、上限が長すぎる）"


# ---- TC-01: Celery の結果の保存先 ----
@pytest.mark.parametrize(
    "operation",
    [
        pytest.param(lambda backend: backend.store_result("i703", 1, "SUCCESS"), id="store_result"),
        pytest.param(lambda backend: backend.get("celery-task-meta-i703"), id="get"),
    ],
)
def test_result_backend_fails_within_limit_when_redis_does_not_reply(operation):
    with silent_redis() as redis:
        backend = RedisBackend(app=app, url=redis.url)
        run = run_with_limit(lambda: operation(backend), WAIT_LIMIT_SECONDS)

    assert run.finished, _not_finished_message("Celery の結果の保存先の読み書き", WAIT_LIMIT_SECONDS)
    assert run.error is not None, "返事をしない相手で失敗に変わらない"
    assert "Timeout" in type(run.error).__name__, f"上限で失敗していない: {run.error!r}"


# ---- TC-02: キャッシュ（settings.CACHES の全部） ----
@pytest.mark.parametrize("alias", list(settings.CACHES))
def test_cache_fails_within_limit_and_ignores_except_sessions(alias, caplog):
    with silent_redis() as redis, override_settings(CACHES=_caches_pointing_to(redis.url, [alias])):
        cache = caches[alias]
        with caplog.at_level(logging.ERROR, logger="django_redis"):
            run = run_with_limit(lambda: (cache.get("i703"), cache.set("i703", 1)), CACHE_WAIT_LIMIT_SECONDS)

    assert run.finished, _not_finished_message(f"キャッシュ {alias} の読み書き", CACHE_WAIT_LIMIT_SECONDS)
    if alias in RAISING_ALIASES:
        assert run.error is not None, f"キャッシュ {alias} は失敗を無視せずエラーにする"
        return
    assert run.error is None, f"キャッシュ {alias} の失敗を無視せず、例外で終わった: {run.error!r}"
    assert run.value[0] is None
    assert any(r.name.startswith("django_redis") for r in caplog.records), (
        f"キャッシュ {alias} で無視した失敗がログに残っていない"
    )


# ---- TC-03: 問題の一覧の API ----
@pytest.fixture
def problem_world(transactional_db):
    """要求は別のスレッド（別の DB 接続）で流すので、データはコミットして見えるようにする"""
    category = OrganizationCategory.objects.create(name="I703", slug="cat-i703")
    org = Organization.objects.create(name="org_I703", slug="org-i703", category=category)
    admin = User.objects.create_user(
        email="admin_i703@example.com", user_id="admin_i703", password="pass",
        organization=org, role="admin",
    )
    subject = Subject.objects.create(name="科目I703", slug="subj-i703", organization=org)
    problem = make_problem(subject, admin, "問題I703")
    return {"admin": admin, "problem": problem}


@pytest.mark.django_db(transaction=True)
def test_problem_list_returns_200_without_cache_when_redis_does_not_reply(problem_world):
    # スロットリングは conftest.py の autouse の fixture が止めている（止めないと待ちが 5 秒ずつ増えるだけ）
    with silent_redis() as redis, override_settings(CACHES=_caches_pointing_to(redis.url, list(settings.CACHES))):
        client = APIClient()
        client.force_authenticate(user=problem_world["admin"])

        def get_problem_list():
            try:
                return client.get("/api/problems/")
            finally:
                connection.close()  # このスレッドの DB 接続を閉じる（残るとテストの DB を片付けられない）

        run = run_with_limit(get_problem_list, API_WAIT_LIMIT_SECONDS)

    assert run.finished, _not_finished_message("問題の一覧の API", API_WAIT_LIMIT_SECONDS)
    assert run.error is None, f"問題の一覧の API が例外で終わった: {run.error!r}"
    response = run.value
    assert response.status_code == 200
    body = response.json()
    assert [(p["id"], p["question_text"]) for p in body] == [(problem_world["problem"].id, "問題I703")]
