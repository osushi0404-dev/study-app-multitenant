"""
I481: 連続学習日数（StudyStreak.update_streak）の既定の日付を日本時間の今日にする

TC-09（docs/tests/open/I481_auto_test.md）に対応。
"""
from datetime import date, datetime, timezone as dt_timezone
from unittest import mock
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth import get_user_model

from accounts.models import StudyStreak

User = get_user_model()

MORNING = datetime(2026, 3, 10, 8, 0, tzinfo=ZoneInfo("Asia/Tokyo"))  # UTC では 03-09 23:00


# TC-09
@pytest.mark.django_db
def test_update_streak_default_date_is_local_today():
    user = User.objects.create_user(email="s_i481@example.com", user_id="s_i481", password="pass")
    streak, _ = StudyStreak.objects.get_or_create(user=user)
    StudyStreak.objects.filter(id=streak.id).update(
        last_study_date=date(2026, 3, 9), current_streak=1, longest_streak=1)
    streak.refresh_from_db()

    # 本物の timezone.now() と同じく UTC の時刻を返す
    with mock.patch("django.utils.timezone.now", return_value=MORNING.astimezone(dt_timezone.utc)):
        streak.update_streak()

    streak.refresh_from_db()
    assert streak.current_streak == 2
    assert streak.longest_streak == 2
    assert streak.last_study_date == date(2026, 3, 10)
