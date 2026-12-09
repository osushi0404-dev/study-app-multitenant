"""
I678: 「はじめにすること」の済みの判定（GET /api/dashboard/getting-started/）。
TC-07〜TC-09（docs/tests/open/I678_auto_test.md）に対応。
"""
import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from problems.models import Problem, Subject

User = get_user_model()

URL = "/api/dashboard/getting-started/"
NOTHING = {"has_subject": False, "has_problem": False, "has_other_member": False}


@pytest.fixture
def category(db):
    return OrganizationCategory.objects.create(name="I678", slug="i678-dash")


def make_org(category, key, **attrs):
    return Organization.objects.create(
        name=f"組織_{key}", slug=f"i678-dash-{key}", category=category, type="school", **attrs)


@pytest.fixture
def org_a(category):
    return make_org(category, "a")


@pytest.fixture
def org_b(category):
    return make_org(category, "b")


@pytest.fixture
def admin_a(org_a):
    return User.objects.create_user(user_id="i678_dash_admin_a", organization=org_a, role="admin")


def client_for(user):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    return client


def make_subject(org, name):
    return Subject.objects.create(name=name, slug=f"i678-{name}", organization=org)


def make_problem(subject, user, *, is_deleted=False):
    return Problem.objects.create(
        subject=subject, organization=subject.organization, created_by=user,
        question="問題文", problem_type="single", difficulty=1, is_deleted=is_deleted)


def fetch(user):
    response = client_for(user).get(URL)
    assert response.status_code == status.HTTP_200_OK
    return response.json()


# ------------------------------------------------------------------ TC-07 ----
def test_tc07_each_step_turns_done_from_own_data(org_a, admin_a):
    # (0) 管理者だけ
    assert fetch(admin_a) == NOTHING
    # (1) 運営の利用者はメンバーに数えない
    User.objects.create_user(user_id="i678_dash_staff", organization=org_a, role="user", is_staff=True)
    assert fetch(admin_a) == NOTHING
    # (2) 科目を 1 つ
    subject = make_subject(org_a, "dash-a")
    assert fetch(admin_a) == {**NOTHING, "has_subject": True}
    # (3) 削除済みの問題だけ
    make_problem(subject, admin_a, is_deleted=True)
    assert fetch(admin_a) == {**NOTHING, "has_subject": True}
    # (4) 削除されていない問題を 1 問
    make_problem(subject, admin_a)
    assert fetch(admin_a) == {"has_subject": True, "has_problem": True, "has_other_member": False}
    # (5) メンバーを 1 人
    User.objects.create_user(user_id="i678_dash_member", organization=org_a, role="user")
    assert fetch(admin_a) == {"has_subject": True, "has_problem": True, "has_other_member": True}


# ------------------------------------------------------------------ TC-08 ----
def test_tc08_other_organization_data_is_not_counted(org_a, org_b, admin_a):
    admin_b = User.objects.create_user(user_id="i678_dash_admin_b", organization=org_b, role="admin")
    User.objects.create_user(user_id="i678_dash_member_b", organization=org_b, role="user")
    make_problem(make_subject(org_b, "dash-b"), admin_b)

    assert fetch(admin_a) == NOTHING
    assert fetch(admin_b) == {"has_subject": True, "has_problem": True, "has_other_member": True}


# ------------------------------------------------------------------ TC-09 ----
OUTSIDERS = {
    "member": ({}, "user"),
    "individual": ({"is_individual": True}, "admin"),
    "official": ({"is_official": True}, "admin"),
    "shared": ({"type": Organization.TYPE_PERSONAL, "slug": Organization.SHARED_PERSONAL_SLUG}, "admin"),
    "inactive": ({"is_active": False}, "admin"),
}


@pytest.mark.parametrize("key", ["anonymous", *OUTSIDERS])
def test_tc09_outsiders_are_refused(category, org_a, key):
    if key == "anonymous":
        user = None
    elif key == "member":
        user = User.objects.create_user(user_id="i678_dash_out", organization=org_a, role="user")
    else:
        attrs, role = OUTSIDERS[key]
        fields = {"name": f"組織_{key}", "slug": f"i678-dash-{key}", "category": category, "type": "school", **attrs}
        user = User.objects.create_user(
            user_id="i678_dash_out", organization=Organization.objects.create(**fields), role=role)
    if user is not None:
        # 403 の根拠: can_manage_members が false（メンバーは admin でない・ほかは invitable() に入らない）
        assert user.can_manage_members is False

    response = client_for(user).get(URL)

    expected = status.HTTP_401_UNAUTHORIZED if user is None else status.HTTP_403_FORBIDDEN
    assert response.status_code == expected
    assert isinstance(response.json()["error"]["main_message"], str)
