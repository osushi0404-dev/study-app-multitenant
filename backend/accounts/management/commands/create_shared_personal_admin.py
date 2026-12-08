"""共有の「個人用」組織の管理者（開発側）を作り、パスキーの登録用リンクを出す（I666）

ひとりで使う人（/signup の「ひとりで使う」）が学ぶ科目・問題は、開発側がこの管理者として、ふつうの
科目管理・問題管理の画面で登録する（設計確認メモ 2026-12-08。公開前に #665 で「公式」の組織へ移す）。
URL は標準出力にだけ出す（ログには値を出さない）。
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import User
from accounts.registration_links import issue_link, link_url
from accounts.services import (
    SIGNUP_DUPLICATE_EMAIL,
    SIGNUP_DUPLICATE_USER_ID,
    email_in_use,
    get_shared_personal_organization,
    user_id_in_use,
)


class Command(BaseCommand):
    help = '共有の「個人用」組織の管理者を作り、登録用リンク（1 時間・1 回だけ）を出す'

    def add_arguments(self, parser):
        parser.add_argument('user_id', help='作る管理者のユーザー ID')
        parser.add_argument('email', help='作る管理者のメールアドレス')

    def handle(self, *args, **options):
        organization = get_shared_personal_organization()
        if organization is None:
            raise CommandError('共有の「個人用」組織がありません（マイグレーション 0027 を流してください）')
        user_id, email = options['user_id'], User.objects.normalize_email(options['email'])
        if user_id_in_use(user_id):
            raise CommandError(SIGNUP_DUPLICATE_USER_ID)
        if email_in_use(email):
            raise CommandError(SIGNUP_DUPLICATE_EMAIL)
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    user_id=user_id, email=email, password=None, organization=organization, role='admin')
                link, token = issue_link(target=user, issued_by=None)
        except IntegrityError:
            raise CommandError('このユーザーIDかメールアドレスは使えません')
        expires = timezone.localtime(link.expires_at).strftime('%Y/%m/%d %H:%M')
        self.stdout.write(f'登録用リンク（{expires} まで・1 回だけ）:')
        self.stdout.write(link_url(token))
