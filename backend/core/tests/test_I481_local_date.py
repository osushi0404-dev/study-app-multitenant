"""
I481: 監視の日ごとの鍵・ログの時刻を日本時間にそろえ、`.now(...).date()` の書き方を止める

- 監視（core/monitoring.py）の日ごとの数のキャッシュの鍵が日本時間の日付になる（TC-10）
- ログの時刻が時間帯つきで、ログを読む管理コマンドが今までの時間帯の無い行とも比べられる（TC-11）
- `.now(...).date()`（`timezone.now().date()` など。UTC などの日付になる）を構文木で探して止める（TC-12）。
  ruff の DTZ はこの書き方を止めない。`now = timezone.now()` と行を分けて `now.date()` と書く形は追わない
  （値の流れまでは見ない。規約 §9 とレビューで見る）

TC-10〜TC-12（docs/tests/open/I481_auto_test.md）に対応。
"""
import ast
import json
import logging
from datetime import datetime, timezone as dt_timezone
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

import pytest

from core.enhanced_logging import DetailedFormatter
from core.management.commands.analyze_logs import Command as AnalyzeLogsCommand
from core.monitoring import ErrorTracker, RequestMonitor, UserActivityMonitor

MORNING = datetime(2026, 3, 10, 8, 0, tzinfo=ZoneInfo("Asia/Tokyo"))  # UTC では 03-09 23:00
BACKEND_DIR = Path(__file__).resolve().parents[2]


def frozen(now):
    # 本物の timezone.now() と同じく UTC の時刻を返す（日本時間の時刻を返すと .date() でも日本時間の日付になり、
    # 直す前の書き方の誤りが見えない）
    return mock.patch("django.utils.timezone.now", return_value=now.astimezone(dt_timezone.utc))


# TC-10
def test_monitoring_daily_keys_use_local_date():
    fake_cache = mock.MagicMock()
    fake_cache.get.return_value = 0

    with frozen(MORNING), mock.patch("core.monitoring.cache", fake_cache):
        ErrorTracker._update_error_stats({"error_type": "ValueError"})
        RequestMonitor._update_slow_request_stats({})
        UserActivityMonitor._update_activity_stats("1", "login")
        summary = ErrorTracker.get_error_summary(days=2)

    keys = {c.args[0] for c in fake_cache.set.call_args_list}
    assert {
        "error_count_2026-03-10",
        "error_type_ValueError_2026-03-10",
        "slow_requests_2026-03-10",
        "user_activity_1_2026-03-10",
    } <= keys
    assert list(summary["daily_counts"]) == ["2026-03-10", "2026-03-09"]


# TC-11
def test_log_timestamp_is_local_and_aware():
    record = logging.LogRecord("i481", logging.INFO, __file__, 1, "message", None, None)
    record.created = MORNING.timestamp()  # ログの時刻は記録が作られた時刻

    payload = json.loads(DetailedFormatter().format(record))

    assert payload["timestamp"] == "2026-03-10T08:00:00+09:00"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-03-10T08:00:00", MORNING),  # 今までのログの行（時間帯なし）
        ("2026-03-10T08:00:00+09:00", MORNING),
        ("2026-03-10 08:00:00", MORNING),
        ("bad", datetime.min.replace(tzinfo=dt_timezone.utc)),
    ],
)
def test_analyze_logs_timestamps_are_comparable(value, expected):
    command = AnalyzeLogsCommand()
    parsed = command.parse_timestamp(value)

    with frozen(MORNING):
        cutoff = command.parse_time_range("1h")

    assert parsed == expected
    assert isinstance(parsed >= cutoff, bool)  # naive と aware の比べの TypeError が出ない


def find_now_date_calls(source: str) -> list[int]:
    """`<…now(...)>.date()` の呼び出しの行を返す（受け手が `now` という名前の呼び出しのもの）"""
    lines = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "date"):
            continue
        receiver = node.func.value
        if not isinstance(receiver, ast.Call):
            continue
        callee = receiver.func
        name = callee.attr if isinstance(callee, ast.Attribute) else getattr(callee, "id", None)
        if name == "now":
            lines.append(node.lineno)
    return lines


# TC-12（当たるべき書き方・当たらない書き方を毎回渡して、探し方そのものの失敗の注入にする）
@pytest.mark.parametrize(
    "source",
    [
        "timezone.now().date()",
        "datetime.now(tz=UTC).date()",
        "now().date()",
        "x = timezone.now().date().isoformat()",
    ],
)
def test_finder_catches_now_date(source):
    assert len(find_now_date_calls(source)) == 1


@pytest.mark.parametrize(
    "source",
    [
        "timezone.localdate()",
        "timezone.localtime().date()",
        "timezone.localdate(timezone.now())",
        's = "timezone.now().date()"',
    ],
)
def test_finder_ignores_local_dates(source):
    assert find_now_date_calls(source) == []


def test_backend_has_no_now_date_calls():
    found = []
    for path in sorted(BACKEND_DIR.rglob("*.py")):
        if "migrations" in path.parts:
            continue
        for line in find_now_date_calls(path.read_text(encoding="utf-8")):
            found.append(f"{path.relative_to(BACKEND_DIR)}:{line}")

    assert found == [], "「今日」は timezone.localdate() で決める（規約 §9）: " + ", ".join(found)
