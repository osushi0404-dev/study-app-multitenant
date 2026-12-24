# I828 手動テスト: 本番の構成を手元で動かす

前提: No.1 で起動した構成（プロジェクト名 `study-prod-local`・`https://localhost:8443`）。No.2 以降の `P` は `docker compose -p study-prod-local` の略。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | プロンプトに `! bash scripts/prod-local.sh up` を入力する | 最後に 6 つのサービスが `Healthy` か `Started` と表示され、エラーが出ずに終わる | Human |  | 試した手段: `docker compose -f`。見張りの許す形の一覧に無く、Claude からは止まる（I710。安全装置なので広げない）。実装のステップ 5 で済んでいて、その後に変更が無ければ、やり直さずその結果を使う |
| 2 | `P ps -a` を見る（AC1・AC6） | 6 つとも `Up`。ホストのポートが出るのは `frontend` の 8080・8443 だけ | Claude |  |  |
| 3 | `P exec -T backend` で、動いているプロセス・利用者・`/app/.env` の有無を見る。`docker inspect` の Mounts も見る（AC1・AC9） | gunicorn が利用者 `django` で動く。`/app/.env` が無い。ソースの bind mount が無い | Claude |  | `docker inspect` は `--format` で Mounts だけを出し、環境変数を出さない |
| 4 | e2e のコンテナから、この機械の 5432・6379・8000 番と、本番の構成の DB・Redis・backend への接続を試す（AC6） | 本番の構成の 3 つには、どれもつながらない | Claude |  | 開発用のポート（5452・6399・8020）は別物 |
| 5 | `http://localhost:8080/` を開く | 301 で `https://localhost/` に移る案内が返る | Claude |  | 手元だけポートが 8443 なので、移った先は開かない |
| 6 | `https://localhost:8443/`・`/login`・`/admin/users`・`/assets/` のファイル・`/api/` の応答のヘッダーを見る（AC7） | どれも `X-Robots-Tag: noindex`。`/admin/users` は画面の HTML（Django の管理画面でない）。`/assets/` は `immutable`、HTML は `no-cache` | Claude |  |  |
| 7 | `https://localhost:8443/api/` の下を `X-Forwarded-Proto: http` を付けて呼ぶ（AC2・AC3） | 301 にならず、付けないときと同じ応答が返る（偽の値が backend に届けば 301 になる） | Claude |  |  |
| 8 | `P exec -T backend python manage.py create_official_organization …` でリンクを作り、`e2e/prod/smoke.spec.ts` で、登録 → ログアウト → パスキーでログイン → 科目と問題を作る → クイズに答える、を通す（AC3・AC4） | ダッシュボードが出て、クイズの結果の画面に答えた 1 問が出る。通信はすべて `https://localhost:8443` 宛て。コンソールに新しいエラーが無い | Claude |  | リンクの値は記録に書かない |
| 9 | 8 の中で、約 4.9MB の PNG を付けて問題を作る（AC10） | 201 が返り、画像が画面に出る | Claude |  |  |
| 10 | `P stop db` の後、backend の状態を見て、`P start db` で戻す（AC11） | 止めている間に backend が `unhealthy` になり、戻すと `healthy` になる | Claude |  |  |
| 11 | 各コンテナの `/sys/fs/cgroup/memory.current` を、8 の直後に読む | 6 つの値と合計を記録する（2GB に収まるかの判断の材料。合否は付けない） | Claude |  |  |
| 12 | 開発用の `docker compose ps` と `http://localhost:3020/login` を見る（AC8） | 開発の 6 つが今までどおり動き、ログインの画面が出る | Claude |  |  |
| 13 | プロンプトに `! bash scripts/prod-local.sh down` を入力する | `study-prod-local` のコンテナと volume が消える | Human |  | 試した手段: `docker compose -f`。No.1 と同じ理由で Claude からは止まる。No.2〜12 が終わってから行う |

## 画面確認
理由: `frontend/src` を変えない。本番の構成の画面は No.8 で確かめ、画像を `.evidence/I828/` に置く。

| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論:
