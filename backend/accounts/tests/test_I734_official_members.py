"""
I734: ひとりで使う人は「公式」の組織の一般のメンバー（本人ひとりの組織を作らない）

TC-01〜TC-07・TC-12〜TC-17（docs/tests/open/I734_auto_test.md）に対応。
マイグレーション 0030 は、テストの DB が今のモデル（is_individual の列なし・--no-migrations）から作られるので、
本体の関数 move_users_to_official に「本人ひとりの組織」の QuerySet を渡して確かめる（計画変更記録）。
"""
import importlib
import uuid

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from accounts import passkeys
from accounts.models import Organization, OrganizationCategory, Passkey, RegistrationLink
from accounts.signup import SIGNUP_UNAVAILABLE
from accounts.tests.webauthn_soft_authenticator import SoftAuthenticator
from problems.models import (
    Choice, MediaAsset, Problem, ProblemMediaAsset, QuizAnswer, QuizSession, Subject, UserSubjectAccess,
)
from studylogs.models import SpacedRepetitionCard

User = get_user_model()
migration = importlib.import_module("accounts.migrations.0030_move_individual_users_to_official")

ORIGIN = "http://localhost:3000"
MEMBERS = "/api/members/"
ME = "/api/auth/me/"


@pytest.fixture(autouse=True)
def _settings(settings):
    settings.WEBAUTHN_RP_ID = "localhost"
    settings.WEBAUTHN_ALLOWED_ORIGINS = [ORIGIN]


def _org(cat, slug, **extra):
    fields = {"name": slug, "slug": slug, "type": "school", "category": cat, "is_active": True, **extra}
    return Organization.objects.create(**fields)


def _user(user_id, org, role="user", **extra):
    return User.objects.create_user(
        email=f"{user_id}@example.com", user_id=user_id, password=None, organization=org, role=role, **extra)


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def w(db):
    cat = OrganizationCategory.objects.create(name="I734", slug="i734-cat")
    official = _org(cat, "i734-official", is_official=True)
    org_a = _org(cat, "i734-org-a")
    staff_org = _org(cat, "i734-staff")
    data = {
        "cat": cat, "official": official, "org_a": org_a,
        "op_admin": _user("op_admin", official, "admin"),
        "solo1": _user("solo1", official),
        "solo2": _user("solo2", official),
        "a_admin": _user("a_admin", org_a, "admin"),
        "a_user": _user("a_user", org_a),
        "staff": User.objects.create_user(user_id="i734_staff", password=None, organization=staff_org,
                                          is_staff=True),
    }
    data["off_subj"] = Subject.objects.create(name="公式の科目", slug="i734-off", organization=official)
    data["off_prob"] = Problem.objects.create(
        subject=data["off_subj"], organization=official, created_by=data["op_admin"], question="公式の問題",
        problem_type="single", difficulty=1)
    data["off_correct"] = Choice.objects.create(problem=data["off_prob"], text="正解", is_correct=True, order=1)
    Choice.objects.create(problem=data["off_prob"], text="不正解", is_correct=False, order=2)
    return data


def _answer(user, w):
    """user が公式の科目の回を作り、公式の問題に正しく答え、復習のカードを作る。回の id を返す"""
    client = _client(user)
    created = client.post("/api/quiz/", {"subject": w["off_subj"].id}, format="json")
    assert created.status_code == status.HTTP_201_CREATED, created.content
    session_id = created.json()["id"]
    answered = client.post(f"/api/quiz/{session_id}/submit_answer/", {
        "problem_id": w["off_prob"].id, "selected_choice_ids": [w["off_correct"].id]}, format="json")
    assert answered.status_code == status.HTTP_200_OK, answered.content
    card = client.post("/api/study/spaced-repetition/create_card/", {"problem_id": w["off_prob"].id},
                       format="json")
    assert card.status_code in (status.HTTP_200_OK, status.HTTP_201_CREATED), card.content
    return session_id


# ------------------------------------------------------------ マイグレーション ----
def _move(individual_ids):
    return migration.move_users_to_official(
        organization_model=Organization, user_model=User,
        content_models=[Subject, Problem, MediaAsset, ProblemMediaAsset],
        individual=Organization.objects.filter(pk__in=individual_ids))


def _solo_org(w, slug):
    return _org(w["cat"], slug, type=Organization.TYPE_PERSONAL)


@pytest.mark.django_db
def test_tc01_moves_users_of_empty_individual_orgs(w):
    o1, o2 = _solo_org(w, "p-i734-1"), _solo_org(w, "p-i734-2")
    u1, u2 = _user("old_solo1", o1), _user("old_solo2", o2)
    UserSubjectAccess.objects.create(user=u2, subject=w["off_subj"])
    QuizSession.objects.create(user=u2, subject=w["off_subj"])
    before = (UserSubjectAccess.objects.count(), QuizSession.objects.count())
    assert _move([o1.pk, o2.pk]) == (2, 2)
    for user in (u1, u2):
        user.refresh_from_db()
        assert (user.organization_id, user.role) == (w["official"].id, "user")
    assert not Organization.objects.filter(pk__in=[o1.pk, o2.pk]).exists()
    assert (UserSubjectAccess.objects.count(), QuizSession.objects.count()) == before


@pytest.mark.django_db
def test_tc02_old_admin_becomes_official_user(w):
    org = _solo_org(w, "p-i734-admin")
    old_admin = _user("old_admin", org, "admin")
    _move([org.pk])
    old_admin.refresh_from_db()
    assert (old_admin.organization_id, old_admin.role) == (w["official"].id, "user")


@pytest.mark.django_db
def test_tc03_orgs_with_content_or_only_staff_are_kept(w):
    with_subject, with_problem = _solo_org(w, "p-i734-s"), _solo_org(w, "p-i734-p")
    with_media, only_staff = _solo_org(w, "p-i734-m"), _solo_org(w, "p-i734-st")
    people = {
        with_subject: _user("keep_s", with_subject, "admin"),
        with_problem: _user("keep_p", with_problem),
        with_media: _user("keep_m", with_media),
        only_staff: _user("keep_st", only_staff, is_staff=True),
    }
    Subject.objects.create(name="以前の科目", slug="i734-old", organization=with_subject)
    Problem.objects.create(subject=w["off_subj"], organization=with_problem, created_by=people[with_problem],
                           question="以前の問題", problem_type="single", difficulty=1)
    MediaAsset.objects.create(
        organization=with_media, usage_kind="problem", storage_key=f"x/{uuid.uuid4()}.png",
        original_filename="a.png", mime_type="image/png", file_size_bytes=1, checksum_sha256="0" * 64)
    _move([org.pk for org in people])
    for org, person in people.items():
        assert Organization.objects.filter(pk=org.pk).exists()
        person.refresh_from_db()
        assert person.organization_id == org.pk
    assert people[with_subject].role == "admin"


@pytest.mark.django_db
def test_tc03b_staff_stays_and_org_is_kept(w):
    org = _solo_org(w, "p-i734-mixed")
    general, staff = _user("mixed_user", org), _user("mixed_staff", org, is_staff=True)
    _move([org.pk])
    general.refresh_from_db()
    staff.refresh_from_db()
    assert (general.organization_id, general.role) == (w["official"].id, "user")
    assert staff.organization_id == org.pk
    assert Organization.objects.filter(pk=org.pk).exists()


@pytest.mark.django_db
def test_tc04_second_run_and_no_official(w, caplog):
    org = _solo_org(w, "p-i734-again")
    _user("again", org)
    _move([org.pk])

    def snapshot():
        return (Organization.objects.count(),
                sorted(User.objects.values_list("user_id", "organization_id", "role")))

    before = snapshot()
    assert _move([org.pk]) == (0, 0)
    assert snapshot() == before
    # 公式の組織が無い DB: 何も変えず、移せなかった人の数だけを警告のログに出す（個人の情報は出さない）
    Organization.objects.filter(pk=w["official"].pk).update(is_official=False)
    left = _solo_org(w, "p-i734-left")
    stays = _user("stays_here", left)
    assert _move([left.pk]) == (0, 0)
    stays.refresh_from_db()
    assert stays.organization_id == left.pk
    assert "not_moved=1" in caplog.text and "stays_here" not in caplog.text


# ---------------------------------------------------------------------- 登録 ----
IND = {"kind": "individual", "user_id": "new_solo", "email": "new_solo@example.com"}


def _options():
    return APIClient().post("/api/auth/signup/options/", IND, format="json")


def _complete(data):
    credential = SoftAuthenticator().registration_response(data["options"]["challenge"])
    return APIClient().post("/api/auth/signup/complete/",
                            {"challenge_id": data["challenge_id"], "credential": credential}, format="json")


@pytest.mark.django_db
def test_tc05_individual_signup_joins_official(w):
    orgs = Organization.objects.count()
    options = _options()
    assert options.status_code == status.HTTP_200_OK, options.content
    response = _complete(options.json())
    assert response.status_code == status.HTTP_200_OK, response.content
    user = User.objects.get(user_id="new_solo")
    assert (user.organization_id, user.role) == (w["official"].id, "user")
    assert Organization.objects.count() == orgs


@pytest.mark.django_db
@pytest.mark.parametrize("change", [{"is_official": False}, {"is_active": False}])
def test_tc06_individual_signup_without_official(w, change):
    before = (Organization.objects.count(), User.objects.count())
    # complete: options の後に公式の組織が無くなったとき
    data = _options().json()
    Organization.objects.filter(pk=w["official"].pk).update(**change)
    complete = _complete(data)
    assert complete.status_code == status.HTTP_400_BAD_REQUEST
    assert complete.json()["error"]["details"]["kind"] == [SIGNUP_UNAVAILABLE]
    # options: 公式の組織が無いとき
    options = _options()
    assert options.status_code == status.HTTP_400_BAD_REQUEST
    assert options.json()["error"]["details"]["kind"] == [SIGNUP_UNAVAILABLE]
    assert (Organization.objects.count(), User.objects.count()) == before


@pytest.mark.django_db
def test_tc07_me_flags(w):
    expected = {
        "solo1": (True, False, False),
        "op_admin": (False, True, False),
        "a_admin": (False, True, True),
        "a_user": (False, False, False),
    }
    for user_id, flags in expected.items():
        body = _client(w[user_id]).get(ME).json()
        assert (body["is_individual_user"], body["can_view_members"], body["can_manage_members"]) == flags, user_id
        assert "organization_is_individual" not in body


# ------------------------------------------------------------- メンバー管理 ----
def _reauth(user):
    return {"HTTP_X_REAUTH_TOKEN": passkeys.issue_reauth_token(user=user)}


@pytest.mark.django_db
def test_tc12_individual_user_cannot_list_members(w):
    response = _client(w["solo1"]).get(MEMBERS)
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert "solo2" not in response.content.decode()


@pytest.mark.django_db
def test_tc13_official_admin_cannot_manage(w):
    admin, target = w["op_admin"], w["solo1"]
    passkey = Passkey.objects.create(user=target, credential_id=b"i734", public_key=b"k", sign_count=0, name="鍵")
    client = _client(admin)

    def counts():
        return User.objects.count(), RegistrationLink.objects.count(), Passkey.objects.count()

    before = counts()
    responses = [
        client.post(MEMBERS, {"user_id": "x734"}, format="json", **_reauth(admin)),
        client.get(f"{MEMBERS}{target.id}/passkeys/"),
        client.post(f"{MEMBERS}{target.id}/registration-link/", **_reauth(admin)),
        client.delete(f"{MEMBERS}{target.id}/registration-link/", **_reauth(admin)),
        client.delete(f"{MEMBERS}{target.id}/passkeys/{passkey.id}/", **_reauth(admin)),
    ]
    assert [r.status_code for r in responses] == [status.HTTP_403_FORBIDDEN] * len(responses)
    assert counts() == before


@pytest.mark.django_db
def test_tc14_official_admin_lists_members(w):
    response = _client(w["op_admin"]).get(MEMBERS)
    assert response.status_code == status.HTTP_200_OK
    rows = {row["user_id"]: row for row in response.json()["results"]}
    assert set(rows) == {"op_admin", "solo1", "solo2"}
    assert (rows["solo1"]["email"], rows["solo1"]["role"]) == ("solo1@example.com", "user")


def _results(resp):
    body = resp.json()
    return body["results"] if isinstance(body, dict) and "results" in body else body


@pytest.mark.django_db
def test_tc15_individual_user_cannot_read_others_records(w):
    session_id = _answer(w["solo2"], w)
    card = SpacedRepetitionCard.objects.get(user=w["solo2"])
    assert QuizAnswer.objects.filter(session_id=session_id).count() == 1
    client = _client(w["solo1"])
    for path in (f"/api/quiz/{session_id}/", f"/api/study/sr-cards/{card.id}/"):
        assert client.get(path).status_code == status.HTTP_404_NOT_FOUND, path
    assert _results(client.get("/api/quiz/")) == []
    assert _results(client.get("/api/study/sr-cards/")) == []
    assert _results(client.get("/api/study/sr-reviews/")) == []


@pytest.mark.django_db
def test_tc16_official_admin_has_no_org_settings(w):
    client = _client(w["op_admin"])
    assert client.patch("/api/organization/", {"name": "x"}, format="json",
                        **_reauth(w["op_admin"])).status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/dashboard/getting-started/").status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_tc16b_official_admin_cannot_read_member_records(w):
    session_id = _answer(w["solo1"], w)
    card = SpacedRepetitionCard.objects.get(user=w["solo1"])
    client = _client(w["op_admin"])
    for path in (f"/api/quiz/{session_id}/", f"/api/study/sr-cards/{card.id}/"):
        assert client.get(path).status_code == status.HTTP_404_NOT_FOUND, path
    assert _results(client.get("/api/quiz/")) == []
    overview = client.get("/api/dashboard/overview/")
    assert overview.status_code == status.HTTP_200_OK
    assert overview.json()["totals"]["answered_count"] == 0
    analytics = client.get("/api/dashboard/analytics/")
    assert analytics.status_code == status.HTTP_200_OK
    assert analytics.json()["subject_breakdown"] == []


@pytest.mark.django_db
def test_tc17_org_admin_still_manages(w):
    client = _client(w["a_admin"])
    listed = client.get(MEMBERS)
    assert listed.status_code == status.HTTP_200_OK
    rows = listed.json()["results"]
    assert {row["user_id"] for row in rows} == {"a_admin", "a_user"}
    assert all("email" in row for row in rows)
    created = client.post(MEMBERS, {"user_id": "a_new"}, format="json", **_reauth(w["a_admin"]))
    assert created.status_code == status.HTTP_201_CREATED, created.content
