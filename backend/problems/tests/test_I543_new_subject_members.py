"""
I543: 管理者が作った科目を、作った時点で同じ組織にいる全員（作った管理者を含む）の学ぶ科目に入れる

- 入れる相手は科目の組織のメンバーだけ。ほかの組織・組織の無い利用者には入れない
- 組織の無い管理者が作った（組織の無い）科目は誰にも入れない
- 前に一覧を読んだ利用者にも、古いキャッシュで隠れない（bulk_create はシグナルを送らない）
- 外した科目は戻らない（既存の科目を入れ直さない）・人数でクエリの数が増えない

TC-01〜TC-07（docs/tests/open/I543_auto_test.md）に対応。
"""
import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from core.cache_service import cache_service
from core.subject_service import user_subjects_cache_key
from problems.models import Subject, UserSubjectAccess

User = get_user_model()

SUBJECTS_URL = "/api/subjects/"
USER_SUBJECTS_URL = "/api/user/subjects/"
NEW_NAME = "試し英単語"
# キャッシュを本当に通すため、どの置き場も LocMem にする（Redis が無い環境で素通りしない）
LOCMEM = {
    alias: {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": f"i543-{alias}"}
    for alias in settings.CACHES
}


def _user(user_id, org, role="user"):
    return User.objects.create_user(
        email=f"{user_id}@example.com", user_id=user_id, password="pass", organization=org, role=role)


@pytest.fixture
def world(db):
    category = OrganizationCategory.objects.create(name="I543分類", slug="i543-cat")
    org_a = Organization.objects.create(name="I543組織A", slug="i543-org-a", type="school", category=category)
    org_b = Organization.objects.create(name="I543組織B", slug="i543-org-b", type="school", category=category)
    official = Organization.objects.create(
        name="I543公式", slug="i543-official", type="corporate", category=category, is_official=True)
    return {
        "org_a": org_a, "org_b": org_b, "official": official,
        "admin_a": _user("i543_admin_a", org_a, role="admin"),
        "member_a": _user("i543_member_a", org_a),
        "member_b": _user("i543_member_b", org_b),
        "user_none": _user("i543_user_none", None),
        "official_admin": _user("i543_official_admin", official, role="admin"),
        "solo": _user("i543_solo", official),
    }


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _create(admin, name=NEW_NAME):
    response = _client(admin).post(SUBJECTS_URL, {"name": name, "description": ""}, format="json")
    assert response.status_code == 201, response.content
    return Subject.objects.get(pk=response.json()["id"])


def _names(user):
    response = _client(user).get(USER_SUBJECTS_URL)
    assert response.status_code == 200
    return {row["name"] for row in response.json()}


def _access_count(user):
    return UserSubjectAccess.objects.filter(user=user).count()


# ---- TC-01: 作った管理者と同じ組織の利用者の候補に出る（AC1・AC2） ----
def test_new_subject_added_to_org_members(world, django_capture_on_commit_callbacks):
    w = world
    with django_capture_on_commit_callbacks(execute=True):
        subject = _create(w["admin_a"])

    rows = UserSubjectAccess.objects.filter(subject=subject)
    assert set(rows.values_list("user_id", flat=True)) == {w["admin_a"].pk, w["member_a"].pk}
    assert set(rows.values_list("granted_by_id", flat=True)) == {w["admin_a"].pk}
    assert NEW_NAME in _names(w["admin_a"])
    assert NEW_NAME in _names(w["member_a"])


# ---- TC-02: ほかの組織・組織の無い利用者には入らない（AC5・V1） ----
def test_other_orgs_untouched(world):
    w = world
    before = {name: _access_count(w[name]) for name in ("member_b", "user_none", "solo", "official_admin")}

    subject = _create(w["admin_a"])

    assert UserSubjectAccess.objects.filter(subject=subject).count() == 2
    assert {name: _access_count(w[name]) for name in before} == before
    assert NEW_NAME not in _names(w["member_b"])


# ---- TC-03: 公式の組織で作ると、ひとりで使う人の候補に出る（AC3） ----
def test_official_subject_reaches_individuals(world):
    w = world
    subject = _create(w["official_admin"], name="公式の新しい科目")

    assert "公式の新しい科目" in _names(w["solo"])
    assert set(UserSubjectAccess.objects.filter(subject=subject).values_list("user_id", flat=True)) == {
        w["official_admin"].pk, w["solo"].pk}


# ---- TC-04: 前に一覧を読んだ利用者にも、古いキャッシュで隠れない（AC2・V2） ----
@override_settings(CACHES=LOCMEM)
def test_cache_cleared_for_members(world, django_capture_on_commit_callbacks):
    w = world
    caches["default"].clear()
    # 0 件はキャッシュに入らないので、先に 1 科目を持たせる
    math = Subject.objects.create(name="数学", slug="i543-cache-math", organization=w["org_a"])
    UserSubjectAccess.objects.create(user=w["member_a"], subject=math)
    assert _names(w["member_a"]) == {"数学"}
    # 正の対照: 作る前にキーに値が入っている（キャッシュを本当に通っている）
    assert cache_service.get_subjects_cache(user_subjects_cache_key(w["member_a"].id)) is not None

    with django_capture_on_commit_callbacks(execute=True):
        _create(w["admin_a"])

    assert _names(w["member_a"]) == {"数学", NEW_NAME}


# ---- TC-05: 組織の無い管理者が作った科目は、誰にも入らない（AC5・R1・V1） ----
def test_subject_without_org_added_to_nobody(world):
    w = world
    admin_none = _user("i543_admin_none", None, role="admin")
    before = _access_count(w["user_none"])

    subject = _create(admin_none, name="組織の無い科目")

    assert subject.organization_id is None
    assert UserSubjectAccess.objects.filter(subject=subject).count() == 0
    assert _access_count(w["user_none"]) == before


# ---- TC-06: 外した科目は、別の科目を作っても戻らない（AC6） ----
def test_removed_subject_stays_removed(world):
    w = world
    math = Subject.objects.create(name="数学", slug="i543-math", organization=w["org_a"])
    english = Subject.objects.create(name="英語", slug="i543-english", organization=w["org_a"])
    UserSubjectAccess.objects.create(user=w["member_a"], subject=math)
    UserSubjectAccess.objects.create(user=w["member_a"], subject=english)
    put = _client(w["member_a"]).put(USER_SUBJECTS_URL, {"subject_ids": [english.id]}, format="json")
    assert put.status_code == 200

    _create(w["admin_a"], name="物理")

    assert _names(w["member_a"]) == {"英語", "物理"}


# ---- TC-07: 人数でクエリの数が増えない（R3） ----
def test_query_count_independent_of_members(world):
    w = world

    def count_queries(name):
        with CaptureQueriesContext(connection) as ctx:
            subject = _create(w["admin_a"], name=name)
        return len(ctx.captured_queries), subject

    few, _ = count_queries("少ないとき")
    for i in range(10):
        _user(f"i543_extra_{i}", w["org_a"])
    many, subject = count_queries("多いとき")

    assert few == many
    assert UserSubjectAccess.objects.filter(subject=subject).count() == 12
