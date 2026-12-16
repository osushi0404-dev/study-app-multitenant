"""古い登録の入口・共有の「個人用」組織で作られた開発用のデータを数える・消す（I668）

既定は数えるだけ。--execute を付けたときだけ消す（流す前に控えを取る・docs/runbooks/danger-ops.md）。
出力は件数と user_id だけ（メールアドレスは出さない）。
"""
from django.core.management.base import BaseCommand, CommandError

from accounts.legacy_cleanup import LegacyCleanupUnavailable, cleanup_legacy_register_data


class Command(BaseCommand):
    help = '古い登録の入口・共有の「個人用」組織で作られた開発用のデータを数える（--execute で消す・DEBUG のときだけ）'

    def add_arguments(self, parser):
        parser.add_argument('--execute', action='store_true', help='数えた対象を消す（付けなければ数えるだけ）')

    def handle(self, *args, **options):
        execute = options['execute']
        try:
            summary = cleanup_legacy_register_data(execute=execute)
        except LegacyCleanupUnavailable as error:
            raise CommandError(str(error)) from error
        self.stdout.write('消しました（消す前の数）:' if execute else '数えるだけ（何も消していません）:')
        for target in summary:
            users = ', '.join(target.user_ids) or 'なし'
            self.stdout.write(f'{target.label}: {target.unit} {target.count}（利用者: {users}）')
