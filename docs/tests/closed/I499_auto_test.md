# I499 自動テスト: celery・celery-beat が起動直後に落ちる問題を直し、backend の依存を全部固定する

実行コマンド（例）: `docker compose exec -T backend python -m pytest core/tests/test_I499_celery_worker_redis.py --tb=short`（CI の backend-test が毎回流す）

結果:
- backend（2026-12-05・implement・使い捨ての backend コンテナに固定したファイルを入れて）: TC-01 `1 passed`（TC-01 と I466 のテストで `5 passed`）・TC-01 FG `1 failed`（`VersionMismatch`）・TC-03 両方 `No known vulnerabilities found`・TC-04 `diff` 差分なし
- frontend: 対象外（変更なし）

## テストケース

| TC | レベル | 対象 | 手順 | 期待値 | 結果 |
|---|---|---|---|---|---|
| TC-01 | 結合（pytest・本物の Redis） | `backend/core/tests/test_I499_celery_worker_redis.py` | `start_worker(app, pool="solo", perform_ping_check=False, queues=["i499-worker-check"], shutdown_timeout=10)` の中で `celery.contrib.testing.tasks.ping.apply_async(queue="i499-worker-check").get(timeout=10)` | 戻り値が `"pong"`・pytest の終了コード 0（`1 passed`） | OK（2026-12-05 implement・Red: 実装前の環境〔redis 5.0.1〕で `1 failed`／Green: `1 passed`） |
| TC-01 FG | 失敗の注入 | 同上 | 使い捨てのコンテナ（`docker compose run --rm --no-deps -T backend`）で、固定したファイルを入れた後に `pip install --no-deps redis==5.0.1` で直す前の組み合わせに戻して TC-01 を流す（リポジトリのファイルは変えない） | `kombu.exceptions.VersionMismatch` で失敗・pytest の終了コード 非 0（`1 failed`） | OK（2026-12-05 implement・`1 failed`・`VersionMismatch: … You have 5.0.1`） |
| TC-02 | 既存の全部（pytest） | backend のテスト全部（キャッシュ・セッションを含む） | CI の backend-test（`pytest`） | 全部合格 | 実装前のため未実行（CI が正） |
| TC-03 | 依存の監査 | `backend/requirements.txt`・`backend/requirements-dev.txt` | CI の `pip-audit -r requirements.txt`。実装のときに手元の使い捨てのコンテナで `pip-audit -r requirements.txt`・`pip-audit -r requirements-dev.txt` | どちらも `No known vulnerabilities found`・終了コード 0 | 手元 OK（2026-12-05 implement・両方 `No known vulnerabilities found`）。CI は review-gate で確かめる |
| TC-04 | 作り直しの一致 | 入力のファイルと固定したファイル | 実装のとき、コミットした `requirements.in`・`requirements-dev.in` から、作業用の場所にコミットした `requirements.txt`・`requirements-dev.txt` の写しを置き（出力先に今の版がある状態）、手順書の作り直しのコマンド（backend のイメージ）でもう一度作り、コミットしたファイルと `diff` する | 差分なし（`diff` の終了コード 0） | OK（2026-12-05 implement・`python:3.11-slim` と backend のイメージの両方で作り直して差分なし） |

## 実行記録
- 2026-12-05 review-gate: CI（PR #697・`5b258837`）が緑（`CI_WAIT: OK`。TC-01・TC-02・TC-03 の CI の段を含む）
- 2026-12-05 test-gate: test-gate に回した重いテスト・決定論ゲートは無い（`code-review.sh` の委譲なし）。手元では流し直していない（CI が正）

決定論ゲート（review-gate で流すもの）は置かない（計画書 6「自動」の通り。守りはハッシュ付きの固定と TC-01）。
