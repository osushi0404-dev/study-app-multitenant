# 敵対的レビュー [I828]（別プロセス・2026-12-29 01:52）

- 見た範囲: origin/develop...09a1f5bf137cdabc36c7151788b4303c28b73ac5
- 所要時間: 43 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（41 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I828.md の「## 必ず確かめる項目」（4 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 28 秒 | 0 | 0 | $0.3048 | ― | ― | ― |
| 2 | 報告あり | 39 秒 | 0 | 0 | $0.3162 | ― | ― | ― |
| 3 | 報告あり | 26 秒 | 0 | 0 | $0.3071 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I828] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | V1 | 判定は長さ（50 文字未満）と `django-insecure-` の接頭辞だけを見る。`aaaa…` を 50 文字並べた値のような、長いが弱い値は通る。計画書の「残余リスク」に既出で、普通の事故の範囲外。 | backend/core/settings.py:26 | 静的読解 |

反証失敗（新規の Critical/High なし）。探索した仮説は次のとおり。

- **V1: SECRET_KEY の判定をすり抜ける道**
  - 未設定の場合、既定値は `django-insecure-` で始まるので止まる。
  - 例の値は 20 文字で、長さの判定で止まる。短い値も同じ。
  - `DEBUG` が `0`・`no`・`false` などの場合、`== 'true'` でなければ False になる。つまり True 以外はすべて「本番扱い」で判定が走る。安全側に倒れる。
  - `backend/.env` がイメージに入って `load_dotenv` から読まれる道は、`.dockerignore` が塞いでいる。さらに `load_dotenv` は環境変数を上書きしない。
  - compose を通さずにイメージを起動しても、`ENV DEBUG=False` が効く。
  - 例外の文に値は出ない。
  - celery・celery-beat も `settings.py` を読み込むので、同じ判定を通る。
- **V2: nginx を通さずに届く道**
  - `docker-compose.prod.yml` でポートを開くのは `frontend` だけ。db・redis・backend・celery には `ports` がない。
  - 同じ `app-network` に入っているのは本番の構成のサービスだけ。
  - 80 番は 301 だけを返し、中継しない。
  - 443 番で backend に届くのは `/api/` と `/api/problems/` だけ。
  - `proxy_pass` は変数を使うが、URI の部分を含まない。そのため元の URI がそのまま渡る。`/admin/` などは `try_files` で `index.html` に落ちる。
  - `X-Forwarded-Proto` は `$scheme`、`X-Forwarded-For` は `$remote_addr` で上書きされる。外から来た値は捨てられる。
  - `X-Forwarded-Host`・`X-Forwarded-Port` は上書きされず外から届く。ただし settings に `USE_X_FORWARDED_HOST` がないので無害。
  - `X-Real-IP` も上書きされる。
  - `location /api/problems/` は `nginx-proxy.conf` を読み込んでいるので、ヘッダーの上書きは同じ。

実験は要しなかった。上の項目はすべて、読んで確かめられた。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I828] ── 観点: テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | false-green | FG-03 は `SECRET_KEY` が止まらないことしか確かめていない（`grep -o 'SECRET_KEY '`）。`DB_PASSWORD`・`SITE_DOMAIN`・`SITE_ORIGIN`・`TLS_CERT_DIR` の `:?` が 1 つだけ外れても、TC-03 本体の `not_stopped` は空でなくなり落ちる。FG が確かめているのは「`:?` を全部外すと検出できる」ことまでで、守りは効いている。 | test_i828_prod_compose.sh:57-58 | 静的読解。`sed 's/:?}/:-}/g'` は全置換で、個別の名前の検出は TC-03 本体が担う。 |
| Low | tautology | TC-06 は `^ENV DEBUG=` の行を文字列で見るだけで、`collectstatic` より前に置いた誤りは見ない。ただし前に置くと組み立てが止まる（4-2 のコメント）ので、実害は出ない。補助テストと明記されており、本体は手動 No.3b。 | test_i828_prod_compose.sh:47,54 | 静的読解 |
| Low | 範囲 | `SECRET_KEY` を未設定にするケースは TC-01 に無い（空文字列を渡す）。未設定のときの既定値は 41 文字の `django-insecure-…` で、長さでも接頭辞でも止まるので、守りへの影響は無い。 | test_I828_production_settings.py:37-41 | 静的読解 |

### V3 の判定（読んで確認）
- **TC-01**: 守りを外すと、`DEBUG=False` でも `import core.settings` が終了コード 0 になる。すると `assert returncode != 0` で落ちる。
  - `django_default_prefix`（60 文字）は長さの判定をすり抜けるので、`startswith` の判定だけが止める。その判定を外すと、このケースが落ちる。
  - `ImproperlyConfigured` は設定の中に他の送出元が無い（Grep 確認）。別の理由の失敗では合格にならない。
  - 標準エラーに値が出ないことの確認は、空文字列を除いてある。
- **TC-03**: `--env-file` を必ず渡し、5 つの名前は `env -u` でシェルの環境から外している。正常系（全部そろえば exit 0）を先に確かめているので、docker が無いなど別の理由で全部止まっても false-green にならない。FG-03（`:?` を `:-` に置換）で、止まらない側を検出できる。
- **TC-04**: `ports` を足した写し（FG-04a）と `DEBUG` を変えた写し（FG-04b）で、期待文字列との差が出る。サービスから `DEBUG` を消した場合も、期待文字列と違って落ちる。

### 探索した仮説
- 別の理由で終了コードが 0 以外になり、TC-01 が false-green になる。
- 全止まりで TC-03 が false-green になる。
- sed で注入する場所が外れて、FG-04a が空振りする（`0,/^  redis:$/` は services 直下の行に当たる）。
- `expose`・`network_mode` でポートを迂回する。TC-04 は `ports` しか見ないが、`expose` はホストに開かないので、計画の目的は満たす。

反証失敗（新規の Critical/High なし）。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I828] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | V4 | `settings.py` の `DB_PASSWORD` の既定値は `'password'` のままです。compose の `${DB_PASSWORD:?}` が止めるので、compose 経由では使えません。compose を通さずに起動した場合だけ、弱い DB パスワードが残ります。`SECRET_KEY` と違って、起動を止める判定がありません。 | backend/core/settings.py:103 | 静的読解。このイシューの範囲外の既存の動きです。 |

反証失敗（新規の Critical/High なし）。探索した仮説:
- **イメージへの混入**
  - `backend/.dockerignore` は `.env`、`.env.*`、`*.env` を除きます。`.env.example` だけは残します。`frontend/.dockerignore` は `.env.local` と `.env.*.local` を除きます。`frontend/.env.production` は公開してよい値だけで、秘密は入っていません。
  - `.prod-local/` はリポジトリ直下にあり、backend と frontend のビルド対象の外です。証明書はイメージに `COPY` されず、`:ro` のマウントで渡されます。
- **リポジトリへの混入**
  - `.prod-local/` と `e2e/prod/registration-link.txt` は gitignore に入りました。`*.pem` と `backup_*.sql` はもとから gitignore にあります。
  - `prod-local.sh` は `umask 077` で、鍵と `prod.env` を本人だけが読める形で作ります。
- **画面や出力への漏れ**
  - `SECRET_KEY` が弱いときの例外文は、値を出しません。TC-01 が、値が標準エラーに出ないことを確かめます。
  - e2e の設定は `trace` と `screenshot` を `off` にしています。登録用リンクは、読んだ後に消す作りです。
  - `prod-local.sh` は秘密の値を echo しません。
- **残るもの**
  - `docker inspect` を `--format` なしで流すと、コンテナの環境変数に `SECRET_KEY` が出ます。これは計画書が禁止事項として扱っています。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 09a1f5bf137cdabc36c7151788b4303c28b73ac5
ROUNDS: 1
VERDICT: OK
