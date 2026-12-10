"""
I744: 登録用リンクの画面で、初めて登録する生徒が学ぶ科目を選んで登録する。

WebAuthn の応答は I619 のソフトの認証器で作り、py_webauthn の検証は差し替えない。
TC-01〜TC-10（docs/tests/open/I744_auto_test.md）に対応。
"""
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts import passkeys
from accounts.models import Organization, OrganizationCategory, Passkey, RegistrationLink
from accounts.tests.webauthn_soft_authenticator import SoftAuthenticator
from problems.models import Subject, UserSubjectAccess

User = get_user_model()

ORIGIN = "http://localhost:3000"
LINK_OPTIONS = "/api/auth/registration-links/options/"
LINK_COMPLETE = "/api/auth/registration-links/complete/"
USER_SUBJECTS = "/api/user/subjects/"

LINK_UNUSABLE = "このリンクは使えません。管理者に新しいリンクを発行してもらってください"
AT_LEAST_ONE = "科目を最低1つ選択してください"
INVALID_SUBJECTS = "選択された科目の一部が無効です"
DUPLICATE = "この端末のパスキーはすでに登録されています"


@pytest.fixture(autouse=True)
def _settings(settings):
    settings.RATELIMIT_ENABLE = False
    settings.WEBAUTHN_RP_ID = "localhost"
    settings.WEBAUTHN_ALLOWED_ORIGINS = [ORIGIN]
    settings.REGISTRATION_LINK_BASE_URL = ORIGIN


def _subject(name, org, description=""):
    return Subject.objects.create(name=name, slug=f"s-{name}", organization=org, description=description)


@pytest.fixture
def world(db):
    category = OrganizationCategory.objects.create(name="I744", slug="cat-i744")
    org_a = Organization.objects.create(name="組織A_I744", slug="org-a-i744", category=category)
    org_b = Organization.objects.create(name="組織B_I744", slug="org-b-i744", category=category)
    org_c = Organization.objects.create(name="組織C_I744", slug="org-c-i744", category=category)
    math = _subject("A-数学", org_a, "A の説明")
    english = _subject("A-英語", org_a)
    japanese = _subject("B-国語", org_b)
    shared = _subject("共有", None)
    # まだ登録していない生徒は create_member と同じ password=None・last_login なし
    alice = User.objects.create_user(user_id="alice", password=None, organization=org_a, role="user")
    carol = User.objects.create_user(user_id="carol", password=None, organization=org_c, role="user")
    dave = User.objects.create_user(user_id="dave", password=None, organization=org_a, role="user")
    dave.last_login = timezone.now()  # 一度ログインしたことのある人（パスキーの作り直し）
    dave.save(update_fields=["last_login"])
    UserSubjectAccess.objects.create(user=dave, subject=english)
    return {
        "admin_a": User.objects.create_user(user_id="admin_a", password=None, organization=org_a, role="admin"),
        "admin_c": User.objects.create_user(user_id="admin_c", password=None, organization=org_c, role="admin"),
        "alice": alice, "carol": carol, "dave": dave,
        "math": math, "english": english, "japanese": japanese, "shared": shared,
    }


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    return client


def issued_token(actor, target):
    response = client_for(actor).post(
        f"/api/members/{target.id}/registration-link/", {}, format="json",
        HTTP_X_REAUTH_TOKEN=passkeys.issue_reauth_token(user=actor))
    assert response.status_code == status.HTTP_201_CREATED, response.content
    return response.json()["url"].split("#token=")[1]


def link_options(token):
    return client_for().post(LINK_OPTIONS, {"token": token}, format="json")


def complete(token, subject_ids=None, authenticator=None):
    authenticator = authenticator or SoftAuthenticator()
    options = link_options(token).json()
    credential = authenticator.registration_response(options["options"]["challenge"])
    body = {"token": token, "challenge_id": options["challenge_id"], "credential": credential}
    if subject_ids is not None:
        body["subject_ids"] = subject_ids
    return client_for().post(LINK_COMPLETE, body, format="json")


def subject_ids_of(user):
    return set(UserSubjectAccess.objects.filter(user=user).values_list("subject_id", flat=True))


def sub_message(response):
    return response.json()["error"]["sub_message"]


def assert_nothing_changed(user, before):
    assert Passkey.objects.filter(user=user).count() == 0
    assert RegistrationLink.objects.get(user=user, revoked_at__isnull=True).used_at is None
    assert subject_ids_of(user) == before


# ------------------------------------------------------------------ options ----
@pytest.mark.django_db
def test_tc01_options_lists_own_org_subjects(world):
    response = link_options(issued_token(world["admin_a"], world["alice"]))
    assert response.status_code == status.HTTP_200_OK, response.content
    assert response.json()["subjects"] == [
        {"id": world["math"].id, "name": "A-数学", "description": "A の説明"},
        {"id": world["english"].id, "name": "A-英語", "description": ""},
    ]


@pytest.mark.django_db
def test_tc02_options_for_reregistration_has_no_subjects(world):
    response = link_options(issued_token(world["admin_a"], world["dave"]))
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["subjects"] is None


@pytest.mark.django_db
def test_tc03_options_for_org_without_subjects(world):
    response = link_options(issued_token(world["admin_c"], world["carol"]))
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["subjects"] == []


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["used", "revoked", "expired", "format"])
def test_tc04_options_unusable_link_returns_no_subjects(world, kind):
    token = issued_token(world["admin_a"], world["alice"])
    link = RegistrationLink.objects.get(user=world["alice"])
    if kind == "used":
        link.used_at = timezone.now()
    elif kind == "revoked":
        link.revoked_at = timezone.now()
    elif kind == "expired":
        link.expires_at = timezone.now() - timedelta(seconds=1)
    else:
        token = "short"
    link.save()
    response = link_options(token)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == LINK_UNUSABLE
    assert "subjects" not in response.json()


# ----------------------------------------------------------------- complete ----
@pytest.mark.django_db
def test_tc05_complete_replaces_subjects_with_chosen(world):
    alice, math = world["alice"], world["math"]
    UserSubjectAccess.objects.create(user=alice, subject=world["english"])  # I543 で入っていた科目
    response = complete(issued_token(world["admin_a"], alice), [math.id])
    assert response.status_code == status.HTTP_200_OK, response.content
    assert subject_ids_of(alice) == {math.id}
    assert UserSubjectAccess.objects.get(user=alice).granted_by_id == alice.id
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    mine = client.get(USER_SUBJECTS)
    assert mine.status_code == status.HTTP_200_OK
    assert mine.json() == [{"id": math.id, "name": "A-数学", "problem_count": 0}]


@pytest.mark.django_db
@pytest.mark.parametrize("subject_ids", [[], None])
def test_tc06_complete_requires_one_subject(world, subject_ids):
    alice = world["alice"]
    UserSubjectAccess.objects.create(user=alice, subject=world["english"])
    before = subject_ids_of(alice)
    response = complete(issued_token(world["admin_a"], alice), subject_ids)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == AT_LEAST_ONE
    assert response.json()["error"]["details"]["subject_ids"] == [AT_LEAST_ONE]
    assert_nothing_changed(alice, before)


@pytest.mark.django_db
@pytest.mark.parametrize("other", ["japanese", "shared", "missing"])
def test_tc07_complete_rejects_subjects_outside_own_org(world, other):
    alice = world["alice"]
    before = subject_ids_of(alice)
    other_id = 999999 if other == "missing" else world[other].id
    response = complete(issued_token(world["admin_a"], alice), [world["math"].id, other_id])
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == INVALID_SUBJECTS
    assert_nothing_changed(alice, before)


@pytest.mark.django_db
def test_tc08_complete_in_org_without_subjects(world):
    carol = world["carol"]
    response = complete(issued_token(world["admin_c"], carol))
    assert response.status_code == status.HTTP_200_OK, response.content
    assert subject_ids_of(carol) == set()
    assert Passkey.objects.filter(user=carol).count() == 1


@pytest.mark.django_db
def test_tc09_reregistration_ignores_subject_ids(world):
    dave = world["dave"]
    response = complete(issued_token(world["admin_a"], dave), [world["japanese"].id])
    assert response.status_code == status.HTTP_200_OK, response.content
    assert subject_ids_of(dave) == {world["english"].id}


@pytest.mark.django_db
def test_tc10_failed_passkey_keeps_subjects(world):
    alice = world["alice"]
    authenticator = SoftAuthenticator()
    first = complete(issued_token(world["admin_c"], world["carol"]), authenticator=authenticator)
    assert first.status_code == status.HTTP_200_OK
    UserSubjectAccess.objects.create(user=alice, subject=world["english"])
    before = subject_ids_of(alice)
    # 同じ認証器の鍵は carol のものとして登録済みなので、パスキーの作成が重複で失敗する
    response = complete(issued_token(world["admin_a"], alice), [world["math"].id], authenticator)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == DUPLICATE
    assert_nothing_changed(alice, before)
