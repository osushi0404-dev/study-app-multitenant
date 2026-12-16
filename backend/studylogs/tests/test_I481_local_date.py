"""
I481: 学習の分析・連続日数・復習の予定の「今日」を日本時間の日付で決める

日本時間の 0〜9 時（UTC ではまだ前の日）に、UTC や OS の日付で「今日」を決めると 1 日ずれる。
時刻は日本時間 2026-03-10 08:00（UTC 03-09 23:00）に固定する（実行する日と重ならない日にして、
直す前の date.today() がたまたま同じ日になって通るのを防ぐ）。

TC-01〜TC-08（docs/tests/open/I481_auto_test.md）に対応。
"""
from datetime import date, datetime, timezone as dt_timezone
from unittest import mock
from zoneinfo import ZoneInfo

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import caches
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from problems.models import Subject
from problems.tests.i466_data import make_problem
from studylogs.models import LearningAnalytics, SpacedRepetitionCard, SpacedRepetitionReview
from studylogs.services import SpacedRepetitionService
from studylogs.spaced_repetition import SpacedRepetitionCalculator
from studylogs.tasks import update_daily_analytics_task

User = get_user_model()

JST = ZoneInfo("Asia/Tokyo")
SR = "/api/study/spaced-repetition/"


def at(day, hour, minute=0):
    return datetime(2026, 3, day, hour, minute, tzinfo=JST)


MORNING = at(10, 8)  # UTC では 03-09 23:00


def frozen(now):
    """timezone.localdate()・timezone.now() が使う時刻を決める"""
    # 本物の timezone.now() と同じく UTC の時刻を返す（日本時間の時刻を返すと .date() でも日本時間の日付になり、
    # 直す前の書き方の誤りが見えない）
    return mock.patch("django.utils.timezone.now", return_value=now.astimezone(dt_timezone.utc))


@pytest.fixture(autouse=True)
def _clear_caches():
    for alias in settings.CACHES:
        caches[alias].clear()
    yield
    for alias in settings.CACHES:
        caches[alias].clear()


@pytest.fixture
def learner(db):
    cat = OrganizationCategory.objects.create(name="テストI481", slug="test-cat-i481")
    org = Organization.objects.create(
        name="組織I481", slug="org-i481", type="school", category=cat, is_active=True)
    user = User.objects.create_user(
        email="a_i481@example.com", user_id="a_i481", password="pass", organization=org, role="user")
    subject = Subject.objects.create(name="科目I481", slug="subj-i481", organization=org)
    problem = make_problem(subject, user, "問題I481")
    card = SpacedRepetitionCard.objects.create(user=user, problem=problem, next_review_date=at(11, 0))
    return {"user": user, "problem": problem, "card": card}


def review_at(learner, when):
    review = SpacedRepetitionReview.objects.create(
        card=learner["card"], user=learner["user"], problem=learner["problem"], quality_score=4,
        response_time_seconds=10, is_correct=True, previous_ease_factor=2.5, previous_interval=1,
        previous_repetition_count=0, new_ease_factor=2.5, new_interval=1, new_repetition_count=1,
        next_review_date=at(11, 0),
    )
    # reviewed_at は auto_now_add なので、作った後に時刻を書き換える
    SpacedRepetitionReview.objects.filter(id=review.id).update(reviewed_at=when)
    return review


def client_for(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


# TC-01
def test_daily_analytics_counts_morning_review_on_local_day(learner):
    review_at(learner, at(10, 7, 30))

    analytics = SpacedRepetitionService(learner["user"]).update_daily_analytics(now=MORNING)

    assert analytics.date == date(2026, 3, 10)
    assert analytics.reviewed_cards == 1
    assert list(LearningAnalytics.objects.filter(user=learner["user"]).values_list("date", flat=True)) == [
        date(2026, 3, 10)]


# TC-02（submit_review の API の道と同じく、引数なしで呼ぶ）
def test_daily_analytics_default_date_is_local_today(learner):
    review_at(learner, at(10, 7, 30))

    with frozen(MORNING):
        analytics = SpacedRepetitionService(learner["user"]).update_daily_analytics()

    assert analytics.date == date(2026, 3, 10)
    assert analytics.reviewed_cards == 1


# TC-03
def test_current_streak_uses_local_today(learner):
    review_at(learner, at(9, 20))
    today_review = review_at(learner, at(10, 7, 30))
    service = SpacedRepetitionService(learner["user"])

    assert service._get_current_streak(now=MORNING) == 2

    today_review.delete()
    assert service._get_current_streak(now=MORNING) == 0


# TC-04
def test_learning_insights_period_ends_on_local_today(learner):
    for day in (3, 4, 10):
        LearningAnalytics.objects.create(
            user=learner["user"], date=date(2026, 3, day), reviewed_cards=1, retention_rate=0.9)

    insights = SpacedRepetitionService(learner["user"]).get_learning_insights(days=7, now=MORNING)

    assert sorted(row["date"] for row in insights["analytics_data"]) == [date(2026, 3, 4), date(2026, 3, 10)]


# TC-05
def test_nightly_task_closes_previous_local_day(learner):
    review_at(learner, at(9, 20))

    with frozen(at(10, 2)):  # 日本時間 03-10 02:00（UTC 03-09 17:00）
        result = update_daily_analytics_task()

    assert result["updated_count"] == 1
    assert list(LearningAnalytics.objects.filter(user=learner["user"]).values_list("date", flat=True)) == [
        date(2026, 3, 9)]


# TC-06
def test_update_analytics_api_accepts_iso_date(learner):
    response = client_for(learner["user"]).post(f"{SR}update_analytics/", {"date": "2026-03-10"}, format="json")

    assert response.status_code == 200
    assert LearningAnalytics.objects.filter(user=learner["user"], date=date(2026, 3, 10)).exists()


# TC-07
@pytest.mark.parametrize("value", ["2026-02-30", "2026/03/10"])
def test_update_analytics_api_rejects_bad_date(learner, value):
    response = client_for(learner["user"]).post(f"{SR}update_analytics/", {"date": value}, format="json")

    assert response.status_code == 400
    assert response.json() == {"error": "日付の形式が正しくありません (YYYY-MM-DD)"}


def test_analytics_api_period_ends_on_local_today(learner):
    with frozen(MORNING):
        response = client_for(learner["user"]).get(f"{SR}analytics/", {"days": 7})

    assert response.status_code == 200
    assert response.json()["period"]["end_date"] == "2026-03-10"
    assert response.json()["period"]["start_date"] == "2026-03-04"


# TC-08
def test_spaced_repetition_defaults_are_aware_and_local():
    with frozen(MORNING):
        next_review, _, _ = SpacedRepetitionCalculator.calculate_next_review(1, 2.5, 0, 4)
        params = SpacedRepetitionCalculator.get_due_problems_query_params(1)

    assert next_review.tzinfo is not None
    assert params["next_review_date__lte"] == date(2026, 3, 10)
