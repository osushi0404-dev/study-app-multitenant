# I733 自動テスト: Backend Tests を速くする（pytest の並列化とハーネスの組の重さの直し）

実行コマンド（例）: `docker compose exec backend pytest core/tests/test_I733_test_settings.py`（全体は CI の Backend Tests が並列で流す）

結果:
- backend: 実装前のため未実行
- frontend: 対象なし

## テストケース

| TC | 内容 | 期待値 | 種別 | 失敗の注入（FG） |
|---|---|---|---|---|
| TC-01 | `core/tests/test_I733_test_settings.py::test_worker_redis_db` — 並列のプロセスの中（環境変数 `PYTEST_XDIST_WORKER` が `gw<N>`）では、`settings.CACHES` の全部の項目の `LOCATION` が Redis の DB `N+1` を指す。並列でないとき（変数なし）は `REDIS_URL` のまま | 並列のとき: 全部の `LOCATION` が `/<N+1>` で終わる（`gw0` → `/1`）。並列でないとき: 全部の `LOCATION` が `settings.REDIS_URL` と同じ | pytest（CI の Backend Tests は `-n 4` なので並列の側だけが走る。並列でない側は手元の `-n` なしの流し〔手動テスト 7〕で走る。関数の両方の分岐は TC-02 が覆う） | `core/settings_test.py` の DB の番号の付け替えを外した写し（`LOCATION` を元のまま返す）で、並列のときに不合格になる（実装の段階で `docker compose exec backend pytest -n 2` で確かめ、結果をここに書く） |
| TC-02 | `core/tests/test_I733_test_settings.py::test_worker_redis_location_unit` — DB の番号を付け替える関数 `worker_redis_location(url, worker)` の単体: `('redis://localhost:6379/0', 'gw0')` → `'redis://localhost:6379/1'`・`('redis://redis:6379/0', 'gw3')` → `'redis://redis:6379/4'`・`(url, None)` → `url` のまま・`(url, 'gw15')` → `ValueError`（Redis の既定の DB は 0〜15） | 4 つの組がすべて期待どおり | pytest | 関数を `return url` に変えると 1・2 番目が不合格になる（実装の段階で確かめ、結果をここに書く） |

## 決定論ゲート（自動実走）
<!-- このイシューで足す決定論のテストは pytest（TC-01・TC-02）だけで、CI の Backend Tests が流す。review-gate で 1 回流すゲートは無い -->
