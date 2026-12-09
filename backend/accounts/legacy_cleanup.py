"""古い登録の入口・共有の「個人用」組織で作られた開発用のデータを数える・消す（I668）

開発の DB でだけ、管理コマンド cleanup_legacy_register_data から手で流す（マイグレーションにしない。
develop を取り込んだほかのワークツリーで自動で消えないように・I668 の設計確認メモ）。
消す対象は、古い仕組みで作られる形だけ。「公式」の組織とそこに属する人・物は、どの対象からも外す。
"""
from dataclasses import dataclass

from django.conf import settings
from django.db import transaction
from django.db.models import Q, QuerySet

from accounts.models import Organization, User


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


def _legacy_individual_orgs() -> QuerySet[Organization]:
    """T2: 以前の /register のひとりの利用者の組織（管理者がいる・科目を持つ。/signup の形は role='user' で科目なし）"""
    ids = (Organization.objects
           .filter(is_individual=True, is_official=False)
           .filter(Q(users__role='admin') | Q(subjects__isnull=False))
           .values_list('pk', flat=True).distinct())
    return Organization.objects.filter(pk__in=ids)


def _legacy_members() -> QuerySet[User]:
    """T3: 以前の共通の招待リンクのメンバー（登録用リンクのメンバーはメールアドレスを持たない）"""
    return (User.objects
            .filter(role='user', is_superuser=False,
                    organization__is_individual=False, organization__is_official=False)
            .exclude(email__isnull=True).exclude(email='')
            .exclude(organization__in=_shared_personal_orgs()))


def _user_ids(users: QuerySet[User]) -> list[str]:
    return sorted(users.values_list('user_id', flat=True))


def summarize() -> list[TargetSummary]:
    shared = _shared_personal_orgs()
    individual = _legacy_individual_orgs()
    member_ids = _user_ids(_legacy_members())
    return [
        TargetSummary('T1 共有の「個人用」組織', '組織', shared.count(),
                      _user_ids(User.objects.filter(organization__in=shared))),
        TargetSummary('T2 以前の /register のひとりの利用者の組織', '組織', individual.count(),
                      _user_ids(User.objects.filter(organization__in=individual))),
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
            _legacy_individual_orgs().delete()
            _shared_personal_orgs().delete()
    return summary
