# I698 手動テスト: I499 のレビューの残り（celery のテストの待ちの上限・開発用の依存の監査・入力と固定のずれの確かめ）

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | 実装の後、`docker compose up -d --build --renew-anon-volumes backend celery celery-beat` でイメージとコンテナを作り直し、1 分待ってから `docker compose ps --format "{{.Service}} {{.Status}}"` と `docker compose logs --tail=50 celery` を見る | backend・celery・celery-beat の状態が `Up … (healthy)`。作り直した後の celery のログに `Connected to redis://:**@redis:6379/0` と `celery@… ready.` が出て、`OperationalError`・`Timeout reading from socket` が出ていない | Claude |  | ソケットの上限（5 秒）を足した設定で、ワーカーと beat がふだんどおり動くか |
| 2 | PR #702 の CI の backend-lint のログを `gh run view --job=<backend-lint のジョブ> --log` で見る | `pip-audit -r requirements.txt -r requirements-dev.txt` を流した段が `No known vulnerabilities found` で終わり、`Lock files match inputs` の段が `git diff --exit-code` まで流れて成功している | Claude |  |  |

結論: OK / NG
