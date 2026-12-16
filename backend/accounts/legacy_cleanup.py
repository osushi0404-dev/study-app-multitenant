"""古い登録の入口・共有の「個人用」組織で作られた開発用のデータを数える・消す（I668）

開発の DB でだけ、管理コマンド cleanup_legacy_register_data から手で流す（マイグレーションにしない。
develop を取り込んだほかのワークツリーで自動で消えないように・I668 の設計確認メモ）。
消す対象は、古い仕組みで作られる形だけ。「公式」の組織とそこに属する人・物は、どの対象からも外す。
I668 の T2（以前の /register の本人ひとりの組織）は、I734 で本人ひとりの組織の印（is_individual）を消して
見分けられなくなったので外した（中身の無いものはマイグレーション 0030 が片付け、
中身のあるものはふつうの組織として残る）。
番号（T1・T3）は I668 の記録と合わせるため付け直さない。
"""
from dataclasses import dataclass

from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet

from accounts.models import Organization, User

# 本人ひとりの組織の slug の頭（I539 の 0023・I734 より前の /signup が作った形。type は personal）
LEGACY_SOLO_ORG_SLUG_PREFIX = 'p-'


class LegacyCleanupUnavailable(Exception):
    """流せる環境でない（DEBUG が偽）"""


@dataclass(frozen=True)
class TargetSummary:
    label: str
    unit: str
    count: int
    user_ids: list[str]


def _shared_personal_orgs() -> QuerySet[Organization]:
    """T1: 共有の「個人用」組織（#666 の「まずの形」。#665 から誰も入らない）"""
    return Organization.objects.shared_personal().filter(is_official=False)


def _legacy_solo_orgs() -> QuerySet[Organization]:
    """本人ひとりの組織（0030 で公式の組織へ移らなかった /signup のひとりで使う人がいる。T3 から外す・I734）"""
    return Organization.objects.filter(
        type=Organization.TYPE_PERSONAL, slug__startswith=LEGACY_SOLO_ORG_SLUG_PREFIX)


def _legacy_members() -> QuerySet[User]:
    """T3: 以前の共通の招待リンクのメンバー（登録用リンクのメンバーはメールアドレスを持たない）

    運営（is_staff・is_superuser）は数えない（I737 F6）
    """
    return (User.objects
            .filter(role='user', is_staff=False, is_superuser=False, organization__is_official=False)
            .exclude(email__isnull=True).exclude(email='')
            .exclude(organization__in=_shared_personal_orgs())
            .exclude(organization__in=_legacy_solo_orgs()))


def _user_ids(users: QuerySet[User]) -> list[str]:
    return sorted(users.values_list('user_id', flat=True))


def summarize() -> list[TargetSummary]:
    shared = _shared_personal_orgs()
    member_ids = _user_ids(_legacy_members())
    return [
        TargetSummary('T1 共有の「個人用」組織', '組織', shared.count(),
                      _user_ids(User.objects.filter(organization__in=shared))),
        TargetSummary('T3 以前の共通の招待リンクのメンバー', '利用者', len(member_ids), member_ids),
    ]


def cleanup_legacy_register_data(*, execute: bool) -> list[TargetSummary]:
    """対象を数え、execute のときだけ 1 つのトランザクションで消す。返すのは消す前の数"""
    if not settings.DEBUG:
        raise LegacyCleanupUnavailable('DEBUG が偽のため流せません（開発の DB だけで使うコマンドです）')
    summary = summarize()
    if execute:
        with transaction.atomic():
            # 組織をまたいで消す: 開発の DB の古い形のデータだけ（公式の組織は外した・I668）
            _legacy_members().delete()
            _shared_personal_orgs().delete()
    return summary
