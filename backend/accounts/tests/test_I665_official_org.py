"""I665: /signup の「ひとりで使う」を本人だけの組織にする・/api/auth/me/ の印・「公式」の組織を作る管理コマンド

TC-13〜TC-16（docs/tests/open/I665_auto_test.md）に対応。パスキーはテスト用の認証器で作り、差し替えない。
"""
import re
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory, Passkey, WebAuthnChallenge
from accounts.tests.webauthn_soft_authenticator import SoftAuthenticator
from problems.models import Subject

User = get_user_model()

ORIGIN = "http://localhost:3000"
OPTIONS = "/api/auth/signup/options/"
COMPLETE = "/api/auth/signup/complete/"
IND = {"kind": "individual", "user_id": "solo_learner", "email": "solo@example.com"}


@pytest.fixture(autouse=True)
def _settings(settings):
    settings.WEBAUTHN_RP_ID = "localhost"
    settings.WEBAUTHN_ALLOWED_ORIGINS = [ORIGIN]


@pytest.fixture
def categories(db):
    return {
        "education": OrganizationCategory.objects.create(name="教育", slug="education", display_order=1),
        "personal": OrganizationCategory.objects.create(name="個人利用", slug="personal", display_order=4),
    }


@pytest.fixture
def shared_org(categories):
    return Organization.objects.create(
        name="個人利用", slug=Organization.SHARED_PERSONAL_SLUG, type=Organization.TYPE_PERSONAL,
        is_individual=False, category=categories["personal"], is_active=True)


def counts():
    return Organization.objects.count(), User.objects.count(), Passkey.objects.count()


def signup(body, origin=ORIGIN):
    started = APIClient().post(OPTIONS, body, format="json")
    assert started.status_code == status.HTTP_200_OK, started.content
    data = started.json()
    credential = SoftAuthenticator().registration_response(data["options"]["challenge"], origin=origin)
    return APIClient().post(COMPLETE, {"challenge_id": data["challenge_id"], "credential": credential},
                            format="json")


def bearer(response):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    return client


# ---- TC-13: ひとりで使うは本人だけの組織に role=user で入る ----
@pytest.mark.django_db
def test_tc13_individual_signup_creates_own_org(categories, shared_org):
    before_orgs = Organization.objects.count()
    response = signup(IND)
    assert response.status_code == status.HTTP_200_OK, response.content
    user = User.objects.get(user_id="solo_learner")
    org = user.organization
    assert Organization.objects.count() == before_orgs + 1
    assert org.is_individual is True and org.is_official is False
    assert re.fullmatch(r"p-[0-9a-f]{12}", org.slug)
    assert org.category == categories["personal"]
    assert user.role == "user"
    assert not User.objects.filter(organization=shared_org).exists()


# ---- TC-13b: パスキーの検証が失敗したら本人の組織も残らない ----
@pytest.mark.django_db
def test_tc13b_failed_passkey_leaves_no_org(categories):
    before = counts()
    response = signup(IND, origin="http://evil.example")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert counts() == before


# ---- TC-13c: 「個人利用」のカテゴリーが無いと、ひとりで使うは登録できない ----
@pytest.mark.django_db
def test_tc13c_no_personal_category(db):
    before = WebAuthnChallenge.objects.count()
    response = APIClient().post(OPTIONS, IND, format="json")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["error"]["details"] == {"kind": ["いまは「ひとりで使う」で登録できません"]}
    assert WebAuthnChallenge.objects.count() == before


# ---- TC-14: /api/auth/me/ の organization_is_individual ----
@pytest.mark.django_db
def test_tc14_me_shows_individual_flag(categories):
    solo = bearer(signup(IND))
    assert solo.get("/api/auth/me/").json()["organization_is_individual"] is True
    org = Organization.objects.create(name="塾", slug="i665-juku", type="school", category=categories["education"])
    admin = User.objects.create_user(user_id="i665_admin", email="a665@example.com", password=None,
                                     organization=org, role="admin")
    no_org = User.objects.create_user(user_id="i665_none", email="n665@example.com", password=None)
    for user in (admin, no_org):
        client = APIClient()
        client.force_authenticate(user=user)
        assert client.get("/api/auth/me/").json()["organization_is_individual"] is False


# ---- TC-15: /signup で登録したひとりの利用者は公式の科目だけを読む ----
@pytest.mark.django_db
def test_tc15_signed_up_individual_reads_official_only(categories, shared_org):
    official = Organization.objects.create(
        name="公式", slug="i665-official", type="corporate", category=categories["education"], is_official=True)
    other = Organization.objects.create(name="ほか", slug="i665-other", type="school", category=categories["education"])
    Subject.objects.create(name="公式の科目", slug="o", organization=official)
    Subject.objects.create(name="共有の科目", slug="s", organization=shared_org)
    Subject.objects.create(name="ほかの科目", slug="x", organization=other)
    client = bearer(signup(IND))
    assert [s["name"] for s in client.get("/api/user/subjects/available/").json()] == ["公式の科目"]


def run(*args):
    out = StringIO()
    call_command("create_official_organization", *args, stdout=out)
    return out.getvalue()


# ---- TC-16: 「公式」の組織を作る管理コマンド ----
@pytest.mark.django_db
def test_tc16_command_creates_official_org_and_admin(categories):
    Organization.objects.create(name="同じ slug", slug="official", type="school", category=categories["education"])
    output = run("公式の学習", "official_admin", "official@example.com")
    org = Organization.objects.get(is_official=True)
    assert (org.name, org.type, org.is_individual, org.is_active) == ("公式の学習", "corporate", False, True)
    assert org.slug != "official" and org.slug.startswith("official")
    assert (org.category.slug, org.category.is_active) == ("official", False)
    user = User.objects.get(user_id="official_admin")
    assert user.organization == org and user.role == "admin" and user.has_usable_password() is False
    assert "/passkey-setup#token=" in output
    assert "公式" not in [c["name"] for c in APIClient().get("/api/auth/signup/categories/").json()["results"]]


@pytest.mark.django_db
def test_tc16_command_slug_is_official_when_free(categories):
    run("公式の学習", "official_admin", "official@example.com")
    assert Organization.objects.get(is_official=True).slug == "official"


@pytest.mark.django_db
@pytest.mark.parametrize("args", [
    ("公式の学習", "second_admin", "second@example.com"),  # 公式の組織はすでにある
    ("公式の学習", "official_admin", "other@example.com"),  # 使われているユーザーID
    ("公式の学習", "third_admin", "OFFICIAL@example.com"),  # 使われているメールアドレス（大文字）
])
def test_tc16_command_rejects_when_official_exists_or_values_used(categories, args):
    run("公式の学習", "official_admin", "official@example.com")
    before = counts()
    with pytest.raises(CommandError):
        run(*args)
    assert counts() == before


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["", "あ" * 101])
def test_tc16_command_rejects_bad_name(categories, name):
    before = counts()
    with pytest.raises(CommandError):
        run(name, "official_admin", "official@example.com")
    assert counts() == before


# ---- TC-16c: E2E の種データと公式の組織（fix-loop・F2）----
def _seed_official():
    from accounts.management.commands.seed_e2e import Command as SeedE2E
    SeedE2E()._seed_official_subject()


@pytest.mark.django_db
def test_tc16c_seed_uses_existing_official_without_admin():
    """公式の組織があり管理者がいなくても、種データは新しい公式の組織を作らず、E2E の管理者を足して問題を置く"""
    category = OrganizationCategory.objects.create(slug="official-c", name="公式C", is_active=False)
    official = Organization.objects.create(
        name="公式", slug="official", type="corporate", category=category, is_official=True)
    _seed_official()
    _seed_official()  # 2 回流しても同じ（冪等）
    assert Organization.objects.filter(is_official=True).count() == 1
    subject = Subject.objects.get(name="E2E ひとり用の科目")
    assert subject.organization_id == official.id
    author = subject.problems.get().created_by
    assert author.organization_id == official.id and author.role == "admin"
    assert User.objects.filter(user_id="e2e_official_admin").count() == 1


@pytest.mark.django_db
def test_tc16c_seed_stops_when_admin_id_is_elsewhere(categories):
    """E2E の管理者の ID がほかの組織にいれば、組織を動かさずに止める"""
    category = OrganizationCategory.objects.create(slug="official-c", name="公式C", is_active=False)
    Organization.objects.create(
        name="公式", slug="official", type="corporate", category=category, is_official=True)
    other = Organization.objects.create(name="ほか", slug="other-c", category=categories["education"])
    user = User.objects.create_user(user_id="e2e_official_admin", email="x@example.com", password=None,
                                    organization=other)
    with pytest.raises(CommandError):
        _seed_official()
    user.refresh_from_db()
    assert user.organization_id == other.id
