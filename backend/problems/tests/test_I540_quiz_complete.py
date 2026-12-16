"""
I540: いつものクイズ・苦手を優先で、回の問題を全部答えたら、既出の問題を出し直さず「答え終えた」を返す。

- 全問に答えた回の次の問題は 200 で quiz_complete と回の数（既出の問題を返さない）
- 問題の無い科目は今までどおり 404
- 途中の問題は今までどおり未回答の問題（is_review_mode の鍵は無い）
- 他の組織は 404・認証なしは 401・終えた回は 400

TC-01〜TC-07（docs/tests/open/I540_auto_test.md）に対応。
"""
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from problems.models import Problem, Subject
from problems.tests.i466_data import make_problem

User = get_user_model()

QUIZ_URL = "/api/quiz/"


@pytest.fixture
def world(db):
    cat = OrganizationCategory.objects.create(name="テストI540", slug="test-cat-i540")
    org_a = Organization.objects.create(
        name="組織I540A", slug="org-i540-a", type="school", category=cat, is_active=True)
    org_b = Organization.objects.create(
        name="組織I540B", slug="org-i540-b", type="school", category=cat, is_active=True)
    user_a = User.objects.create_user(
        email="a_i540@example.com", user_id="a_i540", password="pass",
        organization=org_a, role="user",
    )
    user_b = User.objects.create_user(
        email="b_i540@example.com", user_id="b_i540", password="pass",
        organization=org_b, role="user",
    )
    subject_a = Subject.objects.create(name="科目I540A", slug="subj-i540-a", organization=org_a)
    empty_a = Subject.objects.create(name="空科目I540A", slug="subj-i540-empty", organization=org_a)
    make_problem(subject_a, user_a, "P1")
    make_problem(subject_a, user_a, "P2")
    return {"user_a": user_a, "user_b": user_b, "subject_a": subject_a, "empty_a": empty_a}


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _start(client, subject, mode=None):
    payload = {"subject": subject.id}
    if mode:
        payload["mode"] = mode
    response = client.post(QUIZ_URL, payload, format="json")
    assert response.status_code == 201
    return response.data["id"]


def _answer_next(client, session_id, correct):
    """次の問題を取り、正解か不正解の選択肢で答える"""
    shown = client.get(f"{QUIZ_URL}{session_id}/next_problem/")
    assert shown.status_code == 200
    problem = Problem.objects.get(id=shown.data["id"])
    choice = problem.choices.get(is_correct=correct)
    response = client.post(
        f"{QUIZ_URL}{session_id}/submit_answer/",
        {"problem_id": problem.id, "selected_choice_ids": [choice.id]},
        format="json",
    )
    assert response.status_code == 200
    return problem


def _answer_all(client, session_id):
    """2 問に答える（1 問目だけ正解）"""
    _answer_next(client, session_id, correct=True)
    _answer_next(client, session_id, correct=False)


COMPLETE_BODY = {
    "quiz_complete": True, "total_problems": 2, "completed_problems": 2, "correct_answers": 1,
}


@pytest.mark.parametrize("mode", [None, "weak"])
def test_all_answered_returns_quiz_complete(world, mode):
    """TC-01（いつものクイズ）・TC-02（苦手を優先）"""
    client = _client(world["user_a"])
    session_id = _start(client, world["subject_a"], mode)
    _answer_all(client, session_id)

    response = client.get(f"{QUIZ_URL}{session_id}/next_problem/")

    assert response.status_code == 200
    assert response.data == COMPLETE_BODY


def test_subject_without_problems_is_still_404(world):
    """TC-03"""
    client = _client(world["user_a"])
    session_id = _start(client, world["empty_a"])

    response = client.get(f"{QUIZ_URL}{session_id}/next_problem/")

    assert response.status_code == 404
    assert response.data == {"error": "No problems available in this subject"}


def test_mid_session_serves_unanswered_problem(world):
    """TC-04"""
    client = _client(world["user_a"])
    session_id = _start(client, world["subject_a"])
    answered = _answer_next(client, session_id, correct=True)

    response = client.get(f"{QUIZ_URL}{session_id}/next_problem/")

    assert response.status_code == 200
    assert response.data["id"] != answered.id
    assert response.data["total_problems_in_subject"] == 2
    assert "is_review_mode" not in response.data
    assert "quiz_complete" not in response.data


def test_other_org_cannot_read_completed_session(world):
    """TC-05"""
    client = _client(world["user_a"])
    session_id = _start(client, world["subject_a"])
    _answer_all(client, session_id)

    response = _client(world["user_b"]).get(f"{QUIZ_URL}{session_id}/next_problem/")

    assert response.status_code == 404


def test_unauthenticated_is_401(world):
    """TC-06"""
    client = _client(world["user_a"])
    session_id = _start(client, world["subject_a"])
    _answer_all(client, session_id)

    response = APIClient().get(f"{QUIZ_URL}{session_id}/next_problem/")

    assert response.status_code == 401


def test_ended_session_is_recorded_and_serves_nothing(world):
    """TC-07"""
    client = _client(world["user_a"])
    session_id = _start(client, world["subject_a"])
    _answer_all(client, session_id)

    ended = client.post(f"{QUIZ_URL}{session_id}/end/")
    detail = client.get(f"{QUIZ_URL}{session_id}/")
    again = client.get(f"{QUIZ_URL}{session_id}/next_problem/")

    assert ended.status_code == 200
    assert ended.data["is_active"] is False
    assert detail.status_code == 200
    assert detail.data["is_active"] is False
    assert detail.data["ended_at"] is not None
    assert again.status_code == 400
    assert again.data == {"error": "Session is not active"}
