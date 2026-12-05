# I499 計画書: celery・celery-beat が起動直後に落ちる問題を直し、backend の依存を全部固定する

## 基本情報
- **計画書ID**: plan_I499
- **関連イシュー**: #499
- **Draft PR**: #697
- **作成根拠資料**: docs/issues/open/I499.md（起点イシュー・GitHub #499 の本文の写し。grill-me の設計確認メモを含む）
- **実装後評価**: docs/reviews/open/I499_review.md
- **作成日**: 2026-12-05

## 1. 背景/目的
- 開発環境の `celery`・`celery-beat` のコンテナが起動直後に落ち、非同期の処理（メール送信・定期のキャッシュ整理）が動いていない
- 目的: (1) celery・celery-beat が起動して Redis につながる状態にする (2) 同じ形の版のずれが二度と入らないよう、backend の依存を間接の依存まで全部固定する（grill-me で確定）(3) ずれを CI のテストで見つけ、止まったことを開発中に `docker compose ps` で分かるようにする（grill-me で確定）

### 調査結果
**原因の概要**: celery が Redis と話すための部品（kombu）が、固定していなかったためにイメージを作るたびに新しい版（5.7.0）になり、その版が求める Redis の部品（redis-py 6.4 以上）と、固定していた古い版（5.0.1）が合わなくなった。

**詳細**:
1. 再現（2026-12-05・このワークツリーのスタック）: `docker compose ps -a` で `app-1-celery-1`・`app-1-celery-beat-1` が `Exited (1)`。`docker compose logs celery` の最後は `kombu.exceptions.VersionMismatch: Redis transport requires redis-py versions 6.1.0 or later. You have 5.0.1`（`kombu/transport/redis.py` の `_get_client`・ブローカーにつなぐ時点で出る）
2. 入っている版（backend コンテナの `pip list`）: `celery` 5.6.3・`kombu` 5.7.0・`redis` 5.0.1・`django-redis` 7.0.0。`backend/requirements.txt` は直接の依存 20 個だけを固定し、入る依存は全部で 67 個（47 個が固定されていない）
3. 依存の求める範囲（pip の試し解決の `requires_dist`）: `celery` 5.6.3 → `kombu>=5.6.0`（redis を使うときは `kombu[redis]`）。`kombu` 5.7.0 の `redis` の extra → `redis>=6.4.0,<9.0.0`。`django-redis` 7.0.0 → `redis>=4.0.2`
4. なぜ入ったか: `backend/requirements.txt:10` が `celery==5.6.3` と書き、redis を使うことを示す `celery[redis]` と書いていない。そのため、pip は kombu の redis 用の条件（`redis>=6.4`）を解決のときに見ず、新しい kombu と古い redis の組み合わせを黙って入れた
5. CI（`.github/workflows/ci.yml` の backend-test）は pytest で Django の部分だけを流し、celery のワーカーを起動して Redis につなぐテストが無い。CI には Redis のサービス（`redis:7-alpine`・`localhost:6379`）がもうある
6. redis-py の版（PyPI の公開日・2026-12-05 時点）: 8.2.0 は 2026-11-23 公開で「公開から 2 週間以上」に当たらない。当たる最新は **8.1.0（2026-07-30）**。7.x の最後は 7.4.1（2026-06-05）。8.0.0 の後方互換の無い変更: 既定のプロトコルが RESP3（ただし既定の応答の形は RESP2 と互換）・既定の `socket_timeout`／`socket_connect_timeout` が 5 秒・既定の `max_connections` が 100・再試行 10 回。7.0.0: 非推奨だったヘルパーの削除・型ヒントの修正など。このプロジェクトのコードは redis-py を直接呼ばず、django-redis（キャッシュ・セッション）と kombu（celery）だけが使う（`backend/core/settings.py:241-290`）
7. **スパイク（計画の前に確かめた・成立）**: 作業用の場所に入力のファイルを作り、`python:3.11-slim`（Dockerfile と同じ指紋）の使い捨てのコンテナで確かめた。リポジトリは変えていない
   - pip-tools 7.7.0 の `pip-compile --generate-hashes --allow-unsafe --strip-extras` で `requirements.txt`（67 個・全部 `==` とハッシュ）と、`-c requirements.txt` を付けた `requirements-dev.txt`（37 個）が作れた。`kombu` 5.7.0・`redis` 8.1.0・`packaging` 26.3（`kombu[redis]` が求める版に解決された）
   - **`celery[redis]` と書くと、解決が組み合わせを守る**: 入力を `redis==5.0.1` に戻すと、pip-compile は `kombu` を 5.6.2（redis 5 で動く版）に下げて解決した。つまり、入力に `celery[redis]` と書けば、合わない組み合わせは固定したファイルに入らない（根本の直し）
   - 固定したファイルを使い捨ての backend コンテナ（compose の網・本物の Redis）に `pip install --require-hashes` で入れ、django-redis の `default`・`sessions` のキャッシュの書き込みと読み出し、celery のワーカーの起動とタスクの往復（`celery.ping` → `'pong'`）が通った
   - **失敗の注入**: 同じ確かめを直す前の組み合わせ（`redis` 5.0.1・`kombu` 5.7.0）で流すと `VersionMismatch` で落ちた。テストの形（下の TC-01・専用のキューで `ping` を往復させる pytest）でも、直した版で `1 passed`、`redis==5.0.1` を入れ直すと `1 failed`
   - `pip-audit -r`（2.10.1）は、ハッシュ付きの `requirements.txt`・`requirements-dev.txt` のどちらも `No known vulnerabilities found`
   - healthcheck のコマンド: ワーカーは `celery -A core inspect ping -d celery@$HOSTNAME --timeout 5` が 0、Redis に届かないと 69。beat は `python -c "from core.celery import app; app.connection_for_write().ensure_connection(max_retries=1, timeout=5)"` が 0、届かないと 1
8. 依存ファイルを読む場所（`grep -rn requirements`）: `backend/Dockerfile:18-25`（`pip install -r requirements.txt`・dev は `requirements-dev.txt`）、`.github/workflows/ci.yml:23-37,76-82`、`.github/workflows/dependency-audit.yml:39-50`（どれも `pip install -r` と `pip-audit -r requirements.txt`）。ハッシュ付きのファイルは `pip install -r` がそのまま「全部ハッシュで確かめる」モードで入れるので、これらは**変えなくてよい**（ファイル名も変えない）。`scripts/claude/tests/` の 3 か所は文字列の例として名前を使うだけで、中身の形に頼らない
9. Dependabot（`.github/dependabot.yml` の pip・`/backend`）は、`requirements.in` と pip-compile の見出しのある `requirements.txt` を見つけると、pip-compile で作り直す PR を出す（公式の対応。設定の変更は要らない）。手元では確かめられない（GitHub の上でだけ動く）ので、マージの後の最初の実行で確かめる（9 の「後に回す項目」）
10. 今のテストの状態: develop の最新の CI（PR #695 のマージ）は緑

## 2. 受け入れ条件
- [ ] 開発のスタックを作り直して起動すると、`celery`・`celery-beat` が起動したままになり、`docker compose logs celery` に `VersionMismatch` が出ない
- [ ] `celery`・`celery-beat` が、Redis につながっている間は `docker compose ps` で `healthy` と表示され、Redis が止まると `unhealthy` と表示され、Redis が戻ると `healthy` に戻る
- [ ] backend のイメージ（開発用・本番用）と CI に入る依存は、間接の依存を含めて全部の版が固定されている。固定していない依存が入ろうとすると、イメージを作る・CI の依存を入れる時点で止まる
- [ ] 本番のイメージ（`backend/Dockerfile` の `production`）でも、入る `kombu`・`redis` の組み合わせが合っている
- [ ] celery のワーカーが Redis につながってタスクを受け取れることを CI のテストが毎回確かめ、直す前の組み合わせ（`redis==5.0.1` と `kombu` 5.7.0）ではそのテストが落ちる
- [ ] 上げた・固定した依存に high/critical の脆弱性が無い（`pip-audit`）
- [ ] 既存のテスト（キャッシュ・セッションを含む backend のテスト）に退行が無い
- [ ] 依存を足す・上げるときの手順（入力のファイルを直し、固定したファイルを作り直す）が手順書にある

## 3. 影響範囲
- Backend: 依存の版（`redis` 5.0.1 → 8.1.0。ほかは今入っている版のまま固定）。`django-redis`（キャッシュ・セッション）と `kombu`（celery）が使う redis-py が変わる。アプリのコードは変えない。テストを 1 本足す
- Frontend: なし
- DB: なし
- Config/Infra:
  - `backend/Dockerfile`: 変えない（`pip install -r requirements.txt`・`requirements-dev.txt` のまま。ハッシュ付きのファイルなので、全部をハッシュで確かめて入れる）。開発用（`dev`）・本番用（`production`）のどちらも `base` で `requirements.txt` を入れる
  - `docker-compose.yml`: `celery`・`celery-beat` に healthcheck を足す。ビルドの対象（`target: dev`）は変えない。依存が変わるので backend・celery・celery-beat・dashboard-verify-seed・e2e-init のイメージの作り直しが要る（`docker compose up -d --build`）
  - CI（`.github/workflows/*`）: 変えない（同じコマンドでハッシュ付きのファイルを入れる・新しいテストは今の `pytest` で流れる）
  - Dependabot（`.github/dependabot.yml`）: 変えない（pip-compile の形を公式が扱う）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 依存の宣言と固定を分ける。人が書くのは直接の依存だけの入力のファイル（`requirements.in`・`requirements-dev.in`）にし、そこから pip-tools の `pip-compile` で、間接の依存まで全部の版とハッシュを書いた `requirements.txt`・`requirements-dev.txt` を作る（Python のアプリの依存の固定の標準のやり方。ハーネスのテストの依存は uv の lock で固定済み）
- celery は `celery[redis]` と書き、redis を使うことを解決に伝える。これで kombu の redis 用の条件（`redis>=6.4,<9`）を解決が守り、合わない組み合わせは固定したファイルに入らない
- ずれは CI のテストで見つける（ワーカーを起動して本物の Redis でタスクを往復させる）。止まったことは compose の healthcheck で見えるようにする

### 4-1. 入力のファイル（新規）
- 達成すること: 人が直す依存を直接の依存だけにし、版の決め方を入力のファイルに集める
- `backend/requirements.in`: 今の `backend/requirements.txt` の 20 行を写し、2 行を変える
  - `celery==5.6.3` → `celery[redis]==5.6.3`
  - `redis==5.0.1` → `redis==8.1.0`
  - 先頭に注釈: 「直接の依存だけを書く。直したら docs/runbooks/dependency-audit.md『backend の依存の固定』の手順で requirements.txt を作り直す」
- `backend/requirements-dev.in`: 先頭に `-c requirements.txt`（本番用と同じ版にそろえる）と注釈、その後に今の `backend/requirements-dev.txt` の 5 行（`ruff==0.17.1`・`bandit==1.9.4`・`pip-audit==2.10.1`・`pytest==9.1.1`・`pytest-django==4.14.0`）

### 4-2. 固定したファイル（作り直し）
- 達成すること: 入る依存の全部を版とハッシュで固定し、固定していない依存が入ろうとしたらインストールで止める
- `backend/requirements.txt`・`backend/requirements-dev.txt`: 4-1 の入力から、`python:3.11-slim`（`backend/Dockerfile:2` と同じ指紋）のコンテナの中で次を流して作る（手で書かない）
  - `pip-compile --generate-hashes --allow-unsafe --strip-extras --output-file=requirements.txt requirements.in`
  - `pip-compile --generate-hashes --allow-unsafe --strip-extras --output-file=requirements-dev.txt requirements-dev.in`
  - pip-tools は 7.7.0（スパイクで使った版）に固定して入れる
- 作ったファイルの先頭の見出し（`# This file is autogenerated by pip-compile with Python 3.11` と流したコマンド）は残す（Dependabot が作り直しの方法と Python の版をここから読む）

### 4-3. ワーカーのテスト（新規）
- 達成すること: celery のワーカーが Redis につながってタスクを受け取れることを CI で毎回確かめる（ずれの再発防止）
- `backend/core/tests/test_I499_celery_worker_redis.py`:
  - `celery.contrib.testing.worker.start_worker(app, pool="solo", perform_ping_check=False, queues=[QUEUE], shutdown_timeout=10)` で、`core.celery.app` のワーカーをテストの中に起動する（ブローカーは設定の `CELERY_BROKER_URL`＝`REDIS_URL`。CI は `redis://localhost:6379/0`、手元の compose は `redis://redis:6379/0`）
  - `QUEUE = "i499-worker-check"`（専用のキュー）。ほかのテストがブローカーに残したタスクをこのワーカーが拾わないようにする
  - `celery.contrib.testing.tasks.ping` を `apply_async(queue=QUEUE).get(timeout=10)` で送り、戻り値が `"pong"` であることを確かめる
  - DB は使わない（`django_db` の印を付けない）
  - 冒頭の docstring に、確かめること・直す前の組み合わせで落ちること（TC-01 の FG）を書く

### 4-4. compose の healthcheck
- 達成すること: celery・celery-beat が止まっている・Redis につながらないことを `docker compose ps` で見えるようにする
- `docker-compose.yml` の `celery`:
  ```yaml
      healthcheck:
        # I499: ワーカーが Redis（ブローカー）越しに ping に答えるか
        test: ["CMD-SHELL", "celery -A core inspect ping -d celery@$$HOSTNAME --timeout 5"]
        interval: 30s
        timeout: 20s
        retries: 3
        start_period: 30s
  ```
- `docker-compose.yml` の `celery-beat`（beat は ping に答えないので、ブローカーにつながるかを見る）:
  ```yaml
      healthcheck:
        # I499: beat がタスクを送る先（Redis のブローカー）につながるか
        test: ["CMD", "python", "-c", "from core.celery import app; app.connection_for_write().ensure_connection(max_retries=1, timeout=5)"]
        interval: 30s
        timeout: 20s
        retries: 3
        start_period: 30s
  ```
- 再起動の方針（`restart:`）は変えない（healthcheck は表示だけ。止まったコンテナを自動で起こす変更は範囲の外）

### 4-5. 手順書
- 達成すること: 依存を足す・上げるときに、入力のファイルを直して固定したファイルを作り直す手順を、誰でも同じに流せるようにする
- `docs/runbooks/dependency-audit.md` に「## backend の依存の固定（I499）」の節を足す:
  - 人が直すのは `backend/requirements.in`・`backend/requirements-dev.in` だけ。`requirements*.txt` は手で直さない（ハッシュが合わずインストールで止まる）
  - 作り直しのコマンド（今の `requirements*.txt` を出力先に置いたまま流す〔今の版を優先し、入力を変えた依存だけを解決し直す〕。4-2 の 2 行を、`python:3.11-slim` のコンテナで流す 1 つのコマンドの形で書く。`backend` のフォルダを `/src` に載せ、pip-tools 7.7.0 を入れて流す）
  - celery の redis のように、使う機能の extra（`celery[redis]`）を入力に書く理由（解決が組み合わせを守る）
  - Dependabot の PR は入力と固定したファイルの両方を直す（受け取り方は今の「届いた PR の通し方」のまま）
  - Python の版を上げるとき（#554）は、コンテナの版を合わせて作り直す
- 冒頭の段落の役割の一覧に、この節を 1 行足す

## 5. 実装手順（ステップ）
1. 入力のファイル 2 つを作り（4-1）、コンテナで固定したファイル 2 つを作る（4-2）→ TC-03・TC-04
2. ワーカーのテストを足す（4-3）。ステップ 1 の後（新しい redis が要る）→ TC-01（直した版で通る・直す前の版で落ちる）
3. healthcheck を足す（4-4）。ステップ 1 の後。ステップ 2 と並行してよい → 手動 No.1・No.2
4. 手順書を直す（4-5）。ステップ 1 の後
- 実装後に開発のスタックのイメージの作り直しと起動し直しが必要（`docker compose up -d --build`。依存が変わるため）

## 6. テスト計画
### 自動
- TC-01（新規・pytest・結合）: ワーカーが本物の Redis につながり、専用のキューでタスクを往復できる。CI の backend-test で毎回流れる。失敗の注入: 使い捨てのコンテナで `redis==5.0.1` を入れ直して流すと落ちる（スパイクで確かめ済み・実装で再確認）
- TC-02（既存・pytest・CI）: backend のテスト全部（キャッシュ・セッションのテストを含む）が CI で緑
- TC-03（CI の既存の段）: `pip-audit -r requirements.txt` が CI で緑。手元では実装のときに `requirements-dev.txt` も監査する
- TC-04（実装のときに 1 回）: 固定したファイルが入力のファイルから作り直せる（コミットした固定ファイルの写しを出力先に置いたまま、手順書のコマンドでもう一度 pip-compile して差分が無い。pip-compile は出力先にある版を優先するので、新しく公開された版で偽の差分が出ない）
- 決定論ゲート（review-gate で流すもの）は置かない。守りは (1) ハッシュ付きの固定（固定していない依存は pip が止める・イメージを作る時点と CI で気づける）(2) TC-01（CI で毎回）。設定の中身（版の一覧・healthcheck の文言）をテストに写さない（`plan-writing-rules.md`「決定論テストの対象の選び方」）
### 手動（実施者はすべて Claude・`docs/tests/open/I499_manual_test.md`）
- No.1: 作り直して起動 → celery・celery-beat が `healthy`・ログに `VersionMismatch` が無い
- No.2: Redis を止める → 両方が `unhealthy`。戻す → `healthy`
- No.3: 本番のイメージを作り、`kombu`・`redis` の版と `pip check` を見る
- No.4: 素の `python:3.11-slim` に固定したファイルだけで入れ、入った依存が全部ファイルに書いてある（固定していない依存が無い）。ハッシュの無い行を足した写しでは `pip install` が止まる
- No.5: 開発のスタックの backend の画面の入口（`/health/`）が 200 のまま（キャッシュ・セッションの部品の差し替えで backend が起動しなくならない）

## 7. ロールバック
- この PR を revert する（`backend/requirements*.txt` が元の 20 行・5 行に戻り、`.in` と テスト・healthcheck・手順書の節が消える）。その後 `docker compose up -d --build` でイメージを作り直す。DB・データの変更は無い
- 戻すと celery は再び起動直後に落ちる（直す前の状態）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: redis-py 8 の既定の変更（RESP3・5 秒のタイムアウト・接続数 100）で、django-redis のキャッシュ・セッションや kombu の動きが変わる | スパイクでキャッシュ（`default`・`sessions`）の読み書きとワーカーの往復が通ることを確かめた。CI のキャッシュ・セッションのテスト（TC-02）と手動 No.5 で確かめる。通らなければ 7.4.1（7.x の最後・kombu の条件を満たす）に下げる（計画変更記録に書く） | 回避 |
| R2: Dependabot が pip-compile の形（ハッシュ・`-c` の制約）を作り直せず、版上げの PR が来なくなる | 公式が対応する形（pip-compile の見出し・`.in` の隣の `.txt`）に合わせる。手元では確かめられないので、マージの後の最初の実行（Actions の「Dependabot Updates」）で確かめる（9 の「後に回す項目」）。失敗していたら、その間は手順書の作り直しのコマンドで手で版を上げ、Dependabot の形の直しを別のイシューにする | 回避 |
| R3: 誰かが `requirements.in` を直して `requirements.txt` を作り直し忘れる | 新しい依存は入らないので、使うコードの import が CI のテストで落ちて気づける。手順書に作り直しの手順を書く。両者のずれを機械で止める確かめは置かない（pip-compile とネットワークが要り、守りの割に重い） | 受け入れ |
| R4: ハッシュ付きのファイルに手で行を足すと、イメージを作る・CI の依存を入れる時点で止まる | これは狙いの守り（固定していない依存を入れない）。手順書に「手で直さない」と書く | 回避 |
| R5: 固定したファイルを Python 3.11 で作ったので、別の版（#554 の 3.14 など）では印（marker）の違う依存が足りない・余る | 作るコンテナを Dockerfile と同じ `python:3.11-slim` にする。版を上げるときに作り直す手順を手順書に書く（#554 で扱う） | 回避 |
| R6: テストのワーカーが、ほかのテストがブローカーに残したタスクを拾って動かす | 専用のキュー（`i499-worker-check`）だけを聞く。スパイクで確かめた | 回避 |
| R7: CI に Redis が無い環境でテストを流すと、ワーカーのテストがつなぎに行って時間がかかる・落ちる | CI の backend-test と手元の compose には Redis がある（このプロジェクトのテストの前提。キャッシュのテストも同じ）。`get(timeout=10)` で上限を付ける | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 間接の依存まで全部固定する（本番用・開発用の両方）。入力のファイルから固定したファイルを作る。版上げは今の Dependabot
- celery・celery-beat に healthcheck を付け、止まった・Redis につながらないときに `docker compose ps` で分かるようにする
- 版を上げるときは公開から 2 週間以上・`pip-audit` で high/critical なし
- 範囲の外: celery のタスクの登録漏れ（#287）・frontend の依存

Claude が決めた（技術的な選択と理由）:
- **redis を 8.1.0 にする** — kombu 5.7 の条件（`>=6.4,<9`）を満たし、「公開から 2 週間以上」の中の最新の安定版（8.2.0 は 11-23 公開で当たらない）。規約 §0 の「区分が無い道具は最新の安定版」（`rules/ultimate_django_coding_standards.md:11`）。後方互換の無い変更はアプリのコードが直接使わない範囲で、スパイクで動きを確かめた（R1。だめなら 7.4.1）
- **固定の道具は pip-tools（pip-compile）** — Dependabot の pip が公式に作り直しを扱う形で、ファイル名（`requirements*.txt`）と Dockerfile・CI のコマンドを変えずに済む。uv の lock（`uv.lock`）は Dockerfile・CI・dependency-audit のコマンドを全部変える必要があり、範囲が広がる
- **ハッシュまで固定する（`--generate-hashes`）** — 固定していない依存が入ろうとすると pip が止める（AC 3 の「入ろうとすると止まる」を、別のテストを足さずに満たす）。同時に、配布元で差し替えられたファイルを入れない（供給網の攻撃への守り）
- **`celery[redis]` と書く** — 今回の根本の原因（redis 用の条件を解決が見なかった）を断つ。スパイクで、`redis==5.0.1` に戻しても解決が合う kombu を選ぶことを確かめた
- **`--allow-unsafe`** — pip・setuptools などを固定から外さない（ハッシュのモードでは全部の依存にハッシュが要るため）。`--strip-extras` — pip-tools の将来の既定に合わせ、`-c` の制約のファイルとして使えるようにする
- **開発用は `-c requirements.txt` で本番用と版をそろえる** — CI の backend-test は両方を入れるので、同じ依存の版が食い違わないようにする
- **ワーカーの確かめは pytest のテストにし、CI の定義を変えない** — CI の backend-test にもう Redis があり、`pytest` で流れる。`.github/workflows/` を変えない（安全装置の変更を避ける・`docs/runbooks/workflow.md`「止めて聞く条件」2）
- **テストのワーカーは専用のキュー・`pool="solo"`** — 別のテストのタスクを拾わない・スレッドを増やさない（R6）
- **beat の healthcheck はブローカーにつながるかを見る** — beat は ping に答えないため。beat の処理そのものが止まるとプロセスが終わりコンテナが Exited になるので、つながりを見れば足りる
- **healthcheck の間隔 30 秒・上限 20 秒・3 回** — `celery inspect` は Django を読み込むので数秒かかる。既存の backend・frontend の healthcheck（10 秒間隔）より緩くし、開発の機械の負荷を抑える。止まってから最大でおよそ 1 分半で `unhealthy` になる
- **CI・Dockerfile・Dependabot の設定は変えない** — ハッシュ付きのファイルは `pip install -r` がそのまま扱い、Dependabot は pip-compile の形を自分で見つける（調査結果 8・9）
- 決定論ゲートを置かない — 守りはハッシュの固定と TC-01（6 の自動）

要件適合性・業務ロジック: 受け入れ条件の範囲の中だけを変える（依存・テスト・healthcheck・手順書）。マルチテナント・状態の遷移・承認の条件に関わる変更は無い。

セキュリティ・BP:
- 入力の検証・認証・認可・機密データの扱い・OWASP の項目に当たる変更は無い（アプリのコードを変えない）
- 依存の既知の脆弱性: `pip-audit` を実際に流し、`requirements.txt`・`requirements-dev.txt` のどちらも「No known vulnerabilities found」（調査結果 7）。重大度の基準は今のまま（pip-audit は全件で止める・bandit は MEDIUM 以上を直し LOW は `# nosec`。npm は今回触らない）
- ハッシュの固定で、配布元で差し替えられた依存を入れない（供給網の守りが強くなる）
- healthcheck のコマンドに秘密の値を書かない（`REDIS_URL` は今の環境変数を使う）

P3/P5/P8（データ整合性・運用・コスト）: DB の変更は無い（10 は不要）。非同期処理（celery）の運用に関わるので 11 を書く。新しいインフラ・外部サービスは無い（12 は不要。Dependabot の PR は今と同じ週 1 回で、間接の依存の版上げの分だけまとめの PR の中身が増える）。依存ファイルの変更の Dockerfile・compose への波及は 3 の影響範囲に書いた
P6（性能・UX）: 影響なし（画面の変更なし・データ量や外部 API の懸念なし）
P9（プライバシー）: 影響なし（個人情報・未成年データ・テナントデータを扱わない）

設計品質: アプリのコードを変えない。テストは設定値（`CELERY_BROKER_URL`）を読み、URL を書かない。healthcheck の値は compose の既存の書き方にそろえる。

設計判断の区別: 上の「イシューに明記」と「Claude が決めた」の通り。「Claude が決めた」はすべて技術的な選択で、要件・基本設計・UI/UX の仮定は無い（止めて聞く条件に当たらない）。

台帳の残りの一覧（`docs/reviews/backlog/`。実装対象のファイルと `FILE=-` で grep した）:
- 一覧 I213.md F11: 残す — `dependency-audit.md` の行だが、中身は CI の services のイメージの例外の機械の確かめで、今回の依存の固定と関係しない
- 一覧 I224.md F9: 残す — ハーネスの push の回数の測定で、今回と関係しない
- 一覧 I223.md B1〜B4: 残す — bot のアカウントの後片付けで、今回と関係しない

Danger Ops: 無（データの削除・破壊的なマイグレーション・強制 push は無い。依存の版の変更とイメージの作り直しだけ）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| マージの後の最初の Dependabot（pip・`/backend`）の実行で、pip-compile の形の作り直しが通るか（Actions の「Dependabot Updates」の成否）を確かめる | #698 | GitHub の上でだけ動き、この PR の中では確かめられない（R2） |

## 11. 運用設計
- ログ: 変えない（celery の既定のログ。healthcheck の結果は `docker inspect` の Health に残る）
- タイムアウト・再試行: healthcheck は 1 回の上限 20 秒・3 回続けて失敗で `unhealthy`。テストは `get(timeout=10)`。redis-py 8 の既定（接続・読み書き 5 秒・再試行あり）は、規約 §14「外部の I/O には必ずタイムアウト」に沿う方向の変更
- 切り戻し: 7 の通り（revert とイメージの作り直し）。Feature Flag・段階リリースは不要（開発環境と CI だけ・本番環境はまだ無い）

## 必ず確かめる項目（高リスクと判定されたときに敵対的レビューが使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 2 | 読んで可 | TC-01 のテストが、直す前の組み合わせ（redis 5.0.1・kombu 5.7.0）で本当に落ちる形か（専用のキューで往復させ、`"pong"` を確かめている。失敗の注入の記録が auto_test にある） |
| V2 | 3 | 読んで可 | 固定したファイルがハッシュ付きで、Dockerfile・CI の `pip install -r` が全部の依存をハッシュで確かめるモードで入れるか（固定していない依存が入らない） |
| V3 | 1 | 読んで可 | `requirements.in` が `celery[redis]` と書き、固定したファイルの `kombu`・`redis` の組み合わせが kombu の条件（`redis>=6.4,<9`）を満たすか |

## 計画変更記録
- 2026-12-05 implement: 計画書の記載: 4-2・4-5「`python:3.11-slim`（Dockerfile と同じ指紋）のコンテナで作り直す」 → 採った方法: 手順書のコマンドは `docker compose run --rm --no-deps -T backend` の使い捨てのコンテナ（backend のイメージ＝Dockerfile の土台）で流す — 理由: `/simplify` の指摘（土台のイメージの指紋を手順書に写すと、Dependabot が Dockerfile の指紋を上げるたびに食い違う）。backend のイメージで作り直した結果は、`python:3.11-slim` で作ったものとバイト単位で同じ（`diff` で確認）。計画レビューのやり直し: 不要（作り直しの道具・旗・出力は同じで、方式・範囲・受け入れ条件を変えない）
- 2026-12-05 plan-review: 計画書の記載: TC-04・手動 No.4・R2 → 採った方法: TC-04 は出力先に今の固定ファイルを置いて作り直す・No.4 はファイルに無い名前（`tabulate==0.9.0`）と名前の正規化で比べる・R2 に失敗したときの扱いを足す — 理由: 計画レビューの Warning 3 件（`docs/reviews/closed/I499_plan_review_20261205_0246.md`）への対応。計画レビューのやり直し: 不要（findings への対応の追記だけ）

## レビュー結果
- [20261205_0246 判定: ✅ 完了](../../reviews/closed/I499_plan_review_20261205_0246.md)
