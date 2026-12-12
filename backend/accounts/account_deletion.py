"""利用者のアカウントを消す（I757。#759 の退会も delete_account を使う）

消すと、利用者を CASCADE で参照する物（パスキー・登録用リンク・学習の記録など）も一緒に消える。
組織の科目・問題は残る（Problem.created_by は SET_NULL・I757）
"""
import logging

from django.db import transaction
from django.http import Http404

from .models import User
from .registration_links import revoke_sessions

logger = logging.getLogger(__name__)


def delete_account(*, user: User) -> None:
    """呼ぶ側のトランザクションの中で呼ぶ。先に refresh を失効の表に入れる（記録は利用者を消しても残るため）"""
    revoke_sessions(user=user)
    user.delete()


def remove_member(*, actor: User, target: User) -> None:
    """組織の管理者（actor）が、同じ組織のほかの人（target）を外す

    2 人の行を主キーの順にロックしてから確かめ直す。同時にお互いを外したとき、後の方は
    相手（＝自分を外した人）か自分が消えているので 404 になり、管理者が 0 人にならない。
    受け付けの後に無効にされた・管理者でなくなった actor の操作も 404 で止める
    """
    with transaction.atomic():
        locked = {user.pk: user for user in User.objects.select_for_update()
                  .filter(pk__in=[actor.pk, target.pk]).order_by('pk')}
        actor_now, target_now = locked.get(actor.pk), locked.get(target.pk)
        if (actor_now is None or target_now is None or not actor_now.is_active
                or not actor_now.can_manage_members
                or actor_now.organization_id != target_now.organization_id):
            raise Http404
        delete_account(user=target_now)
    logger.info('member removed user_id=%s removed_by=%s', target.pk, actor.pk)
