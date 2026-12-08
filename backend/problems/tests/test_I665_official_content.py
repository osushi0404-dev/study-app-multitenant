"""
I665: 「公式」の組織の科目・問題を、ひとりの利用者だけが読む（テナントの分離の例外・設計書 9.3）

例外は「is_individual=True の利用者 × is_official=True の組織 × 読み取り」だけ。5 つの組み合わせ
（①ひとり×公式＝読める・解答できる ②組織×公式＝見えない・解答できない ③ひとり×ほかの組織＝見えない
④ひとり×書き込み＝できない ⑤公式の管理者×ひとりの記録＝見えない）を API の入口ごとに確かめる。
TC-01〜TC-12・TC-22（docs/tests/open/I665_auto_test.md）に対応。差し替えは失敗の注入（*_fg）だけで使う。
"""
import hashlib
import json
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from core.subject_service import subject_service
from problems import querysets, selectors
from problems.models import (
    Choice, MediaAsset, MediaAssetContent, Problem, QuizAnswer, Subject, UserSubjectAccess,
)
from problems.querysets import learning_org_id
from problems.services import tenant_scope
from studylogs.models import SpacedRepetitionCard

User = get_user_model()

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
       b"\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00"
       b"\x00\x00IEND\xaeB`\x82")


def _org(cat, name, slug, **extra):
    return Organization.objects.create(name=name, slug=slug, type="school", category=cat, is_active=True, **extra)


def _user(user_id, org, role):
    return User.objects.create_user(
        email=f"{user_id}@example.com", user_id=user_id, password=None, organization=org, role=role)


def _subject(org, name, slug):
    return Subject.objects.create(name=name, slug=slug, organization=org)


def _problem(subject, user, question):
    problem = Problem.objects.create(
        subject=subject, organization=subject.organization, created_by=user,
        question=question, problem_type="single", difficulty=1, explanation=f"{question}の解説")
    correct = Choice.objects.create(problem=problem, text="正解", is_correct=True, order=1)
    Choice.objects.create(problem=problem, text="不正解", is_correct=False, order=2)
    return problem, correct


@pytest.fixture
def w(db):
    """公式・ひとり・ふつうの組織 2 つと、それぞれの科目・問題（共通の前提）"""
    cat = OrganizationCategory.objects.create(name="I665", slug="i665-cat")
    official = _org(cat, "公式I665", "i665-official", is_official=True)
    solo_org = _org(cat, "ひとりI665", "i665-solo", is_individual=True)
    old_solo_org = _org(cat, "以前のひとりI665", "i665-old-solo", is_individual=True)
    school = _org(cat, "学校I665", "i665-school")
    other = _org(cat, "別の学校I665", "i665-other")
    data = {
        "cat": cat, "official": official, "solo_org": solo_org, "school": school, "other": other,
        "official_admin": _user("i665_official_admin", official, "admin"),
        "solo": _user("i665_solo", solo_org, "user"),
        "old_solo_admin": _user("i665_old_solo_admin", old_solo_org, "admin"),
        "member": _user("i665_member", school, "user"),
        "school_admin": _user("i665_school_admin", school, "admin"),
        "other_user": _user("i665_other_user", other, "user"),
    }
    data["official_subject"] = _subject(official, "公式の科目", "i665-official-subject")
    data["official_problem"], data["official_correct"] = _problem(
        data["official_subject"], data["official_admin"], "公式の問題")
    data["school_subject"] = _subject(school, "学校の科目", "i665-school-subject")
    data["school_problem"], _ = _problem(data["school_subject"], data["school_admin"], "学校の問題")
    data["other_subject"] = _subject(other, "別の学校の科目", "i665-other-subject")
    data["other_problem"], _ = _problem(data["other_subject"], data["other_user"], "別の学校の問題")
    data["solo_own_subject"] = _subject(solo_org, "ひとりの以前の科目", "i665-solo-own")
    data["solo_own_problem"], _ = _problem(data["solo_own_subject"], data["solo"], "ひとりの以前の問題")
    asset = MediaAsset.objects.create(
        organization=official, subject=data["official_subject"], usage_kind="problem",
        storage_key=f"org/x/subjects/y/problem/{uuid.uuid4()}.png", original_filename="a.png",
        mime_type="image/png", file_size_bytes=len(PNG), checksum_sha256=hashlib.sha256(PNG).hexdigest())
    MediaAssetContent.objects.create(asset=asset, data=PNG)
    data["official_asset"] = asset
    # 科目の一覧のキャッシュ（Redis・組織の番号のキー）は、テストの DB を作り直すと前の実行の値に当たるので消す
    for org in Organization.objects.all():
        subject_service.invalidate_cache(org.id)
    return data


def _client(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    return client


def _results(resp):
    body = resp.json()
    return body["results"] if isinstance(body, dict) and "results" in body else body


def _names(resp):
    return {item["name"] for item in _results(resp)}


def _answer_official(w):
    """ひとりの利用者が公式の科目の回を作り、公式の問題に正しく答える（TC-01b の手順）"""
    client = _client(w["solo"])
    created = client.post("/api/quiz/", {"subject": w["official_subject"].id}, format="json")
    assert created.status_code == status.HTTP_201_CREATED, created.content
    session_id = created.json()["id"]
    nxt = client.get(f"/api/quiz/{session_id}/next_problem/")
    assert nxt.status_code == status.HTTP_200_OK and nxt.json()["id"] == w["official_problem"].id
    answered = client.post(f"/api/quiz/{session_id}/submit_answer/", {
        "problem_id": w["official_problem"].id, "selected_choice_ids": [w["official_correct"].id]}, format="json")
    assert answered.status_code == status.HTTP_200_OK, answered.content
    assert answered.json()["is_correct"] is True
    return session_id


# ---- TC-01: ①ひとり×公式＝読める ----
@pytest.mark.django_db
def test_tc01_individual_reads_official(w):
    client = _client(w["solo"])
    assert _names(client.get("/api/subjects/")) == {"公式の科目"}
    detail = client.get(f"/api/subjects/{w['official_subject'].id}/")
    assert detail.status_code == status.HTTP_200_OK and detail.json()["name"] == "公式の科目"
    assert [s["name"] for s in client.get("/api/user/subjects/available/").json()] == ["公式の科目"]
    put = client.put("/api/user/subjects/", {"subject_ids": [w["official_subject"].id]}, format="json")
    assert put.status_code == status.HTTP_200_OK
    assert [s["id"] for s in put.json()] == [w["official_subject"].id]
    assert [s["id"] for s in client.get("/api/user/subjects/").json()] == [w["official_subject"].id]
    assert client.get(f"/api/media/{w['official_asset'].id}/").status_code == status.HTTP_200_OK


# ---- TC-01b: ①ひとり×公式＝解答できる（記録は本人に付き、公式の問題を指す） ----
@pytest.mark.django_db
def test_tc01b_individual_answers_official(w):
    session_id = _answer_official(w)
    answer = QuizAnswer.objects.get(session_id=session_id)
    assert answer.session.user == w["solo"] and answer.problem == w["official_problem"]
    assert SpacedRepetitionCard.objects.filter(user=w["solo"], problem=w["official_problem"]).count() == 1
    client = _client(w["solo"])
    assert len(client.get(f"/api/quiz/{session_id}/").json()["answers"]) == 1
    cards = _results(client.get("/api/study/sr-cards/"))
    assert len(cards) == 1


def _assert_org_user_cannot_see_official(w):
    member = _client(w["member"])
    admin = _client(w["school_admin"])
    for client in (member, admin):
        assert "公式の科目" not in _names(client.get("/api/subjects/"))
        assert client.get(f"/api/subjects/{w['official_subject'].id}/").status_code == status.HTTP_404_NOT_FOUND
        assert "公式の科目" not in {s["name"] for s in client.get("/api/user/subjects/available/").json()}
        assert client.get(f"/api/media/{w['official_asset'].id}/").status_code == status.HTTP_404_NOT_FOUND
    listed = {p["id"] for p in _results(admin.get("/api/problems/"))}
    assert w["official_problem"].id not in listed
    assert admin.get(f"/api/problems/{w['official_problem'].id}/").status_code == status.HTTP_404_NOT_FOUND


# ---- TC-02: ②組織×公式＝見えない ----
@pytest.mark.django_db
def test_tc02_org_users_cannot_see_official(w):
    _assert_org_user_cannot_see_official(w)


def _patch_learning_org_id(monkeypatch, fn):
    for module in (querysets, tenant_scope, selectors):
        monkeypatch.setattr(module, "learning_org_id", fn)


# ---- TC-02-FG: 例外を組織の利用者にも広げると TC-02 の確かめが落ちる ----
@pytest.mark.django_db
def test_tc02_fg_broadened_exception_is_caught(w, monkeypatch):
    official_id = w["official"].id
    _patch_learning_org_id(monkeypatch, lambda user: official_id)
    with pytest.raises(AssertionError):
        _assert_org_user_cannot_see_official(w)


# ---- TC-03: ②組織×公式＝解答できない・記録が増えない ----
@pytest.mark.django_db
def test_tc03_org_user_cannot_answer_official(w):
    client = _client(w["member"])
    created = client.post("/api/quiz/", {"subject": w["official_subject"].id}, format="json")
    assert created.status_code == status.HTTP_400_BAD_REQUEST
    own = client.post("/api/quiz/", {"subject": w["school_subject"].id}, format="json")
    assert own.status_code == status.HTTP_201_CREATED
    before = QuizAnswer.objects.count()
    resp = client.post(f"/api/quiz/{own.json()['id']}/submit_answer/", {
        "problem_id": w["official_problem"].id, "selected_choice_ids": [w["official_correct"].id]}, format="json")
    assert resp.status_code == status.HTTP_404_NOT_FOUND
    assert QuizAnswer.objects.count() == before
    put = client.put("/api/user/subjects/", {"subject_ids": [w["official_subject"].id]}, format="json")
    assert put.status_code == status.HTTP_400_BAD_REQUEST
    assert not UserSubjectAccess.objects.filter(user=w["member"]).exists()
    card = client.post("/api/study/spaced-repetition/create_card/", {"problem_id": w["official_problem"].id},
                       format="json")
    assert card.status_code == status.HTTP_404_NOT_FOUND
    assert not SpacedRepetitionCard.objects.filter(user=w["member"]).exists()


# ---- TC-04: ③ひとり×公式以外のほかの組織・本人の以前の科目＝見えない・解答できない ----
@pytest.mark.django_db
def test_tc04_individual_cannot_see_other_orgs(w):
    client = _client(w["solo"])
    for subject in (w["school_subject"], w["solo_own_subject"]):
        assert client.get(f"/api/subjects/{subject.id}/").status_code == status.HTTP_404_NOT_FOUND
    assert client.post("/api/quiz/", {"subject": w["school_subject"].id},
                       format="json").status_code == status.HTTP_400_BAD_REQUEST
    session = client.post("/api/quiz/", {"subject": w["official_subject"].id}, format="json").json()
    before = QuizAnswer.objects.count()
    for problem in (w["other_problem"], w["solo_own_problem"]):
        resp = client.post(f"/api/quiz/{session['id']}/submit_answer/", {
            "problem_id": problem.id, "selected_choice_ids": []}, format="json")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
    assert QuizAnswer.objects.count() == before
    assert client.post("/api/study/spaced-repetition/create_card/", {"problem_id": w["school_problem"].id},
                       format="json").status_code == status.HTTP_404_NOT_FOUND


def _assert_learning_org_ids(w, fn):
    no_org = User.objects.filter(user_id="i665_noorg").first() or User.objects.create_user(
        email="i665_noorg@example.com", user_id="i665_noorg", password=None)
    assert fn(w["solo"]) == w["official"].id
    assert fn(w["member"]) == w["school"].id
    assert fn(w["official_admin"]) == w["official"].id
    assert fn(no_org) is None
    Organization.objects.filter(pk=w["official"].pk).update(is_active=False)
    assert fn(User.objects.get(pk=w["solo"].pk)) is None


# ---- TC-05: learning_org_id の値 ----
@pytest.mark.django_db
def test_tc05_learning_org_id(w):
    _assert_learning_org_ids(w, learning_org_id)
    Organization.objects.filter(pk=w["official"].pk).update(is_active=True, is_official=False)
    assert learning_org_id(User.objects.get(pk=w["solo"].pk)) is None


# ---- TC-05-FG: 判定を外した関数・全員に公式を返す関数は TC-05 の確かめに落ちる ----
@pytest.mark.django_db
def test_tc05_fg_wrong_functions_are_caught(w):
    official_id = w["official"].id
    for wrong in (lambda user: user.organization_id, lambda user: official_id):
        with pytest.raises(AssertionError):
            _assert_learning_org_ids(w, wrong)
        Organization.objects.filter(pk=official_id).update(is_active=True)


def _counts():
    return Subject.objects.count(), Problem.objects.count(), MediaAsset.objects.count()


# ---- TC-06: ④ひとり×公式の作成・編集・削除＝できない ----
@pytest.mark.django_db
def test_tc06_individual_cannot_write_official(w):
    client = _client(w["solo"])
    before = _counts()
    sid, pid = w["official_subject"].id, w["official_problem"].id
    payload = {
        "subject": sid, "question_text": "新規", "problem_type": "single_choice", "difficulty": "easy",
        "explanation": "解説", "choices": [json.dumps({"text": "A", "is_correct": True}),
                                          json.dumps({"text": "B", "is_correct": False})],
    }
    responses = [
        client.post("/api/subjects/", {"name": "x"}, format="json"),
        client.patch(f"/api/subjects/{sid}/", {"name": "y"}, format="json"),
        client.delete(f"/api/subjects/{sid}/"),
        client.get("/api/problems/"),
        client.post("/api/problems/", payload, format="multipart"),
        client.patch(f"/api/problems/{pid}/", {"explanation": "x"}, format="multipart"),
        client.delete(f"/api/problems/{pid}/"),
        client.post(f"/api/problems/{pid}/images/upload/", {}, format="multipart"),
        client.post("/api/problems/generate_ai/", {"subject_id": sid}, format="json"),
    ]
    assert [r.status_code for r in responses] == [status.HTTP_403_FORBIDDEN] * len(responses)
    assert all("error" in r.json() for r in responses)
    assert _counts() == before
    assert Subject.objects.get(pk=sid).name == "公式の科目"
    assert Problem.objects.get(pk=pid).is_deleted is False


# ---- TC-07: 以前の形のひとりの利用者（role=admin）も書けない ----
@pytest.mark.django_db
def test_tc07_old_individual_admin_cannot_write(w):
    client = _client(w["old_solo_admin"])
    before = Subject.objects.count()
    assert client.post("/api/subjects/", {"name": "自分の科目"},
                       format="json").status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/problems/").status_code == status.HTTP_403_FORBIDDEN
    assert client.patch(f"/api/subjects/{w['official_subject'].id}/", {"name": "y"},
                        format="json").status_code == status.HTTP_403_FORBIDDEN
    assert Subject.objects.count() == before


# ---- TC-08: DB の制約 ----
@pytest.mark.django_db
def test_tc08_second_official_is_rejected(w):
    with pytest.raises(IntegrityError, match="unique_official_organization"):
        with transaction.atomic():
            _org(w["cat"], "2つ目の公式", "i665-official-2", is_official=True)
    assert Organization.objects.filter(is_official=True).count() == 1


@pytest.mark.django_db
def test_tc08_official_cannot_be_individual(db):
    cat = OrganizationCategory.objects.create(name="I665b", slug="i665-cat-b")
    with pytest.raises(IntegrityError, match="official_org_not_individual"):
        with transaction.atomic():
            _org(cat, "ひとりの公式", "i665-solo-official", is_official=True, is_individual=True)
    assert Organization.objects.filter(is_official=True).count() == 0


# ---- TC-09: 公式の組織の管理者はふつうに作れる・直せる（キャッシュも消える） ----
@pytest.mark.django_db
def test_tc09_official_admin_manages_content(w):
    solo = _client(w["solo"])
    assert _names(solo.get("/api/subjects/")) == {"公式の科目"}  # キャッシュを作る
    admin = _client(w["official_admin"])
    assert admin.post("/api/subjects/", {"name": "公式の新しい科目"},
                      format="json").status_code == status.HTTP_201_CREATED
    created = admin.post("/api/problems/", {
        "subject": w["official_subject"].id, "question_text": "公式の新しい問題", "problem_type": "single_choice",
        "difficulty": "easy", "explanation": "解説",
        "choices": [json.dumps({"text": "A", "is_correct": True}), json.dumps({"text": "B", "is_correct": False})],
    }, format="multipart")
    assert created.status_code == status.HTTP_201_CREATED, created.content
    patched = admin.patch(f"/api/problems/{w['official_problem'].id}/", {"question_text": "直した"},
                          format="multipart")
    assert patched.status_code == status.HTTP_200_OK
    assert _names(solo.get("/api/subjects/")) == {"公式の科目", "公式の新しい科目"}


# ---- TC-10: ⑤公式の管理者×ひとりの記録＝見えない ----
@pytest.mark.django_db
def test_tc10_official_admin_cannot_see_individual_records(w):
    session_id = _answer_official(w)
    admin = _client(w["official_admin"])
    assert _results(admin.get("/api/quiz/")) == []
    assert admin.get(f"/api/quiz/{session_id}/").status_code == status.HTTP_404_NOT_FOUND
    assert _results(admin.get("/api/study/sr-cards/")) == []
    assert _results(admin.get("/api/study/sr-reviews/")) == []
    overview = admin.get("/api/dashboard/overview/")
    assert overview.status_code == status.HTTP_200_OK
    assert overview.json()["totals"]["answered_count"] == 0
    members = admin.get("/api/members/")
    assert members.status_code == status.HTTP_403_FORBIDDEN
    assert "i665_solo" not in members.content.decode()


# ---- TC-11: 公式の科目が 0 件・公式の組織が無いとき ----
@pytest.mark.django_db
def test_tc11_no_official_subjects(w):
    Subject.objects.filter(organization=w["official"]).delete()
    client = _client(w["solo"])
    assert client.get("/api/user/subjects/available/").json() == []
    assert _results(client.get("/api/subjects/")) == []
    Organization.objects.filter(pk=w["official"].pk).update(is_official=False)
    client = _client(User.objects.get(pk=w["solo"].pk))
    assert client.get("/api/user/subjects/available/").json() == []
    assert _results(client.get("/api/subjects/")) == []


# ---- TC-11b: 選んだ公式の科目が後で消されたとき ----
@pytest.mark.django_db
def test_tc11b_selected_official_subject_deleted(w):
    solo = _client(w["solo"])
    solo.put("/api/user/subjects/", {"subject_ids": [w["official_subject"].id]}, format="json")
    deleted = _client(w["official_admin"]).delete(f"/api/subjects/{w['official_subject'].id}/")
    assert deleted.status_code == status.HTTP_204_NO_CONTENT
    assert solo.get("/api/user/subjects/").json() == []
    assert solo.get("/api/dashboard/overview/").status_code == status.HTTP_200_OK
    assert solo.post("/api/quiz/", {"subject": w["official_subject"].id},
                     format="json").status_code == status.HTTP_400_BAD_REQUEST


# ---- TC-11c: 公式の問題の論理削除の後も記録は残り、出題から外れる ----
@pytest.mark.django_db
def test_tc11c_soft_deleted_official_problem_keeps_records(w):
    _answer_official(w)
    answers, cards = QuizAnswer.objects.count(), SpacedRepetitionCard.objects.count()
    deleted = _client(w["official_admin"]).delete(f"/api/problems/{w['official_problem'].id}/")
    assert deleted.status_code == status.HTTP_204_NO_CONTENT
    assert Problem.objects.get(pk=w["official_problem"].pk).is_deleted is True
    assert (QuizAnswer.objects.count(), SpacedRepetitionCard.objects.count()) == (answers, cards)
    solo = _client(w["solo"])
    session = solo.post("/api/quiz/", {"subject": w["official_subject"].id}, format="json")
    assert solo.get(f"/api/quiz/{session.json()['id']}/next_problem/").status_code == status.HTTP_404_NOT_FOUND


# ---- TC-12: 共有の「個人用」組織（is_individual=False）のメンバーは例外に当たらない ----
@pytest.mark.django_db
def test_tc12_shared_personal_member_cannot_see_official(w):
    shared = Organization.objects.filter(slug=Organization.SHARED_PERSONAL_SLUG, is_individual=False).first()
    if shared is None:
        shared = Organization.objects.create(
            name="個人利用I665", slug=Organization.SHARED_PERSONAL_SLUG, type=Organization.TYPE_PERSONAL,
            category=w["cat"], is_active=True, is_individual=False)
    member = _user("i665_shared_member", shared, "user")
    resp = _client(member).get(f"/api/subjects/{w['official_subject'].id}/")
    assert resp.status_code == status.HTTP_404_NOT_FOUND


# ---- TC-22: 公式の組織は招待の引き当てに出ない ----
@pytest.mark.django_db
def test_tc22_official_is_not_invitable(w):
    anon = _client()
    slug = w["official"].slug
    for route in ("/api/subjects/public/", "/api/organizations/subjects/public/"):
        resp = anon.get(f"{route}?slug={slug}")  # 存在しない組織と同じ 200・[]
        assert resp.status_code == status.HTTP_200_OK and resp.json() == []
    before = User.objects.filter(organization=w["official"]).count()
    resp = anon.post(f"/api/auth/register/{slug}/", {
        "email": "i665_joiner@example.com", "user_id": "i665_joiner", "password": "Str0ng!Pass#665",
        "password_confirm": "Str0ng!Pass#665"}, format="json")  # pragma: allowlist secret
    assert resp.status_code == status.HTTP_400_BAD_REQUEST
    assert resp.json()["error"]["main_message"] == "組織の設定に失敗しました"
    assert User.objects.filter(organization=w["official"]).count() == before
    assert _client(w["official_admin"]).get("/api/auth/me/").json()["can_manage_members"] is False


# ---- TC-24: ひとりの利用者に、問題を作った人（公式の組織の管理者）の情報が届かない（#721 F1） ----
def _keys(node):
    if isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from _keys(value)
    elif isinstance(node, list):
        for item in node:
            yield from _keys(item)


@pytest.mark.django_db
def test_tc24_individual_does_not_receive_problem_creator(w):
    session_id = _answer_official(w)
    client = _client(w["solo"])
    detail = client.get(f"/api/quiz/{session_id}/")
    cards = client.get("/api/study/sr-cards/")
    assert detail.status_code == status.HTTP_200_OK and cards.status_code == status.HTTP_200_OK
    # 問題が応答に入っていること（空の応答で合格しない）
    assert detail.json()["answers"][0]["problem"]["id"] == w["official_problem"].id
    assert _results(cards)[0]["problem"]["id"] == w["official_problem"].id
    admin = w["official_admin"]
    for resp in (detail, cards):
        keys = set(_keys(resp.json()))
        assert not keys & {"created_by", "created_by_username"}, keys
        text = resp.content.decode()
        assert admin.user_id not in text and admin.email not in text
