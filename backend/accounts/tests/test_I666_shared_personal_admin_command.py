"""共有の「個人用」組織の管理者（開発側）を作る管理コマンド（I666・TC-17）"""
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from accounts.models import Organization, OrganizationCategory

User = get_user_model()


@pytest.fixture
def shared_org(db):
    category = OrganizationCategory.objects.create(name="個人利用", slug="personal")
    return Organization.objects.create(
        name="個人利用", slug=Organization.SHARED_PERSONAL_SLUG, type=Organization.TYPE_PERSONAL,
        is_individual=False, category=category, is_active=True)


def run(*args):
    out = StringIO()
    call_command("create_shared_personal_admin", *args, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_tc17_creates_admin_and_prints_registration_link(shared_org):
    output = run("content_admin", "content@example.com")
    user = User.objects.get(user_id="content_admin")
    assert user.organization_id == shared_org.id
    assert user.role == "admin" and user.is_staff is False
    assert user.email == "content@example.com"
    assert user.has_usable_password() is False
    assert "/passkey-setup#token=" in output


@pytest.mark.django_db
def test_tc17_rejects_used_values(shared_org):
    run("content_admin", "content@example.com")
    with pytest.raises(CommandError):
        run("content_admin", "other@example.com")
    with pytest.raises(CommandError):
        run("another_admin", "CONTENT@example.com")


@pytest.mark.django_db
def test_tc17_requires_shared_org():
    with pytest.raises(CommandError):
        run("content_admin", "content@example.com")
