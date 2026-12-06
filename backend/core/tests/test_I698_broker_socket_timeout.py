"""
I698: Redis（ブローカー）が接続を受け付けたまま返事をしないとき、ブローカーへの接続が
上限の時間で失敗に変わり、止まり続けない（TC-07・docs/tests/open/I698_auto_test.md）

返事をしない相手は、このテストの中で立てる TCP の待ち受け（受け付けるだけで何も返さない）。
つなぎ方は celery のテスト用ワーカー（start_worker）が起動の前に行うものと同じ
（app の設定の転送のオプションを使う接続で default_channel を開く）。
上限が無いと永遠に待つので、別のスレッドで動かし、決めた時間で待つのをやめて落とす。
本物の Redis・DB は使わない。
"""
import socket
import threading
import time

from kombu.exceptions import OperationalError

from core.celery import app

# ブローカーの上限（5 秒）に、つなぎ直しの分の余裕を足した、待つ時間の上限
WAIT_LIMIT_SECONDS = 30


def _start_silent_server() -> tuple[socket.socket, list[socket.socket]]:
    """受け付けるだけで何も返さない TCP の待ち受けを、空いているポートに立てる"""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(16)
    accepted: list[socket.socket] = []

    def accept_forever() -> None:
        while True:
            try:
                conn, _ = server.accept()
            except OSError:
                return  # 待ち受けを閉じた
            accepted.append(conn)

    threading.Thread(target=accept_forever, daemon=True).start()
    return server, accepted


def test_broker_connection_fails_within_limit_when_redis_does_not_reply():
    server, accepted = _start_silent_server()
    port = server.getsockname()[1]
    outcome: dict[str, BaseException] = {}

    def connect() -> None:
        with app.connection_for_write(f"redis://127.0.0.1:{port}/0") as conn:
            try:
                conn.default_channel
            except BaseException as exc:  # 何で終わったかを本体のスレッドで確かめる
                outcome["error"] = exc

    started = time.monotonic()
    worker = threading.Thread(target=connect, daemon=True)
    worker.start()
    worker.join(WAIT_LIMIT_SECONDS)
    elapsed = time.monotonic() - started
    try:
        assert not worker.is_alive(), f"ブローカーへの接続が {WAIT_LIMIT_SECONDS} 秒たっても終わらない（上限が無い）"
        error = outcome.get("error")
        assert isinstance(error, OperationalError), f"返事をしない相手で OperationalError にならない: {error!r}"
        assert elapsed < WAIT_LIMIT_SECONDS
    finally:
        server.close()
        for conn in accepted:
            conn.close()
