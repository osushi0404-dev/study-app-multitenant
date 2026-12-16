"""I734: ひとりで使う人を、本人ひとりの組織から「公式」の組織の一般のメンバーへ移す

#665 の形では「ひとりで使う」が本人だけの組織（is_individual）を作り、科目・問題は公式の組織のものを例外で読んでいた。
I734 からひとりで使う人は公式の組織の一般のメンバー（role='user'）になる。次の 0031 で is_individual の列を消す前に、
今いる人を移す。

- 公式の組織が無い DB では何もしない（移せなかった人の数を警告のログに出す・計画書 R6）
- 移すのは、中身（科目・問題・画像・問題と画像の結び付き）を持たない本人ひとりの組織の人だけ。中身のある古い組織
  （以前の /register の形）は動かさない（中身を消さない・計画書 R2）
- 役割は必ず user にする（古い形の管理者を公式の組織の管理者にしない・計画書 R1）。運営（is_staff・is_superuser）は動かさない
- 利用者がいなくなった組織だけを消す。学習の記録は利用者と科目・問題を指し、組織を指さないので残る
- 過去のモデルで書き、後でモデルが変わってもこのマイグレーションの意味が変わらないようにする
"""
import logging

from django.db import migrations

logger = logging.getLogger(__name__)


def move_users_to_official(*, organization_model, user_model, content_models, individual):
    """individual（本人ひとりの組織の QuerySet）の人を公式の組織へ移す本体。(移した人数, 消した組織の数) を返す

    テストは --no-migrations で、今のモデルに is_individual の列が無いので、本人ひとりの組織の選び方（下の
    マイグレーションの関数）と分け、モデルと対象の組織を受け取る形にした（I734 の TC-01〜TC-04 が今のモデルで呼ぶ）
    """
    general = user_model.objects.filter(is_staff=False, is_superuser=False)
    official = organization_model.objects.filter(is_official=True).first()
    if official is None:
        not_moved = general.filter(organization__in=individual).count()
        if not_moved:
            logger.warning('I734 individual users not moved: no official organization not_moved=%s', not_moved)
        return 0, 0
    individual = individual.exclude(pk=official.pk)
    with_content = set()
    for model in content_models:
        with_content.update(model.objects.filter(organization__in=individual)
                            .values_list('organization_id', flat=True))
    target_ids = list(individual.exclude(pk__in=with_content).values_list('pk', flat=True))
    moved = general.filter(organization_id__in=target_ids).update(organization=official, role='user')
    remaining = user_model.objects.filter(organization_id__in=target_ids).values('organization_id')
    deleted = (organization_model.objects.filter(pk__in=target_ids).exclude(pk__in=remaining)
               .delete()[1].get(organization_model._meta.label, 0))
    logger.info('I734 individual users moved to official moved=%s deleted_organizations=%s', moved, deleted)
    return moved, deleted


def move_individual_users_to_official(apps, schema_editor):
    Organization = apps.get_model('accounts', 'Organization')
    move_users_to_official(
        organization_model=Organization,
        user_model=apps.get_model('accounts', 'User'),
        content_models=[apps.get_model('problems', name)
                        for name in ('Subject', 'Problem', 'MediaAsset', 'ProblemMediaAsset')],
        individual=Organization.objects.filter(is_individual=True, is_official=False),
    )


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0029_remove_empty_shared_personal_org'),
        ('problems', '0028_problem_source_optional_explanation'),
    ]

    operations = [
        # 戻すときは何もしない（移した人は公式の組織の一般のメンバーのままで、古いコードでも公式の科目で学べる。
        # 消した組織は中身が無い。完全に戻すのは控えから・計画書 7 節）
        migrations.RunPython(move_individual_users_to_official, reverse_code=migrations.RunPython.noop),
    ]
