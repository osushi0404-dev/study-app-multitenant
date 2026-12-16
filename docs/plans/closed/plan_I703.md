# I703 計画書: I698 のレビューの残り（依存の固定のずれの確かめの誤検知・Redis のほかの接続の待ちの上限・作り直しのスクリプトの引数）

## 基本情報
- **計画書ID**: plan_I703
- **関連イシュー**: #703
- **Draft PR**: #704
- **作成根拠資料**: docs/issues/open/I703.md（起点イシュー・GitHub #703 の本文の写し）
- **実装後評価**: docs/reviews/open/I703_review.md
- **作成日**: 2026-12-07

## 1. 背景/目的
- I698 のレビューで止めなかった指摘（F1〜F5・敵対的レビューの Low）と、I698 で後に回した「Redis のほかの接続の待ちの上限」を直す
- 目的: CI のずれの確かめが、依存を触っていない PR を落とさないようにする。Redis が返事をしないときも、Celery の結果の保存先とキャッシュが止まり続けないようにする

### 調査結果
**原因の概要**: CI は、作り直した依存の固定ファイルを、ハッシュの行まで丸ごと比べています。そのため、PyPI の側の事情（同じ版に配布ファイルが足される）でも落ちえます。また、Celery の結果の保存先は、Redis が返事をしないと 2 分間待ち続けます。キャッシュは部品の既定で 5 秒で止まりますが、設定に書いていないうえ、2 つのキャッシュは失敗が画面のエラーになります。

**詳細**:
1. **F1（CI のずれの確かめ）**: `.github/workflows/ci.yml:34-40` の `Lock files match inputs` は、`sh scripts/compile-requirements.sh` で固定を作り直し、`git diff --exit-code -- requirements.txt requirements-dev.txt` で比べる。`pip-compile --generate-hashes`（`backend/scripts/compile-requirements.sh:10`）は、固定した版の配布ファイルを PyPI から全部集めてハッシュを書く。PyPI は既存の版に配布ファイルを足すことを許しているため、依存を触っていない PR でもハッシュの行だけが増えて落ちうる。PyPI 側で変わりうるのはハッシュの行（`    --hash=sha256:…`）だけで、`名前==版`（と環境の条件）の行は、入力と今の固定が同じなら変わらない
   - 固定した部品で実際に起きた例があるかの確かめ（PyPI の各版の配布ファイルの公開日時の差）は、サンドボックスが pypi.org への通信を止めているため未実施（grill-me の設計確認メモ。方式がハッシュを比べないので、結果に関係なく受け入れ条件が成り立つ）
2. **Redis のほかの接続（スパイクで確かめた・2026-12-07・手元の backend コンテナ）**: テストの中と同じく、受け付けるだけで何も返さない TCP の待ち受けを立てて測った（スパイクのファイルは消した）
   - Celery の結果の保存先（`backend/core/settings.py:245` の `CELERY_RESULT_BACKEND`）: 今の設定（`app.conf.redis_socket_timeout` は 120.0・`redis_socket_connect_timeout` は None・`redis_retry_on_timeout` は False）で `RedisBackend.get`・`store_result` が **40 秒・60 秒たっても待ち続けた**。`redis_socket_timeout`・`redis_socket_connect_timeout` を 5 にすると、両方とも **5.0 秒で `TimeoutError: Timeout reading from socket`** に変わった（成立）
   - django-redis のキャッシュ（`backend/core/settings.py:258-300` の `CACHES`）: 今の版（redis-py 8・`redis.connection.DEFAULT_SOCKET_TIMEOUT = 5`・`DEFAULT_SOCKET_CONNECT_TIMEOUT = 5`）では、`SOCKET_TIMEOUT` を書かなくても **5.1 秒で `TimeoutError`** になった。上限は部品の既定に頼っていて、設定に書いていない（部品の既定が変わると気づかずに無くなる）。`SOCKET_TIMEOUT = 5`・`SOCKET_CONNECT_TIMEOUT = 5` を書いた場合も 5 秒で失敗に変わり、`IGNORE_EXCEPTIONS: True` なら `get`・`set`・`delete_pattern` が例外を出さずに 5.0 秒で返った。`CONNECTION_POOL_KWARGS` の `retry_on_timeout: True`（`default` だけ）でも 5.0 秒（2 倍にならない）
   - 手元の backend コンテナの redis-py は 8.1.0（`backend/requirements.txt` は 8.2.0。イメージが #701 より前のまま）。どちらも redis-py 8 で既定は同じ
3. **キャッシュの使われ方**: `IGNORE_EXCEPTIONS: True` は `default` だけ（`settings.py:269`）。`problems` は問題の一覧の API（`backend/problems/views.py:204` の `cache_service.get_problems_cache`・`:219` の `set_problems_cache`。`backend/core/cache_service.py:96-120`）が使うので、Redis が返事をしないと **問題の一覧が 5 秒後にエラー（500）** になる。`analytics` は `cache_service` の統計・分析のキャッシュ（`cache_service.py:155-213`）。キャッシュの消し込み（`_delete_by_pattern`・`cache_service.py:221-242`）は例外を捕まえて続ける。`sessions` は `SESSION_ENGINE = 'django.contrib.sessions.backends.cache'`（`settings.py:366-367`）で、API の認証は JWT（`settings.py:160`）なので使うのは Django の管理画面だけ。スロットリング（`settings.py:330-331`）と django-ratelimit（`RATELIMIT_USE_CACHE = 'default'`・`settings.py:328`）は `default` を使う
4. **無視した例外の記録**: `DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS` が設定に無いので、`IGNORE_EXCEPTIONS` で無視した Redis の失敗はどこにも記録されない（規約 §14 の「例外の握りつぶし」に当たる。django-redis の公式の設定で、ロガーに `exception` で出せる）
5. **F2**: `backend/scripts/compile-requirements.sh:7` の `cd "${1:-$(dirname "$0")/..}"` は、空の文字列を渡されても既定の backend のフォルダに切り替わり、本物の固定ファイルを書き換える
6. **敵対的レビューの Low**: `scripts/claude/tests/test_i109_dependency_audit.sh:56-61` は、`pip-audit -r requirements.txt -r requirements-dev.txt` をワークフローのファイル全体から `grep -qF` で探す。同じファイルの画面の監査（`:62-75`）は `job_block` でジョブの `run` だけを見ているのに、backend だけがファイル全体を見ている
7. **F4・F5（`backend/core/tests/test_I698_broker_socket_timeout.py`）**: F4: 待ち受けのスレッドは `server.close()` で `accept` から起きないことがあり（`:31-37`）、`finally` の後に受け付けた接続が閉じられないまま残りうる。F5: 待つ上限（`WAIT_LIMIT_SECONDS = 30`・`:20`）を超えたときの文が「上限が無い」だけ（`:57`）で、上限の合計（ソケットの上限＋`CELERY_BROKER_CONNECTION_TIMEOUT` など）が 30 秒を超えた場合と区別できない
8. **規約の照合**: 規約 §14（`rules/ultimate_django_coding_standards.md:221`「外部の I/O（OpenAI・SendGrid・Redis）には必ずタイムアウトを付ける」・`:200-219`「例外の握りつぶし」）。依存は変えない（`backend/requirements*.txt` を触らないので、`backend/Dockerfile`・`docker-compose.yml` への波及なし）

## 2. 受け入れ条件
- [ ] CI のずれの確かめが、ハッシュの行と注釈を除いて比べる（`名前==版`〔環境の条件を含む〕の行と、行の頭から書くオプションの行〔`--extra-index-url` など〕を比べる）。固定した版に PyPI で配布ファイルが後から足されても（ハッシュの行だけが変わっても）、依存を触っていない PR で落ちない。入力を変えて固定を作り直していない変更（`名前==版` の違い・足りない／余計な部品・オプションの行の違い）は今までどおり落ちる（→ TC-04・手動 No.2）
- [ ] Redis が接続したまま返事をしないとき、Celery の結果の保存先の読み書きが 5 秒、キャッシュ 4 つの読み書きが 0.5 秒の上限で失敗に変わり、止まり続けない（→ TC-01・TC-02）
- [ ] そのとき、`default`・`problems`・`analytics` のキャッシュはエラーにならずキャッシュ無しで続き、問題の一覧の API は、画面の通信の打ち切り（10 秒・`frontend/src/services/api.ts:55`）より短い時間で 200 と問題の一覧を返す。`sessions`（管理画面）はエラーになる。無視した失敗はログに残る（→ TC-02・TC-03）
- [ ] F2・敵対的レビューの Low・F4・F5 について、直したか・直さない理由が計画書に書いてある（→ 9。どれも直す）

## 3. 影響範囲
- Backend: `backend/core/settings.py`（Celery の結果の保存先とキャッシュ 4 つの上限・`IGNORE_EXCEPTIONS`・無視した例外のログ）・`backend/scripts/compile-requirements.sh`（F2）・`backend/scripts/check-lock-pins.sh`（新規・F1）・テスト（`backend/core/tests/silent_redis.py` 新規・`test_I698_broker_socket_timeout.py`・`test_I703_redis_socket_timeout.py` 新規・`test_I703_lock_pins.py` 新規）
- Frontend: なし
- DB: なし
- Config/Infra: `.github/workflows/ci.yml`（backend-lint の `Lock files match inputs` の段）・`docs/runbooks/dependency-audit.md`（ずれの確かめの説明）・`scripts/claude/tests/test_i109_dependency_audit.sh`（敵対的レビューの Low）。依存（`requirements*.txt`）は変えないので Dockerfile・docker-compose.yml への波及なし。設定を変えるので、手元では backend・celery・celery-beat を作り直す（手動 No.1）

## 4. 変更点一覧（具体）

### 修正アプローチ
- F1 は、比べ方を「固定ファイル全体」から「`名前==版` の行だけ」に変える。比べる処理はスクリプトに出して、ネットワーク無しでテストできるようにする（CI の段は、写しのフォルダで作り直して、スクリプトで比べるだけにする。本物の固定ファイルを書き換えない）
- Redis は、上限を部品の既定に頼らず設定に書き、失敗したときの振る舞いを grill-me で決めたとおりにする（キャッシュは続ける・管理画面のセッションはエラー・無視した失敗はログに残す）
- テストは、I698 の TC-07 と同じ形（テストの中に返事をしない待ち受けを立てる）を共通の部品にして、F4・F5 を直したうえで使い回す

### 4-1. F1: 依存の固定のずれを `名前==版` の行だけで比べる
- 達成すること: ハッシュの行だけが違うときは合格（exit 0）、`名前==版` の行が違う・足りない・余計なときは不合格（exit 1）で、違う行を出す
- `backend/scripts/check-lock-pins.sh`（新規・POSIX sh）: 引数 `<今の固定のフォルダ> <作り直した固定のフォルダ>`。どちらかが空・フォルダでないときは exit 2。`requirements.txt`・`requirements-dev.txt` ごとに、字下げした行（ハッシュ）・`#` で始まる行（注釈）・空の行を除いた全部（部品の行とオプションの行）を取り出し、行末の ` \` を外して比べる（`diff -u`）。片方のファイルが無いときは exit 2。どちらかの固定から取り出した行に部品の行（英数字で始まる）が 0 行のときも exit 2（形が変わって何も比べずに合格するのを防ぐ・R6）。どちらかのファイルで違いがあれば exit 1
  ```sh
  pins() { grep -vE '^[[:space:]]|^#|^$' "$1" | sed 's/[[:space:]]*\\$//'; }
  ```
- `.github/workflows/ci.yml` の `Lock files match inputs`: 次の形にする（`run` の中だけ。`working-directory: backend` はそのまま。`permissions`・トリガー・secrets は触らない）
  ```yaml
  run: |
    work="$(mktemp -d)"
    cp requirements.in requirements-dev.in requirements.txt requirements-dev.txt "$work"/
    sh scripts/compile-requirements.sh "$work"
    sh scripts/check-lock-pins.sh . "$work"
  ```
  コメントも「`名前==版` の行だけを比べる（PyPI で同じ版に配布ファイルが足されてハッシュの行が変わっても落とさない・I703）」に直す
- `docs/runbooks/dependency-audit.md:59-60`: 「CI のずれの確かめ」の説明を、写しで作り直して `check-lock-pins.sh` で `名前==版` の行だけを比べる形に直す。ハッシュの行・見出しの注釈（`with Python 3.x`）の違いでは落ちないこと、落ちたときの直し方（今までどおり作り直してコミット）を書く。`:59` の「見出しの `with Python 3.x` がずれると CI の確かめが落ちる」は、「版がずれて部品の版が変わると落ちる」に直す

### 4-2. F2: 作り直しのスクリプトが空の引数を拒む
- 達成すること: 空の文字列を渡されたら、既定のフォルダに切り替えずに止まる（本物の固定ファイルを書き換えない）
- `backend/scripts/compile-requirements.sh:7`: `${1:-…}` を `${1-…}` に変え、`[ -n "$dir" ]` で空を拒んで exit 2（標準エラーに理由）。引数の省略（未設定）は今までどおり backend のフォルダ

### 4-3. Redis のほかの接続の待ちの上限と、失敗したときの振る舞い
- 達成すること: 返事をしない Redis で、結果の保存先が 5 秒、キャッシュ 4 つが 0.5 秒で失敗に変わる。`default`・`problems`・`analytics` は失敗を無視してキャッシュ無しで続け、無視した失敗をログに残す。`sessions` はエラーにする
- `backend/core/settings.py`:
  - Celery: `CELERY_REDIS_SOCKET_TIMEOUT = REDIS_SOCKET_TIMEOUT_SECONDS`・`CELERY_REDIS_SOCKET_CONNECT_TIMEOUT = REDIS_SOCKET_TIMEOUT_SECONDS`（`core/celery.py` の `config_from_object(..., namespace='CELERY')` で `redis_socket_timeout`・`redis_socket_connect_timeout` になる）
  - 上限の値は定数 1 つ `REDIS_SOCKET_TIMEOUT_SECONDS = 5` にまとめ、I698 の `CELERY_BROKER_TRANSPORT_OPTIONS`（`settings.py:252-255`）もこの定数を使う（ハードコードの重複をなくす。値は 5 のまま）
  - `CACHES` の 4 つの `OPTIONS` に `'SOCKET_TIMEOUT': REDIS_CACHE_SOCKET_TIMEOUT_SECONDS`・`'SOCKET_CONNECT_TIMEOUT': REDIS_CACHE_SOCKET_TIMEOUT_SECONDS` を足す（定数 `REDIS_CACHE_SOCKET_TIMEOUT_SECONDS = 0.5`。キャッシュは 1 回の要求で 8〜10 回呼ぶので、1 回で済むブローカー・結果の保存先より短くする・fix-loop F1）
  - `problems`・`analytics` の `OPTIONS` に `'IGNORE_EXCEPTIONS': True` を足す。`sessions` には足さない（理由をコメントに書く: 無視するとログインしたのにすぐ外れる、分かりにくい壊れ方になる）
  - `DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS = True` を足す（無視した失敗を django-redis のロガー〔既定は `django_redis.cache`〕に `exception` で出す。ロガーの設定は `core/enhanced_logging.py` の既定のまま）
  - スロットリングのコメント（`settings.py:330-331`）は `default` のままなので変えない
- `backend/core/cache_service.py`: 変えない（`problems`・`analytics` の `get`・`set` は `IGNORE_EXCEPTIONS` で、消し込みは今の `try/except` で続く。TC-02・TC-03 で確かめる。`print` の直しは範囲の外）

### 4-4. 敵対的レビューの Low: backend の監査のコマンドをジョブの `run` の中で探す
- 達成すること: コマンドがコメントにだけ残り、`run` から消えたときに不合格になる
- `scripts/claude/tests/test_i109_dependency_audit.sh:56-61`: 画面の監査と同じく `job_block` を使い、`ci.yml` の `backend-lint` と `dependency-audit.yml` の `backend-audit` の `run` から、シェルのコメントの行（空白の後に `#` で始まる行）を除いたうえで `pip-audit` の行を取り出して `grep -qF` で比べる（`job_block` は `run` の文字列をそのまま出すので、`run: |` の中のコメントに残った文字列で合格しないようにする）

### 4-5. F4・F5: 返事をしない待ち受けを共通の部品にする
- 達成すること: 待ち受けと受け付けた接続を確実に閉じ、上限を超えたときの文が原因を取り違えない
- `backend/core/tests/silent_redis.py`（新規・テストの部品。`test_*.py` でないので pytest は集めない）: コンテキストマネージャ `silent_redis_url()` が `redis://127.0.0.1:<空いているポート>/0` を返す。待ち受けは `settimeout(0.2)` の `accept` を止めの印（`threading.Event`）まで回し、出るときに印を立ててスレッドを `join` し、待ち受けと受け付けた接続を全部閉じる（F4）。もう 1 つ `run_with_limit(fn, limit)`: 別のスレッドで `fn` を動かし、`limit` 秒で待つのをやめて、終わったか・戻り値・例外・かかった時間を返す
- `backend/core/tests/test_I698_broker_socket_timeout.py`: 上の部品を使うように直す。上限を超えたときの文を「30 秒たっても終わらない（上限が無いか、上限の合計〔ソケットの上限・`CELERY_BROKER_CONNECTION_TIMEOUT`・つなぎ直し〕が 30 秒を超えている）」にする（F5）

### 4-6. 新しいテスト
- `backend/core/tests/test_I703_redis_socket_timeout.py`（TC-01〜TC-03）: 詳細は `docs/tests/open/I703_auto_test.md`
- `backend/core/tests/test_I703_lock_pins.py`（TC-04）: `check-lock-pins.sh` を `subprocess` で、`tmp_path` に作った小さな固定ファイルに対して流す（ネットワーク・pip-compile は使わない）

## 5. 実装手順（ステップ）
1. テストの部品 `silent_redis.py` を作り、TC-07（I698）をそれで書き直す（F4・F5）→ TC-05。ステップ 2 の前提
2. `test_I703_redis_socket_timeout.py`（TC-01〜TC-03）を先に書き、今の設定で TC-01・TC-02 の `problems`・`analytics`・TC-03 が落ちることを確かめる（直す前に落ちる再発防止のテスト）→ TC-01〜TC-03。ステップ 1 の後
3. `settings.py` に上限・`IGNORE_EXCEPTIONS`・無視した例外のログを足す → TC-01〜TC-03。ステップ 2 の後
4. `check-lock-pins.sh` と `test_I703_lock_pins.py` を作る → TC-04。ステップ 1〜3 と並行してよい
5. `ci.yml` の段を直し、`dependency-audit.md` の説明を直す → 手動 No.2。ステップ 4 の後
6. `compile-requirements.sh` の空の引数を拒む（F2）。ステップ 5 の CI の段が写しのフォルダを渡すので、ステップ 5 と同じコミットにしてよい
7. `test_i109_dependency_audit.sh` を直す → TC-06。ほかと並行してよい
8. 手元で backend・celery・celery-beat を作り直して動くかを見る（実装後にサービスの作り直しが必要）→ 手動 No.1

## 6. テスト計画
### 自動
- テストのレベル: 結合（pytest・CI の backend-test に常設）で、返事をしない待ち受けに本物の設定のクライアントをつなぐ（TC-01〜TC-03）。問題の一覧の API は DRF の `APIClient` で流す（TC-03）。`check-lock-pins.sh` は pytest からの `subprocess`（TC-04）。ハーネスの決定論のテスト（TC-06）
- 差し替え: 上限の値を差し替えない（本物の設定で測る）。TC-02・TC-03 は `override_settings(CACHES=…)` で接続先（`LOCATION`）だけを待ち受けに替え、`OPTIONS` は `settings.CACHES` の写しを使う。TC-03 はスロットリングを `API_THROTTLE_ENABLED=False` で止める（スロットリングも `default` を通るので、待ちが 5 秒ずつ増えるだけで確かめる中身が変わらない。`default` の失敗の無視は TC-02 が確かめる）
- 再発防止: TC-01（結果の保存先が止まり続ける）・TC-02 の `problems`・`analytics`・TC-03（問題の一覧が 500）は、今の設定で落ちる。TC-04 は `名前==版` の違いを不合格にすることを確かめるので、比べる処理が何も比べない形に壊れると落ちる
- 認可・テナント境界: 変えないのでテストを足さない（TC-03 は既存の組織の利用者で一覧を取る）
- 作らないテスト（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）: F2（空の引数）はテストを作らない — 失敗の注入で写しの変数が空になる書き方は意図的な手順の中でしか起きず、起きても本物の固定ファイルの書き換えは `git status`・次の CI で気づける。`settings.py` の値を写して比べるテストは作らない（振る舞いを TC-01〜TC-03 で確かめる）。`dependency-audit.md` の文言はテストにしない
### 手動
- `docs/tests/open/I703_manual_test.md`（実施者はすべて Claude）: No.1 作り直した backend・celery・celery-beat が動き続ける／No.2 PR の CI の新しい段が `check-lock-pins.sh` まで流れて合格している

## 7. ロールバック
- PR を revert する（DB・依存の変更なし）。手元は revert 後に backend・celery・celery-beat を作り直す
- CI の段だけが問題になったときは、`ci.yml` の段を I698 の形（`sh scripts/compile-requirements.sh` ＋ `git diff --exit-code`）に戻す

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 上限（キャッシュは 0.5 秒・ブローカーと結果の保存先は 5 秒）で、ふだんの重い Redis の処理（`delete_pattern` の SCAN・`clear`）が途中で切れる | キャッシュのデータは小さく、I698 でブローカーに同じ 5 秒を付けて 6 分以上エラーが無かった。手動 No.1 で作り直した後のログを見る。キャッシュの失敗は `IGNORE_EXCEPTIONS`／`_delete_by_pattern` の `try/except` で続く | 回避 |
| R2: ハッシュの行を比べないので、手で書き換えたハッシュの行（消した・足した）を CI のずれの確かめで止められない | 固定ファイルは手で直さない決まり（`dependency-audit.md:51`）。ハッシュの行の差分はコードレビューで見え、消したハッシュは `pip install --require-hashes`（Dockerfile・CI）が、その配布ファイルを使う環境で止める。PyPI は同じ配布ファイル名の中身の差し替えを許さないので、別のハッシュで別の中身が入ることはない | 受け入れ |
| R3: Redis が返事をしない間に問題を直すと、キャッシュの消し込みが失敗し、Redis が戻った後に古い一覧が最大 1 時間（`problems` の `TIMEOUT`）見える | 今も `_delete_by_pattern` は失敗を無視して続く（この変更で増えない）。Redis が返事をしない間はキャッシュの読み出しも失敗するので古い一覧は出ない。無視した失敗はログに残るようになる | 受け入れ |
| R4: Redis が返事をしない間、無視した失敗のログが 1 回の要求ごとに出て増える | 返事をしない状態そのものが異常で、記録が要る（規約 §14）。ログの量の上限は `core/enhanced_logging.py` の今の設定のまま | 受け入れ |
| R5: Redis が返事をしないとき、問題の一覧の応答が、1 回の要求のキャッシュの呼び出しの回数（8〜10 回。problems の get・set、監視の記録〔`core/monitoring.py` の利用者の活動・遅い要求の記録〕、本番ではスロットリング）×キャッシュの上限だけ遅くなる。上限が 5 秒だと約 40〜50 秒で、画面（10 秒）・gunicorn（既定 30 秒）で打ち切られて 502 になる（コードレビュー F1） | キャッシュの上限を 0.5 秒にする（ブローカー・結果の保存先は 5 秒のまま）。障害の間も約 5〜10 秒で返る（TC-03 で実測）。ふだんの Redis は同じネットワークの中で数ミリ秒なので切れない（手動 No.1） | 回避 |
| R6: `pip-compile` が出力の形を変え、部品の行が英数字で始まらなくなると、`check-lock-pins.sh` が何も比べず合格する | `check-lock-pins.sh` は、どちらかの固定から取り出した部品の行が 0 行なら exit 2 にする（TC-04 で確かめる） | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- F1 は `名前==版` の行だけを比べる（ユーザー「BP の観点でベストなやり方で」・2026-12-07。`.github/workflows/ci.yml` の変更の確認はこれで得た）
- 上限は、結果の保存先（`CELERY_REDIS_SOCKET_TIMEOUT`・`CELERY_REDIS_SOCKET_CONNECT_TIMEOUT`）が 5 秒、キャッシュ 4 つ（`SOCKET_TIMEOUT`・`SOCKET_CONNECT_TIMEOUT`）が 0.5 秒（grill-me では両方 5 秒と決めたが、fix-loop でコードレビュー F1〔障害の間の応答が約 40〜50 秒で 502〕を受けてキャッシュを 0.5 秒にした。ユーザー「BP の観点でベストなやり方で進めて」・2026-12-07）
- `problems`・`analytics` は `IGNORE_EXCEPTIONS: True`、`sessions` は今のままエラー、スロットリング・django-ratelimit は `default` のまま
- PyPI の配布ファイルの後からの追加の確かめは省く（サンドボックスが pypi.org への通信を止めているため）
Claude が決めた（技術的な選択と理由）:
- 比べる処理を `backend/scripts/check-lock-pins.sh` に出し、CI は写しのフォルダで作り直す — ネットワーク無しでテストでき（TC-04）、CI が本物の固定ファイルを書き換えない。`compile-requirements.sh` はフォルダを引数で受け取れる（I698）ので作り直しの処理は増やさない
- 比べる行は「行の頭が英数字の行（行末の ` \` を外す）」— `名前==版` だけでなく環境の条件（`; python_version < …`）も比べるため。注釈（`# via`・見出しの `with Python 3.x`）は比べない（入れる部品が変わらないため）。部品の行が 0 行なら exit 2（R6）
- 上限は定数 `REDIS_SOCKET_TIMEOUT_SECONDS` 1 つにまとめ、I698 のブローカーの設定も使う — 設定値の重複をなくす（値は変わらない）
- キャッシュの上限は部品の既定（redis-py 8 は 5 秒）と同じでも設定に書く — 部品の版上げで既定が変わっても上限が残り、規約 §14 を設定で満たすため
- `DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS = True` を足す — 無視した失敗を記録しないと規約 §14 の「例外の握りつぶし」になる（django-redis の公式の設定）。grill-me の「キャッシュ無しで続ける」を変えず、記録だけを足す
- `cache_service.py` は変えない — `IGNORE_EXCEPTIONS` で `get`・`set` が続き、消し込みは今の `try/except` で続く（TC-03 で確かめる）。中の `print` はこのイシューの項目ではない既存の事項（規約 §16 の表で #563〔§14 の `print` などを Ruff の規則で止める〕が追跡している）
- F2: 空の引数は exit 2 で拒む（直す）／敵対的レビューの Low: 直す（画面の監査と同じ `job_block` を使うだけで、コメントに残った文字列で合格する false-green を消せる）／F4・F5: 直す（新しいテストで同じ待ち受けを使うので、部品にして一緒に直す）
- テストは共通の部品（`silent_redis.py`）を使う — I698 の TC-07 と同じ形を 2 つのファイルで使うため
セキュリティ・BP の確かめ:
- 入力の検証: `check-lock-pins.sh`・`compile-requirements.sh` は空・フォルダでない引数を拒む。外からの入力は無い（CI と手元の開発者だけが流す）
- 認証・認可・機密データ・OWASP: 変えない（API・権限・個人情報を触らない）。`sessions` のエラーは管理画面のログインだけで、失敗を無視しない（ログインの状態を取り違えない）
- ワークフロー（`docs/runbooks/review-rules.md`「GitHub から復旧できない変更のレビュー観点」）: `run` の中だけを変え、secrets を使わない・`permissions`・トリガーを変えない・`pull_request_target` を足さない
- 依存: 足さない・上げない（pip-audit は CI が流す）。bandit: MEDIUM 以上を直す（足す Python はテストと設定だけ）
- P3/P5/P8: DB 変更なし（10 は無し）。外部の Redis の待ちの上限とフォールバックは 11 に書く。新しいインフラ・外部サービスなし（12 は無し）
- P6: 画面の変更なし。性能は R5（Redis の障害のときの応答の遅れ）だけ
- P9 影響なし（個人情報・未成年データ・テナントデータを扱わない）
Danger Ops（有無）:
- 無
一覧（`docs/reviews/backlog/`）:
- 一覧 I213.md F11: 残す — `dependency-audit.md` の行だが、ワークフローのイメージのタグの固定の話で、このイシューの直し（ずれの確かめ）と関係が無い
- 一覧 I493.md F4: 残す — `ci.yml` の行だが、OpenAPI の型の段の失敗の注入の話で関係が無い
- 一覧 I223.md B1〜B4・I224.md F9（`FILE=-`）: 残す — bot・別のイシューの実測の話で、このイシューと関係が無い

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| なし | なし | イシューの項目は全部このイシューで直す（障害の間の要求ごとの待ちは、キャッシュの上限を 0.5 秒にして直した・R5） |

## 11. 運用設計
- タイムアウト: Celery の結果の保存先・ブローカー（I698）の読み書きと接続を、定数 `REDIS_SOCKET_TIMEOUT_SECONDS = 5` でそろえる。キャッシュ 4 つは定数 `REDIS_CACHE_SOCKET_TIMEOUT_SECONDS = 0.5`（1 回の要求で何度も呼ぶため）
- リトライ: 足さない（`default` の `retry_on_timeout: True` は今のまま。スパイクで 5 秒のまま 2 倍にならないことを確かめた。結果の保存先の `redis_retry_on_timeout` は既定の False のまま）
- フォールバック: `default`・`problems`・`analytics` はキャッシュ無しで DB から読む。`sessions` はエラー（管理画面）。Celery の結果を書けないときはワーカーがログに出して次のタスクへ進む（アプリは結果を取り出さない）
- 構造化ログ: 無視した Redis の失敗は `DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS` で django-redis のロガーに例外として出る（項目は `core/enhanced_logging.py` の今の形のまま）
- Feature Flag・段階リリース: 要らない（設定の値だけで、戻すのは revert）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 2 | 読んで可 | TC-04 が、`名前==版` の違い・部品の過不足・部品の行が 0 行を不合格にし、ハッシュの行だけの違いを合格にすることを、本物の `check-lock-pins.sh` で確かめているか（比べる処理が何も比べない形に壊れたら落ちるか） |
| V2 | 1 | 読んで可 | CI の `Lock files match inputs` の段が、写しのフォルダで作り直して `check-lock-pins.sh . "$work"` で比べ、比べる対象が作り直した結果になっているか（作り直しを飛ばす・本物の固定どうしを比べる・失敗を `|| true` などで無視する形になっていないか）。`compile-requirements.sh` が空の引数で本物のフォルダに切り替わらないか |
| V3 | 3 | 読んで可 | ワークフローの変更が `run` の中だけで、secrets・`permissions`・トリガー・`pull_request_target` を変えていないか |
| V4 | 2 | 読んで可 | TC-01〜TC-03 が、今の設定（上限なし・`IGNORE_EXCEPTIONS` なし）で落ち、本物の設定の `OPTIONS` を使って確かめているか（上限の値をテストの中で差し替えていないか）。TC-05 の部品が待ち受けと接続を閉じているか |
| V5 | 3 | 読んで可 | `sessions` に `IGNORE_EXCEPTIONS` を足していないか、スロットリング・django-ratelimit の失敗のときの振る舞い（制限をかけずに通す）が変わっていないか |

## 計画変更記録
- 2026-12-07 plan-review: 計画書の記載: [4-1 に 0 行のときの扱いなし・4-4 はジョブの `run` 全体を探す] → 採った方法: [4-1 に部品の行が 0 行なら exit 2 を明記・4-4 は `run` からシェルのコメントの行を除いて探す・TC-06 の注入を `run: |` の中のコメントに] — 理由: 計画レビューの Warning 2 件（R6 の回避策の書き漏れ・`run` の中のコメントで合格する false-green）。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-07 implement: 計画書の記載: [R5「約 20 秒遅くなる」・TC-03 の待つ上限 60 秒・TC-03 の DB は通常の `db`] → 採った方法: [R5 を実測の約 40 秒に直して後に回す項目に 1 行足す・TC-03 の待つ上限を 90 秒に・TC-03 は `transactional_db`（`django_db(transaction=True)`）にしてスレッドの DB 接続を閉じる] — 理由: 実装で測ると監視の記録（`core/monitoring.py`）も要求ごとに default のキャッシュを読み書きし、待ちが約 40 秒だった（受け入れ条件「止まり続けない」は満たす）。TC-03 は要求を別のスレッド（別の DB 接続）で流すため、コミットしていないデータが見えず空の一覧になった。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件を変えない。リスクの値の訂正とテストの組み方の直し）
- 2026-12-07 implement（/simplify）: 計画書の記載: [TC-02 は 4 つの別名を並べる・TC-03 は `API_THROTTLE_ENABLED=False` を渡す] → 採った方法: [TC-02 は `settings.CACHES` の全部を回し、sessions だけはエラーを期待する・TC-03 は conftest.py の autouse の fixture に任せ、問題は `make_problem` で作る] — 理由: キャッシュを足して上限を書き忘れたときも落ちるようにするため（/simplify の直す深さの指摘）と、既存の部品の使い回し。計画レビューのやり直し: 不要（テストの組み方の整理だけ）
- 2026-12-07 fix-loop: 計画書の記載: [キャッシュ 4 つの上限も 5 秒（`REDIS_SOCKET_TIMEOUT_SECONDS`）・R5 は受け入れ・後に回す項目 1 行・F2 前の比べ方は英数字で始まる行だけ] → 採った方法: [キャッシュ 4 つは `REDIS_CACHE_SOCKET_TIMEOUT_SECONDS = 0.5`（ブローカー・結果の保存先は 5 秒のまま）・R5 は回避・後に回す項目はなし・受け入れ条件 2・3 を値と画面の打ち切り（10 秒）に合わせて直す・`check-lock-pins.sh` はハッシュの行・注釈・空の行を除いた全部を比べる（4-1・TC-04 に場合を足す）] — 理由: コードレビュー F1（障害の間の応答が約 40〜50 秒で gunicorn の 30 秒・画面の 10 秒を超え 502）と F2（`--extra-index-url` などのオプションの行を見逃す・SECURITY）。比べた案は診断メモ `docs/reviews/closed/I703_fix_diagnosis_20261207_1128.md`（B: 早く諦める仕組みの自作・C: gunicorn の打ち切りを延ばす・D: 監視の呼び出しを減らす）。キャッシュの値は grill-me の決定を変えるのでユーザーに確かめた（「BP の観点でベストなやり方で進めて」）。計画レビューのやり直し: 要（受け入れ条件を変える）

## レビュー結果
- [20261207_1136 判定: ✅ 完了](../../reviews/closed/I703_plan_review_20261207_1136.md)
- [20261207_1056 判定: ✅ 完了](../../reviews/closed/I703_plan_review_20261207_1056.md)

## セキュリティレビュー結果

**実施日**: 2026-12-07

読んだもの: `docs/issues/open/I703.md`・この計画書・`backend/core/settings.py`（Redis・キャッシュ・スロットリング・セッション）・`backend/core/cache_service.py`・`backend/problems/views.py:183-225`（問題の一覧）・`.github/workflows/ci.yml`（backend-lint）・`backend/scripts/compile-requirements.sh`。API・権限・シリアライザ・モデル・URL は変えない（`permissions.py`・`serializers.py`・`models.py`・`urls.py` の変更なし）。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | 機密情報 | `DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS` で無視した Redis の例外をログに出す。本番の `REDIS_URL` にパスワードがあると、例外の文に混ざる心配がある | redis-py の接続・読み出しの例外の文は `Timeout reading from socket`・`Error <番号> connecting to <host>:<port>` で、パスワードを含まない（URL 全体を文に入れない）。禁止: 例外を自前で捕まえて `REDIS_URL`・`settings.CACHES` をログに書く処理を足さない |
| Low | OWASP Top 10（設定ミス・可用性） | `problems`・`analytics` の失敗を無視するので、Redis が返事をしない間は応答が最大で約 20 秒遅くなり（R5）、gunicorn のワーカーが埋まりうる | 今は無期限（結果の保存先）・500（`problems`）なので悪化しない。上限 5 秒を全部の Redis の接続にそろえる。スロットリング・django-ratelimit の振る舞い（失敗したら制限をかけずに通す）は変えない（V5） |
| Low | マルチテナント | `problems` のキャッシュの失敗の無視で、ほかの組織の一覧が返ることがあるか | キーに `user_id` が入り（`cache_service.py:102-105`）、失敗のときは `None`（キャッシュ無し）で DB の組織で絞った取り出し（`get_queryset`）に戻る。キー・取り出し方は変えない |
| Low | 依存ライブラリ（供給網） | ずれの確かめでハッシュの行を比べないので、手で書き換えたハッシュの行を CI のこの段では止められない（R2） | PyPI は同じ配布ファイル名の中身の差し替えを許さず、`pip install --require-hashes` が一致しない配布ファイルを止める。固定ファイルの差分はコードレビューで見る。禁止: `--require-hashes`（ハッシュの行の必須）を外さない・`check-lock-pins.sh` の失敗を `|| true` で無視しない（V2） |
| Low | 外部通信（CI） | CI の段は今までどおり PyPI につながる。写しのフォルダを `mktemp -d` で作る | secrets を使わない・`permissions`・トリガーを変えない・`pull_request_target` を足さない（V3）。引数は空・フォルダでないものを拒む（F2・`check-lock-pins.sh`） |
| なし | 認証・認可 | 変更なし（`sessions` は失敗を無視しないので、管理画面のログインの状態を取り違えない） | `sessions` に `IGNORE_EXCEPTIONS` を足さない（V5） |
| なし | 入力検証 | 外からの入力を受ける処理を足さない（スクリプトの引数は CI と開発者だけ） | — |
| なし | ファイル操作 | アップロード・ダウンロードの変更なし（CI の写しのフォルダは一時のフォルダの中だけ） | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | 問題の一覧の API（`GET /api/problems/`） | 一般（組織の利用者） | Redis が返事をしない間に一覧を取り、ほかの組織・古いデータが返るかを試す | 失敗のときはキャッシュ無しで、組織で絞った DB の取り出しを返す | Yes: TC-03（200 と作った問題だけ） | No | Redis が戻った後に古い一覧が最大 1 時間見えうる（R3・今と同じ） | Low |
| 2 | API 全体 | 未認証 | Redis が返事をしない間に大量の要求を送り、スロットリングを外す | スロットリングの振る舞い（失敗したら通す）は今と同じ。上限 5 秒で止まり続けない | Yes: TC-02（`default` の失敗の無視と上限） | No | 障害の間はレート制限が効かない（I127 で決めた可用性優先・今と同じ） | Low |
| 3 | PR（CI の `Lock files match inputs`） | リポジトリに PR を出せる人 | 固定ファイルのハッシュの行だけを書き換えた PR を通す | ハッシュの行の差分はコードレビューで見る。`--require-hashes` が一致しない配布ファイルを止める | No（意図的な書き換えはレビューで見る・`plan-writing-rules.md`「決定論テストの対象の選び方」） | Yes: コードレビューで固定ファイルの差分を見る | R2 | Low |
| 4 | PR（CI の段・`check-lock-pins.sh`） | リポジトリに PR を出せる人 | 比べる処理を何も比べない形に変えて、入力と固定のずれを通す | 比べる処理が壊れたら TC-04 が落ちる。部品の行が 0 行なら exit 2 | Yes: TC-04 | No | わざと TC-04 も一緒に変える PR はコードレビューで見る（GitHub のブランチ保護が最後の守り） | Low |
| 5 | 管理画面（`/admin/`） | 管理者 | Redis が返事をしない間にログインする | 失敗を無視せずエラーにする（ログインしたことにならない） | Yes: TC-02（`sessions` は例外） | No | 障害の間は管理画面が使えない（grill-me で決めた） | Low |

## レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 0件 | 0件 |
| Low     | 5件 | 5件 |

### セキュリティ設計レビュー（2 回目・2026-12-07・fix-loop の計画変更の分）

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | 依存ライブラリ（供給網） | 前の比べ方（英数字で始まる行だけ）は `--extra-index-url`・`--index-url`・`--trusted-host` の追加を見逃し、依存の取り違え（dependency confusion）の入口になりえた（コードレビュー F2） | ハッシュの行・注釈・空の行を除いた全部を比べる（除くものを決めて、新しい種類の行も比べる側に倒す）。TC-04 (i) で確かめる。禁止: 比べる対象を「決めた種類の行だけ」に戻さない |
| Low | OWASP Top 10（可用性） | キャッシュの上限 0.5 秒で、管理画面（`sessions`）も障害の間は 0.5 秒でエラーになる | 失敗を無視しない振る舞いは同じで、早く返るだけ（ログインの状態を取り違えない）。ブローカー・結果の保存先は 5 秒のまま |
| なし | 認証・認可・マルチテナント・入力検証・機密情報・ファイル操作・外部通信 | 変更なし（設定の値と比べる行の範囲だけ） | — |

攻撃シナリオ（追加分）: 6 — 入口: PR（CI の `Lock files match inputs`）・権限: PR を出せる人・操作: 固定ファイルに `--extra-index-url <攻撃者の索引>` を足し、入力は変えない・守るべき条件: 作り直した固定と違う行として不合格（exit 1）・自動テスト化: Yes（TC-04 (i)）・手動: No・残余: なし・重大度: Low

サマリー（2 回目）: Blocker 0・High 0・Medium 0・Low 2（設計）／Low 1（シナリオ）

追記（2026-12-07 fix-loop）: 上の表の「応答が最大で約 20 秒遅くなる」は fix-loop の前の見積もり。キャッシュの上限を 0.5 秒にしたので、障害の間の遅れは R5 のとおり小さくなる（結論は変わらない）

### 残余リスク処遇
- High 以上: なし
- Low（1 回目）: Redis が返事をしない間の応答の遅れ → fix-loop でキャッシュの上限を 0.5 秒にして小さくした（R5・回避）。スロットリングを含めた待ちの実測は #706 に回した
- Low（2 回目）: オプションの行の見逃し → F2 で直した（TC-04 (i)）。sessions が 0.5 秒でエラーになる → 受け入れ（ログインの状態を取り違えない・早く返るだけ）
- Low（レビューの残り・CRLF など）: #706
