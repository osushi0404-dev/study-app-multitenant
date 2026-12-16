# I481 計画書: アプリの「今日」を日本時間の日付にそろえ、書き方の誤りを機械で止める

## 基本情報
- **計画書ID**: plan_I481
- **関連イシュー**: #481
- **Draft PR**: #782
- **作成根拠資料**: docs/issues/open/I481.md（起点イシュー・GitHub #481 の本文の写し）
- **実装後評価**: docs/reviews/open/I481_review.md
- **作成日**: 2026-12-16

## 1. 背景/目的
- 学習の分析・連続学習日数・監視の「今日」を、どこでも日本時間（`TIME_ZONE = 'Asia/Tokyo'`）の日付で決める。日本時間の 0 時〜9 時でも日付が 1 日ずれないようにする
- `date.today()`・時間帯の無い `datetime.now()`・`timezone.now().date()` を新しく書いたら、CI が止めるようにする

### 調査結果
**原因の概要**: サーバーの時計は UTC で動いている。日本時間の朝 9 時より前は UTC ではまだ前の日なので、UTC の日付や OS の日付で「今日」を決める書き方をすると、朝の学習が前の日の分として数えられる。

**詳細**:
1. 2026-12-16 に検索し直した箇所（2026-11-12 の一覧から変わった。ダッシュボードは #473 で `backend/dashboard/selectors.py:204・296` が `timezone.localdate(now)` に、日々のまとめ `DailyStudySummary` は I492 で表ごと消えた）:
   - `timezone.now().date()`（UTC の日付）: `backend/studylogs/views.py:168`（学習の分析の期間の終わり）・`backend/accounts/models.py:452`（`StudyStreak.update_streak`）・`backend/core/monitoring.py:188・216・262・394`（日ごとの数のキャッシュの鍵）
   - `datetime.now().date()`: `backend/studylogs/spaced_repetition.py:105`（`get_due_problems_query_params`）
   - `date.today()`（OS の日付）: `backend/studylogs/services.py:327`（`_get_current_streak`）・`:356`（`update_daily_analytics`）・`:425`（`get_learning_insights`）
   - そのほかの時間帯の無い日時（日付のずれではないが規約 §9 に反する）: `backend/studylogs/spaced_repetition.py:57`（`calculate_next_review` の既定）・`backend/core/enhanced_logging.py:38`（ログの時刻）・`backend/core/management/commands/analyze_logs.py:136・158・160`・`backend/core/management/commands/watch_errors.py:101`・`backend/studylogs/views.py:195`（`strptime` で日付を読む）
   - 検索の式: `grep -rn "timezone.now().date()\|now()\.date()\|date\.today()\|datetime\.now()\|datetime\.utcnow()\|\.date()" --include=*.py backend`（migrations を除く）。テストの中には当たらない
2. 今の利用者に効く道: 復習の API（`POST /api/study/spaced-repetition/submit_review/`・`backend/studylogs/views.py:68-90`）が答えるたびに `update_daily_analytics()` を呼ぶ。コンテナの時間帯は UTC（`Dockerfile`・`docker-compose.yml` に `TZ` の指定が無い）なので、日本時間 12-16 の 8 時の復習は `date.today()` が 12-15 になり、`reviewed_at__date=12-15`（日本時間で比べる）で数えるため、その復習は 12-16 の分析に入らない
3. 毎日 2 時（日本時間）の集計 `update_daily_analytics_task`（`backend/core/celery.py:26-29`・`backend/studylogs/tasks.py:24-42`）: 今は `date.today()` が UTC の日付（日本時間の前の日）になるので、たまたま「前の日の締め」を作っている。`timezone.localdate()` にすると、その日（始まったばかりで空）の分析を作るようになり、意味が変わる
4. ruff の DTZ（flake8-datetimez）を実際に流した（CI と同じ版 0.15.12〔`.pre-commit-config.yaml:19`〕と `backend/requirements-dev.in` の 0.17.6 の両方・2026-12-16）: 11 件、両方の版で同じ。DTZ011 ×3（`services.py:327・356・425`）・DTZ005 ×5（`spaced_repetition.py:57・105`・`enhanced_logging.py:38`・`analyze_logs.py:136`・`watch_errors.py:101`）・DTZ007 ×2（`analyze_logs.py:158`・`views.py:195`）・DTZ901 ×1（`analyze_logs.py:160`）。直さず許すものは無い
5. スパイク（ruff 0.15.12・2026-12-16）: `datetime.min.replace(tzinfo=...)`・`datetime.strptime(...).replace(tzinfo=...)` は DTZ に当たらない。`timezone.now().date()` は DTZ に当たらない（成立: ruff だけでは止まらない。別の止め方が要る）
6. CI の lint: `.github/workflows/ci.yml:14-29` の `backend-lint` が pre-commit（ruff・bandit）を全ファイルに流す。ruff は `backend/pyproject.toml` の `[tool.ruff.lint] select` を読む。テストは `Backend Tests` の段階で pytest が流れる
7. 規約: `rules/ultimate_django_coding_standards.md` §9 に日付の決まりがある（I545）。§13 に「時刻に依存するテストは時刻を固定し、日本時間の 0〜9 時の境目も確かめる」。§15 は §9 を「自動で止める」に入れていない。§16 の表に「「今日」を `date.today()` などで決めている箇所（§9）→ #481」の行と「機械で止められる決まり（§3・§7・§9・…）→ #563」の行がある
8. #563（開いている）は Ruff の `DTZ`・`G004`・`BLE001`・`B006`・`T20`・`DJ` をまとめて足すイシュー。本イシューで `DTZ` を先に入れる（イシューの受け入れ条件）ので、#563 の範囲から `DTZ` が外れる
9. 画面の側: `frontend/src/hooks/useDashboardAchievements.ts:36` の `localDateString()`（端末の日付・GitHub のコメントの F5）と `frontend/src/services/notification.service.ts:106-110`（端末の時刻での通知の予定。端末の時刻で正しい）。F5 は後に回す（9 の表）
10. 時刻の固定: `freezegun` は依存に無い（`backend/requirements-dev.in`）。サービスはすでに `now=None` のキーワードの引数で時刻を受け取る形がある（`backend/studylogs/services.py:107・124・129・158`・I452）。`timezone.localdate(None)` は `timezone.now()` の日本時間の日付になる

## 2. 受け入れ条件
- [ ] アプリが「今日」「その日」を決めるところ（学習の分析・連続学習日数・復習の予定・監視の日ごとの数）が、日本時間の 0 時〜9 時でも日本時間の日付になる
- [ ] 日本時間 12-16 の 8 時（UTC では 12-15 の 23 時）に復習すると、その復習が 12-16 の学習の分析に数えられる・連続学習日数（`_get_current_streak`・`StudyStreak.update_streak`）が 12-16 を今日として数える・監視の日ごとの鍵が 12-16 になる（時刻を固定したテストで確かめる）
- [ ] 毎日 2 時（日本時間）の集計が、今までどおり日本時間の前の日の分析を作る
- [ ] ruff の `DTZ` が有効で、`backend/` に違反が 0 件
- [ ] `date.today()`・時間帯の無い `datetime.now()`・`.now(...).date()`（`timezone.now().date()` を含む）を新しく書くと CI が落ちる（失敗の注入で確かめる）
- [ ] 規約 §9 に、日付の決め方と機械で止める手段が書かれ、§15 の「自動で止める」に §9 が入っている
- [ ] 既存のデータを直さない理由が計画に書かれている（9）

## 3. 影響範囲
- Backend: `studylogs`（サービス・ビュー・間隔反復・定期のタスク）・`accounts`（`StudyStreak.update_streak`）・`core`（監視・ログの時刻・ログを読む管理コマンド 2 つ）
- 変えない（意図的に除外）: `backend/dashboard/selectors.py`・`backend/dashboard/views.py`（#473 で既に `timezone.localdate()`）・`backend/studylogs/services.py:30・111・137`（I452 の正しい書き方）
- Frontend: なし
- DB: スキーマ変更なし・データの更新なし
- Config/Infra: `backend/pyproject.toml`（ruff の規則に `DTZ`）。依存の追加なし（Dockerfile・docker-compose.yml への波及なし）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 「今日」は `timezone.localdate()`、時刻からの日付は `timezone.localdate(<時刻>)`、今の時刻は `timezone.now()` に統一する（規約 §9）
- テストで時刻を決められるよう、サービスの関数は今の書き方（I452）に合わせて `now=None` のキーワード専用の引数を受け取る。差し替え（`mock.patch`）は、引数を足すほどでない静的な関数（監視・`StudyStreak.update_streak` の既定）だけに使う
- 機械の止め方は 2 つ: ruff の `DTZ`（`date.today()`・時間帯の無い `datetime.now()`・`strptime` など）と、ruff が見ない `.now(...).date()` を構文木で探す pytest のテスト
- API の URL・メソッド・権限は変えない。触る API は `SpacedRepetitionViewSet`（`permission_classes = [permissions.IsAuthenticated]`・`backend/studylogs/views.py:20`）の `GET /api/study/spaced-repetition/analytics/`（200・`{"analytics": [...], "period": {"start_date", "end_date", "days"}}`）と `POST /api/study/spaced-repetition/update_analytics/`（200・分析の 1 行。日付の誤りは 400・`{"error": "日付の形式が正しくありません (YYYY-MM-DD)"}`）だけで、応答の形も今のまま。認証なしは 401（今のまま）

### 4-1. 学習の分析（`backend/studylogs/services.py`・`SpacedRepetitionService`）
達成すること: 復習した日本時間の日に、その日の分析・連続日数・洞察の期間が決まる。
- `_get_current_streak(self, *, now=None) -> int`: `today = timezone.localdate(now)`（今は `date.today()`）
- `update_daily_analytics(self, target_date: date | None = None, *, now=None) -> LearningAnalytics`: `target_date` が無ければ `timezone.localdate(now)`
- `get_learning_insights(self, days: int = 7, *, now=None) -> Dict`: `end_date = timezone.localdate(now)`
- import の `date` は型ヒントで使い続ける（`from datetime import date, timedelta` のまま）

### 4-2. 毎日 2 時の集計（`backend/studylogs/tasks.py`・`update_daily_analytics_task`）
達成すること: 2 時に「日本時間の前の日」の分析を締める今の働きを、偶然でなく明示で保つ。
- `service.update_daily_analytics(target_date=timezone.localdate() - timedelta(days=1))`（ループの外で 1 回だけ決める `yesterday` を渡す）。コメントに「2 時に前の日を締める（I481）」を書く

### 4-3. 学習の分析の API（`backend/studylogs/views.py`）
達成すること: 期間の終わりが日本時間の今日になり、日付の読み方が時間帯の無い日時を作らない。
- `analytics`（`GET /api/study/spaced-repetition/analytics/`）: `end_date = timezone.localdate()`
- `update_analytics`（`POST /api/study/spaced-repetition/update_analytics/`）: `datetime.strptime(target_date_str, '%Y-%m-%d').date()` を `django.utils.dateparse.parse_date(target_date_str)` に替える。`None`（形が違う）と `ValueError`（2026-02-30 のような無い日）のどちらも、今と同じ 400 `{'error': '日付の形式が正しくありません (YYYY-MM-DD)'}` を返す（エラーの形は今のまま。§6 の形にそろえるのは本イシューの外）
- `datetime` の import が要らなくなったら外す

### 4-4. 間隔反復の計算（`backend/studylogs/spaced_repetition.py`）
- `calculate_next_review` の既定 `last_review_date = timezone.now()`（今は `datetime.now()`。呼び出し元 `services.py:166` は必ず渡すので、既定は使われていない）
- `get_due_problems_query_params`: `today = timezone.localdate()`（呼び出し元は無い。書き方だけそろえる）
- `from django.utils import timezone` を足す

### 4-5. 連続学習日数のモデル（`backend/accounts/models.py:450`・`StudyStreak.update_streak`）
- `study_date = timezone.localdate()`（今は `timezone.now().date()`。呼び出し元は無いが、`GET /api/streak/` が値を返すので書き方をそろえる）

### 4-6. 監視（`backend/core/monitoring.py`）
- `ErrorTracker._update_error_stats`・`ErrorTracker.get_error_summary`・`RequestMonitor._update_slow_request_stats`・`UserActivityMonitor._update_activity_stats` の `timezone.now().date()` を `timezone.localdate()` に（4 か所）

### 4-7. ログの時刻とログを読む管理コマンド（`backend/core/`）
達成すること: ログに書く時刻とログを読む比べが、時間帯のある日時どうしで行われる。
- `enhanced_logging.py:38` `DetailedFormatter.format`: `"timestamp": timezone.localtime().isoformat()`（`+09:00` が付く）
- `management/commands/analyze_logs.py`:
  - `parse_time_range`: `now = timezone.now()`
  - `parse_timestamp`: ISO の形は `datetime.fromisoformat(...)` の結果に時間帯が無ければ `timezone.make_aware(...)`（今までのログの行は時間帯が無い）。`'%Y-%m-%d %H:%M:%S'` の形は `datetime.strptime(...).replace(tzinfo=timezone.get_current_timezone())`。読めないときは `datetime.min.replace(tzinfo=dt_timezone.utc)`（`from datetime import timezone as dt_timezone`）
- `management/commands/watch_errors.py:101`: 既定の時刻を `timezone.localtime().isoformat()` に

### 4-8. 機械の止め方
- `backend/pyproject.toml`: `[tool.ruff.lint] select = ["E", "F", "W", "DTZ"]`
- `backend/core/tests/test_I481_local_date.py`（新規）に、`backend/` の `.py`（`migrations` を除く）を `ast` で読み、`<…>.date()` の呼び出しのうち、受け手が `now` という名前の呼び出し（`timezone.now()`・`datetime.now(tz=...)`・`now()`）のものを全部挙げて、0 件であることを確かめるテスト。探す関数は同じファイルの中に置き、当たるべき書き方・当たらない書き方（`timezone.localdate()`・`timezone.localtime().date()`）を文字列で渡すテストも並べる（失敗の注入をテストの中で常に行う）

### 4-9. 規約（`rules/ultimate_django_coding_standards.md`）
- §9 に「機械で止める: Ruff の `DTZ`（`backend/pyproject.toml`）と `core/tests/test_I481_local_date.py`（`.now(...).date()`）」を足す
- §15 の「自動で止める」の文から §9 を外し、止める手段として §9 を書く（「この規約の決まりのうち機械で止められるもの（§9 の日付…）を Ruff の規則で止めるのは §16 のイシュー」の §9 を消し、前の文に §9 の日付〔I481〕を足す）
- §16 の表から「「今日」を `date.today()` などで決めている箇所（§9）→ #481」の行を消し、#563 の行の括弧から §9 を外す

## 5. 実装手順（ステップ）
1. 再発防止のテストを先に書き、直す前のコードで落ちることを確かめる（`studylogs/tests/test_I481_local_date.py`・`accounts/tests/test_I481_streak_local_date.py`・`core/tests/test_I481_local_date.py`）→ TC-01〜TC-12
2. 4-1〜4-7 を直す（ステップ 1 の後）→ TC-01〜TC-12
3. 4-8 の ruff の設定を足す（ステップ 2 の後。違反が残ったまま足すと CI が落ちる）→ TC-13・TC-14
4. 4-9 の規約を直す（ステップ 3 と並行してよい）

## 6. テスト計画
### 自動
- テストのレベル: どれもユニット・結合（pytest・DB あり）。画面は変えないので E2E は無し
- 時刻の決め方: 日本時間 2026-12-16 08:00（UTC 2026-12-15 23:00）を `now` に渡す。静的な関数は `mock.patch("django.utils.timezone.now", return_value=...)` で決める（`timezone.localdate()` の中の `now()` が差し替わる）
- 再発防止: TC-01〜TC-12 は直す前のコードで落ちる（`date.today()`・UTC の日付・`now` の引数が無い）。ただし TC-06 と TC-07 の 400 の 2 つは今の働きを保つ確かめで、直す前も通る
- 組織の境界: 変えない（どの集計も本人の記録だけ・`# 組織で絞らない` の印は今のまま）。認可の変更は無いので認可のテストは足さない
- 機械の止め方: TC-12（構文木のテスト・注入つき）・TC-13（CI の ruff）・TC-14（ruff の DTZ の注入）
- 一覧は `docs/tests/open/I481_auto_test.md`
### 手動
- 無し（日付の決め方は自動テストで、止め方は決定論のゲートと CI で確かめる。画面の変更は無い）

## 7. ロールバック
- PR を戻す（revert）。スキーマもデータも変えないので、戻すのはコードと設定だけ

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 2 時の集計を `timezone.localdate()` にすると、空の「その日」の分析を作るように意味が変わる | 4-2 で前の日を明示で渡す。TC-05 で確かめる | 回避 |
| R2: 今までのログの行は時刻に時間帯が無く、`analyze_logs` の比べで naive と aware の比べになって `TypeError` で落ちる | 4-7 で時間帯の無い時刻を `make_aware` してから比べる。TC-11 で確かめる | 回避 |
| R3: 今までのログの行の時刻（コンテナの UTC で書かれた）を日本時間として読むので、`--time-range` の絞り込みで古い行が最大 9 時間ずれて選ばれる | 開発の手元の道具で、ずれは新しいログ（`+09:00` 付き）では起きない。本番の環境はまだ無い | 受け入れ |
| R4: すでに作られた `LearningAnalytics` の行（日本時間の 0〜9 時の復習の分が前の日に入っている）は直らない | 直さない（理由は 9）。新しい行から正しくなる | 受け入れ |
| R5: 構文木のテストは `now = timezone.now()` と別の行に分けて `now.date()` と書く形を止められない | 規約 §9 とレビューで見る（構文木で値の流れまでは追わない）。止める範囲をテストの説明と規約に書く | 受け入れ |
| R6: `parse_date` は `YYYY-MM-DD` 以外を受け付けないなど、今の `strptime` と読み方がわずかに違う | どちらも `YYYY-MM-DD` だけを受け付け、無い日は 400 になる。TC-07 で確かめる | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 既存のデータは直さない（`DailyStudySummary` は表が無い・`StudyStreak.last_study_date` は書かれていない・`LearningAnalytics` は今の画面に出ず、本番の環境も無い）。Danger Ops は無し
- 監視の日ごとの鍵も日本時間にそろえる
- 時刻の固定に依存（`freezegun` など）は足さない
- ruff の `DTZ` の違反 11 件を全部直してから有効にする
- 画面の端末の日付のずれ（F5）は入れず、後に回す
- ダッシュボード（#473）は変えない
Claude が決めた（技術的な選択と理由）:
- `timezone.now().date()` の止め方は pytest の構文木のテスト（4-8）にする — ruff の規則に無く（調査結果 5）、別のリンターを足すと依存が増える。pytest は CI の `Backend Tests` で毎回流れる。`grep` でなく構文木にするのは、文字列やコメントの中の書き方で誤って落ちないため
- 構文木のテストは `.date()` の受け手が「`now` という名前の呼び出し」のときだけを当てる — `timezone.now()`・`datetime.now(tz=UTC)` のどちらも UTC などの日付になる誤り。`timezone.localtime().date()` は §9 の正しい書き方なので当てない
- サービスに `now=None` の引数を足す — I452 の書き方（`services.py:107` など）と同じで、差し替え無しで時刻を決められる（plan-writing-rules 6）
- 2 時の集計は前の日を明示で渡す — 今の働き（調査結果 3）を保つ
- `update_analytics` の日付の読み方は `django.utils.dateparse.parse_date` にする — Django の標準の日付の読み方で、時間帯の無い日時を作らない。エラーの形は今のまま（§6 の形へのそろえは #479 などの範囲で本イシューの外）
- ログの時刻は `timezone.localtime().isoformat()`（`+09:00` 付き）にする — 読む人が日本時間で見られ、時間帯が付くので比べられる
- テストのファイルはアプリごとに分ける（`studylogs`・`accounts`・`core`。規約 §2 の置き場所）
- 規約の §15・§16 も直す — §9 を機械で止めるようになるため、§15・§16 の書きぶりと食い違わないようにする（plan-writing-rules「ルール変更時に関連ファイルを同時更新する」）
- 一覧 docs/reviews/backlog/I545.md F8（§16 の括弧書きの曖昧さ）: 残す — §16 の文の書き方全体の話で、本イシューは #481 の行を消すだけ
- 一覧 docs/reviews/backlog/I545.md F9（§6 の FilterSet）: 残す — §6 の話で本イシューの外
- 一覧 docs/reviews/backlog/I223.md B1〜B4・I224.md F9（`FILE=-`）: 残す — ハーネスの話で本イシューの外
要件適合性: 受け入れ条件の外の仕様の追加は無い。2 時の集計は今の働きを保つだけ。組織の境界は変えない（本人の記録だけを数える今の絞り方のまま）
セキュリティ・BP: 認証・認可・機密データの扱いの変更は無い。入力の検証は `update_analytics` の日付を `parse_date` で読み、読めなければ 400（今と同じ）。依存の追加は無い。bandit・ruff の重大度の基準は今のまま（bandit は MEDIUM 以上を直す・LOW は `# nosec`）。セキュリティ影響なし
P3/P5/P8 影響なし（DB・外部 API・新しいインフラの変更なし。定期のタスクは引数を明示するだけで、タイムアウト・再試行は変えない）
P6 影響なし（画面の変更なし・集計のクエリの数は変えない）
P9 影響なし（個人情報の扱いを変えない。ログに出す項目も変えない）
設計判断の区別: 上の「Claude が決めた」はどれも技術的な選択。要件・UI/UX の仮定は無い
Danger Ops（有無）:
- 無（データの更新もスキーマの変更も無い）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 画面のダッシュボードの達成のお知らせが、連続の始まりの日を端末の日付（`localDateString`）から作る（GitHub のコメントの F5。端末とサーバーの日付が 1 日ずれると同じ節目のお知らせが 2 回出うる） | #508 | 幹を先に（I708）。お知らせの細部で、日付のずれは端末の時計が狂ったときだけ |
| #563 に、`DTZ` は I481 で入れたこと（#563 の範囲から外れる）を知らせる | #563 | 範囲の重なりの整理。#563 の本文は #563 の計画で直す |

## 計画変更記録
- 2026-12-16 implement: 計画書の記載: [4-2 で 2 時の集計に前の日を渡す] → 採った方法: あわせて `backend/studylogs/tests/test_I492_remove_legacy_study_logs.py:127` の差し替え役 `RecordingService.update_daily_analytics` に `target_date=None` の引数を足す — 理由: 差し替え役が本物と同じ呼び方を受け付けないと既存のテストが落ちる（呼び出しの形を変えたことに伴う自明な追随）。テストの中身・期待値は変えない。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件を変えない）

## レビュー結果
- [20261216_0220 判定: ✅ 完了](../../reviews/closed/I481_plan_review_20261216_0220.md)
- 2026-12-16 implement（/simplify）: 計画書の記載: [4-7 `DetailedFormatter.format` は `timezone.localtime().isoformat()`・`parse_timestamp` は ISO の形と `strptime` の形で分ける] → 採った方法: ログの時刻は `datetime.fromtimestamp(record.created, tz=timezone.get_current_timezone()).isoformat()`（記録が作られた時刻・時間帯つき）。`parse_timestamp` は `datetime.fromisoformat` 1 つで両方の形を読み、時間帯が無ければ `make_aware` — 理由: 整形の時刻でなく出来事の時刻になり、時計を読み直さない。読み方の分かれ道が 1 つ減る（`fromisoformat` は `YYYY-MM-DD HH:MM:SS` も読む）。あわせて監視の `get_error_summary` の今日をくり返しの前に 1 回だけ決め、テストの問題作りは `problems/tests/i466_data.py` の `make_problem` を使う。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件を変えない）
