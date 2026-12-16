"""/signup の登録（シンプルな形・I666）

- options: 確かめた入力と、作る予定の利用者の UUID を challenge の行（signup_data）に置き、登録の options を返す
- complete: challenge の行を 1 回だけ取り出し、1 つの atomic で「組織（組織で使う＝新しい組織を作る・ひとりで使う＝
  「公式」の組織に入る・I734）→ 利用者 → パスキー」を作る。
  パスキーの検証が失敗したら全部が巻き戻り、ログインできない組織・利用者を残さない
- 役割と所属は signup_data の kind だけから決める（リクエストの値を使わない）
- ログにメールアドレス・ユーザーIDを出さない（利用者は UUID で書く）
"""
import itertools
import logging
import secrets
import uuid

from django.db import IntegrityError, transaction
from rest_framework import serializers

from problems.services.user_subject_service import add_org_subjects_to_user

from . import passkeys
from .models import Organization, OrganizationCategory, User, WebAuthnChallenge
from .services import (
    SIGNUP_DUPLICATE_EMAIL as DUPLICATE_EMAIL,
    SIGNUP_DUPLICATE_USER_ID as DUPLICATE_USER_ID,
    SIGNUP_KIND_INDIVIDUAL as KIND_INDIVIDUAL,
    SIGNUP_KIND_ORGANIZATION as KIND_ORGANIZATION,
    SIGNUP_UNSELECTABLE_CATEGORY as UNSELECTABLE_CATEGORY,
    email_in_use,
    pick_unused_slug,
    user_id_in_use,
)

logger = logging.getLogger(__name__)

ORGANIZATION_SLUG_PREFIX = 'o-'
SIGNUP_UNAVAILABLE = 'いまは「ひとりで使う」で登録できません'


def new_organization_slug() -> str:
    """推測されない slug（o- と 12 桁の 16 進）。既存のどの組織とも重ならない（設計書 4.3）"""
    return pick_unused_slug(
        ORGANIZATION_SLUG_PREFIX + secrets.token_hex(6) for _ in itertools.count())


def _official_organization_or_error() -> Organization:
    """ひとりで使う人が入る、有効な「公式」の組織（I734）。無ければ登録できないので 400"""
    official = Organization.objects.filter(is_official=True, is_active=True).first()
    if official is None:
        logger.error('signup unavailable reason=official_org_missing')
        raise serializers.ValidationError({'kind': [SIGNUP_UNAVAILABLE]})
    return official


def signup_options(*, data: dict) -> tuple[WebAuthnChallenge, dict]:
    """シリアライザで確かめた入力（SignupOptionsSerializer.validated_data）から options を作る"""
    kind = data['kind']
    if kind == KIND_INDIVIDUAL:
        _official_organization_or_error()
    user_uuid = uuid.uuid4()
    challenge = passkeys.issue_challenge(purpose=WebAuthnChallenge.Purpose.SIGNUP, signup_data={
        'kind': kind,
        'user_uuid': str(user_uuid),
        'user_id': data['user_id'],
        'email': data['email'],
        'organization_name': data.get('organization_name'),
        'organization_type': data.get('organization_type'),
        'category_id': data.get('category_id'),
    })
    options = passkeys.build_signup_registration_options(
        user_uuid=user_uuid, user_id=data['user_id'], challenge=challenge)
    return challenge, options


def _duplicate_error(data: dict) -> serializers.ValidationError:
    if user_id_in_use(data['user_id']):
        return serializers.ValidationError({'user_id': [DUPLICATE_USER_ID]})
    return serializers.ValidationError({'email': [DUPLICATE_EMAIL]})


def _create_user(*, data: dict, organization: Organization, role: str) -> User:
    """セーブポイントの中で作り、一意の制約の違反をその欄の 400 にする（外側の atomic ごと巻き戻る）"""
    if email_in_use(data['email']):  # DB の一意は大文字・小文字を区別するので、作る前にも確かめる
        raise serializers.ValidationError({'email': [DUPLICATE_EMAIL]})
    try:
        with transaction.atomic():
            return User.objects.create_user(
                id=uuid.UUID(data['user_uuid']), user_id=data['user_id'], email=data['email'],
                password=None, organization=organization, role=role)
    except IntegrityError:
        raise _duplicate_error(data)


def _selectable_category_or_error(category_id: int) -> OrganizationCategory:
    """options の後に無効化・削除されていないかを complete の時点で引き直す（I666 fix-loop F3）

    行をロックして、組織を作り終えるまで削除を待たせる（作った後は on_delete=PROTECT が消させない）
    """
    category = (OrganizationCategory.objects.select_for_update()
                .filter(pk=category_id, is_active=True)
                .exclude(slug=OrganizationCategory.PERSONAL_SLUG).first())
    if category is None:
        raise serializers.ValidationError({'category_id': [UNSELECTABLE_CATEGORY]})
    return category


def complete_signup(*, challenge_id: uuid.UUID, credential: dict, user_agent: str) -> dict:
    """パスキーの登録の応答を確かめ、組織・利用者・パスキーを作ってログインさせる"""
    row = passkeys.take_challenge(
        challenge_id=challenge_id, purpose=WebAuthnChallenge.Purpose.SIGNUP, user=None)
    data = row.signup_data
    if not data:
        raise passkeys.PasskeyError(passkeys.VERIFY_FAILED)
    with transaction.atomic():
        if data['kind'] == KIND_ORGANIZATION:
            organization = Organization.objects.create(
                name=data['organization_name'], slug=new_organization_slug(),
                type=data['organization_type'], category=_selectable_category_or_error(data['category_id']),
                is_active=True)
            role = 'admin'
        else:
            # ひとりで使う: 「公式」の組織の一般のメンバーとして入れる（新しい組織は作らない。役割は kind だけから決め、
            # 管理の入口を出さない・設計書 9 節・I734）
            organization = _official_organization_or_error()
            role = 'user'
        user = _create_user(data=data, organization=organization, role=role)
        if data['kind'] == KIND_INDIVIDUAL:
            # ひとりで使う人は、登録の時点で公式の組織の科目を全部学ぶ科目に入れる（I543）
            add_org_subjects_to_user(user=user)
        passkeys.verify_and_create_passkey(
            user=user, challenge=bytes(row.challenge), credential=credential, user_agent=user_agent)
    logger.info('signup completed user_id=%s organization_id=%s kind=%s', user.pk, organization.pk, data['kind'])
    return passkeys.complete_login(user=user)
