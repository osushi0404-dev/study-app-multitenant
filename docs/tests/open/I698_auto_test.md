# I698 自動テスト: I499 のレビューの残り（celery のテストの待ちの上限・開発用の依存の監査・入力と固定のずれの確かめ）

実行コマンド（例）: `docker compose run --rm --no-deps -T -e REDIS_URL=redis://127.0.0.1:6390/0 backend timeout 120 pytest core/tests/test_I499_celery_worker_redis.py -p no:cacheprovider -q`（TC-01 の 1 つ。CI の backend-test は本物の Redis で同じファイルを毎回流す）

結果:
- backend: TC-01・TC-03・TC-04・TC-05 OK（2026-12-07 implement）。TC-02・TC-06 は CI が正
- frontend: 対象外（変更なし）

## テストケース

| TC | レベル | 対象 | 手順 | 期待値 | 結果 |
|---|---|---|---|---|---|
| TC-01 | 結合（使い捨ての backend コンテナ・実装のときに 1 回） | `backend/core/settings.py` の `CELERY_BROKER_TRANSPORT_OPTIONS` と `backend/core/tests/test_I499_celery_worker_redis.py` | 設定を足した後、`docker compose run --rm --no-deps -T` の backend で `REDIS_URL` だけを差し替えて、`timeout 120 pytest core/tests/test_I499_celery_worker_redis.py -p no:cacheprovider -q` を 3 通り流し、始めと終わりの `date +%s` の差を記録する。(a) 返事をしない宛先: コンテナの中で `127.0.0.1:6391` に受け付けるだけで何も返さない TCP の待ち受け（python の `socket` で `accept` して持ち続ける）を立て、`redis://127.0.0.1:6391/0` (b) 断る宛先 `redis://127.0.0.1:6390/0` (c) 名前の引けない宛先 `redis://i698-no-such-host:6379/0` | 3 通りとも pytest が `1 failed` で終わり、かかった時間が 60 秒未満（`timeout` の 124 で打ち切られない）。(a) の失敗の理由は `Timeout reading from socket` | OK（2026-12-07 implement・(a) 7 秒〔`1 failed in 5.23s`・`OperationalError: Timeout reading from socket`〕 (b) 8 秒〔`1 failed in 6.23s`・`Connection refused`〕 (c) 8 秒〔`1 failed in 7.50s`・`Name or service not known`〕。設定を足す前の (a) は 300 秒で打ち切り〔計画書の調査結果 1〕。(a) は `sh -c` の中で python の待ち受けを `&` で起動し、`sleep 1` の後に `date +%s; timeout 120 pytest …; date +%s` を流した。本物の Redis では `test_I499_celery_worker_redis.py`・`test_I466_celery_schedule.py` が `5 passed`） |
| TC-02 | 結合（CI・本物の Redis） | 同上と backend のテスト全部 | CI の backend-test（`pytest`） | 全部合格（`test_I499_celery_worker_redis.py` は `"pong"` が返って合格） | OK（2026-12-07 review-gate・PR #702 の CI〔d62ea826〕の Backend Tests が pass） |
| TC-03 | ずれの確かめ（使い捨ての backend コンテナ・実装のときに 1 回） | `backend/scripts/compile-requirements.sh` | `backend` の下の作業用のフォルダ（コミットしない・終わったら消す）に、(a) develop の依存のファイル 4 つ (b) PR #701（`origin/dependabot/pip/backend/minor-and-patch-13d6c540cc`）の 4 つ (c) develop の 4 つのうち `requirements-dev.in` の `ruff` と `requirements.in` の `pydantic` の版だけを書き換えたもの、を写し、それぞれの写しを `_orig` にも複製する。コンテナで `sh scripts/compile-requirements.sh <写しのフォルダ>` を流し、`diff -q <写し>/requirements.txt <写し>_orig/requirements.txt`・`requirements-dev.txt` も同じく比べる | (a)(b) は 2 つの `diff -q` がどちらも終了コード 0。(c) は 2 つの `diff -q` がどちらも終了コード 1（失敗の注入。CI の `git diff --exit-code` と同じ「差分があれば非 0」） | OK（2026-12-07 implement・`backend/.i698_tc03/` に写して流した。(a)(b) は 4 つの `diff -q` がすべて 0、(c) は 2 つとも 1。作業用のフォルダは消した。本物の backend でもスクリプトを流して、pip-tools を足した分のほかに差分なし） |
| TC-04 | 依存の監査（使い捨ての backend コンテナ・実装のときに 1 回） | pip-tools を足した後の `backend/requirements.txt`・`backend/requirements-dev.txt` | (a) `pip-audit -r requirements.txt -r requirements-dev.txt` (b) コンテナの `/tmp/fg` に 2 つのファイルを写し、開発用の写しに `jinja2==2.10.1`（`pip download --no-deps` と `pip hash` で求めたハッシュ付き）を足して、`/tmp/fg` で同じコマンドを流す | (a) `No known vulnerabilities found`・終了コード 0 (b) `jinja2 2.10.1  PYSEC-…` の行が出て終了コード 1（失敗の注入） | OK（2026-12-07 implement・pip-tools を足した固定で (a) `No known vulnerabilities found`・0 (b) `jinja2 2.10.1  PYSEC-2021-66   2.11.3` などで 1） |
| TC-05 | 決定論（ハーネスのテスト） | `scripts/claude/tests/test_i109_dependency_audit.sh` | (a) そのまま流す (b) `.github/workflows/ci.yml` の写しを `$TMPDIR` に作り、`pip-audit -r requirements.txt -r requirements-dev.txt` を `pip-audit -r requirements.txt` に戻して、`I109_TEST_CI_WF=<写し>` で流す (c) 同じく `dependency-audit.yml` の写しを戻して `I109_TEST_WF=<写し>` で流す | (a) `RESULT: OK`・終了コード 0 (b)(c) `NG: backend 監査コマンドの CI 同一性（ペア検証）`・終了コード 1（失敗の注入） | OK（2026-12-07 implement・(a) `RESULT: OK`・0 (b)(c) `NG: backend 監査コマンドの CI 同一性（ペア検証）`・`RESULT: NG`・1。写しは `$TMPDIR` に作り、終わったら消した） |
| TC-06 | CI | `.github/workflows/ci.yml` の backend-lint | PR の CI | `pip-audit` の段と `Lock files match inputs` の段が成功（Backend Lint & Security が pass） | OK（2026-12-07・PR #702 の CI〔d62ea826〕。手動 No.3 でログも確かめた） |
| TC-07 | 結合（pytest・常設・CI の backend-test） | `backend/core/tests/test_I698_broker_socket_timeout.py`（`backend/core/settings.py` の `CELERY_BROKER_TRANSPORT_OPTIONS`） | テストの中で `127.0.0.1` の空いているポートに受け付けるだけの TCP の待ち受けを立て、`app.connection_for_write("redis://127.0.0.1:<port>/0")` の `default_channel` を別のスレッドで開き、30 秒まで待つ。失敗の注入: 使い捨ての backend コンテナで `/app` を `/tmp/app` に写し、写しの `core/settings.py` から `CELERY_BROKER_TRANSPORT_OPTIONS` を外して同じテストを流す | スレッドが 30 秒以内に終わり、`kombu.exceptions.OperationalError` で終わる（`1 passed`）。失敗の注入では `AssertionError: ブローカーへの接続が 30 秒たっても終わらない（上限が無い）`・`1 failed` | OK（2026-12-07・手元の使い捨てのコンテナで `1 passed in 5.21s`。失敗の注入は `1 failed in 30.05s`。CI は review-gate で確かめる） |

## 再発防止記録（fix-loop・2026-12-07）
- なぜ失敗したか: 直したバグ（返事をしない Redis でブローカーへの接続が止まり続ける）を確かめるテストを、実装のときの 1 回（TC-01）だけにして、常設しなかった。計画で「設定の値を写すテスト」と見なして作らないと決めたが、実際は振る舞いのテストで、`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」の「作る」（直す前のコードで落ちる再発防止のテスト）に当たった
- 何を変えたか: `backend/core/tests/test_I698_broker_socket_timeout.py`（TC-07）を足した。テストの中で返事をしない TCP の待ち受けを立て、app の設定を使うブローカーへの接続が 30 秒以内に `OperationalError` で終わることを確かめる
- セキュリティ上の考慮点: なし（127.0.0.1 の空いているポートだけを使い、外へつながない）
- 次回どう防ぐか: 「止まり続けない」「上限で失敗に変わる」のような振る舞いの直しは、値の照合ではなく振る舞いのテストとして常設する（決まりはもう手順書にある。今回は当てはめの誤り）
- 確かめた結果: 手元の使い捨ての backend コンテナで `1 passed in 5.21s`。失敗の注入（写しの設定から上限を外す）で `1 failed in 30.05s`。ruff は commit のときの pre-commit。全体は CI が正

## 実行記録
- 2026-12-07 review-gate: CI（PR #702・`d62ea826`）が緑（`CI_WAIT: OK`）。決定論ゲート `bash scripts/claude/tests/test_i109_dependency_audit.sh` は code-review.sh が実走（委譲なし）
- 2026-12-07 test-gate: test-gate に回された重いテスト・決定論ゲートは無い（code-review の記録に委譲なし）。手元では流し直していない（CI が正）

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i109_dependency_audit.sh
```
- 2026-12-07（test-gate・2 回目）: TC-07 を CI の Backend Tests（run 47678553088・commit 1657abc1）で確認。`tests/test_I698_broker_socket_timeout.py .`・全体 `964 passed`。決定論ゲート（`bash scripts/claude/tests/test_i109_dependency_audit.sh`）の対象ファイルは 1 回目の後に変えていない（CI の Harness Tests も合格）
