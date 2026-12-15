"""利用者のアカウントを消す（管理者が外す・I757、本人の退会・I759）と、組織を解約する（I760）

利用者を消すと、利用者を CASCADE で参照する物（パスキー・登録用リンク・学習の記録など）も一緒に消える。
組織の科目・問題は残る（Problem.created_by は SET_NULL・I757）。
組織を解約すると、組織を CASCADE で参照する物（全員のアカウント・科目・問題・画像など）がすべて消える。

ロックの順番: 組織の行 → 利用者の行（主キーの順）→ リンク・パスキーなど利用者に付く行。
組織の解約だけが組織の行を取る。登録用リンクでの登録の完了も、利用者の行をリンクの行より先に取る（I760 F1）
"""
import logging

from django.db import models, transaction
from django.http import Http404
from rest_framework.exceptions import PermissionDenied, ValidationError

from .member_management import lock_manageable_target
from .models import Organization, User
from .registration_links import revoke_sessions, revoke_sessions_of

logger = logging.getLogger(__name__)

# 本人が解約できる組織の管理者（can_manage_members）のとき。
# できない組織（公式・共有の personal）では案内を出さない（I760）
LAST_ADMIN = 'ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください'
LAST_ADMIN_NO_DELETION = 'ほかに管理者がいないため退会できません'
ORG_HAS_OPERATOR = '運営のアカウントが所属しているため、この組織は解約できません'


def delete_account(*, user: User) -> None:
    """refresh の失効と利用者の削除を 1 つのトランザクションで行う（呼ぶ側の atomic の中でも安全・I759）

    先に refresh を失効の表に入れる（記録は利用者を消しても残るため）
    """
    with transaction.atomic():
        revoke_sessions(user=user)
        user.delete()


def _lock_withdrawal_rows(*, user: User) -> list[User]:
    """本人の行と、本人が組織に属していれば同じ組織のほかの管理者の行を、主キーの順に 1 回でロックして読み直す

    受け付けの時点の役割で範囲を変えない（受け付けの後に管理者になった人を、2 回目のロックなしで数え直せる。
    2 回目のロックは主キーの順にならず行き詰まりうる・I759 F1）。組織の無い人は本人の 1 行だけ
    """
    condition = models.Q(pk=user.pk)
    if user.organization_id is not None:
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
        if me.is_operator:
            raise PermissionDenied
        if me.is_org_admin and not any(u.pk != me.pk for u in locked):
            raise ValidationError(LAST_ADMIN if me.can_manage_members else LAST_ADMIN_NO_DELETION)
        delete_account(user=me)
    logger.info('account withdrawn user_id=%s', user.pk)


def delete_organization(*, actor: User) -> None:
    """組織の管理者（actor）が自分の組織を解約する（I760）。組織とその中のすべてを消す

    組織の行 → 組織の全員の行（主キーの順）の順にロックしてから確かめ直す。2 人の管理者が同時に解約すると、
    後の方はロックを待った後に組織が無いので 404。受け付けの後に管理者でなくなった・無効になった actor も 404。
    運営のアカウントが属する組織は、運営を巻き込んで消さないよう 400
    """
    with transaction.atomic():
        organization = (Organization.objects.select_for_update()
                        .filter(pk=actor.organization_id).first())
        if organization is None:
            raise Http404
        members = list(User.objects.select_for_update()
                       .filter(organization=organization).order_by('pk'))
        actor_now = next((u for u in members if u.pk == actor.pk), None)
        if actor_now is None or not actor_now.is_active or not actor_now.can_manage_members:
            raise Http404
        if any(u.is_operator for u in members):
            raise ValidationError(ORG_HAS_OPERATOR)
        revoke_sessions_of(users=members)
        organization.delete()
    logger.info('organization deleted organization_id=%s deleted_by=%s members=%s',
                actor.organization_id, actor.pk, len(members))


def remove_member(*, actor: User, target: User) -> None:
    """組織の管理者（actor）が、同じ組織のほかの人（target）を外す

    2 人の行のロックと確かめ直し（同時の外し合い・受け付けの後に変わった actor）は
    member_management.lock_manageable_target（役割の変更・I758 と共通）
    """
    with transaction.atomic():
        delete_account(user=lock_manageable_target(actor=actor, target=target))
    logger.info('member removed user_id=%s removed_by=%s', target.pk, actor.pk)
