"""I668: 古い登録の入口・共有の「個人用」組織で作られた開発用のデータを消す管理コマンドと、マイグレーション 0029

TC-01〜TC-06（docs/tests/open/I668_auto_test.md）に対応。消す対象と残す対象を同じ DB に並べて流す。
I734 で本人ひとりの組織の印（is_individual）を消したので、T2（以前の /register のひとりの利用者の組織）を対象から
外し（見分けられない。中身のある古い組織はふつうの組織として残る）、ひとりで使う人は「公式」の組織のメンバーにした。
マイグレーション 0029 のテスト（TC-07・TC-08）は、今のモデルで過去のマイグレーションの関数を呼ぶ形で、列を消すと
動かないので消した（0029 は流し終えた過去のマイグレーション・I734 の計画変更記録）。
"""
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from accounts.models import Organization, OrganizationCategory
from problems.models import MediaAsset, Problem, QuizSession, Subject

User = get_user_model()
COMMAND = "cleanup_legacy_register_data"
PASSWORD = "Pass-I668-test"  # pragma: allowlist secret（テスト用ダミー値）


def _shared_org(category, name="個人利用I668"):
    return Organization.objects.create(
        name=name, slug=Organization.SHARED_PERSONAL_SLUG, type=Organization.TYPE_PERSONAL, category=category)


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
    Organization.objects.filter(slug=Organization.SHARED_PERSONAL_SLUG).delete()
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
    # 以前の /register のひとりの利用者の組織（I734 で T2 を外したので、ふつうの組織として残る）
    w["legacy_solo_org"] = Organization.objects.create(
        name="legacy_soloさんの学習", slug="p-i668legacy", type=Organization.TYPE_PERSONAL, category=cat)
    w["legacy_solo"] = _user("i668_legacy_solo", w["legacy_solo_org"], role="admin",
                             email="i668_legacy_solo@example.com")
    w["legacy_solo_subject"], w["legacy_solo_problem"] = _subject_with_problem(
        w["legacy_solo_org"], w["legacy_solo"], "ひとり科目I668")
    # /signup のひとりの利用者（「公式」の組織の role='user'・メールアドレスあり。T3 に数えず残す・I734 TC-20）
    w["new_solo"] = _user("i668_new_solo", w["official"], email="i668_new_solo@example.com")
    # 0030 で公式の組織へ移らなかった /signup のひとりの利用者（本人ひとりの組織・role='user'・メールあり。
    # 公式の組織が無い DB・中身のある組織のとき。T3 に数えず残す・I734 の fix-loop F1）
    w["unmoved_solo_org"] = Organization.objects.create(
        name="unmoved_soloさんの学習", slug="p-0123456789ab", type=Organization.TYPE_PERSONAL, category=cat)
    w["unmoved_solo"] = _user("i668_unmoved_solo", w["unmoved_solo_org"], email="i668_unmoved_solo@example.com")
    return w


def _exists(obj):
    return type(obj).objects.filter(pk=obj.pk).exists()


# ---- TC-01: 古い形のデータが消える ----
def test_tc01_execute_removes_legacy_data(world):
    _run("--execute")
    for key in ("shared", "shared_user", "shared_subject", "legacy_member"):
        assert not _exists(world[key]), key


# ---- TC-02: 既定は数えるだけで消さない・メールアドレスを出さない ----
def test_tc02_default_only_counts(world):
    before = _counts()
    out = _run()
    assert _counts() == before
    assert "T1" in out and "T2" not in out and "T3" in out
    assert "組織 1" in out and "利用者 1" in out
    for user_id in ("i668_shared_user", "i668_legacy_member"):
        assert user_id in out
    for user_id in ("i668_legacy_solo", "i668_new_solo", "i668_unmoved_solo"):
        assert user_id not in out
    assert "@" not in out


# ---- TC-03: 残すべきものが残る ----
def test_tc03_execute_keeps_everything_else(world):
    _run("--execute")
    for key in ("official", "official_admin", "official_subject", "official_problem", "org_a", "admin_a",
                "member_a", "subject_a", "problem_a", "session_a", "new_solo", "unmoved_solo_org", "unmoved_solo",
                "legacy_solo_org", "legacy_solo", "legacy_solo_subject", "legacy_solo_problem"):
        assert _exists(world[key]), key


# ---- TC-04: T3 は is_superuser と公式の組織の人を外す ----
def test_tc04_member_target_excludes_superuser_and_official(world):
    official_member = _user("i668_official_member", world["official"], email="i668_official_member@example.com")
    _run("--execute")
    assert _exists(world["superuser"])
    assert _exists(official_member)


# ---- I737 TC-05: T3 は運営（is_staff・is_superuser でない）も外す ----
def test_tc07_member_target_excludes_staff(world):
    staff = _user("i668_staff_member", world["org_a"], email="i668_staff_member@example.com", is_staff=True)
    out = _run()
    assert "i668_staff_member" not in out
    assert "利用者 1" in out and "i668_legacy_member" in out
    _run("--execute")
    assert _exists(staff)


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


# ---- TC-20b（I734 fix-loop F1）: 本人ひとりの組織の外し方は type と slug の頭の両方で見る ----
def test_tc20b_solo_org_exclusion_needs_personal_type_and_prefix(world):
    # slug が p- でも種類が personal でない組織のメンバーは、以前の招待リンクのメンバーとして数える
    other_org = Organization.objects.create(
        name="p始まりの学校I668", slug="p-school-i668", type="school", category=world["org_a"].category)
    other_member = _user("i668_p_school_member", other_org, email="i668_p_school_member@example.com")
    out = _run()
    assert "利用者 2" in out
    assert "i668_p_school_member" in out and "i668_unmoved_solo" not in out
    _run("--execute")
    assert not _exists(other_member)
    assert _exists(world["unmoved_solo"])
