# I733 計画書: Backend Tests を速くする（pytest の並列化とハーネスの組の重さの直し）

## 基本情報
- **計画書ID**: plan_I733
- **関連イシュー**: #733
- **Draft PR**: #735
- **作成根拠資料**: docs/issues/open/I733.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I733_review.md
- **作成日**: 2026-12-09

## 1. 背景/目的
- PR ごとの CI の待ちは、いま Backend Tests（約 4.5〜7.6 分）とハーネスの組 2/4（約 4〜6.7 分）で決まっている。この 2 つを縮め、CI 1 回の待ちを減らす。料金は 0 のまま（`ubuntu-latest` だけ）。必須チェックの名前「Backend Tests」は変えない

### 調査結果
**原因の概要**: バックエンドのテスト 1058 件を 1 つのプロセスで 1 件ずつ順に流しているので、CPU が 4 つある実行環境でも 1 つしか使っていない。ハーネスのほうは、組を分ける重さの一覧が手元で測った値のままで、CI で一番重いテストを軽く見積もり、組 2/4 に偏っている。

**詳細**:
1. **Backend Tests の内訳**（develop の最新の CI・run 48270815841・2026-12-09・ジョブ 6 分 35 秒）: コンテナの起動 約 18 秒・checkout と Python の準備 約 5 秒・依存の導入 約 16 秒・**pytest 5 分 52 秒**（`1058 passed, 12 warnings in 349.74s`）。準備は合わせて約 40 秒で、時間のほとんどは pytest 本体（AC 1 の「準備の時間」）
2. **遅いテストの上位**（AC 1。手元のコンテナで `pytest --durations=40 --durations-min=1.0`・2026-12-09。1 プロセスで 4 分 08 秒・1056 passed／2 failed〔Celery のワーカーと broker を使う 2 件。手元のコンテナにワーカーが無いための以前からの失敗で、CI では通る〕）: 1 秒以上は 16 件だけで、合計 約 30 秒（全体の 1 割強）。上位は `core/tests/test_I703_redis_socket_timeout.py` の待ちの上限のテスト（5.01 秒×2・4.17 秒・1.10 秒×3。上限まで待つのが仕様）・`accounts/tests/test_I620_registration_links.py` の準備（各 約 1 秒×8・`test_tc07_concurrent_complete_only_once` の本体 2.07 秒）・`accounts/tests/test_I636_member_access.py::test_i636_seed_e2e_creates_staff_and_solo` 1.22 秒。→ **重いテストが少数に集中してはいない**。1 件あたり平均 約 0.23 秒が 1058 件に広がっていて、効くのは並列化。原因がアプリのコードにある遅さは見つからなかった（別イシューの起票は無し）
3. **並列に流す道具が無い**: `backend/requirements-dev.in:4-8` は pytest・pytest-django だけ。`.github/workflows/ci.yml:96-98` は `pytest` を引数なしで呼ぶ。`ubuntu-latest`（公開リポジトリの標準）は 4 つの CPU（論理）を持つ
4. **並列で流すと取り合うもの**（pytest-xdist の各プロセスは別の DB〔`test_learning_app_gw0` など・pytest-django が作る〕を使うが、Redis は共有）:
   - キャッシュは全部 `REDIS_URL`（既定 `redis://localhost:6379/0`）の同じ DB を使い、`KEY_PREFIX` も固定（`backend/core/settings.py:277-325`。`learning_app`・`learning_app_sessions`・`learning_app_problems` など）。各プロセスの DB は ID が 1 から振られるので、別のプロセスの「組織 1」のキャッシュのキーが同じになり、読み合い・消し合いが起きうる
   - キャッシュを丸ごと消す処理: `backend/core/cache_service.py:257-259`（`clear()`）・`backend/core/views.py:215`（`cache.clear()`）。別のプロセスのテストのキャッシュまで消す
   - キャッシュを読み書きするテストは 14 ファイル（`grep -rln "cache\.\(get\|set\|delete\)\|caches\[" --include=test_*.py backend`）
   - ファイル: 画像は DB に保存（`backend/core/settings.py:130`・I587）で、共有のファイルのパスは無い。`time.sleep` を使うテストは無い
5. **パスワードの計算**: `backend/accounts/models.py:126-134` の `create_user` は `set_password` を呼ぶ。Django 5.2（`backend/requirements.txt:298`）の既定の PBKDF2 は 1 回あたり数百ミリ秒かかる。テストの中で `password=` を渡して作る箇所は 90 行ほどある。パスワードの方式（`pbkdf2` など）に頼るテストは無い（`check_password` で照らすだけ・`backend/dashboard/tests/test_I513_seed_dashboard_verify.py:279,316`）
6. **ハーネスの組**（同じ run・ジョブの時間／テスト本体の時間）: 1/4 2 分 24 秒／129 秒・**2/4 5 分 04 秒／288 秒**・3/4 2 分 54 秒／150 秒・4/4 3 分 52 秒／204 秒（本体の合計 771 秒）。各組の「遅いテスト」の CI の値: `test_guard_bash_oracle.sh` **208**（一覧は 105）・`test_i197_adversarial_process.sh` 81（130）・`test_pretooluse_guard_matrix.sh` 78（90）・`test_pretooluse_container_guard.sh` 77（73）・`test_i202_ledger_cleanup.sh` 47（54）・`test_sessionstart_context.sh` 40（42）・`test_i600_git_docker_configs.sh` 32（51）・`test_i193_official_flow.sh` 29（43）・`test_i710_guard_allowlist.sh` 24（一覧に無し）・`test_pretooluse_worktree_guard.sh` 12・`test_i712_guard_gh.sh` 11。一番重い 1 本（208 秒）が下限で、重さを CI の値にすれば組 2/4 は約 210〜220 秒、ほかの 3 組は約 185 秒になる見込み（一番遅い組のジョブ 5 分 04 秒 → 約 4 分）
7. **Claude の CI 待ちはジョブ名を写して待つ**（`scripts/claude/code-review.sh` の `expected_ci_jobs()`・I727 の調査結果 5）。ジョブの名前・数を変えるとこの PR の review-gate の待ちが合わなくなる（審査の入口は BASE の写しで動く）。→ ジョブは分けず、1 つのジョブの中で並列に流す
8. 手元の開発環境: `docker-compose.yml` の backend は `target: dev`（`backend/Dockerfile:22-25` が `requirements-dev.txt` を入れる）。`backend/pytest.ini` の `addopts` を変えなければ、手元の `pytest` は今までどおり 1 プロセスで流れる
9. **キャッシュの全消しは Redis の DB を丸ごと消す**（手元のコンテナで確かめた）: django-redis の `DefaultClient.clear()` は `client.flushdb()` を呼ぶ。→ キーの頭（`KEY_PREFIX`）をプロセスごとに変えても消し合いは防げない。**プロセスごとに Redis の DB の番号を分ける**必要がある
10. **並列の試し**（手元のコンテナに一時的に pytest-xdist 3.8.0 を入れ、Redis を分けずに `-n 4`・Celery の 2 件を外した・2026-12-09）: **1 分 23 秒**（1 プロセスの 4 分 08 秒の約 1/3）・1055 passed／**1 failed**。落ちたのは `core/tests/test_I446_cross_api_tenant_isolation.py::test_staff_only_check[user-GET api/admin/users/<pk>/]`（403 のはずが 400）。ログに `The request's session was deleted before the request completed` — 別のプロセスのキャッシュの全消しで、ログインの記録（セッションのキャッシュ）が消えた。→ 並列化は効く（成立）。Redis を分けないと落ちる（調査結果 9 の裏づけ）。手元のコンテナに入れた pytest-xdist は、実装でイメージを作り直すと正式な版に置き換わる
11. ハーネスの組の試算（`shard.py` に、上の 6 の CI の値を重みにした一覧を渡した・2026-12-09）: 組 1/4 208 秒（`test_guard_bash_oracle.sh` 1 本）・2/4 195 秒・3/4 194 秒・4/4 195 秒（いまは 129〜288 秒）

## 2. 受け入れ条件
比べ方: 同じコミットの CI を 3 回（最初の 1 回＋流し直し 2 回）流し、**3 回の最大値**で比べる（ぶれが大きいので、中央値より厳しい最大値にする・9 の自律判断）。変える前の値は調査結果 1・6 とイシューの表。
- [ ] 遅いテストの上位と準備の時間を測った結果が、この計画書の調査結果 1・2 にある
- [ ] Backend Tests のジョブの時間が、3 回とも **3 分 30 秒以下**（今は 4 分 32 秒〜7 分 37 秒）
- [ ] CI の全部のジョブのうち一番遅いジョブの時間が、3 回とも **4 分 30 秒以下**（今は約 4.5〜7.6 分）
- [ ] Harness Tests 1/4〜4/4 の 4 つのジョブの時間の最大と最小の差が、3 回とも **90 秒以下**（今は 2 分 40 秒）
- [ ] テストの件数と結果が変える前と同じ: 3 回とも `1060 passed`（変える前の 1058 件＋このイシューで足す TC-01・TC-02 の 2 件。どちらも parametrize にしない）で、failed・skipped・error が 0
- [ ] 同じコミットで 3 回続けて Backend Tests が成功する（並列で流しても不安定にならない）
- [ ] 実行環境は全部 `ubuntu-latest` のままで、料金は 0
- [ ] テストが 1 件でも落ちれば、Backend Tests のジョブが失敗する
- [ ] アプリのコードを変えていない（`backend/` で変えるのはテストの設定・依存の開発用の一覧・テストだけ）。計測でアプリのコードに原因が見つかった場合は、別のイシューに起票してある
- [ ] 手元の開発環境で `pytest` を今までどおり（並列にせず）流せる

## 3. 影響範囲
- Backend: テストのときだけの設定（新規 `backend/core/settings_test.py`）・`backend/pytest.ini`（読む設定の名前）・開発用の依存（`backend/requirements-dev.in`・`backend/requirements-dev.txt` に pytest-xdist）・新しいテスト 1 ファイル。アプリのコードは変えない
- Frontend: なし
- DB: なし（CI のテスト用の DB が、並列のプロセスごとに `test_learning_app_gw0`〜`gw3` に分かれるだけ）
- Config/Infra: `.github/workflows/ci.yml`（Backend Tests の `Run pytest` の手順に並列のオプション）・`scripts/claude/tests/shard-weights.txt`（ハーネスの重さ）。Docker: `backend/Dockerfile` の dev は `requirements-dev.txt` を入れるので、手元のイメージを作り直すと pytest-xdist が入る（`docker-compose.yml` の backend・celery などの `target: dev`。作り直さなくても、並列にしない使い方は今までどおり動く）

## 4. 変更点一覧（具体）

### 修正アプローチ
- CI のジョブは分けずに、1 つのジョブの中で pytest を 4 つのプロセスに分けて流す（pytest-xdist）。ジョブの名前・数が変わらないので、ブランチ保護と Claude の CI 待ちに触れない（調査結果 7）
- 並列のプロセスどうしが Redis を取り合わないよう、テストのときだけの設定で、プロセスごとに Redis の DB の番号を分ける（調査結果 4・9）
- 同じテストのときだけの設定で、パスワードの計算を軽い方式にする（Django の公式の手引きが勧める形。調査結果 5）
- ハーネスの重さの一覧を CI の実測に合わせる（調査結果 6・11）

- **4-1. テストのときだけの設定（新規 `backend/core/settings_test.py`）**: 達成すること — 並列のプロセスごとに別の Redis の DB を使う・パスワードの計算を軽くする。本番・開発のサーバーの設定（`core/settings.py`）は変えない
  ```python
  from core.settings import *  # noqa: F401,F403
  from core.settings import CACHES, REDIS_URL

  REDIS_MAX_DB = 15  # Redis の既定の DB は 0〜15

  def worker_redis_location(url, worker):
      """pytest-xdist のプロセス（gw0, gw1, …）ごとに Redis の DB の番号を N+1 に替える。並列でなければそのまま。"""
      if not worker:
          return url
      db = int(worker.removeprefix('gw')) + 1
      if db > REDIS_MAX_DB:
          raise ValueError(f'並列のプロセスが多すぎます（{worker}）。Redis の DB は 0〜{REDIS_MAX_DB}')
      base, _, _ = url.rpartition('/')
      return f'{base}/{db}'

  _WORKER = os.environ.get('PYTEST_XDIST_WORKER')
  for _cache in CACHES.values():
      _cache['LOCATION'] = worker_redis_location(_cache['LOCATION'], _WORKER)

  # テストではパスワードの強さを見ない。計算を軽くする（Django の手引き「Speeding up the tests」）
  PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
  ```
  - キャッシュの `LOCATION` の DB の番号（末尾の `/0`）を付け替える。Celery の `CELERY_BROKER_URL`・`CELERY_RESULT_BACKEND` は付け替えない — Celery を Redis で使うテストは `core/tests/test_I499_celery_worker_redis.py`（専用のキュー `i499-worker-check` だけを聞く）と `core/tests/test_I698_broker_socket_timeout.py` の 2 件だけ。pytest のプロセス（gw0〜gw3）のキャッシュは DB 1〜4 に移るので、そのキャッシュの全消しが broker の DB 0 を消すことは無くなる
  - 子のプロセスを `DJANGO_SETTINGS_MODULE=core.settings` で起こすテスト 2 件（`accounts/tests/test_I620_registration_links.py:783-803`・`core/tests/test_I127_throttling.py:132-148`）は、子のプロセスでは DB 0 のままになる。どちらも子は `django.setup()` の後に設定の値を `print` するだけで、キャッシュを読み書き・全消ししない（コードを読んで確かめた）ので、取り合いは起きない。変えない
  - キャッシュの設定を自分で差し替えるテスト（`LOCATION` を locmem や待ち受けに替える 6 ファイル）は、差し替えた値がそのまま使われるので影響しない
  - `os` は `core.settings` の `*` で入る。明示のために `import os` を書く
- **4-2. `backend/pytest.ini`**: `DJANGO_SETTINGS_MODULE = core.settings_test` に替える。`addopts` は変えない（手元の `pytest` は今までどおり 1 プロセス）
- **4-3. `.github/workflows/ci.yml` の Backend Tests**: `Run pytest` の `run: pytest` を `run: pytest -n 4` に替える（`ubuntu-latest` の 4 CPU に合わせる。`-n auto` は psutil があると物理コアの数〔2〕になりうるので、数で書く）。ジョブの名前・`runs-on`・サービス・ほかの手順は変えない
- **4-4. 開発用の依存**: `backend/requirements-dev.in` に `pytest-xdist==3.8.0` を足し、`backend/scripts/compile-requirements.sh` で `backend/requirements-dev.txt` を作り直す（ハッシュつき。execnet も入る）。足した版に既知の脆弱性が無いことを `pip-audit` で確かめる（CI の Backend Lint & Security も流す）
- **4-5. 新しいテスト `backend/core/tests/test_I733_test_settings.py`**: TC-01・TC-02（DB の番号の付け替えと、並列のときの `settings.CACHES`）
- **4-6. `scripts/claude/tests/shard-weights.txt`**: 調査結果 6 の CI の値（16 本・7 秒以上）に替える。冒頭の「測った日」を「2026-12-09（CI の run 48270815841 の各組の遅いテスト）」に直す。7 秒未満は既定の 2 秒のまま
- **4-7. 見張りの差分テストを 2 つの part に分ける（fix-loop・2026-12-09 の CI で組 1/4 が 1 本だけで 280 秒になったため）**: `scripts/claude/tests/guard_bash_oracle.py` に次の 2 つの引数を足す
  - `--part K/N`: 重複を除いた組み合わせ（`list(dict.fromkeys(cases()))`）の番号 i のうち、`i % N == K - 1` のものだけを調べる。対照の 2 件（guard が動いているかの確かめ）はどの part でも確かめる。`K`・`N` が整数でない・`1 ≤ K ≤ N` でないときは、何も調べずに終了コード 2 で止める。引数なしは今までどおり全部
  - `--list`: 調べる組み合わせを 1 行に 1 つ（`json.dumps` で改行を含む形も 1 行に）出して終わる（bash も見張りも起こさない）。`--part` と一緒に使える
  - `test_guard_bash_oracle.sh` は `--part 1/2`、新しい `test_guard_bash_oracle_2.sh` は `--part 2/2` で呼ぶ（中身はほかは同じ・`unset CLAUDE_PROJECT_DIR` も同じ）。見張り本体（`pretooluse_guard.py`）と組み合わせの作り方は変えない
  - `docs/runbooks/danger-ops.md:128` の「見張りを直したら流すテスト」に `test_guard_bash_oracle_2.sh` を足す（片方だけ流して見張りの退行を見逃さないため）
- **4-8. 新しいハーネスのテスト `scripts/claude/tests/test_i733_oracle_parts.sh`**: TC-03（2 つの part の `--list` の和が全体の `--list` と同じで、重なりが無く、どちらも空でない・壊れた `--part` の値で終了コード 2）
- **4-9. 重さの一覧を直し直す**: 4-7 の 2 本と、ほかの組の上位を、2 回の CI（run 48270815841・48309833504）の遅いテストの値の大きい方にする（ぶれで軽く見積もらないため）。2 本の見張りの差分テストは、48309833504 の 259 秒の半分＋対照の分として各 135 秒にする

## 5. 実装手順（ステップ）
1. 依存を足す（4-4）。→ TC は無し（CI の Backend Lint & Security が依存の固定と監査を確かめる）
2. テストのときだけの設定と pytest.ini（4-1・4-2）と、そのテスト（4-5）を足す。→ TC-01・TC-02（失敗の注入もここで確かめる）。ステップ 1 の後（並列の側を確かめるのに pytest-xdist が要る）
3. CI の並列のオプション（4-3）。ステップ 2 の後（Redis を分けずに並列にすると落ちる・調査結果 10）
4. ハーネスの重さの一覧（4-6）と、同梱した一覧の行（`docs/reviews/backlog/I727.md` の F4）を消す（行が無くならないので、ファイルは残す）。ステップ 1〜3 と並行してよい
5. 手元のイメージを作り直して（`docker compose up -d --build backend`）、正式な版の pytest-xdist を入れる（ステップ 2 の失敗の注入・手動テスト 6・7 の前提）。ステップ 1 の後
7. （fix-loop）見張りの差分テストを分け（4-7）、和を確かめるテスト（4-8）を足し、重さを直し直す（4-9）。→ TC-03（失敗の注入もここで確かめる）
6. CI で 3 回流して時間・件数を確かめる（流し直しは、ユーザーが GitHub の PR の画面の「Re-run all jobs」で行う。GitHub App に Actions の書き込みの権限が無く `gh run rerun` は `Resource not accessible by integration` で断られる・2026-12-09 ユーザー判断）→ 手動テスト 1〜5。落ちるときの確かめ → 手動テスト 6。手元の使い方 → 手動テスト 7

## 6. テスト計画
### 自動
- TC-01・TC-02（pytest・ユニット）: テストのときだけの設定が、並列のプロセスごとに Redis の DB を分けること。CI の Backend Tests は並列で流すので、TC-01 の並列の側を毎回確かめる。手元の `pytest`（並列にしない）は TC-01 の並列でない側を確かめる
- 既存の 1058 件がそのまま全部通ること（CI の Backend Tests）
- TC-03（ハーネス・`scripts/claude/tests/test_i733_oracle_parts.sh`）: 見張りの差分テストを 2 つに分けても、調べる組み合わせが欠けない・重ならないこと。CI の Harness Tests が常に流す
- 決定論のゲート（review-gate で 1 回流すもの）は TC-03 と `guard_bash_oracle.py` の構文の確かめだけ。backend のものは作らない: 時間・件数は CI の結果でしか確かめられず、重さの一覧はテストの写しにしない（plan-writing-rules「決定論テストの対象の選び方」）
### 手動
- `docs/tests/open/I733_manual_test.md` の 1〜8（全部 Claude）。CI の 3 回の時間・件数・落ちるときの失敗・手元の使い方・変えたファイル

## 7. ロールバック
- `.github/workflows/ci.yml` の `-n 4` を外す・`backend/pytest.ini` の設定の名前を `core.settings` に戻す・`backend/core/settings_test.py` と新しいテストを消す・`requirements-dev.*` から pytest-xdist を外す・`shard-weights.txt` を元に戻す。DB・データには何も残らない（テスト用の DB は pytest-django が毎回作って消す）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 並列のプロセスがキャッシュを読み合い・消し合って、テストがときどき落ちる | プロセスごとに Redis の DB を分ける（4-1）。TC-01 が CI で毎回確かめる。3 回続けて通ることを手動テスト 1 で確かめる | 回避 |
| R2: Redis の DB の番号が足りない（既定は 0〜15） | `-n 4` で 1〜4 だけを使う。16 個以上のプロセスでは `ValueError` で止める（TC-02） | 回避 |
| R3: 手元で並列に流すと、開発中のアプリと同じ Redis の DB 1〜4 を使う | 開発のアプリは DB 0 だけを使う（`docker-compose.yml` の `REDIS_URL=redis://redis:6379/0`）。並列にしない手元の `pytest` は今までどおり DB 0（以前からの動き・変えない） | 回避 |
| R4: 並列にしても DB の作成・依存の導入などの準備の時間は減らず、目標に届かない | 準備は約 40 秒で、pytest 本体（約 5 分 50 秒）が 4 つに分かれれば目標（3 分 30 秒）に届く見込み。届かなければ計画変更記録に書いて、組の分け方（`--dist`）や準備の見直しを計画レビューに戻す | 回避 |
| R5: パスワードを軽い方式にすると、パスワードの方式に頼るテストが落ちる | 方式に頼るテストは無い（調査結果 5）。CI の 1058 件で確かめる | 回避 |
| R6: CI の実行環境（地域）でハーネスのテストの時間がぶれ、組の差が 90 秒を超える | 重さは CI の値にした（試算で差 14 秒）。超えたら 3 回の各組の遅いテストで重さを直す。1 本だけで組を占めるテストは重さでは直らないので、その 1 本を分ける（4-7・2026-12-09 の CI で `test_guard_bash_oracle.sh` が 259 秒になった） | 回避 |
| R9: 見張りの差分テストを分けると、一部の組み合わせがどの part でも流れなくなり、見張りの退行を見逃す | 分け方は番号の余りだけの単純な形にし、2 つの part の和が全体と同じで重ならないことを TC-03 が CI で毎回確かめる。対照の 2 件はどの part でも確かめる | 回避 |
| R8: 時間や同時の処理に頼るテスト（`core/tests/test_I703_redis_socket_timeout.py` の待ちの上限・`accounts/tests/test_I620_registration_links.py::test_tc07_concurrent_complete_only_once`）が、4 つのプロセスで CPU を取り合って不安定になる | 手元の 4 並列の試し（調査結果 10）ではどれも通った。CI の 3 回で落ちたら、落ちたテストだけを直す（時間の許容の幅・待ち方。アプリのコードは変えない）。直し方は計画変更記録に書く。テストを外す・飛ばすことはしない（AC 5） | 回避 |
| R7: 本番・開発のサーバーが `core.settings_test` を読む | `core.settings_test` を指すのは `backend/pytest.ini` だけ。`manage.py`・`wsgi.py`・`asgi.py`・`celery.py`・`docker-compose.yml` は `core.settings` のまま（変えない） | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- アプリのコードは変えない。遅さの原因がアプリのコードにあれば別のイシューに起票する（2026-12-09 ユーザー回答）
- 料金 0（`ubuntu-latest` だけ）・必須チェック「Backend Tests」の名前を変えない・テストを減らさない・飛ばさない
- `.github/` の変更と開発用の依存を足すことは、計画レビューの段階でユーザーの承認を取ってから実装に進む（イシューの制約）
- 目標の分数・比べ方は計画で決める（イシュー）
- 2026-12-09 plan-review の段階で、ユーザーが `.github/workflows/ci.yml` の変更（`pytest -n 4`）と開発用の依存の追加（pytest-xdist 3.8.0）を承認した（イシューの制約・止めて聞く条件 2）
Claude が決めた（技術的な選択と理由）:
- **並列の方式は pytest-xdist（1 ジョブの中）**。ジョブを組に分ける案は採らない — ジョブの名前・数を変えると Claude の CI 待ち（`expected_ci_jobs()`）と必須チェックの扱いが変わり、毎回の準備（約 40 秒）がジョブの数だけ増える（調査結果 7）。xdist は pytest-django が公式に対応している（プロセスごとに DB を分ける）
- **`-n 4`（数で書く）**: `ubuntu-latest` の論理 CPU の数。`-n auto` は psutil がある環境で物理コアの数になりうる
- **`--dist` は既定（load）**: テストの重さが全体に薄く広がっている（調査結果 2）ので、1 件ずつ空いたプロセスに配る既定がよく釣り合う
- **プロセスごとに Redis の DB を分ける**（KEY_PREFIX ではなく）: `clear()` が DB を丸ごと消すため（調査結果 9）
- **テストのときだけの設定を別のファイル（`core/settings_test.py`）にする**: 本番の設定（`core/settings.py`）にテストの分岐を入れない。`conftest.py` で設定を書き換える案は、pytest-django が Django を先に起こすので、キャッシュの設定が読まれた後になりうる
- **パスワードの計算を MD5 に**: Django の手引き（Writing and running tests → Speeding up the tests → Password hashing）が勧める形。テストではパスワードの強さを確かめていない。1 回 0.11 秒（手元）
- **比べ方は 3 回の最大値**: ぶれが大きい（4.5〜7.6 分）ので、遅い回でも目標を満たすことを確かめる
- **目標の数**: Backend Tests 3 分 30 秒以下（準備 約 40 秒＋pytest 約 5 分 50 秒の 1/4 前後＋DB の作成・プロセスの起動）・一番遅いジョブ 4 分 30 秒以下（ハーネスの組の試算 208 秒＋準備 約 15〜20 秒＋ぶれ）・ハーネスの組の差 90 秒以下（試算の差 14 秒＋実行環境のぶれ）
- **重さの一覧は 7 秒以上の 16 本**: CI のログには各組の遅い上位 5 本しか出ないので、出ている値だけを使う。ほかは既定の 2 秒（合計の誤差は小さい・調査結果 6）
- 一覧 `scripts/claude/tests/shard-weights.txt` F4: 同梱 — 重さを CI の実測に合わせるのがこのイシューの範囲そのもの。直したら `docs/reviews/backlog/I727.md` の F4 の行を消す
- 一覧 `.github/workflows/ci.yml` I727 F3: 残す — まとめのジョブ（Harness Tests）の作りの確かめで、Backend Tests の並列化と関係しない
- 一覧 `.github/workflows/ci.yml` I493 F4: 残す — API の型の生成（API Types Up To Date）の失敗の注入の話で、Backend Tests と関係しない
- 一覧 `-`（ファイルの分からない行）I224 F9・I223 B1〜B4: 残す — 実測の約束・古い PR／ブランチ／協力者／鍵の片付けで、CI の速さと関係しない
- セキュリティ: 影響なし（テストのときだけの設定と CI の手順。認証・認可・入力・機密データを変えない）。MD5 の方式はテストの設定（`pytest.ini` が読むもの）だけで、本番・開発のサーバーは読まない（R7）。足す依存 pytest-xdist・execnet は `pip-audit` で既知の脆弱性を確かめる（4-4）。bandit は MEDIUM 以上を直す・LOW は `# nosec` で抑える
- P3/P5/P8 影響なし（DB の変更・外部 API・非同期処理・新しいインフラは無い。CI の実行環境も料金も変わらない）。依存のファイルを変えるので、Dockerfile の dev（`requirements-dev.txt` を入れる）への波及は影響範囲に書いた
- P6 影響なし（画面・データ量・API の性能の変更は無い）
- P9 影響なし（個人情報・未成年データ・テナントデータを扱う変更は無い）
- 要件・基本設計・UI/UX の仮定: なし
Danger Ops（有無。有りのときは 影響範囲・代替案・ロールバック・実行コマンド を書く。条件と手順は docs/runbooks/danger-ops.md）:
- 無（`.github/` の変更は安全装置の変更として、計画レビューの段階でユーザーの承認を取る）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| なし | なし | 後に回していた見張りの差分テストの分割は、test-gate の NG を受けて fix-loop で取り込んだ（4-7〜4-9） |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | テストが 1 件でも落ちれば `Run pytest` の手順が失敗し、Backend Tests が失敗する（`pytest -n 4` の終了コード。`continue-on-error`・`|| true` が無い）。手動テスト 6 で手元でも確かめる |
| V2 | 2 | 読んで可 | TC-01 が並列のときに本当に並列の側を確かめている（CI の `pytest -n 4` で `PYTEST_XDIST_WORKER` が入った状態で流れる。並列でないときだけ通るテストになっていない） |
| V4 | 2 | 読んで可 | 見張りの差分テストの 2 つの part の和が全体と同じで、どの part でも対照の 2 件を確かめる（TC-03 が `--list` の和を確かめ、選び方を壊した写しで落ちる）。`test_guard_bash_oracle.sh`・`test_guard_bash_oracle_2.sh` が別々の part を呼ぶ |
| V3 | 3 | 読んで可 | `.github/workflows/ci.yml` の変更が `Run pytest` の 1 行だけで、ジョブの名前・`runs-on`・権限・サービス・ほかのジョブを変えていない |

## 計画変更記録
- 2026-12-09 plan-review: 計画レビュー（20261209_1900）の Warning 5・Info 2 に対応 — 件数の期待を `1060 passed` に固定・子のプロセスを起こす 2 件がキャッシュを触らないことを 4-1 に追記・R8（時間に頼るテスト）を追加・手順 4 に F4 の行の削除・手順 5 にイメージの作り直し・TC-01 にどちらの側がどこで走るかを追記。計画レビューのやり直し: 不要（findings への対応の追記だけ。方式・範囲・受け入れ条件の中身は変えない）
- 2026-12-09 fix-loop: test-gate の手動テスト 2・3 の NG（組 1/4 が `test_guard_bash_oracle.sh` 1 本だけで 280 秒・組の差 114 秒）に対し、「後に回す」にしていた見張りの差分テストの分割を取り込む（4-7〜4-9・手順 7・TC-03・R9）。流し直しは `gh run rerun` が GitHub App の権限不足で使えないので、ユーザーが GitHub の画面で行う（手順 6・手動テスト 1・ユーザー判断）。診断は docs/reviews/I733_fix_diagnosis_20261209_2305.md。計画レビューのやり直し: 要（範囲を変える）
- 2026-12-09 plan-review: 計画レビュー（20261209_2310）の Warning 3 に対応 — 手動テスト 1〜4 の前回（40df45e5・分割の前）の結果を消した（前回の値は I733_review.md の「テスト結果」に残る）・ユーザーが流し直せないときは止めて聞くことを手動テスト 1 に書いた・TC-03 の失敗の注入の結果は実装のときに書く（予定どおり）。計画レビューのやり直し: 不要（記録の書き方だけ）
- 2026-12-09 implement: 計画書の記載: 4-6「調査結果 6 の CI の値（16 本・7 秒以上）」→ 採った方法: 17 本（`test_i727_harness_shard.sh` を 8 秒で足した）— 理由: 前の重さ（手元の 38 秒）で組 1/4 に入り、組 1/4 の CI の上位（最小 8 秒）に出ていないので CI では 8 秒以下。一覧から消すと既定の 2 秒・残すと 38 秒で、どちらも実際から離れる。上限の 8 にした。計画レビューのやり直し: 不要（重さの値の 1 行で、方式・範囲・受け入れ条件を変えない）

## レビュー結果
- [20261209_2310 判定: ✅ 完了](../../reviews/closed/I733_plan_review_20261209_2310.md)
- [20261209_1900 判定: ✅ 完了](../../reviews/closed/I733_plan_review_20261209_1900.md)

## セキュリティレビュー結果

**実施日**: 2026-12-09

アプリのコード（View・シリアライザ・モデル・URL・権限）の変更は無い。変えるのは、テストのときだけの設定（`backend/core/settings_test.py`・`backend/pytest.ini`）・開発用の依存・新しいテスト・CI の `Run pytest` の 1 行・ハーネスの重さの一覧。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 機密情報・セキュリティ設定ミス | テストのときだけの MD5 のパスワードの方式が、本番・開発のサーバーに入ると、パスワードが弱い方式で保存される | 必須: `core.settings_test` を指すのは `backend/pytest.ini` だけにする。`manage.py`・`core/wsgi.py`・`core/asgi.py`・`core/celery.py`・`docker-compose.yml`・`backend/Dockerfile` の `DJANGO_SETTINGS_MODULE` は `core.settings` のまま（R7）。禁止: `core/settings.py` に MD5 を書く・`core/settings_test.py` を `core/settings.py` から読み込む。手動テスト 8（変えたファイルの一覧）で確かめる |
| Low | 依存ライブラリ | 新しい依存（pytest-xdist・execnet）に既知の脆弱性・すり替えがある | 必須: `requirements-dev.txt` をハッシュつきで作り直す（`compile-requirements.sh`）・`pip-audit` と CI の Backend Lint & Security（依存の固定の確かめ・監査）を通す。開発用の一覧だけに入れ、本番のイメージ（`backend/Dockerfile` の production）には入らない |
| Low | セキュリティ設定ミス（CI） | CI の変更でジョブの権限・秘密の扱いが広がる | 禁止: `.github/workflows/ci.yml` で `Run pytest` の 1 行以外（`permissions`・`on`・`runs-on`・`services`・secrets）を変えない（V3） |
| Low | 依存ライブラリ（CI の判定） | 並列にすると、落ちたテストがあっても成功扱いになる（必須チェックが守りにならない） | 必須: `pytest -n 4` の終了コードをそのまま手順の結果にする（`|| true`・`continue-on-error` を付けない）。手動テスト 6 で 1 件落ちると非ゼロになることを確かめる（V1） |

認証・認可／マルチテナント／入力検証／ファイル操作／外部通信: なし（アプリの振る舞いを変えない。並列のプロセスは別のテスト用の DB を使い、ほかの組織のデータの分け方を確かめる既存のテスト〔`core/tests/test_I446_cross_api_tenant_isolation.py` など〕はそのまま全部流れる）

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | 本番・開発のサーバーの起動 | 運用者（誤り） | テスト用の設定（MD5）で起動してしまう | サーバーの入口は `core.settings` だけを読む | No（入口の設定は変えないため。変えれば計画外の変更としてレビューで止まる） | Yes: 手動テスト 8 で変えたファイルの一覧に入口のファイルが無いこと | なし | Low |
| 2 | PR の CI（Backend Tests） | PR を作れる人 | 並列の結果の集め方で、落ちたテストを隠して必須チェックを通す | 1 件でも落ちれば Backend Tests が失敗する | No（pytest-xdist の既定の振る舞い） | Yes: 手動テスト 6 | なし | Low |
| 3 | 依存の導入（CI・手元のイメージ） | 依存の配布元を乗っ取った攻撃者 | 版をすり替えた pytest-xdist を入れさせる | ハッシュつきの固定で入れる | Yes: CI の Backend Lint & Security（依存の固定の確かめ） | No | 固定した版そのものが悪意を持つ場合は防げない（既存のすべての依存と同じ） | Low |

### 追記（fix-loop の計画変更・2026-12-09）

変えるのはハーネスのテスト（`guard_bash_oracle.py` の `--part`・`--list`、`test_guard_bash_oracle_2.sh`、`test_i733_oracle_parts.sh`）・重さの一覧・`docs/runbooks/danger-ops.md` の 1 行だけ。見張り本体（`pretooluse_guard.py`）・アプリのコード・依存・`.github` は変えない。

#### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | セキュリティ設定ミス（安全装置の確かめ） | 差分テストを分けた結果、一部の組み合わせがどの part でも流れず、見張りの退行（危険なコマンドの見逃し）を CI が見落とす | 必須: 選び方は番号の余りだけ（`i % N == K - 1`）。2 つの part の `--list` の和が全体と同じ・重ならないことを TC-03 が CI で毎回確かめる（R9・V4）。対照の 2 件はどの part でも確かめる。禁止: 組み合わせの作り方・判定（見逃し・余計な停止の数え方）を変える |
| Low | セキュリティ設定ミス（手順書） | 見張りを直した人が片方の part だけを流して、残りの半分の退行を見逃す | 必須: `docs/runbooks/danger-ops.md` の「見張りを直したら流すテスト」に 2 本とも書く（4-7）。CI は両方を流す |

認証・認可／マルチテナント／入力検証／機密情報／ファイル操作／外部通信／依存ライブラリ: なし（テストの分け方だけ。`--part` の値は CI と手順書の固定の値で、壊れた値は終了コード 2 で止める）

#### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 4 | PR の CI（Harness Tests） | PR を作れる人 | 見張りを弱める変更と同時に、差分テストの part の選び方を壊して、弱めた形の組み合わせを流さないようにする | どの組み合わせもちょうど 1 つの part で流れる | Yes: TC-03（`--list` の和・重なり） | No | TC-03 自体を同時に弱められると防げない（既存のすべてのテストと同じ・レビューと `TEST_WEAKENING` の検出が見る） | Low |

#### レビュー結果サマリー（追記分）

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 0件 | 0件 |
| Low     | 2件 | 1件 |

### 残余リスク処遇
- 2026-12-10 retro: 設計レビュー・攻撃シナリオの残余リスクは全部 Low（MD5 のテスト専用の設定・依存のすり替え・CI の判定・差分テストの分割）で、必須の条件（R7・V1〜V4・ハッシュの固定・TC-03）で塞がっている。High 以上は無いのでイシュー化しない（受け入れ）。台帳の Low（F1〜F4）は後続イシューと docs/reviews/backlog/I733.md に回した
