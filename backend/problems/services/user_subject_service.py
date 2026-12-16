"""
利用者が学ぶ科目（UserSubjectAccess）の書き換え（I494）

選んだ科目の一覧を丸ごと置き換える。組織の境界はシリアライザの照合に依らず、ここでも
tenant_scope.available_subjects（組織に属さない利用者は空・全体共有の科目は含めない）で絞る。
"""
import logging
from typing import Iterable

from django.contrib.auth import get_user_model
from django.db import transaction

from problems.models import Subject, UserSubjectAccess
from problems.services.tenant_scope import available_subjects
from problems.signals import (
    invalidate_user_subjects_cache_now_and_on_commit, invalidate_users_subjects_cache_now_and_on_commit,
)

logger = logging.getLogger(__name__)


@transaction.atomic
def replace_user_subjects(*, user, subject_ids: Iterable[int]) -> None:
    """利用者の学ぶ科目を subject_ids（自組織の科目だけを使う）に置き換える"""
    # 同じ利用者の同時の保存を順に並べる（足す・外すが混ざらないように）
    list(get_user_model().objects.select_for_update().filter(pk=user.pk).values_list('pk', flat=True))

    wanted = set(available_subjects(user).filter(id__in=list(subject_ids))
                 .values_list('id', flat=True))
    current = set(UserSubjectAccess.objects.filter(user=user).values_list('subject_id', flat=True))
    removed = current - wanted
    added = wanted - current

    if removed:
        UserSubjectAccess.objects.filter(user=user, subject_id__in=removed).delete()
    if added:
        UserSubjectAccess.objects.bulk_create(
            [UserSubjectAccess(user=user, subject_id=subject_id, granted_by=user)
             for subject_id in sorted(added)],
            ignore_conflicts=True,
        )
        # bulk_create は post_save を送らないので、シグナルと同じ消し方（確定の後にも消す）を自分で呼ぶ
        invalidate_user_subjects_cache_now_and_on_commit(user)
    logger.info('user subjects replaced', extra={
        'user_id': user.id, 'organization_id': user.organization_id,
        'added': len(added), 'removed': len(removed),
    })


def add_subject_to_org_members(*, subject: Subject, granted_by) -> int:
    """
    作った科目を、その時点で科目の組織にいる全員（作った管理者を含む）の学ぶ科目に入れる（I543）

    組織の無い科目は誰にも入れない（organization_id=None で引くと組織の無い利用者全員に当たるため）。
    入れた人数を返す。既存の科目を入れ直す処理ではない（利用者が外した科目は戻らない）。
    呼ぶ側のトランザクション（科目の作成）の中で使う
    """
    if subject.organization_id is None:
        return 0
    user_ids = list(get_user_model().objects.filter(organization_id=subject.organization_id)
                    .values_list('pk', flat=True))
    UserSubjectAccess.objects.bulk_create(
        [UserSubjectAccess(user_id=user_id, subject=subject, granted_by=granted_by) for user_id in user_ids],
        ignore_conflicts=True,
    )
    # bulk_create は post_save を送らないので、入れた人全員のキャッシュをまとめて消す
    invalidate_users_subjects_cache_now_and_on_commit(user_ids)
    logger.info('subject added to members', extra={
        'subject_id': subject.id, 'organization_id': subject.organization_id, 'added': len(user_ids),
    })
    return len(user_ids)


def add_org_subjects_to_user(*, user) -> int:
    """利用者が読む組織の科目を全部、その人の学ぶ科目に入れる（I543）。入れた件数を返す"""
    subject_ids = list(available_subjects(user).values_list('id', flat=True))
    if not subject_ids:
        return 0
    UserSubjectAccess.objects.bulk_create(
        [UserSubjectAccess(user=user, subject_id=subject_id) for subject_id in subject_ids],
        ignore_conflicts=True,
    )
    invalidate_user_subjects_cache_now_and_on_commit(user)
    logger.info('org subjects added to user', extra={
        'user_id': user.id, 'organization_id': user.organization_id, 'added': len(subject_ids),
    })
    return len(subject_ids)
