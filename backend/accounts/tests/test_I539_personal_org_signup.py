"""
I539: 招待なしの会員登録を完了できるようにする（利用者ごとの個人用の組織）。

I668 で古い登録の API（/api/auth/register/）・共通の招待リンク・公開の科目一覧を撤去したので、
それらを叩くテスト（TC-01〜TC-06・TC-08〜TC-10）を消した。
I734 で本人ひとりの組織（is_individual）を消し、ひとりで使う人は「公式」の組織の一般のメンバーになった。
本人ひとりの組織に頼るテスト（TC-11・TC-13。同じ確かめは I734 の TC-09・TC-10）と、データマイグレーション 0023 の
テスト（TC-14〜TC-16。今のモデルで過去のマイグレーションの関数を呼ぶ形で、列を消すと動かない。0023 は流し終えた
過去のマイグレーション）を消した。残すのは次:
- slug の候補の選び方・共有の personal 組織は invitable にしない・種類が既定の組織は invitable
- 学校などで管理者が作った科目は学ぶ科目に増えない
- 登録のシリアライザは context の組織の渡し忘れを止める

TC-02・TC-07・TC-07b・TC-12・TC-23（docs/tests/open/I539_auto_test.md）に対応。
"""
import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from accounts.serializers import UserRegistrationSerializer
from accounts.services import pick_unused_slug
from problems.models import UserSubjectAccess

User = get_user_model()

PASSWORD = "I539TestPass123!"  # pragma: allowlist secret（テスト用ダミー値）


@pytest.fixture(autouse=True)
def _settings(settings):
    settings.RATELIMIT_ENABLE = False
    settings.API_THROTTLE_ENABLED = False


@pytest.fixture
def personal_category(db):
    return OrganizationCategory.objects.create(name='個人利用', slug=OrganizationCategory.PERSONAL_SLUG)


@pytest.fixture
def edu_category(db):
    return OrganizationCategory.objects.create(name='教育I539', slug='edu-i539')


@pytest.fixture
def school(edu_category):
    return Organization.objects.create(
        name='学校I539', slug='school-i539', type='school', category=edu_category)


def _payload(user_id, **extra):
    body = {
        'user_id': user_id,
        'email': f'{user_id}@example.com',
        'password': PASSWORD,
        'password_confirm': PASSWORD,
    }
    body.update(extra)
    return body


def _client_for(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


# ---- TC-02: 個人用の組織の slug は使われていない候補を選ぶ ----
@pytest.mark.django_db
def test_pick_unused_slug_skips_taken(personal_category):
    Organization.objects.create(
        name='既存', slug='p-aaaaaaaaaaaa', type='school', category=personal_category)
    assert pick_unused_slug(['p-aaaaaaaaaaaa', 'p-bbbbbbbbbbbb']) == 'p-bbbbbbbbbbbb'


# ---- TC-07: 共有の personal 組織はメンバー管理の対象（invitable）にしない ----
# （I668 で共通の招待リンク・登録 API・公開の科目一覧を撤去した。invitable は User.can_manage_members が使う。
# 本人ひとりの組織は I734 で無くなった）
@pytest.mark.django_db
def test_shared_org_is_not_invitable(personal_category):
    shared = Organization.objects.create(
        name='個人利用', slug='personal', type='personal', category=personal_category)
    assert not Organization.objects.invitable().filter(pk=shared.pk).exists()


# ---- TC-07b: 種類が既定の personal のままの組織は、今のまま invitable ----
@pytest.mark.django_db
def test_default_type_invite_org_stays_invitable(edu_category):
    org = Organization.objects.create(name='E2E風I539', slug='e2e-like-i539', category=edu_category)
    assert org.type == 'personal' and org.is_official is False

    assert Organization.objects.invitable().filter(pk=org.pk).exists()


# ---- TC-12: 学校・種類が既定の招待用の組織では、学ぶ科目は増えない ----
@pytest.mark.django_db
def test_subject_created_in_shared_orgs_is_not_selected(school, edu_category):
    default_type_org = Organization.objects.create(
        name='既定の種類I539', slug='default-type-i539', category=edu_category)
    for org in (school, default_type_org):
        admin = User.objects.create_user(
            email=f'admin_{org.id}@example.com', user_id=f'i539_adm_{org.id}',
            password=PASSWORD, organization=org, role='admin')
        resp = _client_for(admin).post(
            '/api/subjects/', {'name': f'管理者の科目{org.id}', 'description': ''}, format='json')
        assert resp.status_code == status.HTTP_201_CREATED, resp.content
        assert UserSubjectAccess.objects.filter(user=admin).count() == 0


# ---- TC-23: context の組織の渡し忘れは止める（fail-closed）。本人ひとりの組織を作る道は I734 で消した ----
@pytest.mark.django_db
def test_serializer_requires_organization(db):
    context = {}
    users_before, orgs_before = User.objects.count(), Organization.objects.count()
    serializer = UserRegistrationSerializer(data=_payload('i539_ctx'), context=context)
    with pytest.raises(ImproperlyConfigured):
        serializer.is_valid()
    assert User.objects.count() == users_before
    assert Organization.objects.count() == orgs_before
