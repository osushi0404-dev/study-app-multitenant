"""
I703: 返事をしない Redis（受け付けるだけで何も返さない TCP の待ち受け）と、待つ時間に上限を付けて動かす部品。

I698 の TC-07（test_I698_broker_socket_timeout.py）と I703 のテストが使う。
上限の無い接続は永遠に待つので、確かめる処理は run_with_limit で別のスレッドで動かし、決めた時間で待つのをやめる。
本物の Redis・外への通信は使わない（127.0.0.1 の空いているポートだけ）。
"""
import socket
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

# accept の待ちを区切る間隔（止めの印を見に行く間隔）
_ACCEPT_POLL_SECONDS = 0.2


@dataclass
class SilentRedis:
    """立てた待ち受けのポートと、待ち受けのスレッド（出た後に終わっているかを確かめるため）"""

    port: int
    thread: threading.Thread

    @property
    def url(self) -> str:
        return f"redis://127.0.0.1:{self.port}/0"


@contextmanager
def silent_redis() -> Iterator[SilentRedis]:
    """受け付けるだけで何も返さない待ち受けを立て、出るときに待ち受けと受け付けた接続を全部閉じる"""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(16)
    server.settimeout(_ACCEPT_POLL_SECONDS)
    port = server.getsockname()[1]
    stop = threading.Event()
    accepted: list[socket.socket] = []

    def accept_until_stopped() -> None:
        while not stop.is_set():
            try:
                conn, _ = server.accept()
            except TimeoutError:
                continue  # 止めの印を見に行く
            except OSError:
                return
            accepted.append(conn)

    thread = threading.Thread(target=accept_until_stopped, daemon=True)
    thread.start()
    try:
        yield SilentRedis(port=port, thread=thread)
    finally:
        # 先に止めの印を立ててスレッドを終わらせてから閉じる（close だけでは accept から起きないことがある・I698 F4）
        stop.set()
        thread.join(_ACCEPT_POLL_SECONDS * 10)
        server.close()
        for conn in accepted:
            conn.close()


@dataclass
class LimitedRun:
    """run_with_limit の結果"""

    finished: bool
    value: Any = None
    error: BaseException | None = None


def run_with_limit(fn: Callable[[], Any], limit: float) -> LimitedRun:
    """fn を別のスレッドで動かし、limit 秒まで待つ（終わらなければ finished=False で返す）"""
    outcome: dict[str, Any] = {}

    def target() -> None:
        try:
            outcome["value"] = fn()
        except BaseException as exc:  # 何で終わったかを呼び出し側で確かめる
            outcome["error"] = exc

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(limit)
    return LimitedRun(
        finished=not worker.is_alive(),
        value=outcome.get("value"),
        error=outcome.get("error"),
    )
