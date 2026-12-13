"""利用者のアカウントを消す（I757。#759 の退会も delete_account を使う）

消すと、利用者を CASCADE で参照する物（パスキー・登録用リンク・学習の記録など）も一緒に消える。
組織の科目・問題は残る（Problem.created_by は SET_NULL・I757）
"""
import logging

from django.db import transaction

from .member_management import lock_manageable_target
from .models import User
from .registration_links import revoke_sessions

logger = logging.getLogger(__name__)


def delete_account(*, user: User) -> None:
    """呼ぶ側のトランザクションの中で呼ぶ。先に refresh を失効の表に入れる（記録は利用者を消しても残るため）"""
    revoke_sessions(user=user)
    user.delete()


def remove_member(*, actor: User, target: User) -> None:
    """組織の管理者（actor）が、同じ組織のほかの人（target）を外す

    2 人の行のロックと確かめ直し（同時の外し合い・受け付けの後に変わった actor）は
    member_management.lock_manageable_target（役割の変更・I758 と共通）
    """
    with transaction.atomic():
        delete_account(user=lock_manageable_target(actor=actor, target=target))
    logger.info('member removed user_id=%s removed_by=%s', target.pk, actor.pk)
