"""
I737: 公式の組織は常に有効（F2）・seed_e2e の古い e2e-org-solo の片付け（F5）

- 公式の組織は save()・update()・作るとき・公式に変えるときのどれでも無効にできず、DB の制約
  （official_organization_always_active）が断る。断られた後もメンバーのパスキーは残る（TC-01・TC-01c）
- seed_e2e は中身の無い古い e2e-org-solo だけを消す（TC-04）

docs/tests/open/I737_auto_test.md の TC-01・TC-01c・TC-04 に対応。
"""
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction

from accounts.models import Organization, OrganizationCategory, Passkey
from accounts.tests.test_I619_passkeys import dummy_passkey

User = get_user_model()

CONSTRAINT = "official_organization_always_active"
TEST_PASSWORD = "I737TestPass123!"  # pragma: allowlist secret（テスト用ダミー値）


@pytest.fixture
def category(db):
    return OrganizationCategory.objects.create(name="I737", slug="cat-i737")


@pytest.fixture
def official(category):
    return Organization.objects.create(
        name="公式I737", slug="official-i737", type="corporate", is_official=True, category=category)


@pytest.fixture
def member(official):
    user = User.objects.create_user(user_id="i737_solo", email="i737_solo@example.com", password=None,
                                    organization=official, role="user")
    dummy_passkey(user, name="I737")
    return user


def _refused_by_constraint(action):
    with pytest.raises(IntegrityError) as excinfo:
        with transaction.atomic():
            action()
    assert CONSTRAINT in str(excinfo.value)


# ---- TC-01: 公式の組織を無効にする保存・更新は DB が断り、パスキーが残る ----
@pytest.mark.django_db
def test_tc01_official_organization_cannot_be_deactivated(official, member):
    def save_inactive():
        official.is_active = False
        official.save()

    _refused_by_constraint(save_inactive)
    _refused_by_constraint(lambda: Organization.objects.filter(pk=official.pk).update(is_active=False))

    official.refresh_from_db()
    official.is_active = False
    with pytest.raises(ValidationError) as excinfo:
        official.full_clean()
    assert "公式の組織は無効にできません" in str(excinfo.value)

    official.refresh_from_db()
    assert official.is_active is True
    assert Passkey.objects.filter(user=member).count() == 1


# ---- TC-01c: 無効のまま公式の組織を作る・無効の組織を公式に変えるのも断る ----
@pytest.mark.django_db
def test_tc01c_inactive_official_cannot_be_created(category):
    # 公式の組織が無い状態で確かめる（一意の制約 unique_official_organization に当たって見かけだけ通らないように）
    assert Organization.objects.filter(is_official=True).count() == 0
    _refused_by_constraint(lambda: Organization.objects.create(
        name="公式I737c", slug="official-i737c", type="corporate", is_official=True, is_active=False,
        category=category))
    inactive = Organization.objects.create(
        name="無効I737", slug="inactive-i737", type="school", is_active=False, category=category)
    _refused_by_constraint(lambda: Organization.objects.filter(pk=inactive.pk).update(is_official=True))
    assert Organization.objects.filter(is_official=True).count() == 0


# ---- TC-04: seed_e2e は中身の無い古い e2e-org-solo だけを消す ----
def _seed():
    call_command("seed_e2e", "--scenario", "tenant_isolation", "--password", TEST_PASSWORD, stdout=StringIO())


def _assert_solo_is_official_member():
    solo = User.objects.get(user_id="e2e_solo")
    assert (solo.organization.is_official, solo.role) == (True, "user")


@pytest.mark.django_db
def test_tc04a_seed_removes_empty_legacy_solo_org(settings, category):
    settings.DEBUG = True
    Organization.objects.create(name="E2E Org Solo", slug="e2e-org-solo", category=category)
    _seed()
    assert not Organization.objects.filter(slug="e2e-org-solo").exists()
    _assert_solo_is_official_member()


@pytest.mark.django_db
def test_tc04b_seed_keeps_legacy_solo_org_with_members(settings, category):
    settings.DEBUG = True
    org = Organization.objects.create(name="E2E Org Solo", slug="e2e-org-solo", category=category)
    keep = User.objects.create_user(user_id="i737_keep", password=None, organization=org, role="user")
    _seed()
    assert Organization.objects.filter(pk=org.pk).exists()
    assert User.objects.filter(pk=keep.pk).exists()
    _assert_solo_is_official_member()
