# I499 手動テスト: celery・celery-beat が起動直後に落ちる問題を直し、backend の依存を全部固定する

前提: このワークツリーのスタック（`docker compose`）で行う。実施は test-gate 段階。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `docker compose up -d --build` で作り直して起動し、2 分待って `docker compose ps -a`、続けて `docker compose logs celery` | `celery`・`celery-beat` の STATUS が `Up … (healthy)`。`docker compose logs celery` に `VersionMismatch` が無く、`Connected to redis://` と `celery@… ready.` の行がある | Claude | OK（2026-12-05 03:09）: 作り直して起動した 30 秒後に `celery`・`celery-beat` が `Up 30 seconds (healthy)`。`docker compose logs celery` に `VersionMismatch` なし・`Connected to redis://:**@redis:6379/0`・`celery@1bb38fcef45f ready.` あり（`Received unregistered task of type 'core.tasks.cache_maintenance_task'` は範囲の外の #287） | AC 1・2 |
| 2 | `docker compose stop redis` の後 2 分待って `docker compose ps`。続けて `docker compose start redis` の後 2 分待って `docker compose ps` | 止めた後: `celery`・`celery-beat` が `(unhealthy)`。戻した後: 両方が `(healthy)` | Claude | OK: Redis を止めた後、`celery`・`celery-beat` が `Up 36 minutes (unhealthy)`。`docker compose start redis` から約 1 分半後に両方が `Up 37 minutes (healthy)` に戻った（コンテナは落ちずに動き続けた） | AC 2。止めるのはこのワークツリーの Redis だけ（キャッシュの中身が消えてもよい開発のデータ） |
| 3 | `docker build --target production -t i499-prod-check backend` の後、`docker run --rm i499-prod-check pip show kombu redis` と `docker run --rm i499-prod-check pip check` | `kombu` の Version が `5.7.0`、`redis` の Version が `8.1.0`。`pip check` が `No broken requirements found.` | Claude | OK: `kombu` Version `5.7.0`・`redis` Version `8.1.0`・`pip check` が `No broken requirements found.`。確かめた後にイメージを消した | AC 4。確かめた後に `docker image rm i499-prod-check` |
| 4 | 素の `python:3.11-slim`（Dockerfile と同じ指紋）に `backend` を載せ、`pip install -r requirements.txt` の後に `pip freeze` を取り、`requirements.txt` の `名前==版` の行と比べる（比べる前に、両方の名前を小文字にし `_` を `-` にそろえる）。次に、`requirements.txt` の写しにハッシュの無い行（ファイルに無い名前の `tabulate==0.9.0`）を足して `pip install -r <写し>` | 1 つ目: `pip freeze` の全部の行が `requirements.txt` にある（pip 自身を除き、無い行が 0）。2 つ目: pip が `Hashes are required in --require-hashes mode` で止まり、終了コード 非 0 | Claude | OK: 1 つ目は `pip install` の終了コード 0。`pip freeze --all` のうち `requirements.txt` に無いのは `pip`・`setuptools`・`wheel` だけ（どれも素のイメージに最初から入っているもの。`pip list` で確認。ファイルから入った依存の漏れは 0）。2 つ目は `ERROR: Hashes are required in --require-hashes mode, but they are missing from some requirements.`・pip の終了コード 1 | AC 3。写しは作業用の場所に作る（リポジトリのファイルは変えない） |
| 5 | No.1 の後、`docker compose exec -T backend curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health/` | `200` | Claude | OK: `200` | R1（redis-py 8 でキャッシュ・セッションの部品が動く） |

## 画面確認
<!-- frontend/src を変えないイシューのため対象外 -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| - | - | - | - | - | - | 理由: frontend/src を変えない |

結論: OK（No.1〜No.5・2026-12-05・test-gate・Claude）
