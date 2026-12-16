"""
I753: 科目の名前の変更・削除の後に、学ぶ人の取り置き（復習のカード・統計）を残さない／
全科目の回の数はそのまま／画像の参照で消せないときは 409 で何も消えない

docs/tests/open/I753_auto_test.md の TC-B03〜TC-B08 に対応する。
"""
import uuid
from datetime import timedelta

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from core.cache_service import cache_service
from problems.models import (
    Choice,
    MediaAsset,
    MediaAssetContent,
    Problem,
    ProblemMediaAsset,
    QuizAnswer,
    QuizSession,
    Subject,
)
from studylogs.models import SpacedRepetitionCard

User = get_user_model()

DUE_CARDS_URL = "/api/study/spaced-repetition/due_cards/"
STATS_URL = "/api/study/spaced-repetition/user_statistics/"
IN_USE_MESSAGE = "ほかの科目の問題がこの科目の画像を使っているため、削除できません"


@pytest.fixture(autouse=True)
def _clear_caches():
    for alias in settings.CACHES:
        caches[alias].clear()
    yield
    for alias in settings.CACHES:
        caches[alias].clear()


def _problem(subject, author):
    problem = Problem.objects.create(
        subject=subject, organization=subject.organization, created_by=author,
        question=f"問題{uuid.uuid4().hex[:6]}", problem_type="single", difficulty=1,
    )
    Choice.objects.create(problem=problem, text="正", is_correct=True)
    Choice.objects.create(problem=problem, text="誤", is_correct=False)
    return problem


def _card(user, problem):
    return SpacedRepetitionCard.objects.create(
        user=user, problem=problem, is_active=True,
        next_review_date=timezone.now() - timedelta(days=1),
    )


@pytest.fixture
def world(db):
    cat = OrganizationCategory.objects.create(name="テストI753", slug="test-cat-i753")
    org_a = Organization.objects.create(name="組織I753A", slug="org-i753-a", category=cat)
    org_b = Organization.objects.create(name="組織I753B", slug="org-i753-b", category=cat)

    def user(name, org, role="user"):
        return User.objects.create_user(
            email=f"{name}_i753@example.com", user_id=f"{name}_i753", password="pass",
            organization=org, role=role,
        )

    admin_a = user("admin_a", org_a, "admin")
    admin_b = user("admin_b", org_b, "admin")
    s1 = Subject.objects.create(name="科目1", slug="i753-subj-1", organization=org_a)
    s2 = Subject.objects.create(name="科目2", slug="i753-subj-2", organization=org_a)
    t1 = Subject.objects.create(name="科目T1", slug="i753-subj-t1", organization=org_b)
    s1_problems = [_problem(s1, admin_a), _problem(s1, admin_a)]
    s2_problem = _problem(s2, admin_a)
    t1_problem = _problem(t1, admin_b)

    learner_a = user("learner_a", org_a)
    other_a = user("other_a", org_a)
    learner_b = user("learner_b", org_b)
    for problem in [*s1_problems, s2_problem]:
        _card(learner_a, problem)
    _card(other_a, s2_problem)
    _card(learner_b, t1_problem)

    return {
        "admin_a": admin_a, "s1": s1, "s2": s2, "s1_problems": s1_problems, "s2_problem": s2_problem,
        "learner_a": learner_a, "other_a": other_a, "learner_b": learner_b, "org_a": org_a,
    }


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _due_cache(user):
    """get_due_cards が作る取り置き（既定の limit=20）"""
    return cache_service.get_spaced_repetition_cache(user.id, f"due_cards_20_org{user.organization_id}")


@pytest.mark.django_db
def test_b03_rename_refreshes_learner_due_cards(world, django_capture_on_commit_callbacks):
    learner = _client(world["learner_a"])
    learner.get(DUE_CARDS_URL)  # 取り置きを作る

    with django_capture_on_commit_callbacks(execute=True):
        res = _client(world["admin_a"]).patch(
            f"/api/subjects/{world['s1'].id}/", {"name": "科目1改"}, format="json")
    assert res.status_code == 200, res.content

    names = {card["problem"]["subject_name"] for card in learner.get(DUE_CARDS_URL).data["cards"]}
    assert "科目1" not in names
    assert "科目1改" in names


@pytest.mark.django_db
def test_b04_delete_refreshes_learner_due_cards_and_statistics(world, django_capture_on_commit_callbacks):
    learner = _client(world["learner_a"])
    assert learner.get(DUE_CARDS_URL).data["count"] == 3
    assert learner.get(STATS_URL).data["total_cards"] == 3

    with django_capture_on_commit_callbacks(execute=True):
        res = _client(world["admin_a"]).delete(f"/api/subjects/{world['s1'].id}/")
    assert res.status_code == 204, res.content

    assert learner.get(DUE_CARDS_URL).data["count"] == 1
    assert learner.get(STATS_URL).data["total_cards"] == 1


@pytest.mark.django_db
def test_b05_rename_keeps_other_learners_and_other_org_caches(world, django_capture_on_commit_callbacks):
    _client(world["other_a"]).get(DUE_CARDS_URL)
    _client(world["learner_b"]).get(DUE_CARDS_URL)
    assert _due_cache(world["other_a"]) is not None
    assert _due_cache(world["learner_b"]) is not None

    with django_capture_on_commit_callbacks(execute=True):
        res = _client(world["admin_a"]).patch(
            f"/api/subjects/{world['s1'].id}/", {"name": "科目1改"}, format="json")
    assert res.status_code == 200, res.content

    assert _due_cache(world["other_a"]) is not None
    assert _due_cache(world["learner_b"]) is not None


@pytest.mark.django_db
def test_b06_all_subject_session_counts_are_kept(world, django_capture_on_commit_callbacks):
    learner = world["learner_a"]
    session = QuizSession.objects.create(user=learner, subject=None, total_problems=3, is_active=True)
    client = _client(learner)
    s1_problem, s2_problem = world["s1_problems"][0], world["s2_problem"]
    right = s1_problem.choices.get(is_correct=True)
    wrong = s2_problem.choices.get(is_correct=False)
    for problem, choice in ((s1_problem, right), (s2_problem, wrong)):
        res = client.post(
            f"/api/quiz/{session.id}/submit_answer/",
            {"problem_id": str(problem.id), "selected_choice_ids": [str(choice.id)], "time_taken": 3},
            format="json")
        assert res.status_code == 200, res.content

    with django_capture_on_commit_callbacks(execute=True):
        res = _client(world["admin_a"]).delete(f"/api/subjects/{world['s1'].id}/")
    assert res.status_code == 204, res.content

    session.refresh_from_db()
    assert (session.total_problems, session.completed_problems, session.correct_answers) == (3, 2, 1)
    assert list(QuizAnswer.objects.filter(session=session).values_list("problem_id", flat=True)) == [s2_problem.id]


@pytest.mark.django_db
def test_b07_restricted_image_is_409_and_nothing_deleted(world):
    s1, s2_problem, org_a = world["s1"], world["s2_problem"], world["org_a"]
    asset = MediaAsset.objects.create(
        organization=org_a, subject=s1, storage_key=f"org/i753/{uuid.uuid4().hex}.png")
    MediaAssetContent.objects.create(asset=asset, data=b"\x89PNG-I753")
    ProblemMediaAsset.objects.create(
        problem=s2_problem, asset=asset, usage_kind="problem", position=1, organization=org_a)
    QuizAnswer.objects.create(
        session=QuizSession.objects.create(user=world["learner_a"], subject=s1, is_active=False),
        problem=world["s1_problems"][0], is_correct=True)

    res = _client(world["admin_a"]).delete(f"/api/subjects/{s1.id}/")

    assert res.status_code == 409, res.content
    error = res.json()["error"]
    assert error["main_message"] == "操作を完了できません"
    assert error["sub_message"] == IN_USE_MESSAGE
    assert Subject.objects.filter(id=s1.id).exists()
    assert Problem.objects.filter(subject=s1).count() == 2
    assert QuizAnswer.objects.filter(problem__subject=s1).count() == 1
    assert MediaAsset.objects.filter(subject=s1).count() == 1
    assert Problem.objects.filter(id=s2_problem.id).exists()


@pytest.mark.django_db
def test_b08_due_cards_and_statistics_are_not_shared_between_users(world):
    """取り置きのキーに利用者が入り、ほかの人（同じ組織・ほかの組織）の値を返さない（I753 で見つけた漏れ）"""
    other = _client(world["other_a"])
    assert other.get(DUE_CARDS_URL).data["count"] == 1  # other_a は S2 の 1 枚だけ
    assert _client(world["learner_b"]).get(STATS_URL).data["total_cards"] == 1

    learner = _client(world["learner_a"])
    assert learner.get(DUE_CARDS_URL).data["count"] == 3  # learner_a は 3 枚（other_a の取り置きを返さない）
    assert learner.get(STATS_URL).data["total_cards"] == 3  # ほかの組織の learner_b の取り置きを返さない
