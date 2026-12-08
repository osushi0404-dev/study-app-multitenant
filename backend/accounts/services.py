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


def get_shared_personal_organization() -> Optional[Organization]:
    """共有の「個人用」組織（/signup の「ひとりで使う」の入れ先・I666）。マイグレーション 0027 が用意する"""
    return (Organization.objects
            .filter(slug=Organization.SHARED_PERSONAL_SLUG, type=Organization.TYPE_PERSONAL,
                    is_individual=False, is_active=True)
            .order_by('id').first())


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
