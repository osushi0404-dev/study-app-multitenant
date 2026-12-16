"""組織の管理者がメンバーを扱う操作の確かめ直し（I757・I758）と、役割の変更（I758）"""
import logging

from django.db import transaction
from django.http import Http404

from .models import User

logger = logging.getLogger(__name__)


def lock_manageable_target(*, actor: User, target: User) -> User:
    """呼ぶ側の transaction.atomic() の中で呼ぶ。2 人の行を主キーの順にロックしてから確かめ直す

    同時にお互いを外す・メンバーに戻すとき、後の方は actor が消えているか管理者でなくなっているので
    404 になり、管理者が 0 人にならない。受け付けの後に無効にされた actor の操作も 404 で止める。
    受け付けの後に運営（is_staff・is_superuser）になった target も 404（範囲の外と同じ・I759）。
    確かめ直した target（ロックした行）を返す
    """
    locked = {user.pk: user for user in User.objects.select_for_update()
              .filter(pk__in=[actor.pk, target.pk]).order_by('pk')}
    actor_now, target_now = locked.get(actor.pk), locked.get(target.pk)
    if (actor_now is None or target_now is None or not actor_now.is_active
            or not actor_now.can_manage_members
            or actor_now.organization_id != target_now.organization_id
            or target_now.is_operator):
        raise Http404
    return target_now


def change_role(*, actor: User, target: User, role: str) -> None:
    """組織の管理者（actor）が、同じ組織のほかの人（target）の役割を role（'admin'/'user'）にする"""
    with transaction.atomic():
        target_now = lock_manageable_target(actor=actor, target=target)
        if target_now.role != role:  # 同じ役割では書き換えない（冪等）
            target_now.role = role
            target_now.save(update_fields=['role', 'updated_at'])
    logger.info('member role changed user_id=%s role=%s changed_by=%s', target.pk, role, actor.pk)
