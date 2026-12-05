# I698 自動テスト: I499 のレビューの残り（celery のテストの待ちの上限・開発用の依存の監査・入力と固定のずれの確かめ）

実行コマンド（例）: `docker compose run --rm --no-deps -T -e REDIS_URL=redis://127.0.0.1:6390/0 backend timeout 120 pytest core/tests/test_I499_celery_worker_redis.py -p no:cacheprovider -q`（TC-01 の 1 つ。CI の backend-test は本物の Redis で同じファイルを毎回流す）

結果:
- backend: 実装前のため未実行（計画の時点の実測は計画書の調査結果 1・3）
- frontend: 対象外（変更なし）

## テストケース

| TC | レベル | 対象 | 手順 | 期待値 | 結果 |
|---|---|---|---|---|---|
| TC-01 | 結合（使い捨ての backend コンテナ・実装のときに 1 回） | `backend/core/settings.py` の `CELERY_BROKER_TRANSPORT_OPTIONS` と `backend/core/tests/test_I499_celery_worker_redis.py` | 設定を足した後、`docker compose run --rm --no-deps -T` の backend で `REDIS_URL` だけを差し替えて、`timeout 120 pytest core/tests/test_I499_celery_worker_redis.py -p no:cacheprovider -q` を 3 通り流し、始めと終わりの `date +%s` の差を記録する。(a) 返事をしない宛先: コンテナの中で `127.0.0.1:6391` に受け付けるだけで何も返さない TCP の待ち受け（python の `socket` で `accept` して持ち続ける）を立て、`redis://127.0.0.1:6391/0` (b) 断る宛先 `redis://127.0.0.1:6390/0` (c) 名前の引けない宛先 `redis://i698-no-such-host:6379/0` | 3 通りとも pytest が `1 failed` で終わり、かかった時間が 60 秒未満（`timeout` の 124 で打ち切られない）。(a) の失敗の理由は `Timeout reading from socket` | 実装前のため未実行（設定を足す前の (a) は 300 秒で打ち切り＝止まり続ける・(b) 6.6 秒・(c) 約 9 秒〔計画書の調査結果 1〕。設定を `app.conf` で当てた試しでは (a) が 7 秒で `Timeout reading from socket`） |
| TC-02 | 結合（CI・本物の Redis） | 同上と backend のテスト全部 | CI の backend-test（`pytest`） | 全部合格（`test_I499_celery_worker_redis.py` は `"pong"` が返って合格） | 実装前のため未実行（CI が正） |
| TC-03 | ずれの確かめ（使い捨ての backend コンテナ・実装のときに 1 回） | `backend/scripts/compile-requirements.sh` | `backend` の下の作業用のフォルダ（コミットしない・終わったら消す）に、(a) develop の依存のファイル 4 つ (b) PR #701（`origin/dependabot/pip/backend/minor-and-patch-13d6c540cc`）の 4 つ (c) develop の 4 つのうち `requirements-dev.in` の `ruff` と `requirements.in` の `pydantic` の版だけを書き換えたもの、を写し、それぞれの写しを `_orig` にも複製する。コンテナで `sh scripts/compile-requirements.sh <写しのフォルダ>` を流し、`diff -q <写し>/requirements.txt <写し>_orig/requirements.txt`・`requirements-dev.txt` も同じく比べる | (a)(b) は 2 つの `diff -q` がどちらも終了コード 0。(c) は 2 つの `diff -q` がどちらも終了コード 1（失敗の注入。CI の `git diff --exit-code` と同じ「差分があれば非 0」） | 実装前のため未実行（スクリプトを作る前に、同じ 2 行の pip-compile で (a)(b) 差分なし・(c) 両方とも差分ありを確認〔計画書の調査結果 3〕） |
| TC-04 | 依存の監査（使い捨ての backend コンテナ・実装のときに 1 回） | pip-tools を足した後の `backend/requirements.txt`・`backend/requirements-dev.txt` | (a) `pip-audit -r requirements.txt -r requirements-dev.txt` (b) コンテナの `/tmp/fg` に 2 つのファイルを写し、開発用の写しに `jinja2==2.10.1`（`pip download --no-deps` と `pip hash` で求めたハッシュ付き）を足して、`/tmp/fg` で同じコマンドを流す | (a) `No known vulnerabilities found`・終了コード 0 (b) `jinja2 2.10.1  PYSEC-…` の行が出て終了コード 1（失敗の注入） | 実装前のため未実行（pip-tools を足す前のファイルで (a) 0・(b) 1 を確認〔計画書の調査結果 2・3〕） |
| TC-05 | 決定論（ハーネスのテスト） | `scripts/claude/tests/test_i109_dependency_audit.sh` | (a) そのまま流す (b) `.github/workflows/ci.yml` の写しを `$TMPDIR` に作り、`pip-audit -r requirements.txt -r requirements-dev.txt` を `pip-audit -r requirements.txt` に戻して、`I109_TEST_CI_WF=<写し>` で流す (c) 同じく `dependency-audit.yml` の写しを戻して `I109_TEST_WF=<写し>` で流す | (a) `RESULT: OK`・終了コード 0 (b)(c) `NG: backend 監査コマンドの CI 同一性（ペア検証）`・終了コード 1（失敗の注入） | 実装前のため未実行（(a) は直す前のテストで `RESULT: OK`〔2026-12-06 plan〕。(b)(c) は探す文字列を直した後でないと意味が無い） |
| TC-06 | CI | `.github/workflows/ci.yml` の backend-lint | PR の CI | `pip-audit` の段と `Lock files match inputs` の段が成功（Backend Lint & Security が pass） | 実装前のため未実行（CI が正） |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i109_dependency_audit.sh
```
