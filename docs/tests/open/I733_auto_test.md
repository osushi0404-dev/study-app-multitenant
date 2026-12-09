# I733 自動テスト: Backend Tests を速くする（pytest の並列化とハーネスの組の重さの直し）

実行コマンド（例）: `docker compose exec backend pytest core/tests/test_I733_test_settings.py`（全体は CI の Backend Tests が並列で流す）

結果:
- backend（2026-12-09・手元のコンテナ・implement）: Red — `core.settings_test` が無い状態で `ModuleNotFoundError`（収集の失敗・exit 2）。Green — `-n` なしで 2 passed・`-n 2` で 2 passed
- 全体（2026-12-09・手元のコンテナ・`pytest -n 4`）: **1060 passed in 38.82s**（変える前は 1 プロセスで 4 分 08 秒・Redis を分けない 4 並列で 1 分 23 秒／1 failed）
- 失敗の注入（2026-12-09・implement。どちらも確かめた後に元に戻した）:
  - TC-01: `core/settings_test.py` の付け替えの行を `pass` にした写しで `-n 2` → `test_worker_redis_db` が不合格（`['redis://redis:6379/0', …]`・exit 1）
  - TC-02: 関数の頭を `return url` にした写しで → `test_worker_redis_location_unit` が不合格（`'redis://localhost:6379/0' == 'redis://localhost:6379/1'`・exit 1）
- frontend: 対象なし

## テストケース

| TC | 内容 | 期待値 | 種別 | 失敗の注入（FG） |
|---|---|---|---|---|
| TC-01 | `core/tests/test_I733_test_settings.py::test_worker_redis_db` — 並列のプロセスの中（環境変数 `PYTEST_XDIST_WORKER` が `gw<N>`）では、`settings.CACHES` の全部の項目の `LOCATION` が Redis の DB `N+1` を指す。並列でないとき（変数なし）は `REDIS_URL` のまま | 並列のとき: 全部の `LOCATION` が `/<N+1>` で終わる（`gw0` → `/1`）。並列でないとき: 全部の `LOCATION` が `settings.REDIS_URL` と同じ | pytest（CI の Backend Tests は `-n 4` なので並列の側だけが走る。並列でない側は手元の `-n` なしの流し〔手動テスト 7〕で走る。関数の両方の分岐は TC-02 が覆う） | `core/settings_test.py` の DB の番号の付け替えを外した写し（`LOCATION` を元のまま返す）で、並列のときに不合格になる（実装の段階で `docker compose exec backend pytest -n 2` で確かめ、結果をここに書く） |
| TC-02 | `core/tests/test_I733_test_settings.py::test_worker_redis_location_unit` — DB の番号を付け替える関数 `worker_redis_location(url, worker)` の単体: `('redis://localhost:6379/0', 'gw0')` → `'redis://localhost:6379/1'`・`('redis://redis:6379/0', 'gw3')` → `'redis://redis:6379/4'`・`(url, None)` → `url` のまま・`(url, 'gw15')` → `ValueError`（Redis の既定の DB は 0〜15） | 4 つの組がすべて期待どおり | pytest | 関数を `return url` に変えると 1・2 番目が不合格になる（実装の段階で確かめ、結果をここに書く） |
| TC-03 | `scripts/claude/tests/test_i733_oracle_parts.sh` — 見張りの差分テスト（`guard_bash_oracle.py`）の `--list --part 1/2` と `--list --part 2/2` の和が `--list`（全体）と同じ・重なりが無い・どちらも空でない。`--part 0/2`・`3/2`・`a/2`・`1/0` は終了コード 2 で、組み合わせを出さない | 全部の確かめが合格（終了コード 0） | ハーネス（CI の Harness Tests・決定論ゲート） | `guard_bash_oracle.py` の選び方を `i % N == 0`（どの part も同じ組み合わせ）にした写しで、和が全体と違い不合格になる。範囲の確かめを外した写しで `0/2` が通り不合格になる（fix-loop で確かめ、結果をここに書く） |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i733_oracle_parts.sh
python3 -m py_compile scripts/claude/tests/guard_bash_oracle.py
bash -n scripts/claude/tests/test_guard_bash_oracle_2.sh
```
