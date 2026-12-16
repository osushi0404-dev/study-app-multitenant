"""
I758: 組織の管理者が、メンバー管理から自分以外のメンバーを管理者にする・管理者をメンバーに戻す。

TC-01〜TC-09（docs/tests/open/I758_auto_test.md）に対応。
"""
import logging
import uuid
from datetime import timedelta
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.http import Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts import member_management, passkeys
from accounts.models import Organization, OrganizationCategory

User = get_user_model()

TEST_PASSWORD = "I758TestPass123!"  # pragma: allowlist secret（テスト用ダミー値）
MEMBERS = "/api/members/"

CANNOT_TARGET_SELF = "自分あてには操作できません。ほかの管理者か運営に依頼してください"
# 403 の文は共通のエラーの形（core.exceptions）が 1 つにそろえる（I757 と同じ）
FORBIDDEN = "この操作を実行する権限がありません"
ROLE_REQUIRED = "役割を指定してください"
ROLE_INVALID = "役割は admin か user で指定してください"


# ---------------------------------------------------------------- 下準備 ----
@pytest.fixture(autouse=True)
def _settings(settings):
    settings.RATELIMIT_ENABLE = False


def _user(name, org, **extra):
    return User.objects.create_user(user_id=name, password=TEST_PASSWORD, organization=org, **extra)


@pytest.fixture
def people(db):
    category = OrganizationCategory.objects.create(name="I758", slug="cat-i758")
    org_a = Organization.objects.create(name="組織A_I758", slug="org-a-i758", category=category)
    org_b = Organization.objects.create(name="組織B_I758", slug="org-b-i758", category=category)
    official = Organization.objects.create(
        name="公式I758", slug="official-i758", category=category, is_official=True)
    return {
        "org_a": org_a,
        "org_b": org_b,
        "admin_a": _user("admin_a", org_a, role="admin"),
        "admin_a2": _user("admin_a2", org_a, role="admin"),
        "alice": _user("alice", org_a),
        "ghost": _user("ghost", org_a, is_active=False),
        "admin_b": _user("admin_b", org_b, role="admin"),
        "bob": _user("bob", org_b),
        "solo": _user("solo", official),
        "op_admin": _user("op_admin", official, role="admin"),
        "staff": _user("staff", org_a, is_staff=True, role="admin"),
    }


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    return client


def reauth(user):
    return {"HTTP_X_REAUTH_TOKEN": passkeys.issue_reauth_token(user=user)}


def change(actor, target_id, body, *, with_reauth=True):
    kw = reauth(actor) if with_reauth else {}
    return client_for(actor).patch(f"{MEMBERS}{target_id}/role/", body, format="json", **kw)


def role_of(user):
    return User.objects.get(pk=user.pk).role


def sub_message(response):
    return response.json()["error"]["sub_message"]


def details(response):
    return response.json()["error"]["details"]


# ---------------------------------------------------- TC-01 役割を変える ----
@pytest.mark.django_db
def test_tc01_promote_then_demote(people):
    admin, alice = people["admin_a"], people["alice"]
    promoted = change(admin, alice.id, {"role": "admin"})
    assert promoted.status_code == status.HTTP_200_OK
    body = promoted.json()
    assert body["role"] == "admin"
    assert body["id"] == str(alice.id)
    assert body["user_id"] == "alice"
    assert body["is_self"] is False
    assert "passkey_count" in body and "registration_link_expires_at" in body
    assert role_of(alice) == "admin"

    demoted = change(admin, alice.id, {"role": "user"})
    assert demoted.status_code == status.HTTP_200_OK
    assert demoted.json()["role"] == "user"
    assert role_of(alice) == "user"
    assert User.objects.get(pk=alice.pk).organization_id == people["org_a"].pk


@pytest.mark.django_db
def test_tc01b_other_admin_inactive_and_same_role(people):
    admin = people["admin_a"]
    assert change(admin, people["admin_a2"].id, {"role": "user"}).status_code == 200
    assert role_of(people["admin_a2"]) == "user"
    assert change(admin, people["ghost"].id, {"role": "admin"}).status_code == 200
    assert role_of(people["ghost"]) == "admin"

    alice = people["alice"]
    before = User.objects.get(pk=alice.pk).updated_at
    assert change(admin, alice.id, {"role": "user"}).status_code == 200
    after = User.objects.get(pk=alice.pk)
    assert after.role == "user" and after.updated_at == before  # 同じ役割では書き換えない


# --------------------------------------- TC-02 管理の API が使える・使えない ----
@pytest.mark.django_db
def test_tc02_admin_apis_follow_role_with_same_token(people):
    admin, alice = people["admin_a"], people["alice"]
    token = str(RefreshToken.for_user(alice).access_token)  # 変える前に作り、使い回す
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def admin_calls(name):
        return (client.get("/api/problems/").status_code,
                client.get(MEMBERS).status_code,
                client.post("/api/subjects/", {"name": name, "description": ""}, format="json").status_code)

    assert admin_calls("I758科目") == (403, 403, 403)
    assert change(admin, alice.id, {"role": "admin"}).status_code == 200
    assert admin_calls("I758科目2") == (200, 200, 201)
    assert change(admin, alice.id, {"role": "user"}).status_code == 200
    assert admin_calls("I758科目3") == (403, 403, 403)


# ------------------------------------------------- TC-03 組織の外 ----
@pytest.mark.django_db
def test_tc03_cannot_change_outside_own_org(people):
    admin = people["admin_a"]
    for target_id in (people["bob"].id, people["solo"].id, people["staff"].id, uuid.uuid4()):
        assert change(admin, target_id, {"role": "admin"}).status_code == status.HTTP_404_NOT_FOUND
    assert role_of(people["bob"]) == "user"
    assert role_of(people["solo"]) == "user"
    assert role_of(people["staff"]) == "admin"


# ------------------------------------------------------- TC-04 自分 ----
@pytest.mark.django_db
def test_tc04_cannot_change_self(people):
    admin = people["admin_a"]
    response = change(admin, admin.id, {"role": "user"})
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == CANNOT_TARGET_SELF
    assert role_of(admin) == "admin"


# --------------------------------------------------- TC-05 入力の誤り ----
@pytest.mark.django_db
def test_tc05_invalid_input(people):
    admin, alice = people["admin_a"], people["alice"]
    for body, message in (({}, ROLE_REQUIRED), ({"role": None}, ROLE_REQUIRED), ({"role": "owner"}, ROLE_INVALID)):
        response = change(admin, alice.id, body)
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert message in str(details(response)["role"])
        assert role_of(alice) == "user"

    extra = change(admin, alice.id, {"role": "admin", "is_staff": True, "organization": people["org_b"].pk})
    assert extra.status_code == 200
    after = User.objects.get(pk=alice.pk)
    assert after.role == "admin" and after.is_staff is False and after.organization_id == people["org_a"].pk

    # 範囲の外の人には、入力の誤りより先に 404 を返す（ほかの組織の人の有無を探らせない）
    assert change(admin, people["bob"].id, {"role": "owner"}).status_code == status.HTTP_404_NOT_FOUND


# ------------------------------------------- TC-06 変えられない人と形 ----
@pytest.mark.django_db
def test_tc06_forbidden(people):
    admin, alice, ghost, solo = people["admin_a"], people["alice"], people["ghost"], people["solo"]
    assert APIClient().patch(f"{MEMBERS}{alice.id}/role/", {"role": "admin"},
                             format="json").status_code == status.HTTP_401_UNAUTHORIZED

    by_member = change(alice, ghost.id, {"role": "admin"})
    assert by_member.status_code == 403 and sub_message(by_member) == FORBIDDEN
    by_official = change(people["op_admin"], solo.id, {"role": "admin"})
    assert by_official.status_code == 403 and sub_message(by_official) == FORBIDDEN

    no_reauth = change(admin, alice.id, {"role": "admin"}, with_reauth=False)
    assert no_reauth.status_code == 403 and sub_message(no_reauth) == FORBIDDEN
    with mock.patch("django.utils.timezone.now", return_value=timezone.now() - timedelta(minutes=6)):
        old = passkeys.issue_reauth_token(user=admin)
    stale = client_for(admin).patch(f"{MEMBERS}{alice.id}/role/", {"role": "admin"}, format="json",
                                    HTTP_X_REAUTH_TOKEN=old)
    assert stale.status_code == 403 and sub_message(stale) == FORBIDDEN

    assert role_of(alice) == "user" and role_of(ghost) == "user" and role_of(solo) == "user"


# --------------------------------------------- TC-07 ほかのメソッド ----
@pytest.mark.django_db
def test_tc07_other_methods_not_allowed(people):
    admin, alice = people["admin_a"], people["alice"]
    url = f"{MEMBERS}{alice.id}/role/"
    for method in ("get", "post", "put", "delete"):
        response = getattr(client_for(admin), method)(url, {"role": "admin"}, format="json", **reauth(admin))
        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED, method
    assert role_of(alice) == "user"


# ------------------------------------- TC-08 ロックの後の確かめ直し ----
@pytest.mark.django_db
def test_tc08_mutual_demotion_keeps_one_admin(people):
    stale_admin_a = User.objects.get(pk=people["admin_a"].pk)  # 戻される前に受け付けた側の物
    admin_a2 = people["admin_a2"]
    assert change(admin_a2, stale_admin_a.id, {"role": "user"}).status_code == 200

    with pytest.raises(Http404):
        member_management.change_role(actor=stale_admin_a, target=admin_a2, role="user")
    assert role_of(admin_a2) == "admin"


@pytest.mark.django_db
def test_tc08_actor_inactivated_after_accepting(people):
    stale_admin = User.objects.get(pk=people["admin_a"].pk)
    User.objects.filter(pk=stale_admin.pk).update(is_active=False)
    with pytest.raises(Http404):
        member_management.change_role(actor=stale_admin, target=people["alice"], role="admin")
    assert role_of(people["alice"]) == "user"


@pytest.mark.django_db
def test_tc08_actor_removed_after_accepting(people):
    stale_admin = User.objects.get(pk=people["admin_a"].pk)
    admin_a2 = people["admin_a2"]
    assert client_for(admin_a2).delete(f"{MEMBERS}{stale_admin.id}/", **reauth(admin_a2)).status_code == 204
    with pytest.raises(Http404):
        member_management.change_role(actor=stale_admin, target=people["alice"], role="admin")
    assert role_of(people["alice"]) == "user"


@pytest.mark.django_db
def test_tc08b_weakened_recheck_lets_admins_reach_zero(people):
    """TC-08 の失敗の注入を常設にする: 確かめ直しを外した写しでは、組織 A の管理者が 0 人になる"""
    def weak(*, actor, target):
        locked = {u.pk: u for u in User.objects.select_for_update()
                  .filter(pk__in=[actor.pk, target.pk]).order_by("pk")}
        target_now = locked.get(target.pk)
        if target_now is None:
            raise Http404
        return target_now

    stale_admin_a = User.objects.get(pk=people["admin_a"].pk)
    admin_a2 = people["admin_a2"]
    assert change(admin_a2, stale_admin_a.id, {"role": "user"}).status_code == 200
    with mock.patch.object(member_management, "lock_manageable_target", weak):
        member_management.change_role(actor=stale_admin_a, target=admin_a2, role="user")
    assert role_of(admin_a2) == "user"
    assert not User.objects.filter(organization=people["org_a"], role="admin", is_staff=False).exists()


# ------------------------------------------------------- TC-09 ログ ----
@pytest.mark.django_db
def test_tc09_log_has_ids_only(people, caplog):
    admin, alice = people["admin_a"], people["alice"]
    alice.email = "alice_i758@example.com"
    alice.save(update_fields=["email"])
    with caplog.at_level(logging.INFO, logger="accounts.member_management"):
        assert change(admin, alice.id, {"role": "admin"}).status_code == 200
    lines = [r.getMessage() for r in caplog.records if r.name == "accounts.member_management"]
    assert lines == [f"member role changed user_id={alice.pk} role=admin changed_by={admin.pk}"]
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "alice_i758@example.com" not in text
    assert "user_id=alice " not in text
