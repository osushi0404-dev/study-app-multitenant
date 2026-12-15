"""
I759: 組織の会員とひとりの利用者が、設定の画面から自分で退会する（DELETE /api/auth/me/）。

TC-01〜TC-13（docs/tests/open/I759_auto_test.md）に対応。
"""
import logging
from datetime import timedelta
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.http import Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken

from accounts import account_deletion, member_management, passkeys
from accounts.models import Organization, OrganizationCategory, Passkey
from accounts.serializers import LoginResponseSerializer
from accounts.tests.test_I757_remove_member import _learning_records, _problem, dummy_passkey
from problems.models import Problem, QuizAnswer, QuizSession, UserSubjectAccess
from studylogs.models import SpacedRepetitionCard, SpacedRepetitionReview

User = get_user_model()

TEST_PASSWORD = "I759TestPass123!"  # pragma: allowlist secret（テスト用ダミー値）
ME = "/api/auth/me/"
REFRESH = "/api/auth/refresh/"
LOGIN = "/api/auth/login/"

LAST_ADMIN = "ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください"
LAST_ADMIN_NO_DELETION = "ほかに管理者がいないため退会できません"  # 公式の組織など、解約できない組織（I760）
FORBIDDEN = "この操作を実行する権限がありません"


# ---------------------------------------------------------------- 下準備 ----
@pytest.fixture(autouse=True)
def _settings(settings):
    settings.RATELIMIT_ENABLE = False


def _user(name, org, **extra):
    return User.objects.create_user(user_id=name, password=TEST_PASSWORD, organization=org, **extra)


@pytest.fixture
def people(db):
    category = OrganizationCategory.objects.create(name="I759", slug="cat-i759")
    org_a = Organization.objects.create(name="組織A_I759", slug="org-a-i759", category=category)
    org_b = Organization.objects.create(name="組織B_I759", slug="org-b-i759", category=category)
    official = Organization.objects.create(
        name="公式I759", slug="official-i759", category=category, is_official=True)
    return {
        "org_a": org_a,
        "org_b": org_b,
        "admin_a": _user("admin_a", org_a, role="admin"),
        "admin_a2": _user("admin_a2", org_a, role="admin"),
        "alice": _user("alice", org_a),
        "ghost_admin": _user("ghost_admin", org_a, role="admin", is_active=False),
        "admin_b": _user("admin_b", org_b, role="admin"),
        "bob": _user("bob", org_b),
        "solo": _user("solo", official),
        "op_admin": _user("op_admin", official, role="admin"),
        "staff": _user("staff", org_a, role="admin", is_staff=True),
        "root": _user("root", org_a, is_superuser=True),
    }


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    return client


def reauth(user):
    return {"HTTP_X_REAUTH_TOKEN": passkeys.issue_reauth_token(user=user)}


def withdraw_api(user, *, with_reauth=True):
    kw = reauth(user) if with_reauth else {}
    return client_for(user).delete(ME, **kw)


def sub_message(response):
    return response.json()["error"]["sub_message"]


def exists(user):
    return User.objects.filter(pk=user.pk).exists()


def org_active_admins(org):
    return User.objects.filter(organization=org, role="admin", is_active=True,
                               is_staff=False, is_superuser=False).count()


# ---------------------------------------------------- TC-01 一般のメンバー ----
@pytest.mark.django_db
def test_tc01_member_withdraws_and_records_are_deleted(people):
    alice, bob, admin = people["alice"], people["bob"], people["admin_a"]
    problem_a = _problem(people["org_a"], admin)
    problem_b = _problem(people["org_b"], people["admin_b"])
    alice_session = _learning_records(alice, problem_a)
    bob_session = _learning_records(bob, problem_b)
    dummy_passkey(alice)
    dummy_passkey(bob)
    refresh = RefreshToken.for_user(alice)
    access = str(refresh.access_token)
    assert User.objects.count() == 10

    response = withdraw_api(alice)

    assert response.status_code == status.HTTP_204_NO_CONTENT and response.content == b""
    assert not exists(alice)
    assert User.objects.count() == 9
    assert Passkey.objects.filter(user_id=alice.pk).count() == 0
    assert QuizSession.objects.filter(user_id=alice.pk).count() == 0
    assert QuizAnswer.objects.filter(session_id=alice_session.pk).count() == 0
    assert SpacedRepetitionCard.objects.filter(user_id=alice.pk).count() == 0
    assert SpacedRepetitionReview.objects.filter(user_id=alice.pk).count() == 0
    assert UserSubjectAccess.objects.filter(user_id=alice.pk).count() == 0
    # ほかの組織の人の物は消えない（AC8）
    assert Passkey.objects.filter(user=bob).count() == 1
    assert QuizSession.objects.filter(user=bob).count() == 1
    assert QuizAnswer.objects.filter(session=bob_session).count() == 1
    assert SpacedRepetitionCard.objects.filter(user=bob).count() == 1
    assert SpacedRepetitionReview.objects.filter(user=bob).count() == 1
    assert UserSubjectAccess.objects.filter(user=bob).count() == 1
    # 組織の問題は残る
    problem_a.refresh_from_db()
    assert problem_a.created_by_id == admin.pk
    assert Problem.objects.filter(pk=problem_b.pk).exists()
    # もう入れない
    assert APIClient().post(REFRESH, {"refresh": str(refresh)}, format="json").status_code == 401
    assert APIClient().get(ME, HTTP_AUTHORIZATION=f"Bearer {access}").status_code == 401
    login = APIClient().post(LOGIN, {"email": "alice", "password": TEST_PASSWORD}, format="json")
    assert login.status_code != status.HTTP_200_OK
    assert "access" not in login.json()


# ------------------------------------------------- TC-02 ひとりの利用者 ----
@pytest.mark.django_db
def test_tc02_individual_user_withdraws(people):
    response = withdraw_api(people["solo"])
    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert not exists(people["solo"])
    assert exists(people["op_admin"])


# ------------------------------------- TC-03 ほかに管理者がいる管理者 ----
@pytest.mark.django_db
def test_tc03_admin_with_other_admin_withdraws(people):
    admin = people["admin_a"]
    problem = _problem(people["org_a"], admin)

    response = withdraw_api(admin)

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert not exists(admin)
    problem.refresh_from_db()
    assert problem.created_by_id is None
    assert User.objects.get(pk=people["admin_a2"].pk).role == "admin"


# ------------------------------------------------- TC-04 最後の管理者 ----
@pytest.mark.django_db
@pytest.mark.parametrize("name, message", [("admin_b", LAST_ADMIN), ("op_admin", LAST_ADMIN_NO_DELETION)])
def test_tc04_last_admin_cannot_withdraw(people, name, message):
    target = people[name]
    response = withdraw_api(target)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == message
    assert User.objects.get(pk=target.pk).role == "admin"


@pytest.mark.django_db
def test_tc04c_inactive_and_staff_admins_do_not_count(people):
    """組織 A に残るのが無効の管理者と運営だけなら、admin_a は最後の管理者"""
    User.objects.filter(pk=people["admin_a2"].pk).update(role="user")
    admin = User.objects.get(pk=people["admin_a"].pk)

    response = withdraw_api(admin)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == LAST_ADMIN
    assert User.objects.get(pk=admin.pk).role == "admin"


# --------------------------------------------------------- TC-05 運営 ----
@pytest.mark.django_db
@pytest.mark.parametrize("name", ["staff", "root"])
def test_tc05_staff_cannot_withdraw(people, name):
    response = withdraw_api(people[name])
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert sub_message(response) == FORBIDDEN
    assert exists(people[name])


# ---------------------------------------------- TC-06 断られる呼び出し ----
@pytest.mark.django_db
def test_tc06_rejected_calls(people):
    alice, bob = people["alice"], people["bob"]

    assert APIClient().delete(ME).status_code == status.HTTP_401_UNAUTHORIZED

    no_reauth = withdraw_api(alice, with_reauth=False)
    assert no_reauth.status_code == 403 and sub_message(no_reauth) == FORBIDDEN

    with mock.patch("django.utils.timezone.now", return_value=timezone.now() - timedelta(minutes=6)):
        stale = reauth(alice)
    old = client_for(alice).delete(ME, **stale)
    assert old.status_code == 403 and sub_message(old) == FORBIDDEN

    others = client_for(alice).delete(ME, **reauth(bob))
    assert others.status_code == 403 and sub_message(others) == FORBIDDEN

    assert exists(alice) and exists(bob)


# ------------------------------------------------------------ TC-07 印 ----
@pytest.mark.django_db
def test_tc07_withdrawal_block_in_me(people):
    expected = {
        "alice": None, "solo": None, "admin_a": None, "admin_b": "last_admin",
        "op_admin": "last_admin", "staff": "staff", "root": "staff",
    }
    for name, block in expected.items():
        body = client_for(people[name]).get(ME).json()
        assert body["withdrawal_block"] == block, name

    User.objects.filter(pk=people["admin_a2"].pk).update(role="user")
    admin = User.objects.get(pk=people["admin_a"].pk)
    assert client_for(admin).get(ME).json()["withdrawal_block"] == "last_admin"

    login_body = LoginResponseSerializer({"access": "a", "refresh": "r", "user": admin}).data
    assert login_body["user"]["withdrawal_block"] == "last_admin"


# --------------------------------------------- TC-08 ロックの後の確かめ直し ----
@pytest.mark.django_db
def test_tc08_concurrent_last_admins(people):
    """(1) 2 人の管理者の後の方は、ロックの後に数え直して 400（管理者が 0 人にならない）"""
    stale_admin_a = User.objects.get(pk=people["admin_a"].pk)
    assert withdraw_api(people["admin_a2"]).status_code == status.HTTP_204_NO_CONTENT

    with pytest.raises(ValidationError) as excinfo:
        account_deletion.withdraw(user=stale_admin_a)

    assert LAST_ADMIN in str(excinfo.value.detail)
    assert exists(stale_admin_a)
    assert org_active_admins(people["org_a"]) == 1


@pytest.mark.django_db
def test_tc08_already_deleted(people):
    """(2) 受け付けの後に消えていた本人は 404"""
    stale = User.objects.get(pk=people["admin_a"].pk)
    User.objects.filter(pk=stale.pk).delete()
    with pytest.raises(Http404):
        account_deletion.withdraw(user=stale)


@pytest.mark.django_db
def test_tc08_became_staff(people):
    """(3) 受け付けの後に運営になった本人は止める"""
    stale = User.objects.get(pk=people["alice"].pk)
    User.objects.filter(pk=stale.pk).update(is_staff=True)
    with pytest.raises(PermissionDenied):
        account_deletion.withdraw(user=stale)
    assert exists(stale)


@pytest.mark.django_db
def test_tc08_became_admin(people):
    """(4) 受け付けの後に管理者になった本人は、ほかの管理者の行もロックして数え直す"""
    stale_bob = User.objects.get(pk=people["bob"].pk)
    User.objects.filter(pk=stale_bob.pk).update(role="admin")
    account_deletion.withdraw(user=stale_bob)
    assert not exists(stale_bob)

    carol = _user("carol", people["org_b"])
    User.objects.filter(pk=carol.pk).update(role="admin")
    User.objects.filter(pk=people["admin_b"].pk).delete()
    with pytest.raises(ValidationError):
        account_deletion.withdraw(user=carol)
    assert exists(carol)


@pytest.mark.django_db
def test_tc08b_without_relock_last_admin_is_deleted(people):
    """失敗の注入: ロックの後に読み直さない（呼ぶ前の物を返す）と、組織 A の管理者が 0 人になる（V1）"""
    stale_admin_a = User.objects.get(pk=people["admin_a"].pk)
    stale_admin_a2 = User.objects.get(pk=people["admin_a2"].pk)
    assert withdraw_api(people["admin_a2"]).status_code == status.HTTP_204_NO_CONTENT

    with mock.patch.object(account_deletion, "_lock_withdrawal_rows",
                           return_value=[stale_admin_a, stale_admin_a2]):
        account_deletion.withdraw(user=stale_admin_a)

    assert not exists(stale_admin_a)
    assert org_active_admins(people["org_a"]) == 0


# --------------------------------------------------------- TC-09 ログ ----
@pytest.mark.django_db
def test_tc09_log_has_no_personal_info(people, caplog):
    solo = people["solo"]
    with caplog.at_level(logging.INFO, logger="accounts.account_deletion"):
        assert withdraw_api(solo).status_code == status.HTTP_204_NO_CONTENT
    lines = [r.getMessage() for r in caplog.records if r.name == "accounts.account_deletion"]
    assert lines == [f"account withdrawn user_id={solo.pk}"]
    assert all("solo" not in line for line in lines)


# ------------------------------------------- TC-10 ほかのメソッドは今のまま ----
@pytest.mark.django_db
def test_tc10_get_and_patch_unchanged(people):
    alice = people["alice"]
    got = client_for(alice).get(ME)
    assert got.status_code == 200 and got.json()["user_id"] == "alice"
    patched = client_for(alice).patch(ME, {"email": "alice-i759@example.com"}, format="json")
    assert patched.status_code == 200
    assert User.objects.get(pk=alice.pk).email == "alice-i759@example.com"


# --------------------------------------------- TC-11 delete_account の atomic ----
@pytest.mark.django_db
def test_tc11_delete_account_is_atomic(people):
    alice = people["alice"]
    RefreshToken.for_user(alice)
    before = BlacklistedToken.objects.count()

    with mock.patch.object(User, "delete", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError):
            account_deletion.delete_account(user=alice)

    assert BlacklistedToken.objects.count() == before
    assert exists(alice)


# ---------------------------------------- TC-12 確かめ直しの運営の条件 ----
@pytest.mark.django_db
def test_tc12_lock_recheck_rejects_staff_target(people):
    admin = people["admin_a"]
    stale_alice = User.objects.get(pk=people["alice"].pk)
    User.objects.filter(pk=stale_alice.pk).update(is_staff=True)

    with pytest.raises(Http404):
        account_deletion.remove_member(actor=admin, target=stale_alice)
    with pytest.raises(Http404):
        member_management.change_role(actor=admin, target=stale_alice, role="admin")

    assert exists(stale_alice)
    assert User.objects.get(pk=stale_alice.pk).role == "user"
