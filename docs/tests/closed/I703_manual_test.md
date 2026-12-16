# I703 手動テスト: I698 のレビューの残り（依存の固定のずれの確かめ・Redis のほかの接続の待ちの上限）

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | 実装の後、`docker compose up -d --build --renew-anon-volumes backend celery celery-beat` でイメージとコンテナを作り直し、6 分待ってから `docker compose ps --format "{{.Service}} {{.Status}}"` と `docker compose logs --since 6m backend celery celery-beat` を見る | backend・celery・celery-beat の状態が `Up … (healthy)`。6 分間のログに `Timeout reading from socket`・`TimeoutError`・`OperationalError`・`Connection to broker lost`・`Exception ignored` が 1 行も無い。celery のログに `celery@… ready.` が出ている | Claude | OK（2026-12-07 12:04 作り直し・12:10 確認。backend・celery・celery-beat とも `Up 6 minutes (healthy)`。6 分間のログは `/health/` の 200 だけで、挙げた語は 0 行。`celery@d3af65ecc5a4 ready.`〔12:04:38〕。キャッシュの上限 0.5 秒の版で確かめた） | 結果の保存先（5 秒）とキャッシュ（fix-loop で 0.5 秒）の上限を足した設定で、ふだんの動き（ワーカーの待ち・ヘルスチェックのキャッシュの読み書き）が上限で切れないか（R1） |
| 2 | PR #704 の CI の backend-lint のログを `gh run view --job=<backend-lint のジョブ> --log` で見る | `Lock files match inputs` の段が `sh scripts/compile-requirements.sh "$work"` と `sh scripts/check-lock-pins.sh . "$work"` を流して成功している（段が緑。依存を変えていない PR なので違いの行が出ない） | Claude | OK（2026-12-07・run 47737769958 の Backend Lint & Security〔pass・2m0s〕。`Lock files match inputs` の段は 2 つのスクリプトを流し、違いの行の出力は無し。ジョブのログに `##[error]` は 0 件） | 本物の pip-compile（PyPI につながる CI）で、新しい段が動くか |

結論: Claude の 2 件とも OK。Human の項目なし
