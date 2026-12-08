"""
組織の境界（ユーザーが読む組織の科目・問題）の判定

読む組織は problems.querysets.learning_org_id で決める（本人ひとりの組織の利用者は「公式」の組織・I665）。
境界の判定のためキャッシュは使わない。読む組織の無いユーザーは何も扱えない。
全体共有科目（Subject.organization が空）は含めない。
記録の絞り込みの本体（scope_to_user_org・各モデルの for_user の土台）は problems.querysets にある。
"""
from typing import Optional

from django.db.models import QuerySet

from problems.models import Problem, Subject
from problems.querysets import learning_org_id, scope_to_user_org

__all__ = ['available_subjects', 'available_problems', 'scope_to_user_org']


def available_subjects(user) -> QuerySet[Subject]:
    """ユーザーが読む組織の科目"""
    org_id = learning_org_id(user)
    if org_id is None:
        return Subject.objects.none()
    return Subject.objects.filter(organization_id=org_id)


def available_problems(user, subject: Optional[Subject] = None) -> QuerySet[Problem]:
    """
    ユーザーが読む組織の未削除の問題（科目の指定があればその科目）

    問題の組織は subject 経由で判定する（Problem.organization は null 可のため使わない）。
    """
    org_id = learning_org_id(user)
    if org_id is None:
        return Problem.objects.none()
    problems = Problem.objects.filter(
        is_deleted=False, subject__organization_id=org_id
    )
    if subject is not None:
        problems = problems.filter(subject=subject)
    return problems
