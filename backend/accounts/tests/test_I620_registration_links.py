"""
I620: 組織の管理者（と運営）が発行する、パスキーを登録するための 1 回だけの登録用リンク。

WebAuthn の応答は I619 のソフトの認証器で作り、py_webauthn の検証は差し替えない。
TC-01〜TC-12（docs/tests/open/I620_auto_test.md）に対応。
"""
import contextlib
import hashlib
import logging
import re
import threading
import uuid
from datetime import datetime, timedelta
from io import StringIO
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import connection, connections
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts import passkeys, registration_links
from accounts.serializers import MemberCreateSerializer
from accounts.models import Organization, OrganizationCategory, Passkey, RegistrationLink, WebAuthnChallenge
from accounts.tests.webauthn_soft_authenticator import SoftAuthenticator

User = get_user_model()

TEST_PASSWORD = "I620TestPass123!"  # pragma: allowlist secret（テスト用ダミー値）
ORIGIN = "http://localhost:3000"

MEMBERS = "/api/members/"
ADMIN_USERS = "/api/admin/users/"
LINK_OPTIONS = "/api/auth/registration-links/options/"
LINK_COMPLETE = "/api/auth/registration-links/complete/"
LOGIN_OPTIONS = "/api/auth/passkeys/login/options/"
LOGIN = "/api/auth/passkeys/login/"
REFRESH = "/api/auth/refresh/"

LINK_UNUSABLE = "このリンクは使えません。管理者に新しいリンクを発行してもらってください"
CANNOT_TARGET_SELF = "自分あてには操作できません。ほかの管理者か運営に依頼してください"
INACTIVE_TARGET = "無効の利用者には発行できません"
STAFF_TARGET = "運営のアカウントには画面から発行できません"
INDIVIDUAL_TARGET = "個人利用の利用者には発行できません"

VERIFY_FAILED = "パスキーを確かめられませんでした。もう一度お試しください"
DUPLICATE = "この端末のパスキーはすでに登録されています"
DUPLICATE_USER_ID = "このユーザーIDは既に使用されています"
URL_PATTERN = re.compile(r"^http://localhost:3000/passkey-setup#token=([A-Za-z0-9_-]{43})$")


# ---------------------------------------------------------------- 下準備 ----
@pytest.fixture(autouse=True)
def _settings(settings):
    settings.RATELIMIT_ENABLE = False
    settings.WEBAUTHN_RP_ID = "localhost"
    settings.WEBAUTHN_ALLOWED_ORIGINS = [ORIGIN]
    settings.REGISTRATION_LINK_BASE_URL = ORIGIN


@pytest.fixture
def category(db):
    return OrganizationCategory.objects.create(name="I620", slug="cat-i620")


@pytest.fixture
def org_a(category):
    return Organization.objects.create(name="組織A_I620", slug="org-a-i620", category=category)


@pytest.fixture
def org_b(category):
    return Organization.objects.create(name="組織B_I620", slug="org-b-i620", category=category)


@pytest.fixture
def solo_org(category):
    """ひとりで使う人の組織＝「公式」の組織（I734。本人ひとりの組織は無くなった）"""
    return Organization.objects.create(
        name="公式I620", slug="official-i620", category=category, is_official=True)


def _user(name, org, **extra):
    return User.objects.create_user(user_id=name, password=TEST_PASSWORD, organization=org, **extra)


@pytest.fixture
def people(org_a, org_b, solo_org):
    return {
        "admin_a": _user("admin_a", org_a, role="admin"),
        "admin_a2": _user("admin_a2", org_a, role="admin"),
        "alice": _user("alice", org_a),
        "ghost": _user("ghost", org_a, is_active=False),
        "admin_b": _user("admin_b", org_b, role="admin"),
        "bob": _user("bob", org_b),
        "solo": _user("solo", solo_org),
        "op_admin": _user("op_admin", solo_org, role="admin"),
        "staff": _user("staff", org_a, is_staff=True, role="admin"),
        "root": _user("root", org_b, is_staff=True, is_superuser=True, role="admin"),
    }


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    return client


def reauth(user):
    return {"HTTP_X_REAUTH_TOKEN": passkeys.issue_reauth_token(user=user)}


def sub_message(response):
    return response.json()["error"]["sub_message"]


def dummy_passkey(user, name="ダミー"):
    return Passkey.objects.create(user=user, credential_id=uuid.uuid4().bytes, public_key=b"\x00", name=name)


def link_path(base, target):
    return f"{base}{target.id}/registration-link/"


def issue(actor, target, base=MEMBERS, *, with_reauth=True):
    kw = reauth(actor) if with_reauth else {}
    return client_for(actor).post(link_path(base, target), {}, format="json", **kw)


def issued_token(actor, target, base=MEMBERS):
    response = issue(actor, target, base)
    assert response.status_code == status.HTTP_201_CREATED, response.content
    match = URL_PATTERN.match(response.json()["url"])
    assert match, response.json()["url"]
    return match.group(1)


def link_options(token):
    return client_for().post(LINK_OPTIONS, {"token": token}, format="json")


def complete(token, authenticator=None, *, options=None):
    authenticator = authenticator or SoftAuthenticator()
    options = options or link_options(token).json()
    credential = authenticator.registration_response(options["options"]["challenge"])
    response = client_for().post(
        LINK_COMPLETE, {"token": token, "challenge_id": options["challenge_id"], "credential": credential},
        format="json")
    return authenticator, response


def passkey_login(authenticator, user):
    options = client_for().post(LOGIN_OPTIONS, {}, format="json").json()
    credential = authenticator.assertion_response(options["options"]["challenge"], user_handle=user.id.bytes)
    return client_for().post(LOGIN, {"challenge_id": options["challenge_id"], "credential": credential},
                             format="json")


# ------------------------------------------------------------- TC-01 一覧 ----
@pytest.mark.django_db
def test_tc01_list_requires_org_admin(people):
    assert client_for().get(MEMBERS).status_code == status.HTTP_401_UNAUTHORIZED
    assert client_for(people["alice"]).get(MEMBERS).status_code == status.HTTP_403_FORBIDDEN
    # 403 の文は共通のエラー処理（core.exceptions）が決まった文にそろえる
    assert client_for(people["solo"]).get(MEMBERS).status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_tc01_list_scoped_to_own_org(people):
    dummy_passkey(people["alice"])
    dummy_passkey(people["alice"], "2 個目")
    issue(people["admin_a"], people["admin_a2"])
    response = client_for(people["admin_a"]).get(MEMBERS)
    assert response.status_code == status.HTTP_200_OK
    results = response.json()["results"]
    rows = {row["user_id"]: row for row in results}
    assert [row["user_id"] for row in results] == ["admin_a", "admin_a2", "alice", "ghost"]
    assert rows["alice"]["passkey_count"] == 2
    assert rows["alice"]["registration_link_expires_at"] is None
    assert rows["admin_a2"]["registration_link_expires_at"] is not None
    assert rows["admin_a"]["is_self"] is True and rows["alice"]["is_self"] is False
    assert rows["ghost"]["is_active"] is False
    assert set(rows["alice"]) == {"id", "user_id", "email", "role", "is_active", "last_login", "created_at",
                                  "passkey_count", "registration_link_expires_at", "is_self"}


@pytest.mark.django_db
def test_tc01_list_expired_link_is_not_shown(people):
    issue(people["admin_a"], people["alice"])
    RegistrationLink.objects.filter(user=people["alice"]).update(expires_at=timezone.now() - timedelta(seconds=1))
    rows = {row["user_id"]: row for row in client_for(people["admin_a"]).get(MEMBERS).json()["results"]}
    assert rows["alice"]["registration_link_expires_at"] is None


@pytest.mark.django_db
def test_tc01_list_query_count_does_not_grow(people, org_a):
    admin = people["admin_a"]
    with CaptureQueriesContext(connection) as few:
        client_for(admin).get(MEMBERS)
    for i in range(5):
        dummy_passkey(_user(f"extra{i}", org_a))
    with CaptureQueriesContext(connection) as many:
        response = client_for(admin).get(MEMBERS)
    assert response.json()["count"] == 9
    assert len(many) == len(few)


# ------------------------------------------------------------- TC-02 作成 ----
@pytest.mark.django_db
def test_tc02_create_member(people, org_a):
    response = client_for(people["admin_a"]).post(MEMBERS, {"user_id": "new_member"}, format="json")
    assert response.status_code == status.HTTP_201_CREATED, response.content
    body = response.json()
    assert body["user_id"] == "new_member" and body["role"] == "user" and body["is_active"] is True
    user = User.objects.get(user_id="new_member")
    assert user.organization == org_a
    assert not user.has_usable_password()
    assert user.email is None


@pytest.mark.django_db
def test_tc02_create_member_ignores_extra_fields(people):
    response = client_for(people["admin_a"]).post(
        MEMBERS, {"user_id": "x_member", "role": "admin", "is_active": False, "is_staff": True,
                  "organization": str(people["bob"].organization_id)}, format="json")
    assert response.status_code == status.HTTP_201_CREATED
    user = User.objects.get(user_id="x_member")
    assert (user.role, user.is_active, user.is_staff) == ("user", True, False)
    assert user.organization_id == people["admin_a"].organization_id


@pytest.mark.django_db
@pytest.mark.parametrize("user_id", ["ab", "bad-id", "alice", ""])
def test_tc02_create_member_invalid(people, user_id):
    response = client_for(people["admin_a"]).post(MEMBERS, {"user_id": user_id}, format="json")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "user_id" in response.json()["error"]["details"]


@pytest.mark.django_db
def test_i636_create_member_race_is_400(people, caplog):
    """I636 TC-04（F4）: 存在の確認の後に同じ ID の行ができても、500 でなく重複の 400"""
    org_b = people["bob"].organization
    real = MemberCreateSerializer.validate_user_id

    def racing(self, value):
        value = real(self, value)
        _user(value, org_b)  # 確認と作成の間に、別の組織で同じ ID が作られた
        return value

    with mock.patch.object(MemberCreateSerializer, "validate_user_id", racing), \
            caplog.at_level(logging.INFO, logger="accounts.registration_links"):
        response = client_for(people["admin_a"]).post(MEMBERS, {"user_id": "racer"}, format="json")
    assert response.status_code == status.HTTP_400_BAD_REQUEST, response.content
    assert sub_message(response) == DUPLICATE_USER_ID
    assert list(User.objects.filter(user_id="racer").values_list("organization_id", flat=True)) == [org_b.pk]
    assert "racer" not in caplog.text


@pytest.mark.django_db
@pytest.mark.parametrize("payload,message", [
    ({}, "ユーザーIDを入力してください"),
    ({"user_id": None}, "ユーザーIDを入力してください"),
    ({"user_id": ""}, "ユーザーIDを入力してください"),
    ({"user_id": "ab"}, "ユーザーIDは3文字以上で入力してください"),
    ({"user_id": "a" * 31}, "ユーザーIDは30文字以内で入力してください"),
    ({"user_id": "bad-id"}, "ユーザーIDは半角英数字とアンダースコアのみ使用できます"),
    ({"user_id": ["x"]}, "ユーザーIDは文字で入力してください"),
    ({"user_id": "alice"}, DUPLICATE_USER_ID),
])
def test_i636_create_member_error_messages(people, payload, message):
    """I636 TC-06（F6）: 作成のエラー文はすべて日本語"""
    response = client_for(people["admin_a"]).post(MEMBERS, payload, format="json")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == message


@pytest.mark.django_db
def test_tc02_create_member_forbidden_and_detail_route_is_delete_only(people):
    assert client_for(people["solo"]).post(MEMBERS, {"user_id": "y_y"}, format="json").status_code == 403
    # 詳細の経路は外す（DELETE・本人確認つき・I757）だけ。読む・書き換えるは無い
    detail = f"{MEMBERS}{people['alice'].id}/"
    for method in ("get", "patch", "put"):
        response = getattr(client_for(people["admin_a"]), method)(detail)
        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    assert client_for(people["admin_a"]).delete(detail).status_code == status.HTTP_403_FORBIDDEN
    assert User.objects.filter(pk=people["alice"].pk).exists()


# ------------------------------------------------------------- TC-03 発行 ----
@pytest.mark.django_db
def test_tc03_issue_requires_reauth(people):
    response = issue(people["admin_a"], people["alice"], with_reauth=False)
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_tc03_issue_link(people):
    alice = people["alice"]
    dummy_passkey(alice)
    first_refresh = str(RefreshToken.for_user(alice))
    rotated = client_for().post(REFRESH, {"refresh": str(RefreshToken.for_user(alice))}, format="json")
    assert rotated.status_code == status.HTTP_200_OK, rotated.content
    rotated_refresh = rotated.json()["refresh"]

    before = timezone.now()
    response = issue(people["admin_a"], alice)
    assert response.status_code == status.HTTP_201_CREATED, response.content
    body = response.json()
    token = URL_PATTERN.match(body["url"]).group(1)
    expires_at = datetime.fromisoformat(body["expires_at"])
    assert abs((expires_at - before).total_seconds() - 3600) < 5

    assert Passkey.objects.filter(user=alice).count() == 0
    for refresh in (first_refresh, rotated_refresh):
        assert client_for().post(REFRESH, {"refresh": refresh}, format="json").status_code == 401

    link = RegistrationLink.objects.get(user=alice)
    assert link.token_hash == hashlib.sha256(token.encode()).hexdigest()
    for field in RegistrationLink._meta.concrete_fields:
        assert token not in str(getattr(link, field.attname))
    assert link.issued_by == people["admin_a"]


@pytest.mark.django_db
def test_tc03_issue_again_revokes_previous(people):
    first = issued_token(people["admin_a"], people["alice"])
    second = issued_token(people["admin_a"], people["alice"])
    assert first != second
    links = RegistrationLink.objects.filter(user=people["alice"])
    assert links.count() == 2
    assert links.filter(used_at__isnull=True, revoked_at__isnull=True).count() == 1
    assert link_options(first).status_code == status.HTTP_400_BAD_REQUEST
    assert link_options(second).status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_tc03_issue_targets(people):
    admin = people["admin_a"]
    assert issue(admin, people["bob"]).status_code == status.HTTP_404_NOT_FOUND
    assert issue(admin, people["staff"]).status_code == status.HTTP_404_NOT_FOUND
    response = issue(admin, admin)
    assert response.status_code == status.HTTP_400_BAD_REQUEST and sub_message(response) == CANNOT_TARGET_SELF
    response = issue(admin, people["ghost"])
    assert response.status_code == status.HTTP_400_BAD_REQUEST and sub_message(response) == INACTIVE_TARGET
    assert issue(admin, people["admin_a2"]).status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_tc03_old_passkey_cannot_login_after_issue(people):
    alice = people["alice"]
    authenticator, response = complete(issued_token(people["admin_a"], alice))
    assert response.status_code == status.HTTP_200_OK
    assert passkey_login(authenticator, alice).status_code == status.HTTP_200_OK
    issued_token(people["admin_a"], alice)
    assert passkey_login(authenticator, alice).status_code == status.HTTP_400_BAD_REQUEST


# ------------------------------------------------------- TC-04 失効・失効の表 ----
@pytest.mark.django_db
def test_tc04_revoke(people):
    admin, alice = people["admin_a"], people["alice"]
    token = issued_token(admin, alice)
    path = link_path(MEMBERS, alice)
    assert client_for(admin).delete(path).status_code == status.HTTP_403_FORBIDDEN
    assert client_for(admin).delete(path, **reauth(admin)).status_code == status.HTTP_204_NO_CONTENT
    assert client_for(admin).delete(path, **reauth(admin)).status_code == status.HTTP_204_NO_CONTENT
    response = link_options(token)
    assert response.status_code == status.HTTP_400_BAD_REQUEST and sub_message(response) == LINK_UNUSABLE


@pytest.mark.django_db
def test_tc04_blacklist_app_works(people):
    alice = people["alice"]
    refresh = RefreshToken.for_user(alice)
    response = client_for(alice).post("/api/auth/logout/", {"refresh": str(refresh)}, format="json")
    assert response.status_code == status.HTTP_200_OK
    assert client_for().post(REFRESH, {"refresh": str(refresh)}, format="json").status_code == 401


# ------------------------------------------------------- TC-05 リンクの options ----
@pytest.mark.django_db
def test_tc05_options_ok(people):
    token = issued_token(people["admin_a"], people["alice"])
    response = link_options(token)
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["user_id"] == "alice"
    selection = body["options"]["authenticatorSelection"]
    assert selection["residentKey"] == "required" and selection["userVerification"] == "required"
    assert body["options"]["excludeCredentials"] == []
    assert WebAuthnChallenge.objects.get(pk=body["challenge_id"]).purpose == "link_register"


def _make_unusable(kind, people, token):
    link = RegistrationLink.objects.get(token_hash=hashlib.sha256(token.encode()).hexdigest())
    now = timezone.now()
    if kind == "expired":
        RegistrationLink.objects.filter(pk=link.pk).update(expires_at=now - timedelta(seconds=1))
    elif kind == "used":
        RegistrationLink.objects.filter(pk=link.pk).update(used_at=now)
    elif kind == "revoked":
        RegistrationLink.objects.filter(pk=link.pk).update(revoked_at=now)
    elif kind == "inactive_user":
        User.objects.filter(pk=link.user_id).update(is_active=False)
    elif kind == "inactive_org":
        Organization.objects.filter(pk=people["alice"].organization_id).update(is_active=False)


@pytest.mark.django_db
@pytest.mark.parametrize("kind,reason", [
    ("expired", "expired"), ("used", "used"), ("revoked", "revoked"),
    ("inactive_user", "inactive"), ("inactive_org", "inactive"),
])
def test_tc05_options_unusable(people, kind, reason, caplog):
    token = issued_token(people["admin_a"], people["alice"])
    _make_unusable(kind, people, token)
    with caplog.at_level(logging.WARNING, logger="accounts.registration_links"):
        response = link_options(token)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == LINK_UNUSABLE
    assert f"reason={reason}" in caplog.text


@pytest.mark.django_db
@pytest.mark.parametrize("token", ["short", "A" * 43, "!" * 43, ""])
def test_tc05_options_bad_token(people, token):
    response = link_options(token)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == LINK_UNUSABLE


# ------------------------------------------- I636 TC-02（M2）complete の側の使えないリンク ----
UNUSABLE_KINDS = ["expired", "revoked", "inactive_user", "inactive_org"]


def _assert_complete_rejected(response, alice):
    assert response.status_code == status.HTTP_400_BAD_REQUEST, response.content
    assert sub_message(response) == LINK_UNUSABLE
    assert Passkey.objects.filter(user=alice).count() == 0
    assert RegistrationLink.objects.get(user=alice).used_at is None


def _unusable_after_consume(kind, people, token):
    """challenge を使った直後（1 回目の確かめと鍵つきの引き直しの間）にリンクを使えなくする"""
    real = passkeys.consume_challenge

    def consume_then_break(**kwargs):
        result = real(**kwargs)
        _make_unusable(kind, people, token)
        return result
    return mock.patch.object(passkeys, "consume_challenge", side_effect=consume_then_break)


def _skip_locked_recheck():
    """失敗の注入: 鍵つきの引き直し（lock=True）で、確かめずに行を返す"""
    real = registration_links._usable_link

    def usable(token, *, lock):
        if lock:
            return RegistrationLink.objects.select_related("user__organization").get(
                token_hash=registration_links.hash_token(token))
        return real(token, lock=lock)
    return mock.patch.object(registration_links, "_usable_link", side_effect=usable)


@pytest.mark.django_db
@pytest.mark.parametrize("kind", UNUSABLE_KINDS)
def test_i636_complete_unusable(people, kind):
    alice = people["alice"]
    token = issued_token(people["admin_a"], alice)
    options = link_options(token).json()
    _make_unusable(kind, people, token)
    _, response = complete(token, options=options)
    _assert_complete_rejected(response, alice)


@pytest.mark.django_db
@pytest.mark.parametrize("kind", UNUSABLE_KINDS)
def test_i636_complete_unusable_after_first_check(people, kind):
    alice = people["alice"]
    token = issued_token(people["admin_a"], alice)
    options = link_options(token).json()
    with _unusable_after_consume(kind, people, token):
        _, response = complete(token, options=options)
    _assert_complete_rejected(response, alice)


@pytest.mark.django_db
def test_i636_complete_without_locked_recheck_would_pass(people):
    """上のテストが鍵つきの引き直しを確かめていることの証拠（外すと 200 になる＝上のテストが落ちる）。
    期限切れで確かめる（失効は「使用済みかつ失効」を禁じる DB の制約が別に止めるので、
    引き直しの有無を見分けられない）"""
    token = issued_token(people["admin_a"], people["alice"])
    options = link_options(token).json()
    with _unusable_after_consume("expired", people, token), _skip_locked_recheck():
        _, response = complete(token, options=options)
    assert response.status_code == status.HTTP_200_OK, response.content


@pytest.mark.django_db
def test_i760_complete_locks_user_before_link(people):
    """I760 F1: 登録の完了は利用者の行をリンクの行より先にロックする（組織の解約と同じ順番で行き詰まらない）"""
    token = issued_token(people["admin_a"], people["alice"])
    options = link_options(token).json()
    with CaptureQueriesContext(connection) as queries:
        _, response = complete(token, options=options)
    assert response.status_code == status.HTTP_200_OK, response.content
    locks = [q["sql"] for q in queries.captured_queries if "FOR UPDATE" in q["sql"]]
    first_user = next(i for i, sql in enumerate(locks) if sql.split(" WHERE ")[0].endswith('FROM "users"'))
    first_link = next(i for i, sql in enumerate(locks) if 'FROM "registration_links"' in sql)
    assert first_user < first_link, locks


# ------------------------------------------------------ TC-06 リンクの complete ----
@pytest.mark.django_db
def test_tc06_complete_logs_in(people):
    alice = people["alice"]
    token = issued_token(people["admin_a"], alice)
    second_options = link_options(token).json()  # 2 回目の complete のために先に取っておく
    authenticator, response = complete(token)
    assert response.status_code == status.HTTP_200_OK, response.content
    body = response.json()
    assert set(body) == {"access", "refresh", "user"}
    assert body["user"]["user_id"] == "alice"
    assert Passkey.objects.filter(user=alice).count() == 1
    assert RegistrationLink.objects.get(user=alice).used_at is not None
    assert passkey_login(authenticator, alice).status_code == status.HTTP_200_OK
    _, again = complete(token, options=second_options)
    assert again.status_code == status.HTTP_400_BAD_REQUEST and sub_message(again) == LINK_UNUSABLE
    response = link_options(token)
    assert response.status_code == status.HTTP_400_BAD_REQUEST and sub_message(response) == LINK_UNUSABLE


@pytest.mark.django_db
def test_tc06_complete_rejects_other_challenges(people):
    alice, admin_a2 = people["alice"], people["admin_a2"]
    token = issued_token(people["admin_a"], alice)
    # I619 のログイン済みの登録の challenge（用途 register）
    register_challenge, register_options = passkeys.registration_options(user=alice)
    _, response = complete(token, options={"challenge_id": str(register_challenge.id),
                                           "options": register_options})
    assert response.status_code == status.HTTP_400_BAD_REQUEST and sub_message(response) == VERIFY_FAILED
    # 別の利用者のリンクの challenge
    other_options = link_options(issued_token(people["admin_a"], admin_a2)).json()
    _, response = complete(token, options=other_options)
    assert response.status_code == status.HTTP_400_BAD_REQUEST and sub_message(response) == VERIFY_FAILED
    assert RegistrationLink.objects.get(user=alice).used_at is None


@pytest.mark.django_db
def test_tc06_duplicate_keeps_link_unused(people):
    alice, admin_a2 = people["alice"], people["admin_a2"]
    authenticator, response = complete(issued_token(people["admin_a"], alice))
    assert response.status_code == status.HTTP_200_OK
    token = issued_token(people["admin_a"], admin_a2)
    # alice のパスキーは残っているので、同じ認証器の鍵は重複になる
    _, response = complete(token, authenticator)
    assert response.status_code == status.HTTP_400_BAD_REQUEST and sub_message(response) == DUPLICATE
    assert RegistrationLink.objects.get(user=admin_a2).used_at is None


@pytest.mark.django_db
def test_tc06_reactivated_user(people):
    ghost = people["ghost"]
    ghost.is_active = True
    ghost.save()
    _, response = complete(issued_token(people["admin_a"], ghost))
    assert response.status_code == status.HTTP_200_OK


# ------------------------------------------------------------ TC-07 同時使用 ----
def _rendezvous_in_lock(broken):
    """鍵の中の処理（パスキーの作成）の前で 2 本を待ち合わせる（2 秒で時間切れ）。

    行の鍵があると 2 本目は鍵で待つので待ち合わせは時間切れになり（broken に記録）、1 本目が先に確定する。
    鍵が無いと 2 本とも鍵の中に入って待ち合わせを通る。実行の順に頼らずに、鍵の有無で結果が決まる（I636 L）
    """
    real = passkeys.verify_and_create_passkey
    rendezvous = threading.Barrier(2, timeout=2)

    def wait_then_create(**kwargs):
        try:
            rendezvous.wait()
        except threading.BrokenBarrierError:
            broken.append(True)
        return real(**kwargs)
    return mock.patch.object(passkeys, "verify_and_create_passkey", side_effect=wait_then_create)


@contextlib.contextmanager
def _without_row_lock():
    """失敗の注入: 鍵つきの引き直しと、その前の利用者の行の鍵（I760 F1）を鍵なしにする"""
    real = registration_links._usable_link
    with mock.patch.object(registration_links, "_usable_link",
                           side_effect=lambda token, *, lock: real(token, lock=False)), \
            mock.patch.object(registration_links, "_lock_user_row",
                              side_effect=lambda user: User.objects.filter(pk=user.pk).first()):
        yield


def _complete_twice_at_once(token):
    prepared = []
    for _ in range(2):
        options = link_options(token).json()
        prepared.append((options, SoftAuthenticator().registration_response(options["options"]["challenge"])))
    start = threading.Barrier(2)
    results = []

    def run(options, credential):
        try:
            start.wait()
            response = client_for().post(
                LINK_COMPLETE, {"token": token, "challenge_id": options["challenge_id"],
                                "credential": credential}, format="json")
            results.append(response.status_code)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=run, args=item) for item in prepared]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return sorted(results)


@pytest.mark.django_db(transaction=True)
def test_tc07_concurrent_complete_only_once(people):
    token = issued_token(people["admin_a"], people["alice"])
    broken = []
    with _rendezvous_in_lock(broken):
        results = _complete_twice_at_once(token)
    assert results == [200, 400]
    assert broken, "2 本目が鍵で待たず、待ち合わせが時間切れにならなかった"
    assert Passkey.objects.filter(user=people["alice"]).count() == 1
    assert RegistrationLink.objects.filter(user=people["alice"], used_at__isnull=False).count() == 1


@pytest.mark.django_db(transaction=True)
def test_i636_concurrent_without_row_lock_both_succeed(people):
    """上のテストが行の鍵を確かめていることの証拠（鍵を外すと 2 本とも通る＝上のテストが落ちる）"""
    token = issued_token(people["admin_a"], people["alice"])
    broken = []
    with _rendezvous_in_lock(broken), _without_row_lock():
        results = _complete_twice_at_once(token)
    assert results == [200, 200]
    assert not broken
    assert Passkey.objects.filter(user=people["alice"]).count() == 2


# ---------------------------------------------- TC-08 管理者によるパスキーの扱い ----
@pytest.mark.django_db
def test_tc08_member_passkeys(people):
    admin, alice, bob = people["admin_a"], people["alice"], people["bob"]
    passkey = dummy_passkey(alice, "会社の PC")
    bob_passkey = dummy_passkey(bob)
    response = client_for(admin).get(f"{MEMBERS}{alice.id}/passkeys/")
    assert response.status_code == status.HTTP_200_OK
    assert set(response.json()["results"][0]) == {"id", "name", "created_at", "last_used_at"}
    path = f"{MEMBERS}{alice.id}/passkeys/{passkey.id}/"
    assert client_for(admin).delete(path).status_code == status.HTTP_403_FORBIDDEN
    assert client_for(admin).delete(path, **reauth(admin)).status_code == status.HTTP_204_NO_CONTENT
    assert not Passkey.objects.filter(pk=passkey.pk).exists()

    assert client_for(admin).get(f"{MEMBERS}{bob.id}/passkeys/").status_code == status.HTTP_404_NOT_FOUND
    response = client_for(admin).delete(f"{MEMBERS}{alice.id}/passkeys/{bob_passkey.id}/", **reauth(admin))
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert Passkey.objects.filter(pk=bob_passkey.pk).exists()
    own = dummy_passkey(admin)
    response = client_for(admin).delete(f"{MEMBERS}{admin.id}/passkeys/{own.id}/", **reauth(admin))
    assert response.status_code == status.HTTP_400_BAD_REQUEST and sub_message(response) == CANNOT_TARGET_SELF
    assert client_for(people["solo"]).get(f"{MEMBERS}{alice.id}/passkeys/").status_code == 403


# --------------------------------------------- I636 TC-01（M1）形の違う ID は 404 ----
@pytest.mark.django_db
@pytest.mark.parametrize("passkey_id,from_drf", [("-" * 36, True), ("0" * 36, True), ("g" * 36, False)])
def test_i636_delete_passkey_malformed_id_is_404(people, passkey_id, from_drf):
    admin, alice = people["admin_a"], people["alice"]
    dummy_passkey(alice)
    response = client_for(admin).delete(f"{MEMBERS}{alice.id}/passkeys/{passkey_id}/", **reauth(admin))
    assert response.status_code == status.HTTP_404_NOT_FOUND
    if from_drf:  # URL の形に当たらない値（g）は URL の解決で 404 になり、API のエラーの形ではない
        assert response.json()["error"]["main_message"] == "リソースが見つかりません"
    assert Passkey.objects.filter(user=alice).count() == 1


@pytest.mark.django_db
def test_i636_staff_delete_passkey_malformed_id_is_404(people):
    staff, alice = people["staff"], people["alice"]
    dummy_passkey(alice)
    response = client_for(staff).delete(f"{ADMIN_USERS}{alice.id}/passkeys/{'-' * 36}/", **reauth(staff))
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert Passkey.objects.filter(user=alice).count() == 1


@pytest.mark.django_db
def test_i636_delete_passkey_other_org_member_is_404(people):
    admin, bob = people["admin_a"], people["bob"]
    passkey = dummy_passkey(bob)
    response = client_for(admin).delete(f"{MEMBERS}{bob.id}/passkeys/{passkey.id}/", **reauth(admin))
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert Passkey.objects.filter(user=bob).count() == 1


@pytest.mark.django_db
def test_i636_malformed_member_id_is_404(people):
    response = client_for(people["admin_a"]).get(f"{MEMBERS}{'-' * 36}/passkeys/")
    assert response.status_code == status.HTTP_404_NOT_FOUND


# -------------------------------------------------------------- TC-09 運営 ----
@pytest.mark.django_db
def test_tc09_staff_api(people):
    staff = people["staff"]
    for target in (people["alice"], people["bob"]):
        assert issue(staff, target, ADMIN_USERS, with_reauth=False).status_code == 403
        assert issue(staff, target, ADMIN_USERS).status_code == status.HTTP_201_CREATED
        path = link_path(ADMIN_USERS, target)
        assert client_for(staff).delete(path, **reauth(staff)).status_code == status.HTTP_204_NO_CONTENT
        passkey = dummy_passkey(target)
        response = client_for(staff).get(f"{ADMIN_USERS}{target.id}/passkeys/")
        assert response.status_code == status.HTTP_200_OK and response.json()["count"] == 1
        passkey_path = f"{ADMIN_USERS}{target.id}/passkeys/{passkey.id}/"
        assert client_for(staff).delete(passkey_path).status_code == status.HTTP_403_FORBIDDEN
        assert client_for(staff).delete(passkey_path, **reauth(staff)).status_code == status.HTTP_204_NO_CONTENT


@pytest.mark.django_db
def test_tc09_staff_targets(people):
    staff = people["staff"]
    cases = [(people["root"], STAFF_TARGET), (staff, CANNOT_TARGET_SELF),
             (people["solo"], INDIVIDUAL_TARGET), (people["ghost"], INACTIVE_TARGET)]
    for target, message in cases:
        response = issue(staff, target, ADMIN_USERS)
        assert response.status_code == status.HTTP_400_BAD_REQUEST, target.user_id
        assert sub_message(response) == message
    response = client_for(staff).get(f"{ADMIN_USERS}{people['solo'].id}/passkeys/")
    assert response.status_code == status.HTTP_400_BAD_REQUEST and sub_message(response) == INDIVIDUAL_TARGET
    # 公式の組織の管理者（運営の管理者）は、ひとりで使う人ではないので発行できる（I734 TC-18）
    assert issue(staff, people["op_admin"], ADMIN_USERS).status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_i734_tc19_admin_user_detail_flag(people):
    """運営の利用者の詳細は is_individual_user を返し、organization_is_individual を返さない（I734 TC-19）"""
    staff = people["staff"]
    body = client_for(staff).get(f"{ADMIN_USERS}{people['solo'].id}/").json()
    assert body["is_individual_user"] is True
    assert "organization_is_individual" not in body
    assert client_for(staff).get(f"{ADMIN_USERS}{people['op_admin'].id}/").json()["is_individual_user"] is False


@pytest.mark.django_db
def test_tc09_non_staff_forbidden(people):
    for actor in (people["admin_a"], people["alice"]):
        assert issue(actor, people["alice"], ADMIN_USERS).status_code == status.HTTP_403_FORBIDDEN
        assert client_for(actor).get(f"{ADMIN_USERS}{people['alice'].id}/passkeys/").status_code == 403


# ------------------------------------------------------------- TC-10 コマンド ----
@pytest.mark.django_db
def test_tc10_command(people):
    staff = people["staff"]
    dummy_passkey(staff)
    out = StringIO()
    call_command("issue_registration_link", "staff", stdout=out)
    assert re.search(r"http://localhost:3000/passkey-setup#token=[A-Za-z0-9_-]{43}", out.getvalue())
    assert Passkey.objects.filter(user=staff).count() == 0
    link = RegistrationLink.objects.get(user=staff)
    assert link.issued_by is None and link.used_at is None and link.revoked_at is None
    with pytest.raises(CommandError, match="利用者が見つかりません"):
        call_command("issue_registration_link", "nobody", stdout=StringIO())
    with pytest.raises(CommandError, match=INACTIVE_TARGET):
        call_command("issue_registration_link", "ghost", stdout=StringIO())


# -------------------------------------------------------------- TC-11 ログ ----
@pytest.mark.django_db
def test_tc11_logs_have_no_secrets(people, caplog):
    admin, alice = people["admin_a"], people["alice"]
    passkey = dummy_passkey(alice)
    with caplog.at_level(logging.INFO):
        client_for(admin).delete(f"{MEMBERS}{alice.id}/passkeys/{passkey.id}/", **reauth(admin))
        first = issued_token(admin, alice)
        client_for(admin).delete(link_path(MEMBERS, alice), **reauth(admin))
        link_options(first)
        token = issued_token(admin, alice)
        complete(token)
    text = caplog.text
    for expected in ("registration link issued", "registration link revoked", "registration link used",
                     "passkey deleted by admin"):
        assert expected in text, expected
    for secret in (first, token, hashlib.sha256(token.encode()).hexdigest(), "alice"):
        assert secret not in text


# ------------------------------------------------- TC-13 リンクの土台の確かめ ----
@pytest.mark.parametrize("base,expected", [
    ("https://app.example.com", []),
    ("https://other.example.com", ["accounts.E004"]),
])
def test_tc13_system_check_link_base(settings, base, expected):
    from accounts.checks import check_webauthn_settings

    settings.DEBUG = False
    settings.WEBAUTHN_ALLOWED_ORIGINS = ["https://app.example.com"]
    settings.WEBAUTHN_RP_ID = "app.example.com"
    settings.REGISTRATION_LINK_BASE_URL = base
    assert [error.id for error in check_webauthn_settings(None)] == expected


def test_tc13_empty_origins_do_not_break_settings_loading():
    """パスキーの origin の一覧が空でも、設定の読み込みで落ちない（F3。空は E001 が報告する）"""
    import os
    import subprocess  # nosec B404（テストで manage.py を別のプロセスで動かす）
    import sys
    from pathlib import Path

    env = {**os.environ, "WEBAUTHN_ALLOWED_ORIGINS": "", "FRONTEND_URL": "http://frontend-base.i636.test",
           "DJANGO_SETTINGS_MODULE": "core.settings"}
    env.pop("REGISTRATION_LINK_BASE_URL", None)
    # .env（コンテナでは /app/.env）から REGISTRATION_LINK_BASE_URL を読み直さないよう、子のプロセスの中だけで
    # load_dotenv を止めてから設定を読む（I636 F9。settings.py の `from dotenv import load_dotenv` が
    # 差し替えた関数を読む）
    code = ("import dotenv; dotenv.load_dotenv = lambda *args, **kwargs: False; "
            "import django; django.setup(); from django.conf import settings; "
            "print(repr(settings.WEBAUTHN_ALLOWED_ORIGINS), settings.REGISTRATION_LINK_BASE_URL)")
    result = subprocess.run(  # nosec B603（固定の引数だけ）
        [sys.executable, "-c", code], env=env, cwd=Path(__file__).resolve().parents[2],
        capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[] http://frontend-base.i636.test"


# ---------------------------------------- TC-05 失効した古いトークンが付いていても ----
@pytest.mark.django_db
def test_tc05_stale_token_is_ignored(people):
    """発行で失効した本人のトークンがブラウザに残っていても、リンクの API は 401 にしない"""
    alice = people["alice"]
    token = issued_token(people["admin_a"], alice)
    stale = APIClient()
    stale.credentials(HTTP_AUTHORIZATION="Bearer not-a-valid-token")
    response = stale.post(LINK_OPTIONS, {"token": token}, format="json")
    assert response.status_code == status.HTTP_200_OK
