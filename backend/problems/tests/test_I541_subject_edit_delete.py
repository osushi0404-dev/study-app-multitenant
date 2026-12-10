"""
I541: 科目の編集・削除（更新の同名 400・削除で消える件数・記録ごとの削除）

docs/tests/open/I541_auto_test.md の TC-B01〜TC-B22 に対応する。
"""
import uuid

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from core.cache_service import cache_service
from problems.models import (
    Field,
    MediaAsset,
    MediaAssetContent,
    Problem,
    ProblemMediaAsset,
    QuizAnswer,
    QuizSession,
    Subject,
    UserSubjectAccess,
)
from studylogs.models import LearningWeakness, SpacedRepetitionCard

User = get_user_model()

DUPLICATE_NAME = "同名の科目が既に存在します"


@pytest.fixture(autouse=True)
def _clear_caches():
    for alias in settings.CACHES:
        caches[alias].clear()
    yield
    for alias in settings.CACHES:
        caches[alias].clear()


@pytest.fixture
def setup(db):
    cat = OrganizationCategory.objects.create(name="テストI541", slug="test-cat-i541")
    org_a = Organization.objects.create(name="組織I541A", slug="org-i541-a", category=cat)
    org_b = Organization.objects.create(name="組織I541B", slug="org-i541-b", category=cat)

    def user(name, org, role):
        return User.objects.create_user(
            email=f"{name}_i541@example.com", user_id=f"{name}_i541", password="pass",
            organization=org, role=role,
        )

    return {
        "org_a": org_a,
        "org_b": org_b,
        "admin_a": user("admin_a", org_a, "admin"),
        "user_a": user("user_a", org_a, "user"),
        "user_a2": user("user_a2", org_a, "user"),
        "admin_b": user("admin_b", org_b, "admin"),
        "s1": Subject.objects.create(name="科目1", slug="subj-1", organization=org_a),
        "s2": Subject.objects.create(name="科目2", slug="subj-2", organization=org_a),
        "t1": Subject.objects.create(name="科目T1", slug="subj-t1", organization=org_b),
    }


def _client(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    return client


def _problem(subject, author, *, deleted=False):
    return Problem.objects.create(
        subject=subject, organization=subject.organization, created_by=author,
        question=f"問題{uuid.uuid4().hex[:6]}", problem_type="single", difficulty=1,
        is_deleted=deleted,
    )


def _answer(user, problem):
    session = QuizSession.objects.create(user=user, subject=problem.subject, is_active=False)
    return QuizAnswer.objects.create(session=session, problem=problem, is_correct=True)


def _fill_s1(setup):
    """TC-B07 の S1: 問題 2 問（うち 1 問は論理削除済み）・解答 3 件（2 人）・学ぶ科目の割り当て 2 人"""
    s1, admin = setup["s1"], setup["admin_a"]
    live = _problem(s1, admin)
    gone = _problem(s1, admin, deleted=True)
    _answer(setup["user_a"], live)
    _answer(setup["user_a"], gone)
    _answer(setup["user_a2"], live)
    UserSubjectAccess.objects.create(user=setup["user_a"], subject=s1)
    UserSubjectAccess.objects.create(user=setup["user_a2"], subject=s1)
    return live, gone


def _summary_url(subject):
    return f"/api/subjects/{subject.id}/deletion-summary/"


def _list_names(client):
    data = client.get("/api/subjects/").data
    rows = data["results"] if isinstance(data, dict) else data
    return {row["id"]: row["name"] for row in rows}


# ---- 更新（TC-B01〜B06・TC-B22） ----

@pytest.mark.django_db
def test_b01_admin_updates_name_and_description(setup):
    s1 = setup["s1"]
    client = _client(setup["admin_a"])
    _list_names(client)  # 一覧のキャッシュを作る

    res = client.patch(f"/api/subjects/{s1.id}/", {"name": "科目1改", "description": "説明"}, format="json")

    assert res.status_code == 200, res.content
    assert res.data["name"] == "科目1改"
    assert res.data["description"] == "説明"
    s1.refresh_from_db()
    assert s1.slug == "subj-1"
    assert _list_names(client)[s1.id] == "科目1改"


@pytest.mark.django_db
def test_b02_duplicate_name_is_400_not_500(setup):
    s1 = setup["s1"]
    res = _client(setup["admin_a"]).patch(f"/api/subjects/{s1.id}/", {"name": "科目2"}, format="json")

    assert res.status_code == 400, res.content
    assert res.json()["error"]["details"]["name"] == [DUPLICATE_NAME]
    s1.refresh_from_db()
    assert s1.name == "科目1"


@pytest.mark.django_db
def test_b03_blank_name_is_400(setup):
    s1 = setup["s1"]
    res = _client(setup["admin_a"]).patch(f"/api/subjects/{s1.id}/", {"name": ""}, format="json")

    assert res.status_code == 400, res.content
    assert "name" in res.json()["error"]["details"]
    s1.refresh_from_db()
    assert s1.name == "科目1"


@pytest.mark.django_db
def test_b04_user_cannot_update(setup):
    s1 = setup["s1"]
    res = _client(setup["user_a"]).patch(f"/api/subjects/{s1.id}/", {"name": "改"}, format="json")

    assert res.status_code == 403
    s1.refresh_from_db()
    assert s1.name == "科目1"


@pytest.mark.django_db
def test_b05_other_org_admin_cannot_update(setup):
    s1 = setup["s1"]
    res = _client(setup["admin_b"]).patch(f"/api/subjects/{s1.id}/", {"name": "改"}, format="json")

    assert res.status_code == 404
    s1.refresh_from_db()
    assert s1.name == "科目1"


@pytest.mark.django_db
def test_b06_anonymous_cannot_update(setup):
    res = _client().patch(f"/api/subjects/{setup['s1'].id}/", {"name": "改"}, format="json")
    assert res.status_code == 401


@pytest.mark.django_db
def test_b22_organization_and_slug_are_not_writable(setup):
    s1 = setup["s1"]
    res = _client(setup["admin_a"]).patch(
        f"/api/subjects/{s1.id}/",
        {"name": "科目1", "organization": setup["org_b"].id, "slug": "evil"},
        format="json",
    )

    assert res.status_code == 200, res.content
    s1.refresh_from_db()
    assert s1.organization_id == setup["org_a"].id
    assert s1.slug == "subj-1"


# ---- 削除で消える件数（TC-B07〜B11） ----

@pytest.mark.django_db
def test_b07_summary_counts_include_soft_deleted_problems(setup):
    _fill_s1(setup)
    res = _client(setup["admin_a"]).get(_summary_url(setup["s1"]))

    assert res.status_code == 200, res.content
    assert res.json() == {"problem_count": 2, "answer_count": 3, "learner_count": 2}


@pytest.mark.django_db
def test_b08_summary_of_empty_subject_is_zero(setup):
    res = _client(setup["admin_a"]).get(_summary_url(setup["s2"]))

    assert res.status_code == 200, res.content
    assert res.json() == {"problem_count": 0, "answer_count": 0, "learner_count": 0}


@pytest.mark.django_db
def test_b09_anonymous_cannot_read_summary(setup):
    assert _client().get(_summary_url(setup["s1"])).status_code == 401


@pytest.mark.django_db
def test_b10_other_org_admin_cannot_read_summary(setup):
    assert _client(setup["admin_b"]).get(_summary_url(setup["s1"])).status_code == 404


@pytest.mark.django_db
def test_b11_user_cannot_read_summary(setup):
    assert _client(setup["user_a"]).get(_summary_url(setup["s1"])).status_code == 403


# ---- 削除（TC-B12〜B18・TC-B20・TC-B21） ----

@pytest.mark.django_db
def test_b12_b13_delete_removes_subject_records_and_keeps_others(setup):
    s1, s2, t1 = setup["s1"], setup["s2"], setup["t1"]
    live, _gone = _fill_s1(setup)
    SpacedRepetitionCard.objects.create(user=setup["user_a"], problem=live, next_review_date=timezone.now())
    LearningWeakness.objects.create(user=setup["user_a"], subject=s1, concept_name="c")
    Field.objects.create(subject=s1, name="分野1")
    other = _problem(s2, setup["admin_a"])
    _answer(setup["user_a"], other)
    foreign = _problem(t1, setup["admin_b"])
    client = _client(setup["admin_a"])
    _list_names(client)  # 一覧のキャッシュを作る

    res = client.delete(f"/api/subjects/{s1.id}/")

    assert res.status_code == 204, res.content
    assert not Subject.objects.filter(id=s1.id).exists()
    assert Problem.objects.filter(subject_id=s1.id).count() == 0
    assert QuizAnswer.objects.filter(problem__subject_id=s1.id).count() == 0
    assert QuizSession.objects.filter(subject_id=s1.id).count() == 0
    assert SpacedRepetitionCard.objects.filter(problem__subject_id=s1.id).count() == 0
    assert UserSubjectAccess.objects.filter(subject_id=s1.id).count() == 0
    assert LearningWeakness.objects.filter(subject_id=s1.id).count() == 0
    assert Field.objects.filter(subject_id=s1.id).count() == 0
    # 残るもの（TC-B13）
    assert Problem.objects.filter(subject=s2).count() == 1
    assert QuizAnswer.objects.filter(problem=other).count() == 1
    assert Problem.objects.filter(id=foreign.id).count() == 1
    listed = _list_names(client)
    assert s1.id not in listed
    assert s2.id in listed


@pytest.mark.django_db
def test_b14_delete_subject_with_images(setup):
    s1 = setup["s1"]
    problem = _problem(s1, setup["admin_a"])
    asset = MediaAsset.objects.create(
        organization=setup["org_a"], subject=s1, storage_key=f"org/i541/{uuid.uuid4().hex}.png")
    MediaAssetContent.objects.create(asset=asset, data=b"\x89PNG-I541")
    ProblemMediaAsset.objects.create(
        problem=problem, asset=asset, usage_kind="problem", position=1, organization=setup["org_a"])

    res = _client(setup["admin_a"]).delete(f"/api/subjects/{s1.id}/")

    assert res.status_code == 204, res.content
    assert MediaAsset.objects.filter(subject_id=s1.id).count() == 0
    assert MediaAssetContent.objects.filter(asset_id=asset.id).count() == 0
    assert ProblemMediaAsset.objects.filter(problem__subject_id=s1.id).count() == 0


@pytest.mark.django_db
def test_b15_second_delete_is_404(setup):
    client = _client(setup["admin_a"])
    sid = setup["s1"].id
    assert client.delete(f"/api/subjects/{sid}/").status_code == 204
    assert client.delete(f"/api/subjects/{sid}/").status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("who, expected", [("admin_b", 404), ("user_a", 403), (None, 401)])
def test_b16_b17_b18_others_cannot_delete(setup, who, expected):
    _fill_s1(setup)
    s1 = setup["s1"]
    client = _client(setup[who] if who else None)

    assert client.delete(f"/api/subjects/{s1.id}/").status_code == expected

    assert Subject.objects.filter(id=s1.id).exists()
    assert Problem.objects.filter(subject=s1).count() == 2
    assert QuizAnswer.objects.filter(problem__subject=s1).count() == 3


@pytest.mark.django_db
def test_b20_problem_cache_is_cleared_only_on_commit(setup, django_capture_on_commit_callbacks):
    s1, s2 = setup["s1"], setup["s2"]
    client = _client(setup["admin_a"])

    cache_service.set_problems_cache(["cached"], subject_id=s1.id)
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        assert client.delete(f"/api/subjects/{s1.id}/").status_code == 204
    assert cache_service.get_problems_cache(subject_id=s1.id) == ["cached"]
    assert len(callbacks) >= 1

    cache_service.set_problems_cache(["cached"], subject_id=s2.id)
    with django_capture_on_commit_callbacks(execute=True):
        assert client.delete(f"/api/subjects/{s2.id}/").status_code == 204
    assert cache_service.get_problems_cache(subject_id=s2.id) is None


@pytest.mark.django_db
def test_b21_shared_subject_is_out_of_reach(setup):
    shared = Subject.objects.create(name="共有I541", slug="shared-i541", organization=None)
    _problem(shared, setup["admin_a"])
    client = _client(setup["admin_a"])

    assert client.patch(f"/api/subjects/{shared.id}/", {"name": "改"}, format="json").status_code == 404
    assert client.get(_summary_url(shared)).status_code == 404
    assert client.delete(f"/api/subjects/{shared.id}/").status_code == 404

    shared.refresh_from_db()
    assert shared.name == "共有I541"
    assert Problem.objects.filter(subject=shared).count() == 1


@pytest.mark.django_db
def test_b23_update_clears_problem_cache_on_commit(setup, django_capture_on_commit_callbacks):
    """問題一覧の応答は科目名（subject_name）を含むので、科目の更新の確定の後に消す（fix-loop F1）"""
    s1 = setup["s1"]
    client = _client(setup["admin_a"])

    cache_service.set_problems_cache(["cached"], subject_id=s1.id)
    with django_capture_on_commit_callbacks(execute=True):
        res = client.patch(f"/api/subjects/{s1.id}/", {"name": "科目1改"}, format="json")
    assert res.status_code == 200, res.content
    assert cache_service.get_problems_cache(subject_id=s1.id) is None
