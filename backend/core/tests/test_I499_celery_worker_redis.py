"""
I499: celery のワーカーが Redis（ブローカー）につながり、タスクを 1 往復できる
（TC-01・docs/tests/open/I499_auto_test.md）

ほかのテストがブローカーに残したタスクを拾わないよう、専用のキューだけを聞く。DB は使わない。
"""
from celery.contrib.testing.tasks import ping
from celery.contrib.testing.worker import start_worker

from core.celery import app

QUEUE = "i499-worker-check"


def test_worker_connects_to_redis_and_runs_a_task():
    with start_worker(app, pool="solo", perform_ping_check=False, queues=[QUEUE], shutdown_timeout=10):
        assert ping.apply_async(queue=QUEUE).get(timeout=10) == "pong"
