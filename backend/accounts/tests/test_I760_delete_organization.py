"""
I760: 組織の管理者が、設定の画面から組織を解約する（DELETE /api/organization/）。

TC-01〜TC-09（docs/tests/open/I760_auto_test.md）に対応。退会の理由の文（TC-09）は test_I759_withdraw.py にもある
"""
import logging
from datetime import timedelta
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.http import Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken

from accounts import account_deletion, passkeys
from accounts.models import Organization, OrganizationCategory, Passkey, RegistrationLink
from accounts.registration_links import hash_token
from accounts.tests.test_I757_remove_member import _learning_records, _problem, dummy_passkey
from problems.models import (
    Choice, MediaAsset, MediaAssetContent, Problem, ProblemMediaAsset, QuizAnswer, QuizSession, Subject,
    UserSubjectAccess,
)
from studylogs.models import SpacedRepetitionCard

User = get_user_model()

TEST_PASSWORD = "I760TestPass123!"  # pragma: allowlist secret（テスト用ダミー値）
ORG = "/api/organization/"
ME = "/api/auth/me/"
REFRESH = "/api/auth/refresh/"
LOGIN = "/api/auth/login/"

FORBIDDEN = "この操作を実行する権限がありません"
ORG_HAS_OPERATOR = "運営のアカウントが所属しているため、この組織は解約できません"
LOGIN_FAILED = "ユーザーIDまたはパスワードが正しくありません。"
LAST_ADMIN = "ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください"
LAST_ADMIN_NO_DELETION = "ほかに管理者がいないため退会できません"


# ---------------------------------------------------------------- 下準備 ----
@pytest.fixture(autouse=True)
def _settings(settings):
    settings.RATELIMIT_ENABLE = False


def _user(name, org, **extra):
    return User.objects.create_user(user_id=name, password=TEST_PASSWORD, organization=org, **extra)


def _contents(org, admin, member):
    """科目・問題（選択肢 2）・画像（中身つき）と紐づけ・学習の記録・パスキー・登録用リンクを 1 組作る"""
    problem = _problem(org, admin)
    asset = MediaAsset.objects.create(
        organization=org, subject=problem.subject, storage_key=f"org/{org.slug}/problem/a.png")
    MediaAssetContent.objects.create(asset=asset, data=b"\x89PNG-I760")
    ProblemMediaAsset.objects.create(
        problem=problem, asset=asset, usage_kind="problem", position=1, organization=org)
    _learning_records(member, problem)
    dummy_passkey(member)
    RegistrationLink.objects.create(
        user=member, issued_by=admin, token_hash=hash_token(f"i760-{org.slug}"),
        expires_at=timezone.now() + timedelta(days=1))


@pytest.fixture
def people(db):
    category = OrganizationCategory.objects.create(name="I760", slug="cat-i760")
    org_a = Organization.objects.create(name="組織A_I760", slug="org-a-i760", type="school", category=category)
    org_b = Organization.objects.create(name="組織B_I760", slug="org-b-i760", type="school", category=category)
    official = Organization.objects.create(
        name="公式I760", slug="official-i760", category=category, is_official=True)
    shared = Organization.objects.create(
        name="共有I760", slug=Organization.SHARED_PERSONAL_SLUG, type=Organization.TYPE_PERSONAL,
        category=category)
    p = {
        "org_a": org_a, "org_b": org_b, "official": official, "shared": shared,
        "admin_a": _user("admin_a", org_a, role="admin"),
        "admin_a2": _user("admin_a2", org_a, role="admin"),
        "alice": _user("alice", org_a),
        "admin_b": _user("admin_b", org_b, role="admin"),
        "bob": _user("bob", org_b),
        "solo": _user("solo", official),
        "op_admin": _user("op_admin", official, role="admin"),
        "shared_admin": _user("shared_admin", shared, role="admin"),
    }
    _contents(org_a, p["admin_a"], p["alice"])
    _contents(org_b, p["admin_b"], p["bob"])
    _contents(official, p["op_admin"], p["solo"])
    return p


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    return client


def reauth(user):
    return {"HTTP_X_REAUTH_TOKEN": passkeys.issue_reauth_token(user=user)}


def delete_api(user, *, with_reauth=True):
    kw = reauth(user) if with_reauth else {}
    return client_for(user).delete(ORG, **kw)


def sub_message(response):
    return response.json()["error"]["sub_message"]


def counts(org):
    """組織の中身を表ごとに数える（組織の id と、組織の人の id で絞る）"""
    user_ids = list(User.objects.filter(organization=org).values_list("pk", flat=True))
    return {
        "Organization": Organization.objects.filter(pk=org.pk).count(),
        "User": len(user_ids),
        "Passkey": Passkey.objects.filter(user_id__in=user_ids).count(),
        "RegistrationLink": RegistrationLink.objects.filter(user_id__in=user_ids).count(),
        "Subject": Subject.objects.filter(organization=org).count(),
        "Problem": Problem.objects.filter(organization=org).count(),
        "Choice": Choice.objects.filter(problem__organization=org).count(),
        "MediaAsset": MediaAsset.objects.filter(organization=org).count(),
        "MediaAssetContent": MediaAssetContent.objects.filter(asset__organization=org).count(),
        "ProblemMediaAsset": ProblemMediaAsset.objects.filter(organization=org).count(),
        "QuizSession": QuizSession.objects.filter(user_id__in=user_ids).count(),
        "QuizAnswer": QuizAnswer.objects.filter(session__user_id__in=user_ids).count(),
        "SpacedRepetitionCard": SpacedRepetitionCard.objects.filter(user_id__in=user_ids).count(),
        "UserSubjectAccess": UserSubjectAccess.objects.filter(user_id__in=user_ids).count(),
    }


def org_intact(org, before):
    return counts(org) == before


def login(user_id):
    return APIClient().post(LOGIN, {"email": user_id, "password": TEST_PASSWORD}, format="json")


# ------------------------------------------------------------ TC-01 解約 ----
@pytest.mark.django_db
def test_tc01_admin_deletes_organization_and_everything_in_it(people):
    org_a = people["org_a"]
    user_ids = [people[n].pk for n in ("admin_a", "admin_a2", "alice")]
    asset_ids = list(MediaAsset.objects.filter(organization=org_a).values_list("pk", flat=True))
    before_b, before_official = counts(people["org_b"]), counts(people["official"])
    assert all(v >= 1 for v in counts(org_a).values())
    sessions = {}
    for name in ("alice", "admin_a2"):
        refresh = RefreshToken.for_user(people[name])
        sessions[name] = (str(refresh), str(refresh.access_token))
    assert login("alice").status_code == status.HTTP_200_OK  # 正しい ID とパスワードの裏付け

    response = delete_api(people["admin_a"])

    assert response.status_code == status.HTTP_204_NO_CONTENT and response.content == b""
    assert not Organization.objects.filter(pk=org_a.pk).exists()
    assert not User.objects.filter(pk__in=user_ids).exists()
    assert Passkey.objects.filter(user_id__in=user_ids).count() == 0
    assert RegistrationLink.objects.filter(user_id__in=user_ids).count() == 0
    assert Subject.objects.filter(organization_id=org_a.pk).count() == 0
    assert Problem.objects.filter(organization_id=org_a.pk).count() == 0
    assert Choice.objects.filter(problem__organization_id=org_a.pk).count() == 0
    assert MediaAsset.objects.filter(pk__in=asset_ids).count() == 0
    assert MediaAssetContent.objects.filter(asset_id__in=asset_ids).count() == 0
    assert ProblemMediaAsset.objects.filter(asset_id__in=asset_ids).count() == 0
    assert QuizSession.objects.filter(user_id__in=user_ids).count() == 0
    assert QuizAnswer.objects.filter(session__user_id__in=user_ids).count() == 0
    assert SpacedRepetitionCard.objects.filter(user_id__in=user_ids).count() == 0
    assert UserSubjectAccess.objects.filter(user_id__in=user_ids).count() == 0
    # ほかの組織・公式の組織の物は 1 つも減らない（AC2）
    assert counts(people["org_b"]) == before_b
    assert counts(people["official"]) == before_official
    # もう入れない（AC1）
    for refresh, access in sessions.values():
        assert APIClient().post(REFRESH, {"refresh": refresh}, format="json").status_code == 401
        assert APIClient().get(ME, HTTP_AUTHORIZATION=f"Bearer {access}").status_code == 401
    after = login("alice")
    assert after.status_code == status.HTTP_400_BAD_REQUEST
    assert LOGIN_FAILED in after.content.decode()


# ----------------------------------------------- TC-02 権限の足りない人 ----
@pytest.mark.django_db
@pytest.mark.parametrize("name", ["alice", "op_admin", "shared_admin"])
def test_tc02_users_who_cannot_manage_are_forbidden(people, name):
    orgs = [people[k] for k in ("org_a", "official", "shared")]
    before = [counts(org) for org in orgs]

    response = delete_api(people[name])

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert sub_message(response) == FORBIDDEN
    assert [counts(org) for org in orgs] == before


# ---------------------------------------------- TC-03 断られる呼び出し ----
@pytest.mark.django_db
def test_tc03_rejected_calls(people):
    admin, org_a = people["admin_a"], people["org_a"]
    before = counts(org_a)

    assert APIClient().delete(ORG).status_code == status.HTTP_401_UNAUTHORIZED

    no_reauth = delete_api(admin, with_reauth=False)
    assert no_reauth.status_code == 403 and sub_message(no_reauth) == FORBIDDEN

    with mock.patch("django.utils.timezone.now", return_value=timezone.now() - timedelta(minutes=6)):
        stale = reauth(admin)
    old = client_for(admin).delete(ORG, **stale)
    assert old.status_code == 403 and sub_message(old) == FORBIDDEN

    others = client_for(admin).delete(ORG, **reauth(people["admin_a2"]))
    assert others.status_code == 403 and sub_message(others) == FORBIDDEN

    assert counts(org_a) == before


# ------------------------------------------------ TC-04 GET・PUT は今のまま ----
@pytest.mark.django_db
def test_tc04_get_and_put_unchanged(people):
    admin, org_a = people["admin_a"], people["org_a"]

    got = client_for(admin).get(ORG)
    assert got.status_code == status.HTTP_200_OK and got.json()["name"] == "組織A_I760"

    body = {"name": "組織A_I760改", "type": "school", "category_id": org_a.category_id}
    put = client_for(admin).put(ORG, body, format="json")
    assert put.status_code == status.HTTP_200_OK
    org_a.refresh_from_db()
    assert org_a.name == "組織A_I760改"


# ------------------------------------------------- TC-05 運営のいる組織 ----
@pytest.mark.django_db
def test_tc05_organization_with_operator_cannot_be_deleted(people):
    org_a = people["org_a"]
    staff = _user("staff", org_a, is_staff=True)
    before = counts(org_a)

    response = delete_api(people["admin_a"])

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == ORG_HAS_OPERATOR
    assert counts(org_a) == before
    assert User.objects.filter(pk=staff.pk).exists()


# ------------------------------------------- TC-06 同時の解約の確かめ直し ----
@pytest.mark.django_db
def test_tc06_second_concurrent_deletion_is_404(people):
    stale_admin = User.objects.get(pk=people["admin_a"].pk)
    assert delete_api(people["admin_a2"]).status_code == status.HTTP_204_NO_CONTENT

    with pytest.raises(Http404):
        account_deletion.delete_organization(actor=stale_admin)
    assert not Organization.objects.filter(pk=people["org_a"].pk).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("change", [{"role": "user"}, {"is_active": False}])
def test_tc06_actor_changed_after_request_is_404(people, change):
    org_b = people["org_b"]
    stale_admin = User.objects.get(pk=people["admin_b"].pk)  # role="admin"・is_active=True のまま
    User.objects.filter(pk=stale_admin.pk).update(**change)
    before = counts(org_b)

    with pytest.raises(Http404):
        account_deletion.delete_organization(actor=stale_admin)
    assert counts(org_b) == before


# ---------------------------------------------- TC-07 失効と削除の atomic ----
@pytest.mark.django_db
def test_tc07_revoke_and_delete_are_atomic(people):
    RefreshToken.for_user(people["alice"])
    blacklisted = BlacklistedToken.objects.count()
    before = counts(people["org_a"])

    with mock.patch.object(Organization, "delete", side_effect=RuntimeError):
        with pytest.raises(RuntimeError):
            account_deletion.delete_organization(actor=people["admin_a"])

    assert BlacklistedToken.objects.count() == blacklisted
    assert counts(people["org_a"]) == before


# ------------------------------------------------------ TC-08 ログ ----
@pytest.mark.django_db
def test_tc08_log_has_no_personal_info(people, caplog):
    org_pk, admin = people["org_a"].pk, people["admin_a"]
    with caplog.at_level(logging.INFO, logger="accounts.account_deletion"):
        assert delete_api(admin).status_code == status.HTTP_204_NO_CONTENT

    lines = [r.getMessage() for r in caplog.records if r.name == "accounts.account_deletion"]
    assert lines == [f"organization deleted organization_id={org_pk} deleted_by={admin.pk} members=3"]
    text = " ".join(lines)
    for secret in ("組織A_I760", "admin_a", "alice", "@"):
        assert secret not in text


# ------------------------------------------- TC-09 退会の理由の文の出し分け ----
@pytest.mark.django_db
@pytest.mark.parametrize("name, message", [
    ("admin_b", LAST_ADMIN), ("op_admin", LAST_ADMIN_NO_DELETION), ("shared_admin", LAST_ADMIN_NO_DELETION),
])
def test_tc09_last_admin_withdrawal_message(people, name, message):
    response = client_for(people[name]).delete(ME, **reauth(people[name]))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == message
    assert User.objects.filter(pk=people[name].pk, role="admin").exists()
