"""
I539: 招待なしの会員登録を完了できるようにする（利用者ごとの個人用の組織）。

I668 で古い登録の API（/api/auth/register/）・共通の招待リンク・公開の科目一覧を撤去したので、
それらを叩くテスト（TC-01〜TC-06・TC-08〜TC-10）を消した。残すのは次:
- invitable（メンバー管理の対象の組織）から、本人ひとりの組織と共有の personal 組織を外す
- 本人ひとりの組織の利用者は科目を作れず、ほかの個人用の組織の科目・問題は見えない
- データマイグレーション 0023 は共有の personal 組織の一般の利用者を一人ずつ移す

TC-02・TC-07・TC-07b・TC-11〜TC-16・TC-23（docs/tests/open/I539_auto_test.md）に対応。
"""
import importlib
import re

import pytest
from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from accounts.serializers import UserRegistrationSerializer
from accounts.services import create_personal_organization, pick_unused_slug
from problems.models import Problem, Subject, UserSubjectAccess

User = get_user_model()

# 個人用の組織の slug の形（accounts.services と 0023 の両方の規則をこの 1 つで確かめる）
PERSONAL_SLUG_RE = re.compile(r'^p-[0-9a-f]{12}$')
PASSWORD = "I539TestPass123!"  # pragma: allowlist secret（テスト用ダミー値）
MIGRATION = importlib.import_module('accounts.migrations.0023_move_shared_personal_users')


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


@pytest.fixture
def school_subject(school):
    return Subject.objects.create(name='学校の科目I539', slug='school-subj-i539', organization=school)


def _payload(user_id, **extra):
    body = {
        'user_id': user_id,
        'email': f'{user_id}@example.com',
        'password': PASSWORD,
        'password_confirm': PASSWORD,
    }
    body.update(extra)
    return body


def _individual_user(user_id, category, role='user'):
    """本人ひとりの組織の利用者（以前の /register は role='admin'・/signup は role='user'）"""
    organization = create_personal_organization(user_id=user_id, category=category)
    return User.objects.create_user(
        email=f'{user_id}@example.com', user_id=user_id, password=PASSWORD,
        organization=organization, role=role)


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


# ---- TC-07: 本人ひとりの組織と共有の personal 組織はメンバー管理の対象（invitable）にしない ----
# （I668 で共通の招待リンク・登録 API・公開の科目一覧を撤去した。invitable は User.can_manage_members が使う）
@pytest.mark.django_db
def test_individual_and_shared_orgs_are_not_invitable(personal_category):
    individual = _individual_user('i539_owner', personal_category).organization
    shared = Organization.objects.create(
        name='個人利用', slug='personal', type='personal', category=personal_category)

    invitable = Organization.objects.invitable()
    assert not invitable.filter(pk__in=[individual.pk, shared.pk]).exists()


# ---- TC-07b: 種類が既定の personal のままの組織は、今のまま invitable ----
@pytest.mark.django_db
def test_default_type_invite_org_stays_invitable(edu_category):
    org = Organization.objects.create(name='E2E風I539', slug='e2e-like-i539', category=edu_category)
    assert org.type == 'personal' and org.is_individual is False

    assert Organization.objects.invitable().filter(pk=org.pk).exists()


# ---- TC-11: 本人ひとりの組織の利用者は、管理者（以前の形）でも科目を作れない（I665・設計書 9.1） ----
@pytest.mark.django_db
def test_individual_org_admin_cannot_create_subject(personal_category):
    user = _individual_user('i539_l', personal_category, role='admin')
    client = _client_for(user)

    resp = client.post('/api/subjects/', {'name': '科目I539', 'description': ''}, format='json')

    assert resp.status_code == status.HTTP_403_FORBIDDEN, resp.content
    assert not Subject.objects.filter(name='科目I539').exists()
    assert not UserSubjectAccess.objects.filter(user=user).exists()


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


# ---- TC-13: 別の個人用の組織の科目・問題は見えない ----
@pytest.mark.django_db
def test_individual_admins_are_isolated(personal_category):
    user_a = _individual_user('i539_ma', personal_category, role='admin')
    user_b = _individual_user('i539_mb', personal_category, role='admin')
    subject_b = Subject.objects.create(name='Bの科目', slug='b-subj-i539', organization=user_b.organization)
    problem_b = Problem.objects.create(
        subject=subject_b, organization=user_b.organization, created_by=user_b,
        question='Bの問題', explanation='Bの解説')

    client_a = _client_for(user_a)
    # I665: 本人ひとりの組織の利用者は科目・問題を作れず、本人の組織の科目も読まない（公式の科目だけ）
    subject_a = Subject.objects.create(name='Aの科目', slug='a-subj-i539', organization=user_a.organization)
    UserSubjectAccess.objects.create(user=user_a, subject=subject_a)

    def names(resp):
        data = resp.json()
        items = data['results'] if isinstance(data, dict) else data
        return {item.get('name') or item.get('question') for item in items}

    assert 'Bの科目' not in names(client_a.get('/api/subjects/'))
    assert 'Bの科目' not in names(client_a.get('/api/user/subjects/available/'))
    assert client_a.get(f'/api/subjects/{subject_b.id}/').status_code == status.HTTP_404_NOT_FOUND
    assert client_a.get(f'/api/problems/{problem_b.id}/').status_code == status.HTTP_403_FORBIDDEN
    assert names(client_a.get('/api/user/subjects/')) == set()


# ---- TC-23: context の渡し忘れ・両方の指定は止める（fail-closed） ----
@pytest.mark.django_db
@pytest.mark.parametrize('both', [False, True])
def test_serializer_requires_exactly_one_mode(personal_category, school, both):
    context = {'organization': school, 'personal_category': personal_category} if both else {}
    users_before, orgs_before = User.objects.count(), Organization.objects.count()
    serializer = UserRegistrationSerializer(data=_payload('i539_ctx'), context=context)
    with pytest.raises(ImproperlyConfigured):
        serializer.is_valid()
    assert User.objects.count() == users_before
    assert Organization.objects.count() == orgs_before


# ---------------------------------------------------- データマイグレーション ----
def _shared_org(category):
    return Organization.objects.create(
        name='個人利用', slug='personal', type='personal', category=category)


def _user_in(org, user_id, **extra):
    return User.objects.create_user(
        email=f'{user_id}@example.com', user_id=user_id, password=PASSWORD,
        organization=org, **extra)


def _snapshot():
    return (Organization.objects.count(),
            sorted(User.objects.values_list('user_id', 'organization_id', 'role')))


# ---- TC-14: 一般の利用者だけを一人ずつ移し、運営用のアカウントは動かさない ----
@pytest.mark.django_db
def test_migration_moves_general_users_only(personal_category):
    shared = _shared_org(personal_category)
    _user_in(shared, 'i539_m1', role='user')
    _user_in(shared, 'i539_m2', role='user')
    _user_in(shared, 'i539_staff', role='user', is_staff=True)
    _user_in(shared, 'i539_su', role='user', is_superuser=True)

    MIGRATION.move_shared_personal_users(django_apps, None)

    moved = [User.objects.get(user_id=uid) for uid in ('i539_m1', 'i539_m2')]
    assert moved[0].organization_id != moved[1].organization_id
    for user in moved:
        org = user.organization
        assert user.role == 'admin'
        assert org.type == 'personal'
        assert org.is_individual is True
        assert org.name == f'{user.user_id}さんの学習'
        assert PERSONAL_SLUG_RE.match(org.slug)
        assert org.category.slug == 'personal'
    for uid in ('i539_staff', 'i539_su'):
        kept = User.objects.get(user_id=uid)
        assert kept.organization_id == shared.id
        assert kept.role == 'user'
    assert not User.objects.filter(
        organization=shared, is_staff=False, is_superuser=False).exists()


# ---- TC-15: 2 回目は何も変えない ----
@pytest.mark.django_db
def test_migration_is_idempotent(personal_category):
    shared = _shared_org(personal_category)
    _user_in(shared, 'i539_n1', role='user')
    _user_in(shared, 'i539_staff2', role='user', is_staff=True)

    MIGRATION.move_shared_personal_users(django_apps, None)
    after_first = _snapshot()
    MIGRATION.move_shared_personal_users(django_apps, None)

    assert _snapshot() == after_first


# ---- TC-16: 対象がいなければ何もしない・カテゴリが無いのに対象がいれば止める ----
@pytest.mark.django_db
def test_migration_noop_cases(edu_category):
    before = _snapshot()
    MIGRATION.move_shared_personal_users(django_apps, None)  # 共有の組織が無い
    assert _snapshot() == before

    shared = Organization.objects.create(
        name='個人利用', slug='personal', type='personal', category=edu_category)
    _user_in(shared, 'i539_staff3', role='user', is_staff=True)
    before = _snapshot()
    MIGRATION.move_shared_personal_users(django_apps, None)  # 運営だけ・カテゴリも無い
    assert _snapshot() == before

    _user_in(shared, 'i539_o1', role='user')
    before = _snapshot()
    with pytest.raises(RuntimeError):
        MIGRATION.move_shared_personal_users(django_apps, None)  # カテゴリが無いのに対象がいる
    assert _snapshot() == before
