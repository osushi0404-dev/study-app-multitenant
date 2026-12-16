"""
I543: /signup の「ひとりで使う」の登録で、公式の組織の科目を全部その人の学ぶ科目に入れる

- 入るのは公式の組織の科目だけ（ほかの組織の科目・組織の無い科目は入らない）
- 公式の科目が 0 件でも登録できる・組織で使う人（新しい組織の管理者）には入れない

TC-08・TC-09（docs/tests/open/I543_auto_test.md）に対応。登録は I666 の手助けで本物のパスキーの検証を通す。
"""
import pytest
from django.contrib.auth import get_user_model
from rest_framework import status

from accounts.models import Organization, OrganizationCategory
# I666 の登録の手助けをそのまま使う（_settings は I666 と同じ WebAuthn の設定を入れる autouse の下準備）
from accounts.tests.test_I666_signup import _settings, bearer, ind_input, org_input, signup  # noqa: F401
from problems.models import Subject, UserSubjectAccess

User = get_user_model()

USER_SUBJECTS_URL = "/api/user/subjects/"


@pytest.fixture
def categories(db):
    """org_input が使う「教育」のカテゴリー（テストの DB はマイグレーションを流さない）"""
    return {"education": OrganizationCategory.objects.create(name="教育", slug="education", display_order=1)}


@pytest.fixture
def official(categories):
    return Organization.objects.create(
        name="公式", slug="official-i543", type="corporate", category=categories["education"], is_official=True)


@pytest.fixture
def other_org(categories):
    return Organization.objects.create(
        name="ほかの組織", slug="other-i543", type="school", category=categories["education"])


def _signup_solo():
    response, _ = signup(ind_input())
    assert response.status_code == status.HTTP_200_OK, response.content
    return response, User.objects.get(user_id="solo_learner")


def _names(response):
    listed = bearer(response).get(USER_SUBJECTS_URL)
    assert listed.status_code == status.HTTP_200_OK
    return {row["name"] for row in listed.json()}


# ---- TC-08: ひとりで使う人は登録の直後から公式の科目を全部学べる（AC4） ----
@pytest.mark.django_db
def test_solo_signup_gets_all_official_subjects(categories, official):
    math = Subject.objects.create(name="公式の数学", slug="i543-off-math", organization=official)
    english = Subject.objects.create(name="公式の英語", slug="i543-off-english", organization=official)

    response, solo = _signup_solo()

    rows = UserSubjectAccess.objects.filter(user=solo)
    assert set(rows.values_list("subject_id", flat=True)) == {math.id, english.id}
    assert set(rows.values_list("granted_by_id", flat=True)) == {None}
    assert _names(response) == {"公式の数学", "公式の英語"}


@pytest.mark.django_db
def test_solo_signup_without_official_subjects(categories, official):
    _, solo = _signup_solo()

    assert UserSubjectAccess.objects.filter(user=solo).count() == 0


@pytest.mark.django_db
def test_org_signup_gets_no_subjects(categories, official):
    Subject.objects.create(name="公式の数学", slug="i543-off-math", organization=official)

    response, _ = signup(org_input(categories))

    assert response.status_code == status.HTTP_200_OK, response.content
    admin = User.objects.get(user_id="new_admin")
    assert UserSubjectAccess.objects.filter(user=admin).count() == 0


# ---- TC-09: ほかの組織の科目・組織の無い科目は入らない（AC4・AC5・V3） ----
@pytest.mark.django_db
def test_solo_signup_gets_no_foreign_subjects(categories, official, other_org):
    own = Subject.objects.create(name="公式の数学", slug="i543-off-math", organization=official)
    Subject.objects.create(name="ほかの科目", slug="i543-other", organization=other_org)
    Subject.objects.create(name="共有の科目", slug="i543-shared", organization=None)

    response, solo = _signup_solo()

    assert set(UserSubjectAccess.objects.filter(user=solo).values_list("subject_id", flat=True)) == {own.id}
    assert _names(response) == {"公式の数学"}
