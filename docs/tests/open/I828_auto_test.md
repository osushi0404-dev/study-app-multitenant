# I828 自動テスト: 本番用の設定

実行コマンド: `docker compose exec backend pytest core/tests/test_I828_production_settings.py`（CI でも流れる）

| TC | 内容 | 期待値 | 結果 |
|---|---|---|---|
| TC-01 | 別のプロセスで `DEBUG=False` にして `core.settings` を読み込む。`SECRET_KEY` は (a) 空 (b) `django-insecure-` で始まる 60 文字 (c) `.env.example` の例の値 (d) 49 文字 | 4 つとも終了コードが 0 以外で、標準エラーに `ImproperlyConfigured` が出る。(b)〜(d) は設定した値そのものが標準エラーに出ない。FG: 同じ 4 つを `DEBUG=True` で読むと終了コード 0（止めているのがこの判定だと分かる） | 実装前 不合格 → 実装後 合格（12-27） |
| TC-02 | 別のプロセスで `DEBUG=False`・50 文字の乱数の `SECRET_KEY` で読み込み、Django の `SecurityMiddleware` に http の要求を 2 つ通す（DB は使わない） | `X-Forwarded-Proto: https` を付けた要求は 200・付けない要求は 301（付けないほうが、転送の守りが生きている確かめを兼ねる） | 実装前 不合格 → 実装後 合格（12-27） |
| TC-03 | `docker-compose.prod.yml` を、必須の 5 つの値を 1 つずつ欠いて `docker compose config --quiet` で読む。値は必ず `--env-file` の一時ファイルで渡し（直下の `.env` は読まれない）、5 つの名前は `env -u` でシェルの環境から外す | 5 回とも終了コードが 0 以外。全部そろえると 0。FG: `:?` を `:-` に変えた写しでは、欠けていても 0 になり不合格になる | 合格（12-27・`test_i828_prod_compose.sh` pass=6 fail=0） |
| TC-04 | `docker-compose.prod.yml` を読んだ結果で、ポートを開くサービスと DEBUG を見る | ポートを開くのは `frontend` だけ。backend・celery・celery-beat の `DEBUG` が `False`。FG: `db` に `ports` を足した写し・`DEBUG` を `True` にした写しで不合格になる | 合格（12-27・`test_i828_prod_compose.sh` pass=6 fail=0） |
| TC-05 | 既存の指紋の確かめ（`test_i213_dependabot.sh` の I1）の対象に `docker-compose.prod.yml` を足す | 実物は合格。FG: 指紋を外した写しで不合格になる | 合格（12-27・pass=18 fail=0） |
| TC-06 | `backend/Dockerfile` の本番の段（`AS production` より後ろ）に `ENV DEBUG=False` があるかを `test_i828_prod_compose.sh` で見る（気づかずに消すのを防ぐ補助。動きは手動 No.3b で見る。`collectstatic` の前に置く誤りは組み立てが止まるので見ない） | ある。FG: その行を消した写しで不合格になる | 合格（12-27・`test_i828_prod_compose.sh` pass=8 fail=0） |

（`.env` の読み込みに左右されないよう、TC-01・TC-02 は `SECRET_KEY`・`DEBUG` を必ず環境変数で渡す。(a) は空の文字列で渡す。`load_dotenv` はすでにある環境変数を上書きしない）

結果:
- backend: 5 passed（12-27・手元）
- `test_compose_ports.sh`: 手元は不合格（サンドボックスが `backend/.env` を読ませず、compose を読めないため）。CI で確かめる
- frontend: 対象なし（画面のコードを変えない）

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i828_prod_compose.sh
bash scripts/claude/tests/test_i213_dependabot.sh
bash scripts/claude/tests/test_compose_ports.sh
```

## 実行記録
- 2026-12-29: `test_i828_prod_compose.sh` exit 0（pass=8）。TC-01・02・05 と `test_compose_ports.sh` は CI で合格（コミット 2f450107）。test-gate に回した重いテストは無い
