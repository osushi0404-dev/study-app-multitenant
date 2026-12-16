"""
テストのときだけの設定（I733）。読むのは backend/pytest.ini だけ。
サーバー（manage.py・wsgi・asgi・celery）は core.settings を読む。

- pytest-xdist の並列のプロセス（gw0, gw1, …）ごとに、キャッシュの Redis の DB を分ける。キャッシュの全消し
  （django-redis の clear()）は DB を丸ごと消すので、同じ DB だとほかのプロセスのテストのキャッシュまで消える
- テストではパスワードの強さを確かめないので、計算の軽い方式にする（Django の手引き「Speeding up the tests」）
"""
import os
from urllib.parse import urlsplit

from core.settings import *  # noqa: F401,F403
from core.settings import CACHES  # 下で書き換える名前は明示して読む（* 由来の名前の警告 F405 を避ける）

# Redis の既定の DB は 0〜15。DB 0 は開発のアプリと Celery が使うので、並列のプロセスは 1 から使う
REDIS_MAX_DB = 15


def worker_redis_location(url, worker):
    """並列のプロセスの名前（gwN）なら、Redis の URL の DB の番号を N+1 に替える。並列でなければ url のまま。"""
    if not worker:
        return url
    db = int(worker.removeprefix('gw')) + 1
    if db > REDIS_MAX_DB:
        raise ValueError(f'並列のプロセスが多すぎます（{worker}）。Redis の DB は 0〜{REDIS_MAX_DB}')
    # URL の道（/0 の部分）だけを替える。DB の番号が無い URL・問い合わせの部分（?…）が付いた URL でも壊さない
    return urlsplit(url)._replace(path=f'/{db}').geturl()


_WORKER = os.environ.get('PYTEST_XDIST_WORKER')
for _cache in CACHES.values():
    _cache['LOCATION'] = worker_redis_location(_cache['LOCATION'], _WORKER)

PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
