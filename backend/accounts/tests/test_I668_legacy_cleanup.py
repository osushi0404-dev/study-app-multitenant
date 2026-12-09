"""I668: 古い登録の入口・共有の「個人用」組織で作られた開発用のデータを消す管理コマンドと、マイグレーション 0029

TC-01〜TC-08（docs/tests/open/I668_auto_test.md）に対応。消す対象と残す対象を同じ DB に並べて流す。
"""
import importlib
from io import StringIO

import pytest
from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from accounts.models import Organization, OrganizationCategory
from problems.models import MediaAsset, Problem, QuizSession, Subject

User = get_user_model()
COMMAND = "cleanup_legacy_register_data"
PASSWORD = "Pass-I668-test"  # pragma: allowlist secret（テスト用ダミー値）


def _migration():
    return importlib.import_module("accounts.migrations.0029_remove_empty_shared_personal_org")


def _shared_org(category, name="個人利用I668"):
    return Organization.objects.create(
        name=name, slug=Organization.SHARED_PERSONAL_SLUG, type=Organization.TYPE_PERSONAL,
        is_individual=False, category=category)


def _user(user_id, org, *, role="user", email=None, **extra):
    return User.objects.create_user(
        user_id=user_id, email=email, password=PASSWORD, organization=org, role=role, **extra)


def _subject_with_problem(org, author, name):
    subject = Subject.objects.create(name=name, slug=f"{name}-slug", organization=org)
    problem = Problem.objects.create(
        subject=subject, organization=org, created_by=author, question=f"{name}の問題",
        problem_type="single", difficulty=1)
    return subject, problem


def _counts():
    return {model.__name__: model.objects.count()
            for model in (Organization, User, Subject, Problem, QuizSession, MediaAsset)}


def _run(*args):
    out = StringIO()
    call_command(COMMAND, *args, stdout=out)
    return out.getvalue()


@pytest.fixture
def world(db, settings):
    settings.DEBUG = True
    # 新しい DB はマイグレーション 0027 が共有の組織を作り、0029 が中身の無いものを消す。残っていても数えを揃える
    Organization.objects.filter(slug=Organization.SHARED_PERSONAL_SLUG, is_individual=False).delete()
    cat = OrganizationCategory.objects.create(name="教育I668", slug="edu-i668")
    w = {}
    # 公式の組織（どの対象からも外す）
    w["official"] = Organization.objects.create(
        name="公式I668", slug="official-i668", type="corporate", is_official=True, category=cat)
    w["official_admin"] = _user("i668_official_admin", w["official"], role="admin",
                                email="i668_official_admin@example.com")
    w["official_subject"], w["official_problem"] = _subject_with_problem(
        w["official"], w["official_admin"], "公式科目I668")
    # ふつうの組織
    w["org_a"] = Organization.objects.create(name="組織AI668", slug="org-a-i668", type="school", category=cat)
    w["admin_a"] = _user("i668_admin_a", w["org_a"], role="admin", email="i668_admin_a@example.com")
    w["member_a"] = _user("i668_member_a", w["org_a"])  # 登録用リンクの形（メールなし）
    w["legacy_member"] = _user("i668_legacy_member", w["org_a"], email="i668_legacy_member@example.com")
    w["superuser"] = _user("i668_superuser", w["org_a"], email="i668_superuser@example.com",
                           is_superuser=True, is_staff=True)
    w["subject_a"], w["problem_a"] = _subject_with_problem(w["org_a"], w["admin_a"], "組織A科目I668")
    w["session_a"] = QuizSession.objects.create(user=w["member_a"], subject=w["subject_a"])
    # 共有の「個人用」組織（T1）
    w["shared"] = _shared_org(cat)
    w["shared_user"] = _user("i668_shared_user", w["shared"], email="i668_shared_user@example.com")
    w["shared_subject"], _ = _subject_with_problem(w["shared"], w["shared_user"], "共有科目I668")
    # 以前の /register のひとりの利用者（T2）
    w["legacy_solo_org"] = Organization.objects.create(
        name="legacy_soloさんの学習", slug="p-i668legacy", type=Organization.TYPE_PERSONAL,
        is_individual=True, category=cat)
    w["legacy_solo"] = _user("i668_legacy_solo", w["legacy_solo_org"], role="admin",
                             email="i668_legacy_solo@example.com")
    w["legacy_solo_subject"], w["legacy_solo_problem"] = _subject_with_problem(
        w["legacy_solo_org"], w["legacy_solo"], "ひとり科目I668")
    # /signup のひとりの利用者（role='user'・科目なし。残す）
    w["new_solo_org"] = Organization.objects.create(
        name="new_soloさんの学習", slug="p-i668new", type=Organization.TYPE_PERSONAL,
        is_individual=True, category=cat)
    w["new_solo"] = _user("i668_new_solo", w["new_solo_org"], email="i668_new_solo@example.com")
    return w


def _exists(obj):
    return type(obj).objects.filter(pk=obj.pk).exists()


# ---- TC-01: 古い形のデータが消える ----
def test_tc01_execute_removes_legacy_data(world):
    _run("--execute")
    for key in ("shared", "shared_user", "shared_subject", "legacy_solo_org", "legacy_solo",
                "legacy_solo_subject", "legacy_solo_problem", "legacy_member"):
        assert not _exists(world[key]), key


# ---- TC-02: 既定は数えるだけで消さない・メールアドレスを出さない ----
def test_tc02_default_only_counts(world):
    before = _counts()
    out = _run()
    assert _counts() == before
    assert "T1" in out and "T2" in out and "T3" in out
    assert "組織 1" in out and "利用者 1" in out
    for user_id in ("i668_shared_user", "i668_legacy_solo", "i668_legacy_member"):
        assert user_id in out
    assert "@" not in out


# ---- TC-03: 残すべきものが残る ----
def test_tc03_execute_keeps_everything_else(world):
    _run("--execute")
    for key in ("official", "official_admin", "official_subject", "official_problem", "org_a", "admin_a",
                "member_a", "subject_a", "problem_a", "session_a", "new_solo_org", "new_solo"):
        assert _exists(world[key]), key


# ---- TC-04: T3 は is_superuser と公式の組織の人を外す ----
def test_tc04_member_target_excludes_superuser_and_official(world):
    official_member = _user("i668_official_member", world["official"], email="i668_official_member@example.com")
    _run("--execute")
    assert _exists(world["superuser"])
    assert _exists(official_member)


# ---- TC-05: DEBUG が偽なら止まる ----
def test_tc05_refuses_without_debug(world, settings):
    settings.DEBUG = False
    before = _counts()
    with pytest.raises(CommandError):
        _run("--execute")
    assert _counts() == before


# ---- TC-06: 2 回目は何もしない ----
def test_tc06_second_run_is_noop(world):
    _run("--execute")
    before = _counts()
    out = _run("--execute")
    assert _counts() == before
    assert "組織 0" in out and "利用者 0" in out
    assert "組織 1" not in out and "利用者 1" not in out


# ---- TC-07: 0029 が中身の無い共有の組織を消す ----
def test_tc07_migration_removes_empty_shared_org(db):
    Organization.objects.filter(slug=Organization.SHARED_PERSONAL_SLUG, is_individual=False).delete()
    cat = OrganizationCategory.objects.create(name="個人I668", slug="personal-i668")
    empty = _shared_org(cat)
    _migration().remove_empty_shared_personal_org(django_apps, None)
    assert not _exists(empty)


# ---- TC-08: 0029 が中身のある共有の組織を残す ----
def test_tc08_migration_keeps_shared_org_with_content(db):
    Organization.objects.filter(slug=Organization.SHARED_PERSONAL_SLUG, is_individual=False).delete()
    cat = OrganizationCategory.objects.create(name="個人I668", slug="personal-i668")
    other = Organization.objects.create(name="ほかI668", slug="other-i668", type="school", category=cat)
    author = _user("i668_author", other, role="admin", email="i668_author@example.com")
    other_subject = Subject.objects.create(name="ほか科目I668", slug="other-subject-i668", organization=other)

    with_user = _shared_org(cat, "利用者だけ")
    _user("i668_in_shared", with_user)
    with_subject = _shared_org(cat, "科目だけ")
    Subject.objects.create(name="共有科目だけI668", slug="shared-subject-only-i668", organization=with_subject)
    with_problem = _shared_org(cat, "問題だけ")
    Problem.objects.create(subject=other_subject, organization=with_problem, created_by=author,
                           question="問題だけI668", problem_type="single", difficulty=1)
    with_asset = _shared_org(cat, "画像だけ")
    MediaAsset.objects.create(organization=with_asset, storage_key="org/i668/problem/a.png")

    _migration().remove_empty_shared_personal_org(django_apps, None)
    for org in (with_user, with_subject, with_problem, with_asset):
        assert _exists(org), org.name
