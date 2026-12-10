"""
科目の名前・有無が変わったときに古くなる取り置きの消去（I753）

科目の一覧・問題の一覧の取り置きに加えて、その科目の問題の復習のカードを持つ利用者の取り置き
（復習のカード・統計・分析）も消す。利用者ごとの取り置きはどれもその人の復習のカードから作るので、
カードを持たない人の取り置きに科目は入らない。消すのは確定の後（呼び出し側が on_commit で呼ぶ）。
"""
from collections.abc import Iterable
from uuid import UUID

from core.cache_service import invalidate_problem_dependent_caches, invalidate_user_dependent_caches
from core.subject_service import subject_service
from problems.models import Subject
from studylogs.models import SpacedRepetitionCard


def subject_learner_ids(*, subject: Subject) -> list[UUID]:
    """この科目の問題の復習のカードを持つ利用者の ID（取り置きが古くなる人）"""
    # 組織で絞らない: 組織で絞った get_object() の科目に属するカードだけを、科目の外部キーで選ぶ
    return list(
        SpacedRepetitionCard.objects.filter(problem__subject=subject)
        .values_list('user_id', flat=True).distinct()
    )


def invalidate_subject_caches(*, org_id: int, subject_id: int, learner_ids: Iterable[UUID]) -> None:
    """科目の名前・有無が変わったときの取り置きを消す（確定の後に呼ぶ）"""
    subject_service.invalidate_cache(org_id)
    invalidate_problem_dependent_caches(subject_id)
    for user_id in learner_ids:
        invalidate_user_dependent_caches(user_id)
