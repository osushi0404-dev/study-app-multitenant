"""
I734: ひとりで使う人（「公式」の組織の一般のメンバー）は、公式の科目・問題を自分の組織として読む

テナントの分離に例外は無い（learning_org_id は自分の組織）。TC-08〜TC-11（docs/tests/open/I734_auto_test.md）に対応。
"""
import hashlib
import json
import uuid

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from core.subject_service import subject_service
from problems.models import Choice, MediaAsset, MediaAssetContent, Problem, Subject

User = get_user_model()

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
       b"\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00"
       b"\x00\x00IEND\xaeB`\x82")


def _org(cat, slug, **extra):
    fields = {"name": slug, "slug": slug, "type": "school", "category": cat, "is_active": True, **extra}
    return Organization.objects.create(**fields)


def _user(user_id, org, role="user"):
    return User.objects.create_user(
        email=f"{user_id}@example.com", user_id=user_id, password=None, organization=org, role=role)


def _problem(subject, user, question):
    problem = Problem.objects.create(
        subject=subject, organization=subject.organization, created_by=user,
        question=question, problem_type="single", difficulty=1)
    correct = Choice.objects.create(problem=problem, text="正解", is_correct=True, order=1)
    Choice.objects.create(problem=problem, text="不正解", is_correct=False, order=2)
    return problem, correct


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _results(resp):
    body = resp.json()
    return body["results"] if isinstance(body, dict) and "results" in body else body


@pytest.fixture
def w(db):
    cat = OrganizationCategory.objects.create(name="I734r", slug="i734r-cat")
    official = _org(cat, "i734r-official", is_official=True)
    org_a = _org(cat, "i734r-org-a")
    data = {
        "official": official, "org_a": org_a,
        "op_admin": _user("r_op_admin", official, "admin"),
        "solo1": _user("r_solo1", official),
        "a_admin": _user("r_a_admin", org_a, "admin"),
        "a_user": _user("r_a_user", org_a),
    }
    data["off_subj"] = Subject.objects.create(name="公式の科目", slug="i734r-off", organization=official)
    data["off_prob"], data["off_correct"] = _problem(data["off_subj"], data["op_admin"], "公式の問題")
    data["a_subj"] = Subject.objects.create(name="組織Aの科目", slug="i734r-a", organization=org_a)
    _problem(data["a_subj"], data["a_admin"], "組織Aの問題")
    asset = MediaAsset.objects.create(
        organization=official, subject=data["off_subj"], usage_kind="problem",
        storage_key=f"org/x/subjects/y/problem/{uuid.uuid4()}.png", original_filename="a.png",
        mime_type="image/png", file_size_bytes=len(PNG), checksum_sha256=hashlib.sha256(PNG).hexdigest())
    MediaAssetContent.objects.create(asset=asset, data=PNG)
    data["off_asset"] = asset
    # 科目の一覧のキャッシュ（Redis・組織の番号のキー）は、テストの DB を作り直すと前の実行の値に当たるので消す
    for org in Organization.objects.all():
        subject_service.invalidate_cache(org.id)
    return data


@pytest.mark.django_db
def test_tc08_individual_user_reads_official_and_starts_quiz(w):
    client = _client(w["solo1"])
    assert {s["name"] for s in _results(client.get("/api/subjects/"))} == {"公式の科目"}
    created = client.post("/api/quiz/", {"subject": w["off_subj"].id}, format="json")
    assert created.status_code == status.HTTP_201_CREATED, created.content
    nxt = client.get(f"/api/quiz/{created.json()['id']}/next_problem/")
    assert nxt.status_code == status.HTTP_200_OK and nxt.json()["id"] == w["off_prob"].id


@pytest.mark.django_db
def test_tc09_individual_user_cannot_write(w):
    client = _client(w["solo1"])
    sid, pid = w["off_subj"].id, w["off_prob"].id
    payload = {
        "subject": sid, "question_text": "新規", "problem_type": "single_choice", "difficulty": "easy",
        "explanation": "解説", "choices": [json.dumps({"text": "A", "is_correct": True}),
                                          json.dumps({"text": "B", "is_correct": False})],
    }
    before = (Subject.objects.count(), Problem.objects.filter(is_deleted=False).count())
    responses = [
        client.post("/api/subjects/", {"name": "x"}, format="json"),
        client.post("/api/problems/", payload, format="multipart"),
        client.patch(f"/api/subjects/{sid}/", {"name": "y"}, format="json"),
        client.delete(f"/api/problems/{pid}/"),
    ]
    assert [r.status_code for r in responses] == [status.HTTP_403_FORBIDDEN] * len(responses)
    assert (Subject.objects.count(), Problem.objects.filter(is_deleted=False).count()) == before
    assert Subject.objects.get(pk=sid).name == "公式の科目"


@pytest.mark.django_db
def test_tc10_tenants_stay_separated(w):
    for user in (w["a_user"], w["a_admin"]):
        client = _client(user)
        assert "公式の科目" not in {s["name"] for s in _results(client.get("/api/subjects/"))}
        assert client.get(f"/api/subjects/{w['off_subj'].id}/").status_code == status.HTTP_404_NOT_FOUND
        assert client.get(f"/api/media/{w['off_asset'].id}/").status_code == status.HTTP_404_NOT_FOUND
    solo = _client(w["solo1"])
    assert solo.get(f"/api/subjects/{w['a_subj'].id}/").status_code == status.HTTP_404_NOT_FOUND
    assert solo.get(f"/api/media/{w['off_asset'].id}/").status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_tc11_individual_user_reads_own_records(w):
    client = _client(w["solo1"])
    session = client.post("/api/quiz/", {"subject": w["off_subj"].id}, format="json").json()
    answered = client.post(f"/api/quiz/{session['id']}/submit_answer/", {
        "problem_id": w["off_prob"].id, "selected_choice_ids": [w["off_correct"].id]}, format="json")
    assert answered.status_code == status.HTTP_200_OK, answered.content
    assert len(client.get(f"/api/quiz/{session['id']}/").json()["answers"]) == 1
    assert [s["id"] for s in _results(client.get("/api/quiz/"))] == [session["id"]]
    overview = client.get("/api/dashboard/overview/")
    assert overview.status_code == status.HTTP_200_OK
    assert overview.json()["totals"]["answered_count"] == 1
