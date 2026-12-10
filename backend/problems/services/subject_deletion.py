"""
科目の削除（I541）

科目を消すと、問題（論理削除済みを含む）・解答・クイズの回・復習のカード・学ぶ科目の割り当て・
画像・苦手の分析が CASCADE で一緒に消え、元に戻せない。押す前に何が消えるかを見せるための件数と、
1 つのトランザクションでの削除をここにまとめる。

呼び出し側（`SubjectViewSet`）は、組織で絞った `get_queryset()` から取った科目だけを渡す。
ここの数え上げは、その科目に属する行だけを科目の外部キーで数える。
"""
import logging
from typing import TypedDict

from django.db import transaction

from core.cache_service import invalidate_problem_dependent_caches
from core.subject_service import subject_service
from problems.models import Problem, QuizAnswer, Subject, UserSubjectAccess

logger = logging.getLogger(__name__)


class SubjectDeletionSummary(TypedDict):
    """科目を消すと一緒に消えるものの件数"""
    problem_count: int  # 問題（論理削除済みを含む）
    answer_count: int  # 解答の記録
    learner_count: int  # この科目を学ぶ科目にしている人


def get_subject_deletion_summary(*, subject: Subject) -> SubjectDeletionSummary:
    """科目を消すと一緒に消える問題・解答・学ぶ人の数"""
    return {
        'problem_count': Problem.objects.filter(subject=subject).count(),
        # 組織で絞らない: 組織で絞った get_object() の科目に属する行だけを、科目の外部キーで数える
        'answer_count': QuizAnswer.objects.filter(problem__subject=subject).count(),
        'learner_count': UserSubjectAccess.objects.filter(subject=subject).count(),
    }


def delete_subject(*, subject: Subject, deleted_by) -> SubjectDeletionSummary:
    """
    科目を、その下の記録ごと消す（元に戻せない）

    件数の数え上げと削除を 1 つのトランザクションで行い、科目の一覧・問題の一覧のキャッシュは
    確定の後（on_commit）に消す（取り消されたときにキャッシュだけ消えないように）。
    学ぶ科目のキャッシュは UserSubjectAccess の削除のシグナルが消す。利用者ごとの分析・統計の
    キャッシュの消し方はもとから効かない既存の不具合なので呼ばない（計画書 I541 の調査結果 10）
    """
    subject_id = subject.id
    org_id = subject.organization_id
    with transaction.atomic():
        summary = get_subject_deletion_summary(subject=subject)
        subject.delete()

        def _invalidate_caches() -> None:
            subject_service.invalidate_cache(org_id)
            invalidate_problem_dependent_caches(subject_id)

        transaction.on_commit(_invalidate_caches)

    logger.info(
        "subject deleted subject_id=%s org_id=%s user_id=%s problems=%s answers=%s learners=%s",
        subject_id, org_id, deleted_by.id,
        summary['problem_count'], summary['answer_count'], summary['learner_count'],
    )
    return summary
