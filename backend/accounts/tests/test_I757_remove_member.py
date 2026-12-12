"""
I757: 組織の管理者が、メンバー管理から自分以外のメンバーを組織から外す（アカウントを消す）。

TC-01〜TC-09（docs/tests/open/I757_auto_test.md）に対応。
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
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken

from accounts import account_deletion, passkeys
from accounts.models import Organization, OrganizationCategory, Passkey, RegistrationLink
from accounts.tests.test_I620_registration_links import complete, issued_token, passkey_login
from problems.models import Choice, Problem, QuizAnswer, QuizSession, Subject, UserSubjectAccess
from studylogs.models import SpacedRepetitionCard, SpacedRepetitionReview

User = get_user_model()

TEST_PASSWORD = "I757TestPass123!"  # pragma: allowlist secret（テスト用ダミー値）
ORIGIN = "http://localhost:3000"
MEMBERS = "/api/members/"
REFRESH = "/api/auth/refresh/"
ME = "/api/auth/me/"

CANNOT_TARGET_SELF = "自分あてには操作できません。ほかの管理者か運営に依頼してください"
# 403 の文は共通のエラーの形（core.exceptions）が 1 つにそろえる。権限の不足と本人確認の不足は、
# 呼ぶ人（管理できる人か）と印の有無の組み合わせで見分ける
FORBIDDEN = "この操作を実行する権限がありません"


# ---------------------------------------------------------------- 下準備 ----
@pytest.fixture(autouse=True)
def _settings(settings):
    settings.RATELIMIT_ENABLE = False
    settings.WEBAUTHN_RP_ID = "localhost"
    settings.WEBAUTHN_ALLOWED_ORIGINS = [ORIGIN]
    settings.REGISTRATION_LINK_BASE_URL = ORIGIN


def _user(name, org, **extra):
    return User.objects.create_user(user_id=name, password=TEST_PASSWORD, organization=org, **extra)


@pytest.fixture
def people(db):
    category = OrganizationCategory.objects.create(name="I757", slug="cat-i757")
    org_a = Organization.objects.create(name="組織A_I757", slug="org-a-i757", category=category)
    org_b = Organization.objects.create(name="組織B_I757", slug="org-b-i757", category=category)
    official = Organization.objects.create(
        name="公式I757", slug="official-i757", category=category, is_official=True)
    return {
        "org_a": org_a,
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


def remove(actor, target_id, *, with_reauth=True):
    kw = reauth(actor) if with_reauth else {}
    return client_for(actor).delete(f"{MEMBERS}{target_id}/", **kw)


def sub_message(response):
    return response.json()["error"]["sub_message"]


def _problem(org, created_by):
    subject = Subject.objects.get_or_create(
        organization=org, slug=f"subj-i757-{org.slug}", defaults={"name": f"科目{org.slug}"})[0]
    problem = Problem.objects.create(
        subject=subject, organization=org, created_by=created_by, question="I757問題",
        problem_type="single", difficulty=1, explanation="I757解説")
    Choice.objects.create(problem=problem, text="正", is_correct=True, order=1)
    Choice.objects.create(problem=problem, text="誤", is_correct=False, order=2)
    return problem


def _learning_records(user, problem):
    """クイズの回（回答 1 つ）・間隔反復のカード（復習 1 つ）・学ぶ科目の割り当てを 1 組作る"""
    session = QuizSession.objects.create(user=user, subject=problem.subject, is_active=False)
    QuizAnswer.objects.create(session=session, problem=problem, is_correct=True)
    card = SpacedRepetitionCard.objects.create(
        user=user, problem=problem, next_review_date=timezone.now() - timedelta(days=1))
    SpacedRepetitionReview.objects.create(
        card=card, user=user, problem=problem, quality_score=4, response_time_seconds=10,
        is_correct=True, previous_ease_factor=2.5, previous_interval=1, previous_repetition_count=0,
        new_ease_factor=2.5, new_interval=1, new_repetition_count=1, next_review_date=timezone.now())
    UserSubjectAccess.objects.create(user=user, subject=problem.subject)
    return session


def dummy_passkey(user):
    return Passkey.objects.create(user=user, credential_id=uuid.uuid4().bytes, public_key=b"\x00", name="ダミー")


# ------------------------------------------------------------ TC-01 外す ----
@pytest.mark.django_db
def test_tc01_remove_member_deletes_account_and_records(people):
    admin, alice = people["admin_a"], people["alice"]
    problem = _problem(people["org_a"], admin)
    session = _learning_records(alice, problem)
    dummy_passkey(alice)
    issued_token(admin, alice)  # 開いた登録用リンク（発行はパスキーを消すので、後にもう 1 つ付ける）
    dummy_passkey(alice)
    assert RegistrationLink.objects.filter(user=alice).count() == 1
    subjects, problems = Subject.objects.count(), Problem.objects.count()

    response = remove(admin, alice.id)

    assert response.status_code == status.HTTP_204_NO_CONTENT and response.content == b""
    assert not User.objects.filter(pk=alice.pk).exists()
    assert Passkey.objects.filter(user_id=alice.pk).count() == 0
    assert RegistrationLink.objects.filter(user_id=alice.pk).count() == 0
    assert QuizSession.objects.filter(user_id=alice.pk).count() == 0
    assert QuizAnswer.objects.filter(session_id=session.pk).count() == 0
    assert SpacedRepetitionCard.objects.filter(user_id=alice.pk).count() == 0
    assert SpacedRepetitionReview.objects.filter(user_id=alice.pk).count() == 0
    assert UserSubjectAccess.objects.filter(user_id=alice.pk).count() == 0
    for name in ("admin_a", "admin_a2", "ghost"):
        assert User.objects.filter(pk=people[name].pk).exists()
    assert (Subject.objects.count(), Problem.objects.count()) == (subjects, problems)


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["admin_a2", "ghost"])
def test_tc01b_remove_other_admin_and_inactive_member(people, name):
    response = remove(people["admin_a"], people[name].id)
    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert not User.objects.filter(pk=people[name].pk).exists()
    assert User.objects.filter(pk=people["admin_a"].pk).exists()


# ---------------------------------------------- TC-02 外した後は入れない ----
def _removed_alice_credentials(people):
    admin, alice = people["admin_a"], people["alice"]
    authenticator, response = complete(issued_token(admin, alice))
    assert response.status_code == status.HTTP_200_OK, response.content
    refresh = RefreshToken.for_user(alice)
    return authenticator, refresh, str(refresh.access_token)


@pytest.mark.django_db
def test_tc02_removed_member_cannot_sign_in(people):
    alice = people["alice"]
    authenticator, refresh, access = _removed_alice_credentials(people)

    assert remove(people["admin_a"], alice.id).status_code == status.HTTP_204_NO_CONTENT

    assert APIClient().get(ME, HTTP_AUTHORIZATION=f"Bearer {access}").status_code == 401
    assert APIClient().post(REFRESH, {"refresh": str(refresh)}, format="json").status_code == 401
    login = passkey_login(authenticator, alice)
    assert login.status_code == status.HTTP_400_BAD_REQUEST
    assert "access" not in login.json()


@pytest.mark.django_db
def test_tc02_refresh_is_blacklisted(people):
    alice = people["alice"]
    _, refresh, _ = _removed_alice_credentials(people)
    assert remove(people["admin_a"], alice.id).status_code == status.HTTP_204_NO_CONTENT
    assert BlacklistedToken.objects.filter(token__jti=refresh["jti"]).exists()


# ------------------------------------------------ TC-03 範囲の外は 404 ----
@pytest.mark.django_db
def test_tc03_cannot_remove_outside_own_org(people):
    before = User.objects.count()
    for target_id in (people["bob"].id, people["solo"].id, people["staff"].id, uuid.uuid4()):
        assert remove(people["admin_a"], target_id).status_code == status.HTTP_404_NOT_FOUND
    assert User.objects.count() == before
    for name in ("bob", "solo", "staff"):
        assert User.objects.filter(pk=people[name].pk).exists()


# ----------------------------------------------------- TC-04 自分は 400 ----
@pytest.mark.django_db
def test_tc04_cannot_remove_self(people):
    admin = people["admin_a"]
    response = remove(admin, admin.id)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert sub_message(response) == CANNOT_TARGET_SELF
    assert User.objects.filter(pk=admin.pk).exists()


# ------------------------------------------------ TC-05 作った問題は残る ----
@pytest.mark.django_db
def test_tc05_problems_created_by_removed_admin_remain(people):
    problem = _problem(people["org_a"], people["admin_a2"])

    assert remove(people["admin_a"], people["admin_a2"].id).status_code == status.HTTP_204_NO_CONTENT

    problem = Problem.objects.get(pk=problem.pk)
    assert problem.created_by_id is None
    assert problem.organization_id == people["org_a"].pk and problem.subject.organization_id == people["org_a"].pk
    assert Choice.objects.filter(problem=problem).count() == 2


# --------------------------------------------- TC-06 外せない人と形 ----
@pytest.mark.django_db
def test_tc06_forbidden(people):
    before = User.objects.count()
    alice, admin = people["alice"], people["admin_a"]

    assert APIClient().delete(f"{MEMBERS}{alice.id}/").status_code == status.HTTP_401_UNAUTHORIZED

    by_member = remove(alice, admin.id)
    assert by_member.status_code == 403 and sub_message(by_member) == FORBIDDEN
    by_official = remove(people["op_admin"], people["solo"].id)
    assert by_official.status_code == 403 and sub_message(by_official) == FORBIDDEN

    no_reauth = remove(admin, alice.id, with_reauth=False)
    assert no_reauth.status_code == 403 and sub_message(no_reauth) == FORBIDDEN
    with mock.patch("django.utils.timezone.now", return_value=timezone.now() - timedelta(minutes=6)):
        old = passkeys.issue_reauth_token(user=admin)
    stale = client_for(admin).delete(f"{MEMBERS}{alice.id}/", HTTP_X_REAUTH_TOKEN=old)
    assert stale.status_code == 403 and sub_message(stale) == FORBIDDEN

    assert User.objects.count() == before


# ------------------------------------------------------ TC-07 2 回目 ----
@pytest.mark.django_db
def test_tc07_remove_twice(people):
    alice = people["alice"]
    assert remove(people["admin_a"], alice.id).status_code == status.HTTP_204_NO_CONTENT
    before = User.objects.count()
    assert remove(people["admin_a"], alice.id).status_code == status.HTTP_404_NOT_FOUND
    assert User.objects.count() == before


# ------------------------------------- TC-08 ロックの後の確かめ直し ----
@pytest.mark.django_db
def test_tc08_mutual_removal_keeps_one_admin(people):
    stale_admin_a = User.objects.get(pk=people["admin_a"].pk)  # 外される前に受け付けた側の物
    admin_a2 = people["admin_a2"]
    assert remove(admin_a2, stale_admin_a.id).status_code == status.HTTP_204_NO_CONTENT

    with pytest.raises(Http404):
        account_deletion.remove_member(actor=stale_admin_a, target=admin_a2)
    assert User.objects.filter(pk=admin_a2.pk, role="admin").exists()


@pytest.mark.django_db
@pytest.mark.parametrize("change", [{"role": "user"}, {"is_active": False}])
def test_tc08_actor_changed_after_accepting(people, change):
    stale_admin = User.objects.get(pk=people["admin_a"].pk)
    User.objects.filter(pk=stale_admin.pk).update(**change)

    with pytest.raises(Http404):
        account_deletion.remove_member(actor=stale_admin, target=people["alice"])
    assert User.objects.filter(pk=people["alice"].pk).exists()


# ------------------------------------------------------- TC-09 ログ ----
@pytest.mark.django_db
def test_tc09_log_has_ids_only(people, caplog):
    admin, alice = people["admin_a"], people["alice"]
    alice.email = "alice_i757@example.com"
    alice.save(update_fields=["email"])
    with caplog.at_level(logging.INFO, logger="accounts.account_deletion"):
        assert remove(admin, alice.id).status_code == status.HTTP_204_NO_CONTENT
    lines = [r.getMessage() for r in caplog.records if r.name == "accounts.account_deletion"]
    assert lines == [f"member removed user_id={alice.pk} removed_by={admin.pk}"]
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "alice_i757@example.com" not in text
