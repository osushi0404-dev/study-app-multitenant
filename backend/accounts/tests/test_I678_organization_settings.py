"""
I678: 組織の情報の API（GET・PUT /api/organization/）。
TC-01〜TC-06（docs/tests/open/I678_auto_test.md）に対応。
"""
import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory

User = get_user_model()

URL = "/api/organization/"


@pytest.fixture
def cats(db):
    return {
        "active": OrganizationCategory.objects.create(name="有効", slug="i678-active"),
        "active2": OrganizationCategory.objects.create(name="有効2", slug="i678-active2"),
        "inactive": OrganizationCategory.objects.create(name="無効", slug="i678-inactive", is_active=False),
        "personal": OrganizationCategory.objects.get_or_create(
            slug=OrganizationCategory.PERSONAL_SLUG, defaults={"name": "個人利用"})[0],
    }


# 組織の種類 → 作るときの属性（category はすべて active）
ORG_ATTRS = {
    "org_a": {"type": "school"},
    "org_b": {"type": "corporate"},
    "org_untyped": {"type": Organization.TYPE_PERSONAL},
    "org_individual": {"type": "school", "is_individual": True},
    "org_official": {"type": "school", "is_official": True},
    "org_shared": {"type": Organization.TYPE_PERSONAL, "slug": Organization.SHARED_PERSONAL_SLUG},
    "org_inactive": {"type": "school", "is_active": False},
}


@pytest.fixture
def orgs(cats):
    result = {}
    for key, attrs in ORG_ATTRS.items():
        fields = {"name": f"組織_{key}", "slug": f"i678-{key}", "category": cats["active"], **attrs}
        result[key] = Organization.objects.create(**fields)
    return result


@pytest.fixture
def admins(orgs):
    return {key: User.objects.create_user(user_id=f"i678_admin_{i}", organization=org, role="admin")
            for i, (key, org) in enumerate(orgs.items())}


@pytest.fixture
def member(orgs):
    return User.objects.create_user(user_id="i678_member", organization=orgs["org_a"], role="user")


def client_for(user):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    return client


def valid_body(cats):
    return {"name": "新しい名前", "type": "corporate", "category_id": cats["active2"].id}


def snapshot(org):
    org.refresh_from_db()
    return (org.name, org.type, org.category_id, org.slug, org.is_individual, org.is_official, org.is_active)


# ------------------------------------------------------------------ TC-01 ----
def test_tc01_admin_reads_own_organization(orgs, admins, cats):
    response = client_for(admins["org_a"]).get(URL)
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"name": "組織_org_a", "type": "school", "category_id": cats["active"].id}


# ------------------------------------------------------------------ TC-02 ----
def test_tc02_untyped_organization_reads_type_as_null(orgs, admins, cats):
    response = client_for(admins["org_untyped"]).get(URL)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["type"] is None
    assert response.json()["category_id"] == cats["active"].id


@pytest.mark.parametrize("category_key", ["inactive", "personal"])
def test_tc02_unselectable_category_reads_as_null(orgs, admins, cats, category_key):
    Organization.objects.filter(pk=orgs["org_a"].pk).update(category=cats[category_key])
    # 実際の要求と同じく、利用者と組織を DB から読み直してから入る
    admin = User.objects.get(pk=admins["org_a"].pk)
    response = client_for(admin).get(URL)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["category_id"] is None
    assert response.json()["type"] == "school"


# ------------------------------------------------------------------ TC-03 ----
def test_tc03_put_changes_only_three_fields(orgs, admins, cats):
    org_a, org_b = orgs["org_a"], orgs["org_b"]
    before = snapshot(org_a)
    body = {
        "name": "  新しい名前  ", "type": "corporate", "category_id": cats["active2"].id,
        "slug": "x", "is_individual": True, "is_official": True, "is_active": False,
        "id": org_b.id, "organization_id": org_b.id,
    }
    response = client_for(admins["org_a"]).put(URL, body, format="json")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"name": "新しい名前", "type": "corporate", "category_id": cats["active2"].id}
    name, type_, category_id, slug, is_individual, is_official, is_active = snapshot(org_a)
    assert (name, type_, category_id) == ("新しい名前", "corporate", cats["active2"].id)
    assert (slug, is_individual, is_official, is_active) == before[3:]
    assert (slug, is_individual, is_official, is_active) == ("i678-org_a", False, False, True)


# ------------------------------------------------------------------ TC-04 ----
OUTSIDERS = ["anonymous", "member", "org_individual", "org_official", "org_shared", "org_inactive"]


def outsider(key, admins, member):
    if key == "anonymous":
        return None
    if key == "member":
        return member
    return admins[key]


@pytest.mark.parametrize("key", OUTSIDERS)
def test_tc04_outsiders_cannot_read_or_write(orgs, admins, member, cats, key):
    user = outsider(key, admins, member)
    if user is not None:
        # 403 の根拠: どれも can_manage_members が false（メンバーは admin でない・ほかは invitable() に入らない）
        assert user.can_manage_members is False
    target = user.organization if user is not None else orgs["org_a"]
    before = snapshot(target)
    client = client_for(user)
    expected = status.HTTP_401_UNAUTHORIZED if user is None else status.HTTP_403_FORBIDDEN

    get_response = client.get(URL)
    put_response = client.put(URL, valid_body(cats), format="json")

    for response in (get_response, put_response):
        assert response.status_code == expected
        assert isinstance(response.json()["error"]["main_message"], str)
    assert snapshot(target) == before


# ------------------------------------------------------------------ TC-05 ----
TOO_LONG = "あ" * 101


def bad_bodies(cats):
    base = valid_body(cats)
    return [
        ({**base, "name": ""}, "name", "組織名を入力してください"),
        ({**base, "name": "   "}, "name", "組織名を入力してください"),
        ({**base, "name": TOO_LONG}, "name", None),
        ({**base, "type": "personal"}, "type", None),
        ({**base, "type": "other"}, "type", None),
        ({**base, "category_id": cats["inactive"].id}, "category_id", "選べないカテゴリーです"),
        ({**base, "category_id": cats["personal"].id}, "category_id", "選べないカテゴリーです"),
        ({**base, "category_id": 999999}, "category_id", "選べないカテゴリーです"),
        ({**base, "category_id": "abc"}, "category_id", None),
        ({k: v for k, v in base.items() if k != "name"}, "name", None),
        ({k: v for k, v in base.items() if k != "type"}, "type", None),
        ({k: v for k, v in base.items() if k != "category_id"}, "category_id", None),
    ]


@pytest.mark.parametrize("index", range(12))
def test_tc05_invalid_input_is_rejected_and_nothing_changes(orgs, admins, cats, index):
    body, field, message = bad_bodies(cats)[index]
    before = snapshot(orgs["org_a"])
    response = client_for(admins["org_a"]).put(URL, body, format="json")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    error = response.json()["error"]
    assert error["main_message"] == "入力内容にエラーがあります"
    assert field in error["details"]
    if message is not None:
        assert error["details"][field] == [message]
    assert snapshot(orgs["org_a"]) == before


def test_tc05_name_of_100_chars_is_accepted(orgs, admins, cats):
    body = {**valid_body(cats), "name": "あ" * 100}
    response = client_for(admins["org_a"]).put(URL, body, format="json")
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["name"] == "あ" * 100


# ------------------------------------------------------------------ TC-06 ----
def test_tc06_other_organization_is_untouched_and_unreadable(orgs, admins, cats):
    before_b = snapshot(orgs["org_b"])
    client_for(admins["org_a"]).put(URL, valid_body(cats), format="json")
    assert snapshot(orgs["org_b"]) == before_b

    response = client_for(admins["org_b"]).get(URL)
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"name": "組織_org_b", "type": "corporate", "category_id": cats["active"].id}
    assert "新しい名前" not in response.content.decode()
