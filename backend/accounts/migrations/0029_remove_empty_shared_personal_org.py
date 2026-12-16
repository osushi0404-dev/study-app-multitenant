"""I668: 中身の無い共有の「個人用」組織（0027 が作る）を消す

#665 から /signup の「ひとりで使う」は本人だけの組織を作り、共有の組織には誰も入らない。新しい DB（CI・E2E）に
0027 が作った空の組織を残さない。0027 はマージ済みなので書き換えない（規約 §4）。
組織を指す外部キー（利用者・科目・問題・画像）のどれかがあれば消さない（片付けのコマンドを流さないワークツリーの
データを消さない・I668 の設計確認メモ）。問題と画像の結び付き（ProblemMediaAsset）は問題が無ければ無い。
過去のモデルで書き、後でモデルが変わってもこのマイグレーションの意味が変わらないようにする。
"""
from django.db import migrations

SHARED_SLUG = 'personal'
PERSONAL_TYPE = 'personal'


def remove_empty_shared_personal_org(apps, schema_editor):
    Organization = apps.get_model('accounts', 'Organization')
    User = apps.get_model('accounts', 'User')
    Subject = apps.get_model('problems', 'Subject')
    Problem = apps.get_model('problems', 'Problem')
    MediaAsset = apps.get_model('problems', 'MediaAsset')
    shared = Organization.objects.filter(
        slug=SHARED_SLUG, type=PERSONAL_TYPE, is_individual=False, is_official=False)
    for organization in shared:
        in_use = any(model.objects.filter(organization=organization).exists()
                     for model in (User, Subject, Problem, MediaAsset))
        if not in_use:
            organization.delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0028_organization_is_official'),
        ('problems', '0028_problem_source_optional_explanation'),
    ]

    operations = [
        # 戻すときは何もしない（消したのは中身の無い組織だけで、失うものが無い）
        migrations.RunPython(remove_empty_shared_personal_org, reverse_code=migrations.RunPython.noop),
    ]
