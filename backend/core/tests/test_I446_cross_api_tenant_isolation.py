"""
I446: アプリの全経路を表に載せ、組織・本人の境界を横断で確かめる。

- 番号を受け取る経路: 他組織・全体共有（科目・問題のとき）・同じ組織の別の利用者（本人の記録のとき）の
  番号を、存在しない番号と同じ応答（ステータスと、番号を伏せた本文）で断る（IdCheck）
- 番号を受け取らない一覧・集計: 他組織・別の利用者の中身が出ない（ListCheck）
- 自分の古い記録（他組織の問題への回答を持つクイズの回）からも他組織の中身が出ない（OwnCheck）
- 運用者専用の経路は、組織管理者・一般の利用者が断られる（StaffOnlyCheck）
- 表に無い経路・実在しない表の行があれば落ちる（test_route_table_matches_urlconf）
- 一覧・集計は、ほかの利用者（同じ組織・他組織）の記録を消す前と後で応答が変わらない（集計の数字に他人の記録が
  混ざらない・I737 F8。test_list_unchanged_without_other_users_records）

新しい経路を足したら、ROUTE_TABLE（確かめる）か OUT_OF_SCOPE（理由）に 1 行足す。
- 番号（URL・本文・クエリ）を受け取る → IdCheck（相手の記録の種類・期待するステータス）
- 一覧・集計を返す → ListCheck
- 運用者専用 → StaffOnlyCheck
- 問題・科目・記録の番号を受け取らず中身も返さない → OUT_OF_SCOPE に理由

TC-01〜TC-06（docs/tests/open/I446_auto_test.md）に対応。
"""
import json
import re
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Optional
from unittest import mock

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.urls import URLResolver, get_resolver
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Organization, OrganizationCategory
from problems.models import (
    Choice, MediaAsset, MediaAssetContent, Problem, ProblemMediaAsset, QuizAnswer, QuizSession,
    Subject, UserSubjectAccess,
)
from studylogs.models import SpacedRepetitionCard, SpacedRepetitionReview

User = get_user_model()

# 他組織・全体共有・同じ組織の別の利用者の記録は 446xxxx の番号で作る（本文の番号を伏せるときに
# 日時などほかの数字を誤って伏せないため）。存在しない番号は 4469999
MISSING_ID = 4469999
FOREIGN_UUID = "00000000-0000-4000-8000-000000446001"
MISSING_UUID = "00000000-0000-4000-8000-000000446999"
ID_PATTERN = re.compile(r"(?<!\d)446\d{4}(?!\d)|00000000-0000-4000-8000-000000446\d{3}")
FOREIGN_MARK = "越境I446"
SAME_ORG_MARK = "別人I446"

FOREIGN_PK = {
    "subject": 4460001, "problem": 4460002, "session": 4460003,
    "card": 4460006, "review": 4460007,
}
SAME_ORG_PK = {key: pk + 100 for key, pk in FOREIGN_PK.items()
               if key not in ("subject", "problem")}  # 同じ組織の科目・問題は作らない
SHARED_PK = {"subject": 4460201, "problem": 4460202}

MODELS = {
    "subject": Subject, "problem": Problem, "session": QuizSession,
    "card": SpacedRepetitionCard, "review": SpacedRepetitionReview,
    "asset": MediaAsset,
    "User": User, "QuizAnswer": QuizAnswer, "UserSubjectAccess": UserSubjectAccess,
}


# ---------------------------------------------------------------- 確かめ方 ----
@dataclass(frozen=True)
class IdCheck:
    """番号を入れて、他組織・全体共有・同じ組織の別の利用者を存在しない番号と比べる"""
    actor: str  # "user"・"org_admin"・"anon"
    where: str  # "path"・"body"・"query"
    param: str
    target: str  # MODELS のキー（相手の記録の種類）
    status: int
    same_org: bool = False
    fmt: str = "json"
    path_extra: tuple = ()  # ((名前, 値), ...)。値が "@" で始まれば world の参照
    body_extra: tuple = ()
    writes: Optional[tuple] = None  # ("same", "")・("own", 種類)・("count", モデル)
    list_param: bool = False
    own_status: Optional[int] = None  # 正の対照（自分・自組織の番号で呼んだときのステータス）
    xfail: str = ""


@dataclass(frozen=True)
class ListCheck:
    """番号を入れずに呼び、200 で、他組織・別の利用者の中身が出ない"""
    actor: str = "user"
    xfail: str = ""


@dataclass(frozen=True)
class OwnCheck:
    """他組織を指す古いデータを持つ自分の記録の番号で呼び、他組織の中身が出ない"""
    own: str  # world のキー（URL の <pk> に入れる・一般の利用者で呼ぶ）


@dataclass(frozen=True)
class StaffOnlyCheck:
    """運用者専用。組織管理者・一般の利用者は断られる"""
    status: int


DRF_STAFF = [StaffOnlyCheck(403)]
DJANGO_STAFF = [StaffOnlyCheck(302)]
LIST = [ListCheck()]


def _subj_body(param="subject", status=400, actor="user", **kw):
    return IdCheck(actor, "body", param, "subject", status, **kw)


def _detail(target, actor="user", same_org=False, method="GET", body=(), fmt="json"):
    """URL の <pk> の確かめ（GET は正の対照つき・書き込みは相手が変わらない）"""
    if method == "GET":
        return IdCheck(actor, "path", "pk", target, 404, same_org=same_org, own_status=200)
    return IdCheck(actor, "path", "pk", target, 404, same_org=same_org, body_extra=body,
                   fmt=fmt, writes=("same", ""))


PROBLEM_FIELDS = (("question", "I446"), ("problem_type", "single"), ("difficulty", 1),
                  ("explanation", "I446"))
SR = "api/study/spaced-repetition/"

ROUTE_TABLE = {
    # ---- 運用者専用 ----
    **{f"GET {p}": DJANGO_STAFF for p in (
        "monitoring/status/", "monitoring/errors/", "monitoring/performance/",
        "monitoring/activity/", "monitoring/alerts/", "cache/stats/")},
    "POST cache/clear/": DJANGO_STAFF,
    "GET api/admin/users/": DRF_STAFF,
    "POST api/admin/users/": DRF_STAFF,
    "GET api/admin/users/statistics/": DRF_STAFF,
    **{f"{m} api/admin/users/<pk>/": DRF_STAFF for m in ("GET", "PUT", "PATCH", "DELETE")},
    "POST api/admin/users/<pk>/reset_password/": DRF_STAFF,
    "POST api/admin/users/<pk>/toggle_active/": DRF_STAFF,
    # I620: 運営の登録用リンク・パスキー（組織の管理者・一般の利用者は 403）
    "GET api/admin/users/<pk>/passkeys/": DRF_STAFF,
    **{f"{m} api/admin/users/<pk>/registration-link/": DRF_STAFF for m in ("POST", "DELETE")},
    # ---- 本人の情報 ----
    "GET api/auth/me/": LIST,
    "GET api/settings/": LIST,
    "GET api/streak/": LIST,
    # ---- 科目 ----
    **{k: v for prefix in ("api/subjects/", "api/organizations/subjects/") for k, v in {
        f"GET {prefix}": LIST,
        f"GET {prefix}<pk>/": [_detail("subject")],
        **{f"{m} {prefix}<pk>/": [_detail("subject", "org_admin", method=m,
                                          body=(("name", "I446"),))]
           for m in ("PUT", "PATCH", "DELETE")},
        # I541: 削除で消える件数（組織の管理者だけ）
        f"GET {prefix}<pk>/deletion-summary/": [_detail("subject", "org_admin")],
    }.items()},
    # ---- 問題 ----
    "GET api/problems/": [ListCheck("org_admin"),
                          IdCheck("org_admin", "query", "subject", "subject", 200)],
    "POST api/problems/": [_subj_body(actor="org_admin", fmt="multipart",
                                      body_extra=PROBLEM_FIELDS, writes=("count", "problem"))],
    "POST api/problems/generate_ai/": [_subj_body(
        "subject_id", 404, "org_admin", fmt="multipart", body_extra=(("save_to_db", "false"),),
        writes=("count", "problem"))],
    "POST api/problems/generate_adaptive/": [_subj_body(
        "subject_id", 404, "org_admin", fmt="multipart", writes=("count", "problem"))],
    "GET api/problems/<pk>/": [_detail("problem", "org_admin")],
    "DELETE api/problems/<pk>/": [_detail("problem", "org_admin", method="DELETE")],
    **{f"{m} api/problems/<pk>/": [
        _detail("problem", "org_admin", method=m, body=PROBLEM_FIELDS, fmt="multipart"),
        _subj_body(actor="org_admin", fmt="multipart", path_extra=(("pk", "@own.problem"),),
                   body_extra=PROBLEM_FIELDS if m == "PUT" else (), writes=("own", "problem")),
    ] for m in ("PUT", "PATCH")},
    "POST api/problems/<pk>/images/upload/": [IdCheck(
        "org_admin", "path", "pk", "problem", 404, fmt="multipart",
        body_extra=(("usage_kind", "problem"),))],
    "DELETE api/problems/<pk>/images/delete/<asset_id>/": [
        IdCheck("org_admin", "path", "pk", "problem", 404,
                path_extra=(("asset_id", "@foreign.asset"),)),
        IdCheck("org_admin", "path", "asset_id", "asset", 404,
                path_extra=(("pk", "@own.problem"),), writes=("same", "")),
    ],
    # I587: 画像の中身の配信（組織の境界で絞る・他組織は存在しない番号と同じ 404）
    "GET api/media/<asset_id>/": [IdCheck("user", "path", "asset_id", "asset", 404)],
    # ---- クイズ ----
    "GET api/quiz/": LIST,
    "POST api/quiz/": [_subj_body(writes=("count", "session")),
                       # I466: 苦手を優先のモードでも他組織の科目は同じに断る
                       _subj_body(body_extra=(("mode", "weak"),), writes=("count", "session"))],
    "GET api/quiz/<pk>/": [_detail("session", same_org=True), OwnCheck("own.session_mixed")],
    "POST api/quiz/<pk>/end/": [_detail("session", same_org=True, method="POST"),
                                OwnCheck("own.session_mixed")],
    "GET api/quiz/<pk>/next_problem/": [
        IdCheck("user", "path", "pk", "session", 404, same_org=True)],
    "POST api/quiz/<pk>/submit_answer/": [
        _detail("session", same_org=True, method="POST",
                body=(("problem_id", "@own.problem"), ("selected_choice_ids", []))),
        IdCheck("user", "body", "problem_id", "problem", 404,
                path_extra=(("pk", "@own.session_mixed"),),
                body_extra=(("selected_choice_ids", []),),
                writes=("count", "QuizAnswer")),
    ],
    "GET api/user/subjects/": LIST,
    # I494: 学ぶ科目の置き換え（番号の一覧を本文で受ける）・選べる自組織の科目
    "PUT api/user/subjects/": [_subj_body(
        "subject_ids", list_param=True, writes=("count", "UserSubjectAccess"), own_status=200)],
    "GET api/user/subjects/available/": LIST,
    # ---- 間隔反復 ----
    **{f"GET {SR}{a}/": LIST for a in ("analytics", "daily_plan", "due_cards", "user_statistics")},
    f"GET {SR}learning_insights/": LIST,
    f"POST {SR}update_analytics/": LIST,
    f"GET {SR}review_summary/": [ListCheck(),
                                 IdCheck("user", "query", "subject_id", "subject", 400)],
    f"POST {SR}create_card/": [IdCheck("user", "body", "problem_id", "problem", 404,
                                       writes=("count", "card"))],
    f"POST {SR}submit_review/": [IdCheck(
        "user", "body", "card_id", "card", 404, same_org=True,
        body_extra=(("quality_score", 4), ("response_time_seconds", 10)), writes=("same", ""))],
    "GET api/study/sr-cards/": [ListCheck(),
                                IdCheck("user", "query", "subject_id", "subject", 200)],
    "GET api/study/sr-cards/<pk>/": [_detail("card", same_org=True)],
    "GET api/study/sr-reviews/": [ListCheck(),
                                  IdCheck("user", "query", "card_id", "card", 200, same_org=True)],
    "GET api/study/sr-reviews/<pk>/": [_detail("review", same_org=True)],
    # 間違い分析・適応的学習（mistake-analysis・adaptive-learning）の経路は I466 で消した
    # ---- ダッシュボード ----
    "GET api/dashboard/overview/": [ListCheck(),
                                    IdCheck("user", "query", "subject_id", "subject", 400)],
    "GET api/dashboard/analytics/": [ListCheck(),
                                     IdCheck("user", "query", "subject_id", "subject", 400)],
    # I678: 組織の管理者の「はじめにすること」・組織の情報。番号を受け取らず、指すのは呼んだ人の組織だけ
    "GET api/dashboard/getting-started/": [ListCheck(actor="org_admin")],
    "GET api/organization/": [ListCheck(actor="org_admin")],
}

OUT_OF_SCOPE = {
    "ANY health/": "DB の接続の確認だけで、データを返さない",
    "GET api/": "ルーターの入口。経路の一覧だけを返す",
    "GET api/study/": "ルーターの入口。経路の一覧だけを返す",
    "GET api/organizations/": "ルーターの入口。経路の一覧だけを返す",
    **{f"POST api/auth/{p}/": "認証・本人の資格情報だけを扱い、問題・科目・記録の番号を受け取らない"
       for p in ("login", "logout", "refresh", "verify-email", "password-reset",
                 "password-reset-confirm", "change-password")},
    **{f"{m} api/auth/me/": "本人の情報の書き換え。組織・役割は読み取り専用で、番号を受け取らない"
       for m in ("PUT", "PATCH")},
    "DELETE api/auth/me/": ("本人の退会。番号を受け取らず、指すのはログイン中の本人だけ"
                            "（境界は accounts/tests/test_I759_withdraw.py）"),
    **{f"{m} api/settings/": "本人の設定の書き換え。番号を受け取らない" for m in ("PUT", "PATCH")},
    # I619: パスキー。本人のパスキーだけを扱い、問題・科目・記録の番号を受け取らない。他人・別の組織の
    # パスキーの境界は accounts/tests/test_I619_passkeys.py（TC-03〜TC-06）が確かめる
    **{key: "本人のパスキーだけを扱う（境界は accounts/tests/test_I619_passkeys.py）" for key in (
        "GET api/auth/passkeys/", "PATCH api/auth/passkeys/<pk>/", "DELETE api/auth/passkeys/<pk>/",
        "POST api/auth/passkeys/register/options/", "POST api/auth/passkeys/register/",
        "POST api/auth/passkeys/login/options/", "POST api/auth/passkeys/login/",
        "POST api/auth/passkeys/reauth/options/", "POST api/auth/passkeys/reauth/")},
    # I620: メンバー管理・登録用リンク。利用者の番号は利用者の組織で絞り（範囲の外は 404）、リンクの値で
    # 本人を決める。問題・科目・記録の番号を受け取らない。境界は accounts/tests/test_I620_registration_links.py
    **{key: "利用者の番号は組織で絞る／リンクの値で本人を決める（境界は test_I620_registration_links.py）"
       for key in (
           "GET api/members/", "POST api/members/", "GET api/members/<pk>/passkeys/",
           "DELETE api/members/<pk>/passkeys/<passkey_id>/",
           "POST api/members/<pk>/registration-link/", "DELETE api/members/<pk>/registration-link/",
           "POST api/auth/registration-links/options/", "POST api/auth/registration-links/complete/",
           # 運営専用。パスキーの番号を埋める仕組みがこの表に無いので、403 は I620 の TC-09 が確かめる
           "DELETE api/admin/users/<pk>/passkeys/<passkey_id>/")},
    # I757: 組織から外す。利用者の番号は組織で絞り（範囲の外は 404・何も消さない）、問題・科目・記録の番号を
    # 受け取らない。境界は accounts/tests/test_I757_remove_member.py（TC-03）
    "DELETE api/members/<pk>/": "利用者の番号は組織で絞る（範囲の外は 404・境界は test_I757_remove_member.py）",
    # I758: 役割を変える。利用者の番号は組織で絞り（範囲の外は 404・役割は変えない）、本文は role だけ。
    # 境界は accounts/tests/test_I758_change_member_role.py（TC-03・TC-05）
    "PATCH api/members/<pk>/role/":
        "利用者の番号は組織で絞る（範囲の外は 404・境界は test_I758_change_member_role.py）",
    # I666: /signup。ログイン前の入口で、問題・科目・記録の番号を受け取らず中身も返さない（カテゴリーは全組織に
    # 共通の名前と説明だけ）。作った組織・利用者の境界は accounts/tests/test_I666_signup.py（TC-08・TC-14）が確かめる
    **{key: "ログイン前の登録の入口。番号を受け取らない（境界は test_I666_signup.py の TC-08・TC-14）" for key in (
        "GET api/auth/signup/categories/", "POST api/auth/signup/options/", "POST api/auth/signup/complete/")},
    # I678: 書き換えるのは呼んだ人の組織だけ。受け取る番号は全組織に共通のカテゴリーだけ（問題・科目・記録の
    # 番号を受け取らない）。他の組織が変わらないこと・送った組織の指定を使わないことは
    # accounts/tests/test_I678_organization_settings.py
    "PUT api/organization/": "呼んだ人の組織だけを書き換える（境界は test_I678_organization_settings.py）",
    # I760: 解約するのは呼んだ人の組織だけ。番号を受け取らない
    "DELETE api/organization/": ("呼んだ人の組織だけを解約する。番号を受け取らない"
                                 "（境界は accounts/tests/test_I760_delete_organization.py）"),
    **{f"POST {p}": "番号を受け取らない。組織は利用者の組織に固定（SubjectViewSet.perform_create）"
       for p in ("api/subjects/", "api/organizations/subjects/")},
}


# ------------------------------------------------------------ 経路の収集 ----
_NAMED_GROUP = re.compile(r"\(\?P<(\w+)>[^)]*\)")
_CONVERTER = re.compile(r"<(?:\w+:)?(\w+)>")
_FORMAT_SUFFIX = re.compile(r"\(\?P<format>|<(?:\w+:)?format>")
HTTP_METHODS = ("get", "post", "put", "patch", "delete")


def _walk(patterns, prefix=""):
    for pattern in patterns:
        raw = str(pattern.pattern)
        if _FORMAT_SUFFIX.search(raw):  # ルーターの形式の接尾辞（同じビューの別名）
            continue
        if isinstance(pattern, URLResolver):
            yield from _walk(pattern.url_patterns, prefix + raw)
        else:
            yield prefix + raw, pattern.callback


def _normalize(raw):
    path = _NAMED_GROUP.sub(r"<\1>", raw).replace("^", "").replace("$", "")
    return _CONVERTER.sub(r"<\1>", path)


def _methods(callback):
    cls = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
    if cls is None:  # クラスの無い関数ビュー（メソッドを決められない）
        return {"ANY"}
    allowed = set(getattr(cls, "http_method_names", HTTP_METHODS))
    actions = getattr(callback, "actions", None)
    if actions:  # DRF は初回の要求のときに actions へ head（get と同じ処理）を足すので除く
        return {m.upper() for m in actions if m in allowed and m in HTTP_METHODS}
    return {m.upper() for m in HTTP_METHODS if m in allowed and hasattr(cls, m)}


def _collect_routes():
    seen = {}
    for raw, callback in _walk(get_resolver().url_patterns):
        path = _normalize(raw)
        if path.startswith("admin/") or path in seen:  # 管理画面・先に当たる方だけ残す
            continue
        seen[path] = callback
    return {f"{method} {path}" for path, cb in seen.items() for method in _methods(cb)}


# -------------------------------------------------------------- 下準備 ----
def _clear_all_caches():
    for alias in settings.CACHES:
        caches[alias].clear()


@pytest.fixture(autouse=True)
def _clear_caches():
    """Redis があるときに、利用者 ID が同じ別テストの cache を拾わない"""
    _clear_all_caches()
    yield
    _clear_all_caches()


def _problem(subject, user, text, pk=None):
    problem = Problem.objects.create(
        pk=pk, subject=subject, organization=subject.organization, created_by=user,
        question=f"{text}問題", problem_type="single", difficulty=1, explanation=f"{text}解説",
    )
    Choice.objects.create(problem=problem, text=f"{text}選択肢正", is_correct=True, order=1)
    Choice.objects.create(problem=problem, text=f"{text}選択肢誤", is_correct=False, order=2)
    return problem


def _records(user, subject, problem, pks, mark):
    """クイズの回・カード・復習の記録を 1 組作る"""
    pks = pks or {}
    card = SpacedRepetitionCard.objects.create(
        pk=pks.get("card"), user=user, problem=problem,
        next_review_date=timezone.now() - timedelta(days=1))
    return {
        "session": QuizSession.objects.create(
            pk=pks.get("session"), user=user, subject=subject, is_active=True),
        "card": card,
        "review": SpacedRepetitionReview.objects.create(
            pk=pks.get("review"), card=card, user=user, problem=problem, quality_score=4,
            response_time_seconds=10, is_correct=True, previous_ease_factor=2.5,
            previous_interval=1, previous_repetition_count=0, new_ease_factor=2.5,
            new_interval=1, new_repetition_count=1, next_review_date=timezone.now()),
    }


@pytest.fixture
def world(db):
    cat = OrganizationCategory.objects.create(name="テストI446", slug="test-cat-i446")
    org_a = Organization.objects.create(
        name="組織I446A", slug="org-i446-a", type="school", category=cat, is_active=True)
    org_b = Organization.objects.create(
        name="組織I446B", slug="org-i446-b", type="school", category=cat, is_active=True)
    Organization.objects.create(
        name="個人I446", slug="personal-i446", type="personal", category=cat, is_active=True)

    def user(name, org, role="user"):
        return User.objects.create_user(
            email=f"{name}@example.com", user_id=name, password=None, organization=org,
            role=role)

    user_a, user_a2 = user("a_i446", org_a), user("a2_i446", org_a)
    admin_a, user_b = user("admin_a_i446", org_a, "admin"), user("b_i446", org_b)
    subject_a = Subject.objects.create(name="科目I446A", slug="subj-i446-a", organization=org_a)
    subject_b = Subject.objects.create(
        pk=FOREIGN_PK["subject"], name=f"{FOREIGN_MARK}科目", slug="subj-i446-b",
        organization=org_b)
    subject_shared = Subject.objects.create(
        pk=SHARED_PK["subject"], name=f"{FOREIGN_MARK}共有科目", slug="subj-i446-shared",
        organization=None)
    problem_a = _problem(subject_a, admin_a, "I446A")
    problem_b = _problem(subject_b, user_b, FOREIGN_MARK, FOREIGN_PK["problem"])
    _problem(subject_shared, admin_a, f"{FOREIGN_MARK}共有", SHARED_PK["problem"])

    foreign = _records(user_b, subject_b, problem_b, FOREIGN_PK, FOREIGN_MARK)
    same = _records(user_a2, subject_a, problem_a, SAME_ORG_PK, SAME_ORG_MARK)
    # 同じ組織の別の利用者の回答（集計に他人の答えが混ざると数字が変わるように・I737 F8）
    QuizAnswer.objects.create(session=same["session"], problem=problem_a, is_correct=True)
    own = _records(user_a, subject_a, problem_a, None, "自分I446")
    asset = MediaAsset.objects.create(
        id=uuid.UUID(FOREIGN_UUID), organization=org_b, subject=subject_b,
        storage_key="org/i446b/problem/a.png")
    # 中身も入れる（I587: 中身が無いことで 404 になり、境界の確かめが見かけだけ通らないように）
    MediaAssetContent.objects.create(asset=asset, data=b"\x89PNG-I446")
    ProblemMediaAsset.objects.create(
        problem=problem_b, asset=asset, usage_kind="problem", position=1, organization=org_b)

    # 自分の古いデータ（他組織の科目・問題を指す。I166・I431 より前に作られうる形）
    # 進行中の回は 1 人 1 つ（uniq_active_quizsession_per_user）。終了・回答の経路でも中身まで
    # 届くよう、他組織の問題への回答を持つ回を進行中にし、通常の回は終了済みにする
    QuizSession.objects.filter(pk=own["session"].pk).update(is_active=False)
    QuizSession.objects.create(user=user_a, subject=subject_b, is_active=False)
    mixed = QuizSession.objects.create(user=user_a, subject=None, is_active=True)
    for problem in (problem_a, problem_b):
        QuizAnswer.objects.create(session=mixed, problem=problem)
    SpacedRepetitionCard.objects.create(
        user=user_a, problem=problem_b, next_review_date=timezone.now() - timedelta(days=1))
    for subject in (subject_a, subject_b):
        UserSubjectAccess.objects.create(user=user_a, subject=subject)

    refs = {f"foreign.{k}": v.pk for k, v in foreign.items()}
    refs.update({f"same.{k}": v.pk for k, v in same.items()})
    refs.update({f"own.{k}": v.pk for k, v in own.items()})
    refs.update({
        "foreign.subject": subject_b.pk, "foreign.problem": problem_b.pk,
        "foreign.asset": FOREIGN_UUID, "shared.subject": subject_shared.pk,
        "shared.problem": SHARED_PK["problem"], "own.subject": subject_a.pk,
        "own.problem": problem_a.pk, "own.session_mixed": mixed.pk,
        "user_b": user_b.pk,
    })
    return {"refs": refs, "actors": {"user": user_a, "org_admin": admin_a, "anon": None}}


def _client(world, actor, login=False):
    client = APIClient(raise_request_exception=False)
    user = world["actors"][actor]
    if user is not None:
        client.force_authenticate(user=user)
        if login:  # Django の View（monitoring・cache）はセッションで見る
            client.force_login(user)
    return client


def _resolve(world, value):
    if isinstance(value, str) and value.startswith("@"):
        return world["refs"][value[1:]]
    return value


def _url(world, route, params):
    path = route
    for name, value in params.items():
        path = path.replace(f"<{name}>", str(_resolve(world, value)))
    return "/" + path


def _text(response):
    try:
        return json.dumps(response.json(), ensure_ascii=False, sort_keys=True)
    except (ValueError, TypeError):
        return response.content.decode(errors="replace")


def _masked(response):
    return ID_PATTERN.sub("<id>", _text(response))


def _leaks(response):
    text = _text(response)
    found = [mark for mark in (FOREIGN_MARK, SAME_ORG_MARK) if mark in text]
    return found + ID_PATTERN.findall(text)


def _call(client, method, url, data, fmt):
    send = getattr(client, method.lower())
    if method == "GET":
        return send(url)
    return send(url, data, format=fmt)


def _params(checks_type):
    params = []
    for key, checks in ROUTE_TABLE.items():
        for check in checks:
            if isinstance(check, checks_type):
                label = f"{key} {getattr(check, 'param', '')}".strip()
                marks = [pytest.mark.xfail(strict=True, reason=check.xfail)] \
                    if getattr(check, "xfail", "") else []
                params.append(pytest.param(key, check, id=label, marks=marks))
    return params


# ---------------------------------------------------------- TC-04 表の突き合わせ ----
def test_route_table_matches_urlconf():
    routes = _collect_routes()
    table = set(ROUTE_TABLE) | set(OUT_OF_SCOPE)

    assert not routes - table, (
        f"表に無い経路: {sorted(routes - table)}。ROUTE_TABLE（確かめる）か OUT_OF_SCOPE（理由）に"
        " 1 行足す（書き方はこのファイルの冒頭）")
    assert not table - routes, f"実在しない表の行: {sorted(table - routes)}"
    assert not set(ROUTE_TABLE) & set(OUT_OF_SCOPE)
    assert all(reason.strip() for reason in OUT_OF_SCOPE.values())
    assert all(ROUTE_TABLE.values())


# ---------------------------------------------- TC-01・TC-02 番号を受け取る経路 ----
def _snapshot(world, check, variant_id):
    if check.writes is None:
        return None
    kind, name = check.writes
    if kind == "count":
        return MODELS[name].objects.count()
    if kind == "own":
        return list(MODELS[name].objects.filter(pk=world["refs"][f"own.{name}"]).values())
    if variant_id in (MISSING_ID, MISSING_UUID):
        return None
    return list(MODELS[check.target].objects.filter(pk=variant_id).values())


def _id_request(world, key, check, value):
    method, route = key.split(" ", 1)
    path_params = dict(check.path_extra)
    body = {name: _resolve(world, v) for name, v in check.body_extra}
    url_query = ""
    if check.where == "path":
        path_params[check.param] = value
    elif check.where == "body":
        body[check.param] = [value] if check.list_param else value
    else:
        url_query = f"?{check.param}={value}"
    url = _url(world, route, path_params) + url_query
    return _call(_client(world, check.actor), method, url, body, check.fmt)


@pytest.mark.parametrize("key,check", _params(IdCheck))
def test_id_check(world, key, check):
    _run_id_check(world, key, check)


def _run_id_check(world, key, check):
    refs = world["refs"]
    variants = {"他組織": refs[f"foreign.{check.target}"]}
    if check.target in SHARED_PK:
        variants["全体共有"] = refs[f"shared.{check.target}"]
    if check.same_org:
        variants["同じ組織の別の利用者"] = refs[f"same.{check.target}"]
    missing_id = MISSING_UUID if check.target == "asset" else MISSING_ID

    missing = _id_request(world, key, check, missing_id)
    assert missing.status_code == check.status, _text(missing)
    for name, variant_id in variants.items():
        before = _snapshot(world, check, variant_id)
        response = _id_request(world, key, check, variant_id)
        assert response.status_code == check.status, f"{name}: {_text(response)}"
        assert _masked(response) == _masked(missing), name
        assert _snapshot(world, check, variant_id) == before, f"{name}: 書き込まれた"

    if check.own_status is not None:  # 正の対照（全部断るだけの実装で通らない）
        own = _id_request(world, key, check, refs[f"own.{check.target}"])
        assert own.status_code == check.own_status, _text(own)


# -------------------------------------------------- TC-03 一覧・集計と自分の記録 ----
@pytest.mark.parametrize("key,check", _params(ListCheck))
def test_list_check(world, key, check):
    _run_list_check(world, key, check)


def _run_list_check(world, key, check):
    method, route = key.split(" ", 1)
    response = _call(_client(world, check.actor), method, "/" + route, {}, "json")

    assert response.status_code == 200, _text(response)[:300]
    assert _leaks(response) == []


@pytest.mark.parametrize("key,check", _params(OwnCheck))
def test_own_check(world, key, check):
    method, route = key.split(" ", 1)
    url = _url(world, route, {"pk": f"@{check.own}"})
    response = _call(_client(world, "user"), method, url, {}, "json")

    assert _leaks(response) == []


# -------------------------------------------------------- TC-05 運用者専用 ----
@pytest.mark.parametrize("key,check", _params(StaffOnlyCheck))
@pytest.mark.parametrize("actor", ["org_admin", "user"])
def test_staff_only_check(world, key, check, actor):
    method, route = key.split(" ", 1)
    url = _url(world, route, {"pk": "@user_b"})
    response = _call(_client(world, actor, login=True), method, url, {}, "json")

    assert response.status_code == check.status
    assert _leaks(response) == []


# ------------------------- I737 TC-08 ほかの利用者の記録で一覧・集計が変わらない ----
OTHER_USER_IDS = ("a2_i446", "b_i446")  # 同じ組織の別の利用者・他組織の利用者


def _delete_other_users_records():
    """ほかの利用者の記録を消し、消した件数を返す（回答は回と一緒に、復習はカードと一緒にも消える）"""
    removed = 0
    for queryset in (
        QuizSession.objects.filter(user__user_id__in=OTHER_USER_IDS),
        SpacedRepetitionReview.objects.filter(user__user_id__in=OTHER_USER_IDS),
        SpacedRepetitionCard.objects.filter(user__user_id__in=OTHER_USER_IDS),
    ):
        removed += queryset.delete()[0]
    return removed


def _get_list_params():
    # POST の一覧（update_analytics）は呼ぶたびに書き込むので、前と後で比べられない
    # （番号の漏れは test_list_check が見る）
    return [p for p in _params(ListCheck) if p.values[0].startswith("GET ")]


def _run_unchanged_check(world, key, check):
    _, route = key.split(" ", 1)
    client = _client(world, check.actor)
    with mock.patch("django.utils.timezone.now", return_value=timezone.now()):  # 応答の「今」で揺れない
        before = client.get("/" + route)
        _clear_all_caches()  # キャッシュで同じ応答が返って見かけだけ通らないように
        removed = _delete_other_users_records()
        _clear_all_caches()
        after = client.get("/" + route)

    assert removed > 0
    assert (before.status_code, after.status_code) == (200, 200), _text(after)[:300]
    assert _masked(before) == _masked(after)


@pytest.mark.parametrize("key,check", _get_list_params())
def test_list_unchanged_without_other_users_records(world, key, check):
    _run_unchanged_check(world, key, check)


# ------------------------------------------- TC-06 組織に属さない組織管理者 ----
def test_noorg_org_admin_sees_no_problems(world):
    admin = User.objects.create_user(
        email="noorg_admin_i446@example.com", user_id="noorg_admin_i446", password=None,
        organization=None, role="admin")
    world["actors"]["noorg_admin"] = admin
    client = _client(world, "noorg_admin")

    listed = client.get("/api/problems/")
    shared = client.get(f"/api/problems/{SHARED_PK['problem']}/")
    missing = client.get(f"/api/problems/{MISSING_ID}/")

    assert listed.status_code == 200
    assert listed.json() == []
    assert shared.status_code == 404
    assert _masked(shared) == _masked(missing)


# ------------------------------------- TC-07 確かめ方そのものの失敗注入（毎回） ----
# 絞り込みをわざと外した get_queryset に差し替え、確かめ方が落ちる（見逃さない）ことを CI で毎回確かめる。
# 本番のコードの代わりではなく、このファイルの確かめ方が false-green でないことの検査
def _first(key, check_type):
    return next(c for c in ROUTE_TABLE[key] if isinstance(c, check_type))


SCOPE_REMOVED = [
    pytest.param(  # 組織の絞り込みを外す（他組織・全体共有の問題が読める）
        "problems.views.ProblemViewSet",
        lambda self: Problem.objects.filter(is_deleted=False),
        "GET api/problems/<pk>/", IdCheck, id="org-scope-problem"),
    pytest.param(  # 組織の絞り込みを外す（自分の古いカードの他組織の問題文が出る）
        "studylogs.views.SpacedRepetitionCardViewSet",
        lambda self: SpacedRepetitionCard.objects.filter(user=self.request.user),
        "GET api/study/sr-cards/", ListCheck, id="org-scope-card-list"),
    pytest.param(  # 本人の絞り込みを外す（同じ組織の別の利用者・他組織の復習の記録が読める。I492 で目標から移した）
        "studylogs.views.SpacedRepetitionReviewViewSet",
        lambda self: SpacedRepetitionReview.objects.all(),
        "GET api/study/sr-reviews/<pk>/", IdCheck, id="user-scope-review"),
    pytest.param(  # 何でも断るだけ（正の対照が落とす）
        "studylogs.views.SpacedRepetitionReviewViewSet",
        lambda self: SpacedRepetitionReview.objects.none(),
        "GET api/study/sr-reviews/<pk>/", IdCheck, id="deny-all-review"),
]


def _org_only_answers(user):
    return QuizAnswer.objects.filter(problem__subject__organization_id=user.organization_id)


def _org_only_sessions(self):
    return QuizSession.objects.filter(subject__organization_id=self.request.user.organization_id)


# I737 TC-09: 絞り込みを「組織だけ」に変えると落ちる（同じ組織のほかの人の記録が混ざる）
SCOPE_ORG_ONLY = [
    pytest.param("dashboard.selectors.user_answers", _org_only_answers,
                 "GET api/dashboard/overview/", ListCheck, id="org-only-dashboard-answers"),
    pytest.param("problems.views.QuizSessionViewSet.get_queryset", _org_only_sessions,
                 "GET api/quiz/<pk>/", IdCheck, id="org-only-quiz-session"),
]


@pytest.mark.parametrize("target,org_only,key,check_type", SCOPE_ORG_ONLY)
def test_checks_fail_when_scope_is_org_only(world, target, org_only, key, check_type):
    run = _run_id_check if check_type is IdCheck else _run_unchanged_check
    with mock.patch(target, org_only), pytest.raises(AssertionError):
        run(world, key, _first(key, check_type))


@pytest.mark.parametrize("view_path,broken_queryset,key,check_type", SCOPE_REMOVED)
def test_checks_fail_when_scope_removed(world, view_path, broken_queryset, key, check_type):
    run = _run_id_check if check_type is IdCheck else _run_list_check
    with mock.patch(f"{view_path}.get_queryset", broken_queryset):
        with pytest.raises(AssertionError):
            run(world, key, _first(key, check_type))
