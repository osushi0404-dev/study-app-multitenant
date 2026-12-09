"""
会員登録で作る、本人ひとりの組織（個人用の組織）の作り方（I539）

名前・slug・カテゴリの決まりをここ 1 か所に置く。データマイグレーション 0023 は過去のモデルで
同じ決まりを自分の中に書く（後でここが変わってもマイグレーションの意味が変わらないように）。
"""
import itertools
import secrets
from typing import Iterable, Optional

from .models import Organization, OrganizationCategory, User

PERSONAL_ORG_SLUG_PREFIX = 'p-'
# /signup の入力の誤り（I666。シリアライザと登録のサービスで同じ文を使う）
SIGNUP_DUPLICATE_USER_ID = 'このユーザーIDは使えません'
SIGNUP_DUPLICATE_EMAIL = 'このメールアドレスは使えません'
SIGNUP_UNSELECTABLE_CATEGORY = '選べないカテゴリーです'
# /signup の使い方（組織で使う／ひとりで使う）
SIGNUP_KIND_ORGANIZATION = 'organization'
SIGNUP_KIND_INDIVIDUAL = 'individual'
SIGNUP_KINDS = (SIGNUP_KIND_ORGANIZATION, SIGNUP_KIND_INDIVIDUAL)
# 「公式」の組織（設計書 9.2・I665）。カテゴリーは無効にして /signup の選択肢に出さない。
# 種類は personal と呼ばない（種類の見直しは #714）
OFFICIAL_ORG_SLUG = 'official'
OFFICIAL_ORG_TYPE = 'corporate'
OFFICIAL_ORG_NAME_MAX_LENGTH = Organization._meta.get_field('name').max_length
OFFICIAL_CATEGORY_SLUG = 'official'
OFFICIAL_CATEGORY_DEFAULTS = {'name': '公式', 'description': 'サービスが用意する公式の科目・問題',
                              'display_order': 99, 'is_active': False}
OFFICIAL_ALREADY_EXISTS = '「公式」の組織はすでにあります'
OFFICIAL_BAD_NAME = f'組織名は 1〜{OFFICIAL_ORG_NAME_MAX_LENGTH} 文字で入力してください'


class OfficialOrganizationError(Exception):
    """「公式」の組織を作れない理由（管理コマンドが CommandError にする）"""


def personal_org_name(user_id: str) -> str:
    """個人用の組織の名前（ユーザー ID は 3〜30 文字なので name の 100 文字に収まる）"""
    return f'{user_id}さんの学習'


def pick_unused_slug(candidates: Iterable[str]) -> str:
    """候補のうち、どの組織の slug とも重ならない最初のもの（画像の置き場所 org/<slug>/ を重ねない）"""
    for candidate in candidates:
        if not Organization.objects.filter(slug=candidate).exists():
            return candidate
    raise ValueError('使える slug の候補がありません')


def new_personal_org_slug() -> str:
    """推測されない slug（p- と 12 桁の 16 進）。ユーザー ID は URL・画像の置き場所に出さない"""
    return pick_unused_slug(
        PERSONAL_ORG_SLUG_PREFIX + secrets.token_hex(6) for _ in itertools.count())


def email_in_use(email: str) -> bool:
    """メールアドレスが使われているか（DB の一意は大文字・小文字を区別するので、ここでは区別しない・I666）"""
    return User.objects.filter(email__iexact=email).exists()


def user_id_in_use(user_id: str) -> bool:
    return User.objects.filter(user_id=user_id).exists()


def get_personal_category() -> Optional[OrganizationCategory]:
    """「個人利用」カテゴリ（マイグレーション 0017 が作る）。無ければ None（環境の異常）"""
    return OrganizationCategory.objects.filter(slug=OrganizationCategory.PERSONAL_SLUG).first()


def create_personal_organization(*, user_id: str, category: OrganizationCategory) -> Organization:
    """本人ひとりの組織を作る（呼ぶ側のトランザクションの中で使う）"""
    return Organization.objects.create(
        name=personal_org_name(user_id),
        slug=new_personal_org_slug(),
        type=Organization.TYPE_PERSONAL,
        is_individual=True,
        category=category,
        is_active=True,
    )


def create_official_organization(*, name: str, user_id: str, email: str) -> tuple[Organization, User]:
    """「公式」の組織と最初の管理者（パスワード無し）を作る（呼ぶ側のトランザクションの中で使う・I665）

    公式の組織は全体で 1 つだけ（DB の一意の制約も止める）。管理者はパスキーで入る（登録用リンクは呼ぶ側が出す）
    """
    name = name.strip()
    if not name or len(name) > OFFICIAL_ORG_NAME_MAX_LENGTH:
        raise OfficialOrganizationError(OFFICIAL_BAD_NAME)
    if Organization.objects.filter(is_official=True).exists():
        raise OfficialOrganizationError(OFFICIAL_ALREADY_EXISTS)
    email = User.objects.normalize_email(email)
    if user_id_in_use(user_id):
        raise OfficialOrganizationError(SIGNUP_DUPLICATE_USER_ID)
    if email_in_use(email):
        raise OfficialOrganizationError(SIGNUP_DUPLICATE_EMAIL)
    category, _ = OrganizationCategory.objects.get_or_create(
        slug=OFFICIAL_CATEGORY_SLUG, defaults=OFFICIAL_CATEGORY_DEFAULTS)
    organization = Organization.objects.create(
        name=name,
        slug=pick_unused_slug(itertools.chain(
            [OFFICIAL_ORG_SLUG], (f'{OFFICIAL_ORG_SLUG}-{secrets.token_hex(4)}' for _ in itertools.count()))),
        type=OFFICIAL_ORG_TYPE,
        is_official=True,
        is_individual=False,
        category=category,
        is_active=True,
    )
    user = User.objects.create_user(
        user_id=user_id, email=email, password=None, organization=organization, role='admin')
    return organization, user


def selectable_categories():
    """組織が選べるカテゴリー（有効なもので、個人利用を除く）。/signup と組織の情報の編集で同じ条件を使う（I678）"""
    return (OrganizationCategory.objects.filter(is_active=True)
            .exclude(slug=OrganizationCategory.PERSONAL_SLUG).order_by('display_order', 'name'))


def update_organization_settings(*, organization: Organization, name: str, type: str,
                                 category_id: int) -> Organization:
    """組織の情報（組織名・種類・カテゴリー）を直す（I678）。この 3 つの欄だけを書く（slug・印の欄は書かない）"""
    organization.name = name
    organization.type = type
    organization.category_id = category_id
    organization.save(update_fields=['name', 'type', 'category', 'updated_at'])
    return organization
