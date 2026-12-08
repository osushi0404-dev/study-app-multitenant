"""/signup の登録（シンプルな形・I666）

パスキーの応答はテスト用の認証器（SoftAuthenticator）で作り、py_webauthn の本物の検証を通す（差し替えない）。
pytest は --no-migrations なので、共有の「個人用」組織とカテゴリーはテストの中で作る
（データマイグレーションの関数そのものは TC-01・TC-02 で直接呼んで確かめる）。
"""
import importlib
import logging
import uuid
from base64 import urlsafe_b64decode
from datetime import timedelta

import pytest
from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory, Passkey, UserSettings, WebAuthnChallenge
from accounts.services import get_shared_personal_organization
from accounts.tests.webauthn_soft_authenticator import SoftAuthenticator
from problems.models import Problem, Subject

User = get_user_model()

ORIGIN = "http://localhost:3000"
CATEGORIES = "/api/auth/signup/categories/"
OPTIONS = "/api/auth/signup/options/"
COMPLETE = "/api/auth/signup/complete/"
VERIFY_FAILED = "パスキーを確かめられませんでした。もう一度お試しください"
DUPLICATE_USER_ID = "このユーザーIDは使えません"
DUPLICATE_EMAIL = "このメールアドレスは使えません"
INPUT_ERROR = "入力内容にエラーがあります"


# ---------------------------------------------------------------- 下準備 ----
@pytest.fixture(autouse=True)
def _settings(settings):
    settings.WEBAUTHN_RP_ID = "localhost"
    settings.WEBAUTHN_ALLOWED_ORIGINS = [ORIGIN]


@pytest.fixture
def categories(db):
    """マイグレーション 0016・0017 と同じカテゴリー（テストの DB はマイグレーションを流さない）"""
    return {
        "education": OrganizationCategory.objects.create(name="教育", slug="education", display_order=1),
        "certification": OrganizationCategory.objects.create(name="資格", slug="certification", display_order=2),
        "business": OrganizationCategory.objects.create(name="ビジネス", slug="business", display_order=3),
        "personal": OrganizationCategory.objects.create(name="個人利用", slug="personal", display_order=4),
    }


@pytest.fixture
def shared_org(categories):
    return Organization.objects.create(
        name="個人利用", slug=Organization.SHARED_PERSONAL_SLUG, type=Organization.TYPE_PERSONAL,
        is_individual=False, category=categories["personal"], is_active=True)


@pytest.fixture
def other_org(categories):
    return Organization.objects.create(
        name="ほかの組織", slug="other-i666", type="school", category=categories["education"])


@pytest.fixture
def other_user(other_org):
    return User.objects.create_user(
        user_id="other_member", email="other@example.com", password=None, organization=other_org)


def org_input(categories, **extra):
    return {"kind": "organization", "organization_name": "サンプル学習塾", "organization_type": "school",
            "category_id": categories["education"].id, "user_id": "new_admin",
            "email": "admin@example.com", **extra}


def ind_input(**extra):
    return {"kind": "individual", "user_id": "solo_learner", "email": "solo@example.com", **extra}


def counts():
    return (Organization.objects.count(), User.objects.count(), Passkey.objects.count())


def options(body, client=None):
    return (client or APIClient()).post(OPTIONS, body, format="json")


def complete(challenge_id, credential, client=None, **extra):
    body = {"challenge_id": str(challenge_id), "credential": credential, **extra}
    return (client or APIClient()).post(COMPLETE, body, format="json")


def signup(body, authenticator=None):
    """options → 認証器の応答 → complete。(complete の応答, 認証器) を返す"""
    authenticator = authenticator or SoftAuthenticator()
    response = options(body)
    assert response.status_code == status.HTTP_200_OK, response.content
    data = response.json()
    credential = authenticator.registration_response(data["options"]["challenge"])
    return complete(data["challenge_id"], credential), authenticator


def details(response):
    body = response.json()
    assert body["error"]["main_message"] == INPUT_ERROR, body
    return body["error"]["details"]


def b64url_decode(value: str) -> bytes:
    return urlsafe_b64decode(value + "=" * (-len(value) % 4))


def bearer(response):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    return client


# ------------------------------------------------- データマイグレーション ----
def _migration():
    return importlib.import_module("accounts.migrations.0027_ensure_shared_personal_org")


@pytest.mark.django_db
def test_tc01_migration_creates_shared_personal_org_when_missing():
    """TC-01: 共有の「個人用」組織とカテゴリーが無い DB に流すと、1 つずつ作る"""
    _migration().ensure_shared_personal_org(django_apps, None)
    org = Organization.objects.get(slug="personal")
    assert (org.type, org.is_individual, org.is_active, org.name) == ("personal", False, True, "個人利用")
    assert org.category.slug == "personal"
    assert get_shared_personal_organization() == org


@pytest.mark.django_db
def test_tc02_migration_does_not_duplicate_or_rewrite(shared_org):
    """TC-02: すでにあれば作らず、名前も書き換えない"""
    Organization.objects.filter(pk=shared_org.pk).update(name="開発側の名前")
    before = Organization.objects.count()
    _migration().ensure_shared_personal_org(django_apps, None)
    assert Organization.objects.count() == before
    assert Organization.objects.get(pk=shared_org.pk).name == "開発側の名前"


@pytest.mark.django_db
def test_tc02b_migration_reactivates_inactive_shared_org(shared_org):
    """TC-02b: 無効の共有組織があれば、作らずに有効に戻す（名前は変えない・I666 fix-loop F2）"""
    Organization.objects.filter(pk=shared_org.pk).update(is_active=False, name="開発側の名前")
    assert get_shared_personal_organization() is None
    before = Organization.objects.count()
    _migration().ensure_shared_personal_org(django_apps, None)
    assert Organization.objects.count() == before
    org = Organization.objects.get(pk=shared_org.pk)
    assert (org.is_active, org.name) == (True, "開発側の名前")
    assert get_shared_personal_organization() == org


# ------------------------------------------------------------- カテゴリー ----
@pytest.mark.django_db
def test_tc04_categories_list_excludes_personal_and_inactive(categories):
    OrganizationCategory.objects.create(name="止めた", slug="stopped", is_active=False)
    response = APIClient().get(CATEGORIES)
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["count"] == 3
    assert [c["name"] for c in body["results"]] == ["教育", "資格", "ビジネス"]
    assert all(set(c) == {"id", "name", "description"} for c in body["results"])


# ---------------------------------------------------------------- options ----
@pytest.mark.django_db
def test_tc05_options_for_organization(categories):
    before = counts()
    response = options(org_input(categories))
    assert response.status_code == status.HTTP_200_OK, response.content
    body = response.json()
    assert set(body) == {"challenge_id", "options"}
    assert body["options"]["user"]["name"] == "new_admin"
    assert body["options"]["rp"]["id"] == "localhost"
    assert body["options"]["excludeCredentials"] == []
    row = WebAuthnChallenge.objects.get(pk=body["challenge_id"])
    assert row.purpose == "signup" and row.user is None
    assert row.signup_data["kind"] == "organization"
    assert row.signup_data["organization_type"] == "school"
    assert uuid.UUID(row.signup_data["user_uuid"]).bytes == b64url_decode(body["options"]["user"]["id"])
    assert counts() == before


def _inactive_category():
    return OrganizationCategory.objects.create(name="止めた", slug="stopped", is_active=False)


@pytest.mark.django_db
@pytest.mark.parametrize("change, field", [
    ({"kind": "admin"}, "kind"),
    ({"user_id": "ab"}, "user_id"),
    ({"user_id": "a-b"}, "user_id"),
    ({"email": "x"}, "email"),
    ({"organization_name": ""}, "organization_name"),
    ({"organization_name": "あ" * 101}, "organization_name"),
    ({"organization_type": "personal"}, "organization_type"),
    ({"organization_type": None}, "organization_type"),
    ({"category_id": None}, "category_id"),
    ({"category_id": "personal"}, "category_id"),
    ({"category_id": "inactive"}, "category_id"),
    ({"category_id": 999999}, "category_id"),
])
def test_tc06_options_input_errors(categories, change, field):
    if change.get("category_id") == "personal":
        change = {"category_id": categories["personal"].id}
    elif change.get("category_id") == "inactive":
        change = {"category_id": _inactive_category().id}
    body = {k: v for k, v in org_input(categories, **change).items() if v is not None}
    response = options(body)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert field in details(response)
    assert not WebAuthnChallenge.objects.exists()


@pytest.mark.django_db
def test_tc06_options_error_messages(categories):
    def without(key):
        return {k: v for k, v in org_input(categories).items() if k != key}

    assert details(options(org_input(categories, user_id="ab")))["user_id"] == [
        "ユーザーIDは3文字以上で入力してください"]
    assert details(options(org_input(categories, user_id="a-b")))["user_id"] == [
        "ユーザーIDは半角英数字とアンダースコアのみ使用できます"]
    assert details(options(org_input(categories, organization_name="")))["organization_name"] == [
        "組織名を入力してください"]
    assert details(options(without("organization_type")))["organization_type"] == ["組織の種類を選んでください"]
    assert details(options(without("category_id")))["category_id"] == ["カテゴリーを選んでください"]
    assert details(options(org_input(categories, category_id=categories["personal"].id)))["category_id"] == [
        "選べないカテゴリーです"]


@pytest.mark.django_db
def test_tc07_options_rejects_used_user_id_and_email(categories, other_user):
    response = options(org_input(categories, user_id="other_member"))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert details(response)["user_id"] == [DUPLICATE_USER_ID]
    response = options(org_input(categories, email="OTHER@EXAMPLE.COM"))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert details(response)["email"] == [DUPLICATE_EMAIL]
    assert not WebAuthnChallenge.objects.exists()


@pytest.mark.django_db
def test_tc08_options_for_individual_ignores_organization_fields(categories, shared_org):
    response = options(ind_input(organization_name="無視される", organization_type="school",
                                 category_id=categories["education"].id))
    assert response.status_code == status.HTTP_200_OK, response.content
    data = WebAuthnChallenge.objects.get(pk=response.json()["challenge_id"]).signup_data
    assert data["kind"] == "individual"
    assert data["organization_name"] is None
    assert data["organization_type"] is None
    assert data["category_id"] is None


# --------------------------------------------------------------- complete ----
@pytest.mark.django_db
def test_tc09_bad_credential_rolls_back(categories):
    before = counts()
    first = options(org_input(categories)).json()
    second = options(org_input(categories)).json()
    authenticator = SoftAuthenticator()
    # (a) 別の challenge で作った応答
    response = complete(first["challenge_id"],
                        authenticator.registration_response(second["options"]["challenge"]))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["error"]["sub_message"] == VERIFY_FAILED
    assert counts() == before
    # 使った challenge はもう使えない
    again = complete(first["challenge_id"],
                     authenticator.registration_response(first["options"]["challenge"]))
    assert again.status_code == status.HTTP_400_BAD_REQUEST
    assert counts() == before
    # (b) 別の origin の応答
    response = complete(second["challenge_id"], authenticator.registration_response(
        second["options"]["challenge"], origin="http://evil.example"))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["error"]["sub_message"] == VERIFY_FAILED
    assert counts() == before


@pytest.mark.django_db
def test_tc10_unusable_challenges(categories):
    # (a) 同じ challenge で 2 回目
    data = options(org_input(categories)).json()
    credential = SoftAuthenticator().registration_response(data["options"]["challenge"])
    assert complete(data["challenge_id"], credential).status_code == status.HTTP_200_OK
    before = counts()
    assert complete(data["challenge_id"], credential).status_code == status.HTTP_400_BAD_REQUEST
    assert counts() == before
    # (b) 期限切れ
    expired = options(org_input(categories, user_id="expired_admin", email="exp@example.com")).json()
    WebAuthnChallenge.objects.filter(pk=expired["challenge_id"]).update(
        expires_at=timezone.now() - timedelta(seconds=1))
    response = complete(expired["challenge_id"],
                        SoftAuthenticator().registration_response(expired["options"]["challenge"]))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    # (c) ログインの challenge
    login = APIClient().post("/api/auth/passkeys/login/options/", {}, format="json").json()
    response = complete(login["challenge_id"],
                        SoftAuthenticator().registration_response(login["options"]["challenge"]))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    # (d) 存在しない UUID
    response = complete(uuid.uuid4(), credential)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert counts() == before


@pytest.mark.django_db
def test_tc11_role_and_organization_are_decided_by_server(categories, shared_org, other_org):
    extra = {"role": "user", "organization": other_org.id, "is_staff": True, "is_superuser": True}
    response, _ = signup(org_input(categories, **extra))
    assert response.status_code == status.HTTP_200_OK, response.content
    admin = User.objects.get(user_id="new_admin")
    assert admin.role == "admin" and admin.is_staff is False and admin.is_superuser is False
    assert admin.organization_id not in (other_org.id, shared_org.id)

    extra = {"role": "admin", "organization": other_org.id, "is_staff": True}
    response, _ = signup(ind_input(**extra))
    assert response.status_code == status.HTTP_200_OK, response.content
    solo = User.objects.get(user_id="solo_learner")
    assert solo.role == "user" and solo.is_staff is False
    # I665: ひとりで使うは本人だけの組織（送った組織・共有の組織には入らない）
    assert solo.organization.is_individual is True
    assert solo.organization_id not in (other_org.id, shared_org.id)


@pytest.mark.django_db
def test_tc12_complete_ignores_input_in_body(categories):
    data = options(org_input(categories)).json()
    credential = SoftAuthenticator().registration_response(data["options"]["challenge"])
    response = complete(data["challenge_id"], credential, user_id="swapped", email="swap@example.com",
                        kind="individual", organization_name="差し替え")
    assert response.status_code == status.HTTP_200_OK, response.content
    user = User.objects.get(pk=response.json()["user"]["id"])
    assert user.user_id == "new_admin" and user.email == "admin@example.com"
    assert user.organization.name == "サンプル学習塾"
    assert not User.objects.filter(user_id="swapped").exists()


@pytest.mark.django_db
@pytest.mark.parametrize("field, second", [
    ("user_id", {"email": "another@example.com"}),
    ("email", {"user_id": "another_admin"}),
])
def test_tc13_concurrent_signup_with_same_value(categories, field, second):
    a = options(org_input(categories)).json()
    b = options(org_input(categories, **second)).json()
    ok = complete(a["challenge_id"], SoftAuthenticator().registration_response(a["options"]["challenge"]))
    assert ok.status_code == status.HTTP_200_OK
    before = counts()
    response = complete(b["challenge_id"], SoftAuthenticator().registration_response(b["options"]["challenge"]))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    expected = DUPLICATE_USER_ID if field == "user_id" else DUPLICATE_EMAIL
    assert details(response)[field] == [expected]
    assert counts() == before


@pytest.mark.django_db
def test_tc14_tenant_isolation_after_signup(categories, shared_org, other_org, other_user):
    other_subject = Subject.objects.create(name="ほかの科目", slug="other-subj", organization=other_org)
    Problem.objects.create(subject=other_subject, organization=other_org, created_by=other_user,
                           question="ほかの問題")
    Subject.objects.create(name="共有の科目", slug="shared-subj", organization=shared_org)
    # I665: ひとりの利用者が読むのは「公式」の組織の科目だけ
    official = Organization.objects.create(
        name="公式", slug="official-i666", type="corporate", category=categories["education"], is_official=True)
    official_subject = Subject.objects.create(name="公式の科目", slug="official-subj", organization=official)

    admin_client = bearer(signup(org_input(categories))[0])
    subjects = admin_client.get("/api/subjects/")
    assert subjects.status_code == status.HTTP_200_OK
    assert "ほかの科目" not in subjects.content.decode()
    problems = admin_client.get("/api/problems/")
    assert problems.status_code == status.HTTP_200_OK
    assert "ほかの問題" not in problems.content.decode()
    assert admin_client.get(f"/api/subjects/{other_subject.id}/").status_code == status.HTTP_404_NOT_FOUND
    members = admin_client.get("/api/members/")
    assert members.status_code == status.HTTP_200_OK
    assert "other_member" not in members.content.decode()

    solo_client = bearer(signup(ind_input())[0])
    available = solo_client.get("/api/user/subjects/available/")
    assert available.status_code == status.HTTP_200_OK
    names = available.content.decode()
    assert official_subject.name in names and "共有の科目" not in names and "ほかの科目" not in names
    for path in ("/api/members/", "/api/admin/users/"):
        denied = solo_client.get(path)
        assert denied.status_code == status.HTTP_403_FORBIDDEN, path
        assert "new_admin" not in denied.content.decode()


@pytest.mark.django_db
def test_tc15_no_personal_data_in_logs(categories, shared_org, caplog):
    caplog.set_level(logging.DEBUG)
    signup(org_input(categories))
    signup(ind_input())
    text = "\n".join(record.getMessage() for record in caplog.records)
    for value in ("admin@example.com", "solo@example.com", "new_admin", "solo_learner"):
        assert value not in text
    assert "signup completed" in text


@pytest.mark.django_db
def test_tc16_signup_organization_then_login(categories, other_org):
    response, authenticator = signup(org_input(categories))
    assert response.status_code == status.HTTP_200_OK, response.content
    body = response.json()
    assert set(body) == {"access", "refresh", "user"}
    assert body["user"]["user_id"] == "new_admin"
    user = User.objects.get(user_id="new_admin")
    org = user.organization
    assert (org.name, org.type, org.is_individual) == ("サンプル学習塾", "school", False)
    assert org.slug.startswith("o-") and len(org.slug) == 14
    assert Organization.objects.filter(slug=org.slug).count() == 1
    assert user.email == "admin@example.com" and user.has_usable_password() is False
    assert UserSettings.objects.filter(user=user).exists()
    assert Passkey.objects.filter(user=user).count() == 1
    # 登録したパスキーでログインできる
    login = APIClient().post("/api/auth/passkeys/login/options/", {}, format="json").json()
    assertion = authenticator.assertion_response(login["options"]["challenge"], user_handle=user.id.bytes)
    logged_in = APIClient().post("/api/auth/passkeys/login/",
                                 {"challenge_id": login["challenge_id"], "credential": assertion},
                                 format="json")
    assert logged_in.status_code == status.HTTP_200_OK, logged_in.content


@pytest.mark.django_db
def test_tc16_signup_individual_creates_own_org(categories, shared_org):
    """I665: ひとりで使うは本人だけの組織を 1 つ作って role=user で入る（共有の組織には入らない）"""
    before = Organization.objects.count()
    response, _ = signup(ind_input())
    assert response.status_code == status.HTTP_200_OK, response.content
    user = User.objects.get(user_id="solo_learner")
    assert user.organization.is_individual is True and user.role == "user"
    assert user.organization_id != shared_org.id
    assert Organization.objects.count() == before + 1


@pytest.mark.django_db
def test_tc16_broken_token_does_not_block(categories):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer broken.token.value")
    assert client.get(CATEGORIES).status_code == status.HTTP_200_OK
    data = options(org_input(categories), client=client)
    assert data.status_code == status.HTTP_200_OK
    body = data.json()
    credential = SoftAuthenticator().registration_response(body["options"]["challenge"])
    assert complete(body["challenge_id"], credential, client=client).status_code == status.HTTP_200_OK


# ------------------------------------------- complete の時点の引き直し ----
@pytest.mark.django_db
@pytest.mark.parametrize("change", ["deactivate", "delete"])
def test_tc07b_complete_rechecks_category(categories, change):
    """TC-07b: options の後にカテゴリーが無効化・削除されたら、complete は組織を作らず 400（I666 fix-loop F3）"""
    category = OrganizationCategory.objects.create(name="途中で止める", slug="stopping", display_order=9)
    response = options(org_input(categories, category_id=category.id))
    assert response.status_code == status.HTTP_200_OK, response.content
    data = response.json()
    credential = SoftAuthenticator().registration_response(data["options"]["challenge"])
    if change == "deactivate":
        OrganizationCategory.objects.filter(pk=category.pk).update(is_active=False)
    else:
        category.delete()
    before = counts()

    response = complete(data["challenge_id"], credential)

    assert response.status_code == status.HTTP_400_BAD_REQUEST, response.content
    assert details(response) == {"category_id": ["選べないカテゴリーです"]}
    assert counts() == before
