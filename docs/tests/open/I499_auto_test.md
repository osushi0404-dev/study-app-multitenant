# I499 自動テスト: celery・celery-beat が起動直後に落ちる問題を直し、backend の依存を全部固定する

実行コマンド（例）: `docker compose exec -T backend python -m pytest core/tests/test_I499_celery_worker_redis.py --tb=short`（CI の backend-test が毎回流す）

結果:
- backend: 実装前のため未実行
- frontend: 対象外（変更なし）

## テストケース

| TC | レベル | 対象 | 手順 | 期待値 | 結果 |
|---|---|---|---|---|---|
| TC-01 | 結合（pytest・本物の Redis） | `backend/core/tests/test_I499_celery_worker_redis.py` | `start_worker(app, pool="solo", perform_ping_check=False, queues=["i499-worker-check"], shutdown_timeout=10)` の中で `celery.contrib.testing.tasks.ping.apply_async(queue="i499-worker-check").get(timeout=10)` | 戻り値が `"pong"`・pytest の終了コード 0（`1 passed`） | 実装前のため未実行（スパイクで同じ形のテストが `1 passed`・計画書の調査結果 7） |
| TC-01 FG | 失敗の注入 | 同上 | 使い捨てのコンテナ（`docker compose run --rm --no-deps -T backend`）で、固定したファイルを入れた後に `pip install --no-deps redis==5.0.1` で直す前の組み合わせに戻して TC-01 を流す（リポジトリのファイルは変えない） | `kombu.exceptions.VersionMismatch` で失敗・pytest の終了コード 非 0（`1 failed`） | 実装前のため未実行（スパイクで `1 failed` を確かめ済み） |
| TC-02 | 既存の全部（pytest） | backend のテスト全部（キャッシュ・セッションを含む） | CI の backend-test（`pytest`） | 全部合格 | 実装前のため未実行（CI が正） |
| TC-03 | 依存の監査 | `backend/requirements.txt`・`backend/requirements-dev.txt` | CI の `pip-audit -r requirements.txt`。実装のときに手元の使い捨てのコンテナで `pip-audit -r requirements.txt`・`pip-audit -r requirements-dev.txt` | どちらも `No known vulnerabilities found`・終了コード 0 | 実装前のため未実行（スパイクの同じ内容のファイルで 0） |
| TC-04 | 作り直しの一致 | 入力のファイルと固定したファイル | 実装のとき、コミットした `requirements.in`・`requirements-dev.in` から、作業用の場所にコミットした `requirements.txt`・`requirements-dev.txt` の写しを置き（出力先に今の版がある状態）、手順書の作り直しのコマンドでもう一度作り、コミットしたファイルと `diff` する | 差分なし（`diff` の終了コード 0） | 実装前のため未実行 |

決定論ゲート（review-gate で流すもの）は置かない（計画書 6「自動」の通り。守りはハッシュ付きの固定と TC-01）。
