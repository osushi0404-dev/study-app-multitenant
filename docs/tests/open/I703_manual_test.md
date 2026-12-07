# I703 手動テスト: I698 のレビューの残り（依存の固定のずれの確かめ・Redis のほかの接続の待ちの上限）

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | 実装の後、`docker compose up -d --build --renew-anon-volumes backend celery celery-beat` でイメージとコンテナを作り直し、6 分待ってから `docker compose ps --format "{{.Service}} {{.Status}}"` と `docker compose logs --since 6m backend celery celery-beat` を見る | backend・celery・celery-beat の状態が `Up … (healthy)`。6 分間のログに `Timeout reading from socket`・`TimeoutError`・`OperationalError`・`Connection to broker lost`・`Exception ignored` が 1 行も無い。celery のログに `celery@… ready.` が出ている | Claude |  | 結果の保存先とキャッシュに 5 秒の上限を足した設定で、ふだんの動き（ワーカーの待ち・ヘルスチェックのキャッシュの読み書き）が上限で切れないか（R1） |
| 2 | PR #704 の CI の backend-lint のログを `gh run view --job=<backend-lint のジョブ> --log` で見る | `Lock files match inputs` の段が `sh scripts/compile-requirements.sh "$work"` と `sh scripts/check-lock-pins.sh . "$work"` を流して成功している（段が緑。依存を変えていない PR なので違いの行が出ない） | Claude |  | 本物の pip-compile（PyPI につながる CI）で、新しい段が動くか |

結論:
