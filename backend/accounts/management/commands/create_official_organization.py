"""「公式」の組織と最初の管理者を作り、パスキーの登録用リンクを出す（設計書 9.2・15.2・I665）

公式の組織は全体で 1 つだけ。その管理者が、ふつうの科目管理・問題管理の画面で公式の科目・問題を作る。
ひとりの利用者（本人だけの組織）は、その科目・問題を読むだけで学ぶ。
URL は標準出力にだけ出す（ログには値を出さない）。操作の記録（設計書 15.3）は後続の管理コマンドのイシューでそろえる。
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.registration_links import issue_link, link_url
from accounts.services import OfficialOrganizationError, create_official_organization


class Command(BaseCommand):
    help = '「公式」の組織と最初の管理者を作り、登録用リンク（1 時間・1 回だけ）を出す'

    def add_arguments(self, parser):
        parser.add_argument('name', help='公式の組織の名前（1〜100 文字）')
        parser.add_argument('user_id', help='作る管理者のユーザー ID')
        parser.add_argument('email', help='作る管理者のメールアドレス')

    def handle(self, *args, **options):
        try:
            with transaction.atomic():
                _, user = create_official_organization(
                    name=options['name'], user_id=options['user_id'], email=options['email'])
                link, token = issue_link(target=user, issued_by=None)
        except OfficialOrganizationError as error:
            raise CommandError(str(error))
        except IntegrityError:  # 同時に流したときの、DB の一意の制約（公式は 1 つ・ユーザーID・メール）
            raise CommandError('「公式」の組織か、このユーザーIDかメールアドレスはすでにあります')
        expires = timezone.localtime(link.expires_at).strftime('%Y/%m/%d %H:%M')
        self.stdout.write(f'「公式」の組織を作りました。登録用リンク（{expires} まで・1 回だけ）:')
        self.stdout.write(link_url(token))
