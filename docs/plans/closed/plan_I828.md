# I828 計画書: 本番用の設定を直し、手元で本番の構成を動かす

## 基本情報
- **計画書ID**: plan_I828
- **関連イシュー**: #828
- **Draft PR**: #834
- **作成根拠資料**: docs/issues/open/I828.md（起点イシュー・GitHub の本文の写し）
- **実装後評価**: docs/reviews/open/I828_review.md
- **作成日**: 2026-12-24

## 1. 背景/目的
- 本番環境はまだ無く、本番用の設定は一度も通して動かしていない。後の #829（登録の制限）・#830（パスワードの入口を閉じる）・#831（AWS）が、この本番の構成を前提にする
- 本番と同じ構成（DEBUG=False・組み立てた画面・gunicorn・nginx・https）が手元で起動し、パスキーでログインしてクイズを解ける。検索エンジンに載らない

### 調査結果
**原因の概要**: 本番用の設定は書きかけのまま一度も動かされておらず、足りないファイル・仮の値・開発用の既定値が残っている。

**詳細**（1〜7 はイシュー本文の番号。8〜13 は計画の調査で見つけたもの）:
1. `docker-compose.yml` の `nginx`（`production` の profile）が、無いファイル `./nginx/nginx.conf` を読む
2. `frontend_build` の volume に画面を入れる処理が無い。一方 `frontend/Dockerfile` は、組み立てた画面を nginx のイメージに入れる形で動いている（CI の `Frontend Production Build` が組み立てを確かめている）
3. `frontend/.env.production` の `VITE_API_BASE_URL` が仮の値。`frontend/src/services/api.ts:54` は `?? ''` なので、空にすれば同じ origin に通信する
4. `backend/core/settings.py` は DEBUG=False で `SECURE_SSL_REDIRECT = True` だが `SECURE_PROXY_SSL_HEADER` が無い
5. `SECRET_KEY`・`DEBUG` の既定値が開発用（`settings.py:17-20`）。JWT の署名鍵（`SIGNING_KEY`）も同じ値
6. 本番の形の compose の定義が無い。DB・Redis・backend のポートもホストに開く
7. 検索よけが無い
8. **`backend/.dockerignore` が無い**: `COPY . /app/` で手元の `backend/.env` がイメージに入り、`settings.py` の `load_dotenv()` がそれを読む。`SECRET_KEY` を設定し忘れても開発用の値で起動し、5 の「止める」が効かない
9. **画像を登録できない**: nginx の既定の本文の上限は 1MB。アプリは 1 枚 5MB（`backend/problems/utils.py:21`）・1 回に問題用 5 枚と解説用 5 枚（`backend/problems/views.py` の `perform_create`）まで受ける
10. **起動の点検が走らない**: `accounts/checks.py`（E001〜E004）は `manage.py` の点検で動き、gunicorn の起動だけでは動かない
11. **`add_header` の引き継ぎ**: nginx は、内側の `location` に `add_header` が 1 つでもあると外側の `add_header` を引き継がない。今の `nginx/default.conf` の書き方に足すと HTML に検索よけが付かない
12. **ヘルスチェックが見せかけになる**: DEBUG=False では `/health/` も https へ転送される。`curl -f` は 301 を成功とみなすので、DB につながらなくても「正常」になる
13. **`/admin/` の衝突**: 画面にも `/admin/users` のルートがある（`frontend/src/App.tsx:83-85`）。今の nginx の設定は `/admin/` を Django に渡すので、本番では画面の再読み込みで Django の管理画面に変わる

**実験で確かめたこと（2026-12-24）**: e2e のコンテナ（Playwright 1.65.2 の chromium）で
- 自己署名の証明書の `https://localhost`（`ignoreHTTPSErrors`）でも、仮想の認証器でパスキーの登録が通る（`webauthn OK public-key`）
- コンテナの既定の経路の先（gateway）を `--host-resolver-rules` で `localhost:<ポート>` に当てると、この機械の公開ポートに届く（backend の 8020 番の `/health/` が 200）

**道具の制約**:
- 見張り（`pretooluse_guard.py` の `_i710_compose`）は `docker compose -f` を許さない（人の見ていない設定ファイルを外で動かさないため）。本番用の compose の起動は、ユーザーが `!` で流す。避ける書き方はしない。起動した後の `docker compose -p <名前> ps|logs|exec` は許す形に入る
- Playwright MCP は `.mcp.json` の `--allowed-origins` で `http://localhost:*` だけを許す。設定は変えず、e2e のコンテナの Playwright で確かめる
- `docker-compose.yml` の Edit は毎回ユーザーの承認が要る（`.claude/settings.json` の `ask`）

**規約の照合**: `rules/ultimate_django_coding_standards.md:169`（秘密は環境変数から読み、コードと既定値に書かない。本番では DEBUG=False）に合わせる。

## 2. 受け入れ条件
イシューの 8 つに、調査で見つけた 3 つ（★）を足す。
- [x] AC1: 本番の構成が DEBUG=False・gunicorn・本番用の段で動き、ソースの bind mount が無い。celery・celery-beat も動く。本番のイメージは、`DEBUG` を渡し忘れても開発モードで動かない
- [x] AC2: 外から偽の `X-Forwarded-Proto` を送っても nginx が上書きする
- [x] AC3: 本番の構成が手元で起動し、https で画面が開き、パスキーのログインとクイズの回答ができる（転送が繰り返されない）
- [x] AC4: 画面の通信が同じ origin の `/api/` に届く
- [x] AC5: DEBUG=False で `SECRET_KEY` が未設定・既定の値なら起動しない（自動テスト）
- [x] AC6: 外に開くのは nginx のポートだけで、DB・Redis・backend に直接つながらない
- [x] AC7: 画面の HTML の応答に `X-Robots-Tag: noindex` が付く
- [x] AC8: 開発環境の起動と CI は今までどおり動く
- [x] AC9★: 手元の `backend/.env` が本番のイメージに入らない
- [x] AC10★: アプリが許す大きさの画像（5MB まで）が nginx で断られない
- [x] AC11★: DB につながらないとき、backend のヘルスチェックが「正常」にならない

## 3. 影響範囲
- Backend: `core/settings.py`（DEBUG=False のときだけ動きが変わる）・`core/middleware.py`（効いていない HSTS の行を消す）・`Dockerfile` の本番の段・`.dockerignore`（新規）・`.env.example`
- Frontend: `nginx.conf`・`nginx-headers.conf`（新規）・`nginx-proxy.conf`（新規）・`Dockerfile`・`.env.production`（画面のコードは変えない）
- DB: なし（手元の本番の構成は、別のプロジェクト名の新しい空の DB）
- Config/Infra: `docker-compose.prod.yml`（新規）・`docker-compose.yml`（使われていない `nginx` と `frontend_build` を消す）・`nginx/`（消す）・`scripts/prod-local.sh`（新規）
- API の URL・レスポンス・権限・DB の項目の変更は無い

## 4. 変更点一覧（具体）

### 修正アプローチ
- 開発用の `docker-compose.yml` に混ぜず、本番用の `docker-compose.prod.yml` を 1 つ作る。サーバーで誤って開発用のサービス（ポートを開く・`runserver`）が起きないようにするため
- 外に開くのは nginx（`frontend` のイメージ）だけ。そこで https を受け、組み立てた画面を配り、`/api/` だけを backend に渡す（中継は 1 段。`NUM_PROXIES = 1` と #830 の前提に合う）
- 設定の漏れは起動のときに止める。必須の値は compose の `${名前:?}` で、弱い `SECRET_KEY` は Django の設定で止める（二重）

### 4-1. `backend/core/settings.py`
- DEBUG=False で弱い `SECRET_KEY` なら `ImproperlyConfigured`。Django の点検（`accounts/checks.py` の形）でなく設定の読み込みで止める。点検は gunicorn・celery では動かないため（調査結果 10）
  ```python
  # JWT の署名鍵も同じ値なので、公開されている値で本番を動かすと誰でもログインの印を作れる。
  # システムチェックは gunicorn・celery の起動では動かないので、ここで止める（I828）
  SECRET_KEY_MIN_LENGTH = 50  # Django の security.W009 と同じ基準
  if not DEBUG and (len(SECRET_KEY) < SECRET_KEY_MIN_LENGTH or SECRET_KEY.startswith('django-insecure-')):
      raise ImproperlyConfigured('DEBUG=False では、50 文字以上の SECRET_KEY を環境変数で設定してください')
  ```
  例外の文に値は出さない。`.env.example` の例の値（20 文字）も長さで止まる
- `if not DEBUG:` に `SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')` を足す。backend はホストにポートを開かず、nginx が必ず上書きすることが前提である旨をコメントに書く
- `SECURE_HSTS_INCLUDE_SUBDOMAINS`・`SECURE_HSTS_PRELOAD` を消す（既定の False）。ドメインが未定（#831）で、同じドメインのほかの名前まで https に縛り、preload は取り消しに時間がかかるため。`SECURE_HSTS_SECONDS` は残す
- `backend/core/middleware.py:261-263`（`SecurityHeadersMiddleware` が、https でない応答に `includeSubDomains` 付きの HSTS を付ける 3 行）を消す。http の応答の HSTS はブラウザが無視するので効いておらず、上の判断とも食い違う。https の応答の HSTS は Django の `SecurityMiddleware` が付ける
- `NUM_PROXIES` のコメントの `nginx/default.conf` を `frontend/nginx.conf` に直す

### 4-2. `backend/Dockerfile`・`backend/.dockerignore`・`backend/.env.example`
- 本番の段の `collectstatic --noinput || true` を外し、失敗したら組み立てを止める（`mkdir`・`collectstatic`・利用者の作成を `&&` でつなぐ）
- 本番の段の `collectstatic` の後（`USER django` の前）に `ENV DEBUG=False` を置く。`docker-compose.prod.yml` を通さずにこのイメージを起動し、`DEBUG` を渡し忘れても、開発モードで動かないようにする（弱い `SECRET_KEY` なら 4-1 の判定で止まる）。`collectstatic` の前に置くと、組み立ての間は `SECRET_KEY` が無いので 4-1 の判定で組み立てが止まる。`settings.py` の既定（True）は変えない（開発と CI が未設定で動いており、CI の設定は安全装置の変更になる）。compose の `DEBUG: "False"` は残す（compose の定義だけを見て分かるようにする）
- `.dockerignore`: `.env`・`*.env`・`.env.*`（`!.env.example`）・`logs`・`staticfiles`・`**/__pycache__`・`**/.pytest_cache`・`.ruff_cache`・`celerybeat-schedule`・`.claude`
- `.env.example`: 開発用である旨と、本番の値は `docker-compose.prod.yml` の先頭の一覧を見る旨を書く

### 4-3. `frontend/nginx.conf`（本番の nginx の設定をここに寄せる）・`frontend/Dockerfile`・`frontend/.env.production`
- 画面を持つイメージと設定が同じ場所にあり、CI がこのイメージを組み立てているので、`frontend/nginx.conf` に寄せて `nginx/default.conf` は消す
- 80 番: `return 301 https://$host$request_uri;` だけ
- 443 番: `ssl_certificate /etc/nginx/certs/fullchain.pem`・`ssl_certificate_key /etc/nginx/certs/privkey.pem`（証明書は起動のときに渡す。イメージに入れない）・`server_tokens off`。本文の上限は既定の 1MB のまま
- `location /api/`:
  - `resolver 127.0.0.11 valid=10s;` と `set $backend http://backend:8000; proxy_pass $backend;`。更新で backend のコンテナの住所が変わっても、nginx を起こし直さずに届く
  - `Host $host`・`X-Real-IP $remote_addr`・`X-Forwarded-For $remote_addr`・`X-Forwarded-Proto $scheme`。どちらも外から来た値を捨てて上書きする。中継は 1 段なので足し込みは要らず、足し込むと先頭の値を読む `core/middleware.py:118-120`・`core/monitoring.py` の `_get_client_ip` の記録を偽れる（DRF のスロットルは `NUM_PROXIES = 1` なので、値が 1 つでも正しく読む）
  - `add_header X-Robots-Tag noindex always;`（ほかの守りのヘッダーは Django が付けているので重ねない）
- `location /api/problems/`: `client_max_body_size 55m`（5MB × 10 枚＋文字の分）。中継の設定（`resolver`・`proxy_pass`・ヘッダー）は `frontend/nginx-proxy.conf` にまとめ、`/api/` と両方で読む
- `location /assets/`: `try_files $uri =404`・1 年のキャッシュ（ファイル名に中身の印が入る）・共通のヘッダー
- `location /`: `try_files $uri /index.html`・`Cache-Control: no-cache`・共通のヘッダー
- 共通のヘッダー（`X-Robots-Tag: noindex`・`X-Frame-Options: DENY`・`X-Content-Type-Options: nosniff`・`Referrer-Policy: strict-origin-when-cross-origin`・`Strict-Transport-Security: max-age=31536000`〔`includeSubDomains` なし〕）は `frontend/nginx-headers.conf`（新規）に置き、`add_header` を持つ `location` ごとに `include` する（調査結果 11）。404 などの応答にも付くよう、どれも `always` を付ける。効かない古い `X-XSS-Protection` は写さない
  - 手元の localhost への影響: 証明書に誤りのある接続の HSTS はブラウザが無視する決まり（RFC 6797 8.1）なので、自己署名の証明書で開いても、開発の `http://localhost:<ポート>` は https に縛られない。手元の証明書を信頼済みに登録しないことを手順書に書く
- `/admin/`・`/static/`・`/health/`・`/monitoring/` は backend に渡さない（画面のルートとして `index.html` を返す）。監視の画面（`Monitoring.tsx`）が動かないのは開発と同じで、#677 で撤去する予定
- `Dockerfile`: `nginx-headers.conf`・`nginx-proxy.conf` を `/etc/nginx/snippets/` に写す行と `EXPOSE 443` を足す
- `.env.production`: `VITE_API_BASE_URL=`（空）
- `robots.txt` は変えない（イシューの方針）

### 4-4. `docker-compose.prod.yml`（新規）
- 先頭のコメントに、要る値の一覧（`SECRET_KEY`・`DB_PASSWORD`・`SITE_DOMAIN`・`SITE_ORIGIN`・`TLS_CERT_DIR`。任意は `HTTP_PORT`〔80〕・`HTTPS_PORT`〔443〕）と、値の例は書かず作り方だけを書く
- `name: study-prod`。全サービス `restart: unless-stopped`

| サービス | 中身 |
|---|---|
| `db` | 開発と同じ指紋つきの postgres。`POSTGRES_DB: learning_app`・`POSTGRES_USER: postgres`・`POSTGRES_PASSWORD: ${DB_PASSWORD:?}`・`postgres_data`・`init-db.sql`（`:ro`）・`pg_isready`。ポートは開かない |
| `redis` | 開発と同じ指紋つき・同じ起動の引数・`redis_data`。ポートは開かない |
| `backend` | `target: production`。起動は `sh -c "python manage.py check && python manage.py migrate --noinput && exec gunicorn --bind 0.0.0.0:8000 --workers 2 --access-logfile - core.wsgi:application"`。ポートは開かない |
| `celery` | 同じイメージ。`celery -A core worker -l info --concurrency 1`（既定は CPU の数だけ増え、2GB に合わない）。今と同じ ping の確かめ |
| `celery-beat` | 同じイメージ。`celery -A core beat -l info`。今と同じ確かめ |
| `frontend` | `frontend/Dockerfile`。`${HTTP_PORT:-80}:80`・`${HTTPS_PORT:-443}:443`・`${TLS_CERT_DIR:?}:/etc/nginx/certs:ro`。backend が正常になってから起動 |

- backend・celery・celery-beat の環境変数は 1 か所（`x-backend-env`）にまとめる: `DEBUG: "False"`（固定）・`SECRET_KEY: ${SECRET_KEY:?}`・`DB_HOST: db`・`DB_PASSWORD: ${DB_PASSWORD:?}`・`REDIS_URL`・`ALLOWED_HOSTS: ${SITE_DOMAIN:?}`・`FRONTEND_URL`／`WEBAUTHN_ALLOWED_ORIGINS: ${SITE_ORIGIN:?}`・`WEBAUTHN_RP_ID: ${SITE_DOMAIN:?}`
- backend のヘルスチェック: `curl -fsS -H 'X-Forwarded-Proto: https' -H "Host: $$ALLOWED_HOSTS" http://localhost:8000/health/`。転送されず、DB につながらなければ 503 で失敗する（調査結果 12）。`interval: 10s`・`timeout: 5s`・`retries: 3`・`start_period: 60s`（開発用の 18 回は気づくのが遅いので減らす。最初の migrate の間は `start_period` が守る。ステップ 5 で起動にかかった時間を見て、足りなければ延ばす）
- celery・celery-beat は backend が正常になってから起動する（migrate の後）

### 4-5. `docker-compose.yml`・`nginx/`
- 使われていない `nginx` のサービスと `frontend_build` の volume を消し、`nginx/default.conf` を消す（`backend_static` は開発の backend が使うので残す）

### 4-6. `scripts/prod-local.sh`（新規・手元で確かめるための入口）
- `up`: `.prod-local/`（gitignore に足す）に、自己署名の証明書（`openssl`・localhost）と乱数の `SECRET_KEY`・`DB_PASSWORD` の `prod.env` を無ければ作り、`docker compose -p study-prod-local -f docker-compose.prod.yml --env-file .prod-local/prod.env up -d --build --wait` を流す。ポートは 8080・8443
- プロジェクト名を `study-prod-local` に固定するので、本物の `study-prod` とは混ざらない
- 片付けはスクリプトに入れない。`docker compose -p study-prod-local down -v --remove-orphans` は見張りの許す形で、DB のデータの操作は承認なし（I725）なので Claude が流す
- 秘密の値は画面に出さない

### 4-7. `e2e/prod/`（新規・本番の構成の確かめ）
- `e2e/prod/playwright.config.ts` と `e2e/prod/smoke.spec.ts`。ふだんの E2E（`testDir: ./tests`）と CI には入らない。#829・#830 の確かめでも使い回す
- 流し方: `docker compose run --rm --no-deps -T e2e npx playwright test -c prod`（`--no-deps` で、開発の frontend と e2e-init を起こさない）
- 設定: `testDir` は設定と同じフォルダ・`baseURL: 'https://localhost:8443'`・`ignoreHTTPSErrors: true`・`retries: 0`（リンクは 1 回だけ使える）・`trace: 'off'`（トークンが残る）・`globalSetup` なし。`/proc/net/route` の既定の経路の行からこの機械の住所を求め、`launchOptions.args` に `--host-resolver-rules=MAP localhost:8443 <住所>:8443` を渡す（実験で確かめた形）
- 登録用リンクは `e2e/prod/registration-link.txt`（gitignore に足す）に書いて渡し、spec は URL の行だけを取り出し、読んだらすぐ消す。環境変数で渡すとコマンドにトークンが残るため。管理コマンドの出力は会話に出さず、コンテナの `/tmp/` に書いてから `docker compose cp` で運ぶ
- 画像は `e2e/test-results/` に出し、`.evidence/I828/` に写す。ワークツリーで e2e を初めて使うときは先に `npm install` が要る（どちらも手順書の 13 節に書く）

### 4-8. テストと手順書
- `backend/core/tests/test_I828_production_settings.py`（新規）・`scripts/claude/tests/test_i828_prod_compose.sh`（新規・TC-03・TC-04・TC-06）
- `scripts/claude/tests/test_i213_dependabot.sh`: 指紋で固定する確かめ（I1）の対象に `docker-compose.prod.yml` を足す
- `docs/runbooks/frontend-verify.md`: 「13. 本番の構成を手元で動かす（I828）」を足す（起動・確かめ・片付け・`!` で流す理由）
- `docs/runbooks/worktree.md:170`: nginx の説明を今の形に直す
- `scripts/claude/tests/test_compose_ports.sh`: TC-D4（既定の起動で 80・443 が開かない）を消す。`nginx` のサービスが無くなり、対象の無い確かめになるため。本番の構成のポートは TC-04 が見る

## 5. 実装手順（ステップ）
1. backend の設定: 失敗するテストを先に書き、4-1 を直す → TC-01・TC-02
2. イメージと nginx: 4-2・4-3（1 と並行してよい）
3. compose: 4-4・4-5・4-6（1・2 の後）。`docker-compose.yml` の Edit は承認の画面が出るので先に知らせる → TC-03・TC-04
4. 確かめの道具と手順書: 4-7・4-8
5. 実際の起動（3・4 の後。未知のリスクはここに集まるので、レビューの前に行う）: ユーザーに `! bash scripts/prod-local.sh` を 1 回流してもらい（レビュー前のスクリプトがサンドボックスの外で動くので、頼むときに実行する内容とホストのマウントを短く示す）、手動テストの 2 以降を Claude が先に一通り流す。直しが要れば直して、もう一度頼む
6. 開発環境は、消したサービスが起動していないので再起動は要らない

## 6. テスト計画
### 自動
- pytest（DEBUG=False の設定の読み込み）・compose の定義の確かめ。詳細は docs/tests/open/I828_auto_test.md
- DEBUG・環境変数は設定の読み込みのときに決まるので、差し替えでなく別のプロセスで設定を読み込んで確かめる
### 手動
- 手元で本番の構成を起動し、Playwright・curl・コンテナの中の確認で AC を確かめる。詳細は docs/tests/open/I828_manual_test.md

## 7. ロールバック
- PR を revert する。DB の変更は無い。手元の本番の構成は 4-6 の片付けのコマンドで消える
- 開発環境は DEBUG=True なので、4-1 の変更の影響を受けない

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: DEBUG=False で動く既存の環境が、弱い `SECRET_KEY` で起動しなくなる | 開発・CI は DEBUG を設定していない（既定の True）。本番環境はまだ無い。止まるのは狙いどおり | 回避 |
| R2: backend のポートが開くと、偽の `X-Forwarded-Proto` を信じてしまう | ポートを開くのは `frontend` だけであることを TC-04 が CI で見る | 回避 |
| R3: `-p` を付けた `docker compose exec` が、別の compose ファイルで起こしたコンテナに届かない | ステップ 5 の最初に確かめる。届かなければ、確かめのコマンドを `scripts/prod-local.sh` に足し、ユーザーに流してもらう | 回避 |
| R4: CI は本番の backend のイメージの組み立て・nginx の設定の誤りを見ない | `.github` の変更は安全装置の変更でユーザーの承認が要るため、この PR では変えない。壊れても #831 までは手元の起動で気づく。後に回す項目に書く | 受け入れ |
| R5: `.dockerignore` で開発の起動が変わる | 開発はソースを bind mount するので、イメージの中のファイルは使わない。CI の backend のテストと E2E で確かめる | 回避 |
| R6: 手元の自己署名の証明書では、ブラウザでの HSTS の効き方と証明書の自動更新を確かめられない | ヘッダーが付くことだけを手元で見る。残りは後に回す項目の表に書く | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている:
- 本番用の compose を分ける・同じ origin で配る・DEBUG=False を compose で固定・弱い `SECRET_KEY` で止める・gunicorn と celery／celery-beat・nginx のポートだけ開く・`X-Robots-Tag: noindex`・`robots.txt` で禁止しない・メモリを測って記録する

Claude が決めた（技術的な選択と理由）:
- nginx の設定は `frontend/nginx.conf` に寄せる — 画面と同じイメージに入り、volume の受け渡し（調査結果 2）が要らなくなる
- https は nginx が自分で受ける — 前にもう 1 段置くと `NUM_PROXIES`・#830 の前提が崩れる。証明書は置き場所を `TLS_CERT_DIR` で渡すだけにしておく
- `SECRET_KEY` は設定の読み込みで止める — 点検は gunicorn・celery で動かない
- HSTS の `includeSubDomains`・`preload` は付けない — 取り消しにくく、ドメインが未定
- `collectstatic` の `|| true` を外す — 失敗を隠さない
- `/admin/` は、新しい nginx の設定に初めから入れない — 画面の `/admin/users` とぶつかる（調査結果 13）ので、入れると画面が壊れる。残りは後に回す項目の表に書く
- メール・OpenAI の鍵は本番の構成に渡さない — 本番ではメールを使わない方針（#830）。AI の問題作成は鍵が無いと使えない。これは後で直す項目ではなく、この構成の仕様とする
- 見張りの許す形は広げない — 安全装置の変更になる。起動はユーザーが `!` で流す
- 一覧 I213.md F4・F5・F8: 残す — 指紋の対象を 1 つ足すだけで、指摘の箇所（ワークフロー・失敗の注入の見分け）には触らない
- 一覧 I586.md F2・F3・S1、I653.md F5、I725.md F28: 残す — 勉強用のワークツリー・volume の説明の節で、直す行（170 行）と別
- 一覧 I223.md B1〜B4・I224.md F9: 残す — GitHub の運用の話で関係しない

Danger Ops:
- 無（手元に別のプロジェクト名で新しく作るだけ。`down -v` が消すのもその中の空から作った DB）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| CI で本番の backend のイメージの組み立てと nginx の設定の文法を確かめる | #838 | `.github` の変更は承認が要る（R4） |
| django-ratelimit が nginx の後ろで正しい接続元を見ること | #830 | #830 の範囲に明記されている |
| ログの集め方と、コンテナのログの量の上限 | #833 | 通知とログのイシューの範囲。幹を先に（I708） |
| `/admin/` が外から開けないことの正式な確かめと、サーバーの中からの使い方 | #830 | イシューの「含まない」に明記 |
| 証明書の取り方・自動更新と、本物の証明書での HSTS の確かめ | #831 | イシューの「含まない」に明記 |
| 画面のファイルの圧縮（gzip） | #838 | 速さの細部。幹を先に（I708） |
| `CORS_ALLOWED_ORIGINS` が本番でも `localhost:3000` を許す | #838 | 本番は同じ origin で CORS を使わず、ログインの印が無ければデータは取れない。幹を先に（I708） |

## 11. 運用設計
- ログは標準出力（gunicorn の `--access-logfile -`）と今までのファイル
- 起動の順: db → backend（点検 → migrate → gunicorn）→ celery・celery-beat・frontend

## 12. コスト・保守見積もり
- 料金の増加なし。保守は `docker-compose.prod.yml` が 1 つ増える（イメージの指紋は Dependabot の docker-compose の対象〔最上位〕に入る見込み。届かないときも TC の指紋の確かめは残る）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | DEBUG=False で弱い `SECRET_KEY`（未設定・既定・例の値・短い値）のまま起動できる道が無い（TC-01） |
| V2 | 1 | 読んで可 | nginx を通さずに backend・DB・Redis に届く道が無い（TC-04）。外から来た `X-Forwarded-Proto`・`X-Forwarded-For` が backend に届かない |
| V3 | 2 | 読んで可 | TC-01・TC-03・TC-04 が、守りを外した写しで実際に落ちる |
| V4 | 3 | 読んで可 | 秘密の値（`backend/.env`・証明書の鍵・`prod.env`）が、イメージ・リポジトリ・画面の出力に入らない |

## 計画変更記録
- 2026-12-24 plan-review: 1 回目の指摘（docs/reviews/I828_plan_review_20261224_1313.md）を反映。後に回す項目を表にそろえた・`X-Forwarded-For` を上書きにした・画面の応答にも HSTS を付けた・本番の確かめの流し方とヘルスチェックの値を書いた・対象の無くなる TC-D4 を消す・片付けを Claude が流す形にした。計画レビューのやり直し: 要（Blocker の対応）
- 2026-12-24 plan-review: 2 回目の指摘（docs/reviews/I828_plan_review_20261224_1317.md・Warning 3・Info 6）を反映。DB の名前と gunicorn の起動の全文・ヘッダーの `always`・リンクの運び方・`X-Forwarded-For` の確かめを書き足した。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-24 design-security-review: 計画書の記載: `client_max_body_size 55m` を 443 番の全体に置く → 採った方法: `location /api/problems/` だけに置き、中継の共通の設定（`resolver`・ヘッダー・`proxy_pass`）は `frontend/nginx-proxy.conf`（新規）にまとめて `/api/` と両方で読む。`scripts/prod-local.sh` は `umask 077` で秘密のファイルを作る — 理由: 認証の前に大きい本文を受ける範囲を狭めるため。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-27 implement: 計画書の記載: `scripts/prod-local.sh` の `up`・nginx の共通のヘッダーの置き場所・No.8 で科目と問題を画面で作る → 採った方法: 引数は付けない（することが起動だけのため）・2 つの共通の設定は `/etc/nginx/snippets/` に写す・科目と問題は、画面と同じ API を画面の中から呼んで作る — 理由: 約 4.7MB の画像を手元のファイルなしで作れ、確かめたい nginx の上限を同じ経路で通る。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は変わらない）
- 2026-12-27 review-gate の前: 計画書の記載: なし（`/simplify` で見送った）→ 採った方法: 本番のイメージに `ENV DEBUG=False` を足す（4-2）。TC-06 と手動 No.3b を足し、No.1〜3 と No.8 はイメージを作り直した後に確かめ直す — 理由: 公開の前に直すべき設定漏れの備えで、1 行で済み、後に回す利点が無い。計画レビューのやり直し: 要（実装の範囲を足すため）
- 2026-12-27 plan-review: 3 回目の指摘（docs/reviews/I828_plan_review_20261227_1852.md・Warning 3・Info 3）を反映。本文を前の変更の記録に合わせ、TC-06 は「行があるか」だけを見る補助にし、合否の本体を手動 No.3b に置いた。80 番の転送先の `$host` は変えない（影響は送った本人だけ）。計画レビューのやり直し: 不要（findings への対応の追記だけ）

## レビュー結果
- [20261227_1852 判定: ✅ 完了](../../reviews/closed/I828_plan_review_20261227_1852.md)
- [20261224_1317 判定: ✅ 完了](../../reviews/closed/I828_plan_review_20261224_1317.md)
- [20261224_1313 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I828_plan_review_20261224_1313.md)

## セキュリティレビュー結果

**実施日**: 2026-12-24（12-27 に `ENV DEBUG=False` の分を追加。Blocker 0 のまま）

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| High | 認証・認可 | 公開されている既定の `SECRET_KEY` で動くと、誰でもほかの人のログインの印（JWT）を作れる | 必須: 4-1 の判定・compose の `:?`・`.dockerignore` の 3 つ。禁止: 判定を点検（checks）だけに置くこと・例外の文に値を出すこと |
| High | OWASP（設定ミス） | backend のポートが外に開くと、`X-Forwarded-Proto`・`X-Forwarded-For` を偽れる | 必須: ポートを開くのは `frontend` だけ（TC-04）・nginx が両方を上書き。禁止: `$proxy_add_x_forwarded_for`・`$http_x_forwarded_*` を渡すこと |
| Medium | OWASP（設定ミス） | compose を通さずに本番のイメージを起動し、`DEBUG` を渡し忘れると、開発モードで動き、エラーの画面に設定が出る。弱い `SECRET_KEY` の判定も働かない | 必須: イメージに `ENV DEBUG=False`（12-27 に追加・TC-06・手動 No.3b） |
| Medium | 機密情報 | 証明書の鍵・`prod.env`・登録用リンクが、イメージ・リポジトリ・会話に残る | 必須: `.prod-local/`・`e2e/prod/registration-link.txt` を gitignore に足す・スクリプトは `umask 077` で作る・値を画面に出さない。禁止: Dockerfile で鍵を `COPY` すること・`docker inspect` を `--format` なしで流すこと |
| Low | ファイル操作 | 本文の上限を 55MB に上げると、認証の前に大きい本文を nginx に送れる | 上げるのは画像を受ける `location /api/problems/` だけにし、ほかは既定の 1MB のままにする。中継の共通の設定は 1 つのファイルにまとめて両方で読む。画像の種類・大きさ・中身の確かめは今の `validate_image_file` のまま |
| Low | OWASP（設定ミス） | 手元の確かめの間、8080・8443 が同じネットワークの機械からも見える | 開発用のポートと同じ扱い。データは空から作り、確かめの後に消す（手動 No.13） |
| なし | マルチテナント | 権限・データの絞り込みは変えない | — |
| なし | 入力検証 | 新しい入力は無い | — |
| なし | 外部通信 | 新しい外部との通信は無い（中継先は固定の `backend:8000`） | — |
| なし | 依存ライブラリ | 新しいライブラリは足さない | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `/api/` 全体 | 未認証 | 公開されている既定の鍵で JWT を作って送る | 既定・短い鍵では起動しない | Yes: TC-01 | No | 長いが推測できる鍵は見分けられない（手順は乱数で作る） | High |
| 2 | DB・Redis・backend のポート | 未認証 | nginx を通さずにつなぐ | ポートを開くのは nginx だけ | Yes: TC-04 | Yes: No.4 | なし | High |
| 3 | `/api/` | 未認証 | 偽の `X-Forwarded-Proto` で https の判定をすり抜ける | nginx が必ず上書きする | No（nginx の動き） | Yes: No.7 | なし | Medium |
| 4 | `/api/` | 未認証 | 偽の `X-Forwarded-For` で回数制限と記録を逃れる | nginx が必ず上書きする | No（nginx の動き） | Yes: No.7b | django-ratelimit（`key='ip'`）は全員を同じ接続元と見る。#830 で直す（公開の前） | Medium |
| 5 | `/admin/` | 未認証 | Django の管理画面で総当たりをする | nginx が backend に渡さない | No | Yes: No.6 | 正式な確かめは #830 | Medium |
| 6 | `/api/auth/signup/*`・パスワードのログイン | 未認証 | 勝手に登録する・総当たりをする | 公開の前に入口を閉じる | No | No | この PR では開いたまま。外に公開するのは #829・#830 の後の #831 | Medium |
| 7 | 本番のイメージ | イメージを手に入れた人 | 中の `.env` から秘密を読む | `.env` をイメージに入れない | No | Yes: No.3 | なし | Medium |
| 8 | `/api/` | 未認証 | 大きい本文を送り続けてディスクを埋める | 上限を上げるのは `/api/problems/` だけ | No | Yes: No.9（5MB の画像が通る） | 量での悪用の対策は後に回す（I708） | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 2件（計画の守りで対処済み） | 2件（同） |
| Medium  | 1件 | 5件 |
| Low     | 2件 | 1件 |

### 残余リスク処遇
- High 2 件・Medium 3 件は対処済み（TC-01・TC-04・TC-06・手動 No.3b・4・7・7b）。`/admin/` と回数制限は #830（公開の前）。長いが推測できる鍵は受け入れ（手順は乱数で作る）（2026-12-29 retro）
