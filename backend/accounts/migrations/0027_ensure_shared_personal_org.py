"""I666: 共有の「個人用」組織（slug 'personal'・type 'personal'・is_individual=False）を必ずある状態にする

/signup の「ひとりで使う」の入れ先（設計確認メモ 2026-12-08）。0014 は「組織の無い利用者がいたとき」にだけ
作るので、新しい DB（CI・E2E）には無い。無いときだけ 1 つ作る。あって無効なら有効に戻す（入れ先が使える状態を
保証する。名前などほかの欄は書き換えない・I666 fix-loop F2）。
過去のモデルで書き、後でモデル・サービスが変わってもこのマイグレーションの意味が変わらないようにする。
"""
from django.db import migrations

SHARED_SLUG = 'personal'
PERSONAL_TYPE = 'personal'
# 0017 と同じ値（0017 の後なので、ふつうはすでにある）
PERSONAL_CATEGORY = {'slug': 'personal', 'name': '個人利用', 'description': '個人ユーザー', 'display_order': 4}


def ensure_shared_personal_org(apps, schema_editor):
    Organization = apps.get_model('accounts', 'Organization')
    OrganizationCategory = apps.get_model('accounts', 'OrganizationCategory')
    existing = Organization.objects.filter(slug=SHARED_SLUG, type=PERSONAL_TYPE, is_individual=False)
    if existing.exists():
        existing.filter(is_active=False).update(is_active=True)
        return
    category, _ = OrganizationCategory.objects.get_or_create(
        slug=PERSONAL_CATEGORY['slug'],
        defaults={key: value for key, value in PERSONAL_CATEGORY.items() if key != 'slug'})
    Organization.objects.create(
        name='個人利用', slug=SHARED_SLUG, type=PERSONAL_TYPE, is_individual=False,
        category=category, is_active=True)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0026_webauthnchallenge_signup'),
    ]

    operations = [
        # 戻すときは何もしない（足した行は I539 から「残す」決まりの組織で、残しても害が無い）
        migrations.RunPython(ensure_shared_personal_org, reverse_code=migrations.RunPython.noop),
    ]
