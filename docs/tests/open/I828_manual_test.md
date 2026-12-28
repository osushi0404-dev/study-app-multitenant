# I828 手動テスト: 本番の構成を手元で動かす

前提: No.1 で起動した構成（プロジェクト名 `study-prod-local`・`https://localhost:8443`）。No.2 以降の `P` は `docker compose -p study-prod-local` の略。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | プロンプトに `! bash scripts/prod-local.sh` を入力する | 最後に 6 つのサービスが `Healthy` か `Started` と表示され、エラーが出ずに終わる | Human | OK（12-27・`ENV DEBUG=False` を足したイメージで流し直し。6 つとも Healthy） | 試した手段: `docker compose -f`。見張りの許す形の一覧に無く、Claude からは止まる（I710。安全装置なので広げない）。実装のステップ 5 で済んでいて、その後に変更が無ければ、やり直さずその結果を使う |
| 2 | `P ps -a` を見る（AC1・AC6） | 6 つとも `Up`。ホストのポートが出るのは `frontend` の 8080・8443 だけ | Claude | OK（12-29）: 6 つとも Up。ポートは frontend の 8080・8443 だけ |  |
| 3 | `P exec -T backend` で、動いているプロセス・利用者・`/app/.env` の有無を見る。`docker inspect` の Mounts も見る（AC1・AC9） | gunicorn が利用者 `django` で動く。`/app/.env` が無い。ソースの bind mount が無い | Claude | OK（12-29）: gunicorn（2 workers）・利用者 django・/app/.env なし。backend・celery・celery-beat のマウントは 0 | `docker inspect` は `--format` で Mounts だけを出し、環境変数を出さない |
| 3b | `docker inspect --format '{{range .Config.Env}}{{if eq . "DEBUG=False"}}{{.}}{{end}}{{end}}' study-prod-local-backend`（コンテナでなくイメージの値） | `DEBUG=False` が出る（compose を通さなくても開発モードにならない） | Claude | OK（12-29）: `DEBUG=False` | 式が当たった行だけを出すので、ほかの環境変数は出ない |
| 4 | `docker inspect` の `NetworkSettings.Ports` を、本番の構成の DB・Redis・backend・celery・celery-beat のコンテナごとに見る（AC6） | 5 つとも、ホスト側の割り当て（`HostPort`）が無い | Claude | OK（12-29）: 5 つとも HostPort なし | 開発環境のポートと取り違えないよう、接続でなくコンテナの割り当てで見る |
| 5 | `http://localhost:8080/` を開く | 301 で `https://localhost/` に移る案内が返る | Claude | OK（12-27）: 301・https://localhost/login（nginx のコンテナの中から http://localhost/login を呼んで確かめた） | 手元だけポートが 8443 なので、移った先は開かない |
| 6 | `https://localhost:8443/`・`/login`・`/admin/users`・`/assets/` のファイル・`/api/` の応答のヘッダーを見る（AC7） | どれも `X-Robots-Tag: noindex` と `Strict-Transport-Security: max-age=31536000`（`includeSubDomains` なし）。`/admin/users` は画面の HTML（Django の管理画面でない）。`/assets/` は `immutable`、HTML は `no-cache` | Claude | OK（12-29）: prod/smoke.spec.ts の 2 本目で確かめた |  |
| 7 | `https://localhost:8443/api/` の下を `X-Forwarded-Proto: http` を付けて呼ぶ（AC2・AC3） | 301 にならず、付けないときと同じ応答が返る（偽の値が backend に届けば 301 になる） | Claude | OK（12-29）: 付けても付けなくても 401。転送なし（同じ spec） |  |
| 7b | ログインなしで `/api/` の下を `X-Forwarded-For: 203.0.113.9` を付けて呼び、401 にする。`P exec` で `/app/logs/errors.jsonl` のその要求の `X-Forwarded-For` を見る（V2） | 記録の値は実際の接続元 1 つだけで、`203.0.113.9` を含まない | Claude | OK（12-27）: 記録の 9 件とも 172.23.0.1 だけ・203.0.113.9 は 0 件 |  |
| 8 | `P exec -T backend python manage.py create_official_organization …` でリンクを作り（出力はコンテナの `/tmp/` に書き、`cp` で `e2e/prod/registration-link.txt` に運ぶ）、`docker compose run --rm --no-deps -T e2e npx playwright test -c prod` で、登録 → ログアウト → パスキーでログイン → 科目と問題を作る → クイズに答える、を通す（AC3・AC4） | ダッシュボードが出て、クイズの結果の画面に答えた 1 問が出る。通信はすべて `https://localhost:8443` 宛て。コンソールに新しいエラーが無い | Claude | OK（12-29）: 2 passed。通信は https://localhost:8443 だけ。コンソールは、もとからある 2 件（ログイン前の設定の読み込みの 401 とその記録）だけ | リンクの値は記録に書かない |
| 9 | 8 の中で、約 4.9MB の PNG を付けて問題を作る（AC10） | 201 が返り、画像が画面に出る | Claude | OK（12-29）: 201。約 4.8MB の PNG が画面に出た |  |
| 10 | `P stop db` の後、backend の状態を見て、`P start db` で戻す（AC11） | 止めて 1 分以内に backend が `unhealthy` になり、戻して 1 分以内に `healthy` になる | Claude | OK（12-27）: 止めて約 1 分で unhealthy・戻して 45 秒後の確認で healthy |  |
| 11 | 各コンテナの `/sys/fs/cgroup/memory.current` を、8 の直後に読む | 6 つの値と合計を記録する（2GB に収まるかの判断の材料。合否は付けない） | Claude | 12-27: db 130MB・redis 10MB・backend 182MB・celery 112MB・celery-beat 92MB・frontend 26MB、合計 約 552MB |  |
| 12 | 開発用の `docker compose ps` と `http://localhost:3020/login` を見る（AC8） | 開発の 6 つが今までどおり動き、ログインの画面が出る | Claude | OK（12-27）: 開発の 6 つとも Up のまま。`/login` が「学習アプリ - 効率的な学習体験」の題で開いた |  |
| 13 | No.2〜12 の後に `docker compose -p study-prod-local down -v --remove-orphans` を流し、`docker ps -a` と `docker volume ls` を見る | `study-prod-local` のコンテナと volume が 1 つも残らない。開発環境のものは残っている | Claude | OK（12-29）: コンテナ・volume とも 0。開発の 6 つは動いたまま | DB のデータの操作は承認なし（I725） |

## 画面確認
理由: `frontend/src` を変えない。本番の構成の画面は No.8 で確かめ、画像を `.evidence/I828/` に置く。

| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: OK（No.1〜13 すべて）
