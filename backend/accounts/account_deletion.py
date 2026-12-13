"""利用者のアカウントを消す（管理者が外す・I757、本人の退会・I759）

消すと、利用者を CASCADE で参照する物（パスキー・登録用リンク・学習の記録など）も一緒に消える。
組織の科目・問題は残る（Problem.created_by は SET_NULL・I757）
"""
import logging

from django.db import models, transaction
from django.http import Http404
from rest_framework.exceptions import PermissionDenied, ValidationError

from .member_management import lock_manageable_target
from .models import User
from .registration_links import revoke_sessions

logger = logging.getLogger(__name__)

LAST_ADMIN = 'ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください'


def delete_account(*, user: User) -> None:
    """refresh の失効と利用者の削除を 1 つのトランザクションで行う（呼ぶ側の atomic の中でも安全・I759）

    先に refresh を失効の表に入れる（記録は利用者を消しても残るため）
    """
    with transaction.atomic():
        revoke_sessions(user=user)
        user.delete()


def _lock_withdrawal_rows(*, user: User) -> list[User]:
    """本人の行と、本人が組織の管理者ならほかの管理者の行を、主キーの順に 1 回でロックして読み直す

    管理者でない本人（一般のメンバー・ひとりの利用者）は本人の 1 行だけをロックする（ロックを広げない）
    """
    condition = models.Q(pk=user.pk)
    if user.is_org_admin:
        condition |= user.other_org_admins_q()
    return list(User.objects.select_for_update().filter(condition).order_by('pk'))


def withdraw(*, user: User) -> None:
    """本人が退会する（I759）。ロックしてから確かめ直す

    2 人の管理者が同時に退会すると、後の方はロックを待った後に相手が消えているので、ほかの管理者が
    いないと数えて 400 になる（管理者が 0 人にならない）。受け付けの後に消えた・運営になった本人は止める
    """
    with transaction.atomic():
        locked = _lock_withdrawal_rows(user=user)
        me = next((u for u in locked if u.pk == user.pk), None)
        if me is None:
            raise Http404
        if me.is_org_admin and not user.is_org_admin:
            # 受け付けの後に管理者になった。ほかの管理者の行もロックして数え直す（本人の行はロック済み）
            locked = _lock_withdrawal_rows(user=me)
        if me.is_operator:
            raise PermissionDenied
        if me.is_org_admin and not any(u.pk != me.pk for u in locked):
            raise ValidationError(LAST_ADMIN)
        delete_account(user=me)
    logger.info('account withdrawn user_id=%s', user.pk)


def remove_member(*, actor: User, target: User) -> None:
    """組織の管理者（actor）が、同じ組織のほかの人（target）を外す

    2 人の行のロックと確かめ直し（同時の外し合い・受け付けの後に変わった actor）は
    member_management.lock_manageable_target（役割の変更・I758 と共通）
    """
    with transaction.atomic():
        delete_account(user=lock_manageable_target(actor=actor, target=target))
    logger.info('member removed user_id=%s removed_by=%s', target.pk, actor.pk)
