# I481 自動テスト: アプリの「今日」を日本時間の日付にそろえ、書き方の誤りを機械で止める

実行コマンド（例）: `docker compose exec -T backend python -m pytest studylogs/tests/test_I481_local_date.py accounts/tests/test_I481_streak_local_date.py core/tests/test_I481_local_date.py --tb=short`（正は CI の Backend Tests）

結果:
- backend（Red・2026-12-16・直す前）: 15 件落ち・11 件通る。通ったのは TC-06・TC-07 の 400 の 2 つ（今の働きを保つ確かめ）と TC-12 の探し方のテスト 8 つ。TC-12 の `backend/` 全体のテストは `accounts/models.py:452`・`core/monitoring.py:188・216・262・394`・`studylogs/spaced_repetition.py:105`・`studylogs/views.py:168` で落ちた
  - 最初は差し替えの時刻を日本時間のまま返したため、TC-07 の GET・TC-09・TC-10 が直す前でも通った（日本時間の時刻の `.date()` は日本時間の日付になる）。本物の `timezone.now()` と同じく UTC の時刻を返すように直して、落ちることを確かめ直した
- backend（Green・2026-12-16）: 新しい 3 ファイルの 26 件が合格。関係する既存のテスト（`studylogs/tests`・`core/tests/test_I437_no_pii_in_logs.py`・`core/tests/test_I466_celery_schedule.py`・`dashboard`・`accounts/tests/test_I759_withdraw.py`）も合格（`test_I492` の差し替え役の引数を直した後・計画変更記録）
- TC-13: 手元で ruff 0.15.12（CI と同じ版）を `backend/` に流して `All checks passed!`。CI の結果は review-gate で見る
- TC-14（2026-12-16）: `DTZ` を足す前の設定では `datetime.date.today()` の入力が exit 0。足した後は `datetime.date.today()` が exit 1（`DTZ011`）・`datetime.datetime.now()` が exit 1（`DTZ005`）
- frontend: 変更なし

## 共通の前提
- 固定の時刻: 日本時間 2026-03-10 08:00（UTC 2026-03-09 23:00）。以下 `MORNING`。実行する日（CI の日付）と重ならない日を選ぶ（直す前の `date.today()` がたまたま同じ日になって通るのを防ぐ）
- 時刻の渡し方: サービスは `now=MORNING` を渡す。静的な関数・モデルの既定は `mock.patch("django.utils.timezone.now", return_value=MORNING)`
- TC-01〜TC-12 は直す前のコードで落ちる（再発防止）。ただし TC-06 と TC-07 の 400 の 2 つは今の働きを保つ確かめで、直す前も通る。ステップ 1 で落ちることを確かめて記録する

## テストケース

### `backend/studylogs/tests/test_I481_local_date.py`
| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | 学習者 1 人・カード 1 枚・`reviewed_at` が日本時間 03-10 07:30 の復習 1 件。`SpacedRepetitionService(user).update_daily_analytics(now=MORNING)` | 戻り値の `date == date(2026, 3, 10)`・`reviewed_cards == 1`。`LearningAnalytics` の行は 03-10 の 1 行だけ |
| TC-02 | TC-01 と同じデータで、`django.utils.timezone.now` を `MORNING` に差し替え、`submit_review` の API の道と同じく引数なしで `update_daily_analytics()` を呼ぶ | `date == date(2026, 3, 10)`・`reviewed_cards == 1`（直す前は `date.today()` が実行日の日付になり落ちる） |
| TC-03 | 復習が日本時間 03-09 20:00 と 03-10 07:30 に 1 件ずつ。`_get_current_streak(now=MORNING)` | `2`。03-10 の復習を消すと `0`（今日やっていない） |
| TC-04 | `LearningAnalytics` の行を 03-03・03-04・03-10 に作る（`reviewed_cards=1`）。`get_learning_insights(days=7, now=MORNING)` | 読む期間が 03-04〜03-10（戻り値の `analytics_data` の日付が 03-04 と 03-10 の 2 つで、03-03 は入らない） |
| TC-05 | `django.utils.timezone.now` を日本時間 03-10 02:00（UTC 03-09 17:00）に差し替え、7 日以内に答えた学習者がいる状態で `update_daily_analytics_task()` を流す | `LearningAnalytics` の行の日付が 03-09 の 1 行だけ（03-10 の行は無い）。戻り値の `updated_count == 1` |
| TC-06 | `POST /api/study/spaced-repetition/update_analytics/` に `{"date": "2026-03-10"}` | 200。`LearningAnalytics` に 03-10 の行がある |
| TC-07 | 同じ API に `{"date": "2026-02-30"}`・`{"date": "2026/03/10"}`。`GET /api/study/spaced-repetition/analytics/?days=7` を `timezone.now` を `MORNING` に差し替えて呼ぶ | 前の 2 つは 400 で本文が `{"error": "日付の形式が正しくありません (YYYY-MM-DD)"}`。GET は 200 で `period.end_date == "2026-03-10"`・`period.start_date == "2026-03-04"` |
| TC-08 | `timezone.now` を `MORNING` に差し替え、`SpacedRepetitionCalculator.calculate_next_review(1, 2.5, 0, 4)`（`last_review_date` なし）と `get_due_problems_query_params(1)` | 前者の次の復習の日時に時間帯がある（`tzinfo is not None`）。後者の `next_review_date__lte == date(2026, 3, 10)` |

### `backend/accounts/tests/test_I481_streak_local_date.py`
| TC | 内容 | 期待値 |
|---|---|---|
| TC-09 | `StudyStreak` が `last_study_date=03-09`・`current_streak=1`・`longest_streak=1`。`timezone.now` を `MORNING` に差し替えて `update_streak()` | `current_streak == 2`・`longest_streak == 2`・`last_study_date == date(2026, 3, 10)` |

### `backend/core/tests/test_I481_local_date.py`
| TC | 内容 | 期待値 |
|---|---|---|
| TC-10 | `timezone.now` を `MORNING` に、`core.monitoring.cache` を `mock.MagicMock`（`get` は 0 を返す）に差し替え、`ErrorTracker._update_error_stats({"error_type": "ValueError"})`・`RequestMonitor._update_slow_request_stats({})`・`UserActivityMonitor._update_activity_stats("1", "login")`・`ErrorTracker.get_error_summary(days=2)` | `cache.set` の鍵に `error_count_2026-03-10`・`error_type_ValueError_2026-03-10`・`slow_requests_2026-03-10`・`user_activity_1_2026-03-10` がある。`get_error_summary` の `daily_counts` の鍵が `["2026-03-10", "2026-03-09"]` |
| TC-11 | `DetailedFormatter().format(record)` の JSON の `timestamp`（`record.created` を `MORNING` にする）。`analyze_logs.Command().parse_timestamp` に `"2026-03-10T08:00:00"`（時間帯なし・今までのログ）・`"2026-03-10T08:00:00+09:00"`・`"2026-03-10 08:00:00"`・`"bad"` を渡し、それぞれを `parse_time_range("1h")` の戻り値と `>=` で比べる | `timestamp == "2026-03-10T08:00:00+09:00"`。前の 3 つは `MORNING` と等しく、`"bad"` は `datetime.min.replace(tzinfo=UTC)`。4 つとも比べで `TypeError` が出ない |
| TC-12 | 構文木のチェック（同じファイルの関数 `find_now_date_calls(source)`）: 当たるべき書き方 `timezone.now().date()`・`datetime.now(tz=UTC).date()`・`now().date()`・`x = timezone.now().date().isoformat()` と、当たらない書き方 `timezone.localdate()`・`timezone.localtime().date()`・`timezone.localdate(timezone.now())`・`s = "timezone.now().date()"` を渡す。続けて `backend/` の `.py`（`migrations` を除く）を全部読む | 当たるべき 4 つは 1 件ずつ当たる・当たらない 4 つは 0 件（失敗の注入をテストの中で毎回行う）。`backend/` 全体は 0 件（落ちたときは `ファイル:行` を並べる。直す前は `accounts/models.py:452`・`core/monitoring.py` の 4 件・`studylogs/spaced_repetition.py:105`・`studylogs/views.py:168` で落ちる） |

### ruff（CI の backend-lint と、実装の段階での失敗の注入）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-13 | CI の `backend-lint`（pre-commit の ruff 0.15.12・`backend/pyproject.toml` の `select` に `DTZ`） | 合格（違反 0 件） |
| TC-14 | 失敗の注入（ステップ 3 で 1 回流して記録する）: CI と同じ版の ruff で `ruff check --config backend/pyproject.toml --stdin-filename backend/studylogs/fg_I481.py -` に `import datetime` と `x = datetime.date.today()` の 2 行を標準入力で渡す。同じく `datetime.datetime.now()` の 1 行 | どちらも非 0 で終わり、`DTZ011`・`DTZ005` が出る。`DTZ` を足す前の設定では同じ入力が 0 で終わる（設定で止まっていることの確かめ） |

## 決定論ゲート（自動実走）
<!-- このイシューの決定論の確かめは pytest（TC-12 の構文木のテストは注入をテストの中に持つ）と CI の ruff（TC-13）が毎回行う。review-gate で 1 回流すゲートは無い -->

## 実行記録
- 2026-12-16 test-gate: 決定論ゲートは無し（test-gate に回されたものも無し）。pytest・ruff は CI（PR #782・コミット 6ca29e7b）の Backend Tests・Backend Lint & Security が pass（`gh pr checks 782`・exit 0）。手元では流し直さない
