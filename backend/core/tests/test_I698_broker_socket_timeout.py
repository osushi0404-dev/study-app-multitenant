"""
I698: Redis（ブローカー）が接続を受け付けたまま返事をしないとき、ブローカーへの接続が
上限の時間で失敗に変わり、止まり続けない（TC-07・docs/tests/closed/I698_auto_test.md）

返事をしない相手は、このテストの中で立てる TCP の待ち受け（core/tests/silent_redis.py・I703 で部品にした）。
つなぎ方は celery のテスト用ワーカー（start_worker）が起動の前に行うものと同じ
（app の設定の転送のオプションを使う接続で default_channel を開く）。
本物の Redis・DB は使わない。
"""
import socket

import pytest
from kombu.exceptions import OperationalError

from core.celery import app
from core.tests.silent_redis import run_with_limit, silent_redis

# ブローカーの上限（5 秒）に、つなぎ直しの分の余裕を足した、待つ時間の上限
WAIT_LIMIT_SECONDS = 30


def test_broker_connection_fails_within_limit_when_redis_does_not_reply():
    with silent_redis() as redis:

        def connect() -> None:
            with app.connection_for_write(redis.url) as conn:
                conn.default_channel

        run = run_with_limit(connect, WAIT_LIMIT_SECONDS)

    # I698 F5: 30 秒を超えた原因は「上限が無い」だけとは限らない
    assert run.finished, (
        f"ブローカーへの接続が {WAIT_LIMIT_SECONDS} 秒たっても終わらない（上限が無いか、上限の合計"
        f"〔ソケットの上限・CELERY_BROKER_CONNECTION_TIMEOUT・つなぎ直し〕が {WAIT_LIMIT_SECONDS} 秒を超えている）"
    )
    assert isinstance(run.error, OperationalError), f"返事をしない相手で OperationalError にならない: {run.error!r}"


def test_silent_redis_closes_listener_and_stops_thread():
    """I703 TC-05（I698 F4）: 出た後は待ち受けが閉じ、待ち受けのスレッドが終わっている"""
    with silent_redis() as redis:
        socket.create_connection(("127.0.0.1", redis.port), timeout=1).close()

    assert not redis.thread.is_alive()
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", redis.port), timeout=1)
