# I703 自動テスト: I698 のレビューの残り（依存の固定のずれの確かめ・Redis のほかの接続の待ちの上限）

実行コマンド（例）: `docker compose exec backend pytest core/tests/test_I703_redis_socket_timeout.py core/tests/test_I703_lock_pins.py core/tests/test_I698_broker_socket_timeout.py`

結果:
- backend: 実装前のため未実行
- frontend: 変更なし

| TC | レベル | 対象 | 手順 | 期待値 | 結果 |
|---|---|---|---|---|---|
| TC-01 | 結合（pytest・常設・CI の backend-test） | `backend/core/tests/test_I703_redis_socket_timeout.py`（`settings.py` の `CELERY_REDIS_SOCKET_TIMEOUT`・`CELERY_REDIS_SOCKET_CONNECT_TIMEOUT`） | `silent_redis_url()` の待ち受けに、`celery.backends.redis.RedisBackend(app=core.celery.app, url=<待ち受け>)`（上限は app の設定のまま）をつなぎ、`store_result("i703", 1, "SUCCESS")` と `get("celery-task-meta-i703")` をそれぞれ `run_with_limit(…, 30)` で動かす。失敗の注入: 直す前の設定（ステップ 2 で、`settings.py` を直す前に流す） | 両方とも 30 秒以内に終わり、`redis.exceptions.TimeoutError` で終わる（かかった時間は 4〜15 秒）。失敗の注入では `AssertionError`（「30 秒たっても終わらない」）で `failed` | 実装前のため未実行 |
| TC-02 | 結合（pytest・常設・CI の backend-test） | 同じファイル（`settings.py` の `CACHES` の `OPTIONS`・`DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS`） | `default`・`problems`・`analytics`・`sessions` ごとに（`pytest.mark.parametrize`）、`override_settings(CACHES={別名: {**settings.CACHES[別名], 'LOCATION': <待ち受け>}})` の下で `caches[別名].get("i703")` と `.set("i703", 1)` を `run_with_limit(…, 30)` で動かす。`caplog` で `django_redis` のロガーの記録を見る。失敗の注入: 直す前の設定（ステップ 2） | `default`・`problems`・`analytics`: 30 秒以内に終わり、例外なし・`get` は `None`、`caplog` に `django_redis` の `ERROR` の記録が 1 件以上。`sessions`: 30 秒以内に終わり、`redis.exceptions.TimeoutError`（または django-redis の `ConnectionInterrupted`）で終わる。失敗の注入では `problems`・`analytics` が例外で終わって `failed`（`default` は記録が無くて `failed`） | 実装前のため未実行 |
| TC-03 | 結合（pytest・常設・CI の backend-test） | 同じファイル（問題の一覧の API `GET /api/problems/`・`backend/problems/views.py:183-225`） | 組織・組織の管理者・科目・問題 1 件を作り、`override_settings(CACHES=<4 つの LOCATION を待ち受けに替えた写し>, API_THROTTLE_ENABLED=False)` の下で、`APIClient.force_authenticate(管理者)` で `GET /api/problems/` を `run_with_limit(…, 60)` で流す。失敗の注入: 直す前の設定（ステップ 2） | 60 秒以内に終わり、`status_code == 200`・本文が配列で、作った問題の `id` と `question_text` を含む（件数 1）。失敗の注入では `problems` のキャッシュの例外で 500（または例外）になって `failed` | 実装前のため未実行 |
| TC-04 | 単体（pytest・常設・CI の backend-test） | `backend/core/tests/test_I703_lock_pins.py`（`backend/scripts/check-lock-pins.sh`） | `tmp_path` に「今の固定」と「作り直した固定」の 2 つのフォルダを作り、`requirements.txt`・`requirements-dev.txt` に `pip-compile` の形（見出しの注釈・`名前==版 \`・字下げした `--hash=sha256:…` の行・`# via` の行）の小さな固定を書いて、`subprocess.run(["sh", <スクリプト>, 今, 作り直し])` を流す。場合: (a) 同じ (b) ハッシュの行を 1 行足しただけ・見出しの `with Python 3.x` だけが違う (c) `requirements.txt` の部品の版が違う (d) `requirements-dev.txt` に部品が 1 つ多い (e) 環境の条件（`; python_version < "3.12"`）だけが違う (f) 作り直した側の `requirements-dev.txt` が無い (g) 片方の固定に部品の行が 1 行も無い（注釈だけ） (h) 引数が空の文字列 | (a)(b) は exit 0。(c)(d)(e) は exit 1 で、標準出力に違う部品の行（例: `-django==5.2.1`・`+django==5.2.2`）が出る。(f)(g)(h) は exit 2。（(c)(d)(e)(g) が、比べる処理が何も比べない形に壊れたときの失敗の注入を兼ねる） | 実装前のため未実行 |
| TC-05 | 結合（pytest・常設・CI の backend-test） | `backend/core/tests/test_I698_broker_socket_timeout.py`（`silent_redis.py` を使う形に直したもの・F4・F5） | 直したテストを流す。続けて、`silent_redis_url()` を出た後に、そのポートへの接続が拒まれる（待ち受けが閉じた）ことと、待ち受けのスレッドが終わっていることを、同じファイルのテスト 1 本で確かめる | `2 passed`（TC-07 の確かめは I698 のとおり 30 秒以内に `OperationalError`）。出た後のポートへの `socket.create_connection` が `ConnectionRefusedError`、スレッドの `is_alive()` が `False` | 実装前のため未実行 |
| TC-06 | 決定論（ハーネス・常設・CI の Harness Tests） | `scripts/claude/tests/test_i109_dependency_audit.sh`（敵対的レビューの Low） | 本物のファイルで流す。失敗の注入: `ci.yml` の写しで、backend-lint の `pip-audit` の段の `run` を `pip-audit -r requirements.txt` に戻し、同じ段の `run: |` のブロックの中にシェルのコメントの行 `# pip-audit -r requirements.txt -r requirements-dev.txt` を残して（`run` の文字列に入る、いちばん通りやすい置き方）、`I109_TEST_CI_WF=<写し>` で流す（本物のファイルは書き換えない） | 本物で exit 0（`OK: backend 監査コマンドの CI 同一性（ペア検証）`）。失敗の注入で exit 1（`NG: backend 監査コマンドの CI 同一性（ペア検証）`） | 実装前のため未実行 |

## 実行記録
-

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i109_dependency_audit.sh
```
