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
from django.db.models.deletion import RestrictedError

from problems.models import Problem, QuizAnswer, Subject, UserSubjectAccess
from problems.services.subject_cache import invalidate_subject_caches, subject_learner_ids

logger = logging.getLogger(__name__)


class SubjectInUseError(Exception):
    """ほかの科目の問題がこの科目の画像を使っていて、科目を消せない（ProblemMediaAsset.asset が RESTRICT・I753）"""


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

    件数の数え上げと削除を 1 つのトランザクションで行い、科目の一覧・問題の一覧と、この科目の問題の
    復習のカードを持つ人の取り置きは確定の後（on_commit）に消す（取り消されたときにキャッシュだけ
    消えないように・I753）。学ぶ科目のキャッシュは UserSubjectAccess の削除のシグナルが消す。

    ほかの科目の問題がこの科目の画像を使っていると SubjectInUseError を投げ、何も消さない
    （トランザクションの中で投げるので、取り消される）。
    """
    subject_id = subject.id
    org_id = subject.organization_id
    with transaction.atomic():
        summary = get_subject_deletion_summary(subject=subject)
        learner_ids = subject_learner_ids(subject=subject)
        try:
            subject.delete()
        except RestrictedError as exc:
            logger.warning(
                "subject delete restricted subject_id=%s org_id=%s user_id=%s",
                subject_id, org_id, deleted_by.id,
            )
            raise SubjectInUseError from exc

        transaction.on_commit(lambda: invalidate_subject_caches(
            org_id=org_id, subject_id=subject_id, learner_ids=learner_ids))

    logger.info(
        "subject deleted subject_id=%s org_id=%s user_id=%s problems=%s answers=%s learners=%s",
        subject_id, org_id, deleted_by.id,
        summary['problem_count'], summary['answer_count'], summary['learner_count'],
    )
    return summary
