from io import BytesIO

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from accounts.models import Organization, OrganizationCategory

User = get_user_model()
# 公式の組織の E2E の管理者（開発で入るときは issue_registration_link にこの ID を渡す・I665）
E2E_OFFICIAL_ADMIN_ID = 'e2e_official_admin'
# I734 より前の seed が作ったひとりの利用者の組織（e2e_solo が公式の組織へ移ると空になる。空なら消す・I737 F5）
LEGACY_E2E_SOLO_ORG_SLUG = 'e2e-org-solo'


def _solid_png(width, height, rgb):
    """一色の PNG のバイト列"""
    from PIL import Image
    buf = BytesIO()
    Image.new('RGB', (width, height), rgb).save(buf, format='PNG')
    return buf.getvalue()


# E2E のクイズの問題に付ける画像の中身（I776）。画像を押して拡大の画面を開き、閉じる流れを E2E で確かめる。
# 拡大の画面は画像の実寸で開くので、閉じるボタン（右上）が画像の上に収まる大きさにする（1×1 だとボタンが隠れる）
E2E_PNG = _solid_png(240, 160, (63, 81, 181))
# 画像の識別用のキー（組織の中で一意）。用途ごとに 1 枚
E2E_QUIZ_IMAGE_KEYS = {
    'problem': 'e2e/quiz-subject/problem.png',
    'explanation': 'e2e/quiz-subject/explanation.png',
}

SCENARIOS = {
    'login': '_seed_login',
    'tenant_isolation': '_seed_tenant_isolation',
    'quiz_session': '_seed_quiz_session',
}


class Command(BaseCommand):
    help = 'Seed E2E test data by scenario'

    def add_arguments(self, parser):
        parser.add_argument(
            '--scenario', required=True, choices=SCENARIOS.keys(),
        )
        parser.add_argument(
            '--password',
            required=True,
            help='E2E test user password. Pass via env var; do not hardcode.',
        )
        parser.add_argument(
            '--flush',
            action='store_true',
            help='Flush DB before seeding (use only on E2E test DB)',
        )

    def handle(self, *args, **options):
        # E2E の利用者（既知のパスワード・運営を含む）を本番に作らない（I636 design-security-review）
        if not settings.DEBUG:
            raise CommandError('seed_e2e は DEBUG が真の環境（開発・E2E）でだけ流せます')
        self.e2e_password = options['password']

        if options['flush']:
            from django.core.management import call_command
            call_command('flush', '--no-input')
            call_command('migrate', '--noinput')

        method = getattr(self, SCENARIOS[options['scenario']])
        method()
        self.stdout.write(
            self.style.SUCCESS(f"Seeded scenario: {options['scenario']}")
        )

    def _get_or_create_category(self):
        cat, _ = OrganizationCategory.objects.get_or_create(
            slug='education',
            defaults={
                'name': '教育',
                'description': 'E2E テスト用カテゴリー',
                'display_order': 99,
            },
        )
        return cat

    def _seed_login(self):
        cat = self._get_or_create_category()
        org_a, _ = Organization.objects.get_or_create(
            slug='e2e-org-a',
            defaults={'name': 'E2E Org A', 'category': cat},
        )
        User.objects.filter(user_id='e2e_user_a').delete()
        User.objects.create_user(
            email='e2e_user_a@example.com',
            user_id='e2e_user_a',
            password=self.e2e_password,
            organization=org_a,
            role='admin',  # /subject-management へのアクセスに admin ロールが必要
        )
        # I102: 問題管理 authz E2E 用の非admin ユーザー（org_a・role='user'）。
        # 「問題管理」メニュー非表示・/quiz-management 遮断を検証するために必要。
        # メンバーはメールアドレスを持たない（I668・設計書 2 節）。ログインはユーザー ID とパスワード
        User.objects.filter(user_id='e2e_user_c').delete()
        User.objects.create_user(
            user_id='e2e_user_c',
            password=self.e2e_password,
            organization=org_a,
            role='user',
        )

    def _seed_tenant_isolation(self):
        self._seed_login()
        cat = self._get_or_create_category()
        org_b, _ = Organization.objects.get_or_create(
            slug='e2e-org-b',
            defaults={'name': 'E2E Org B', 'category': cat},
        )
        User.objects.filter(user_id='e2e_user_b').delete()
        user_b = User.objects.create_user(
            email='e2e_user_b@example.com',
            user_id='e2e_user_b',
            password=self.e2e_password,
            organization=org_b,
            role='admin',  # org_b admin として /subject-management にアクセスし、org_a データが見えないことを検証
        )
        self._seed_org_b_subject(org_b, user_b)
        self._seed_verification_accounts(cat)
        from problems.models import Subject
        org_a = Organization.objects.get(slug='e2e-org-a')
        Subject.objects.get_or_create(
            name='E2E Subject A',
            organization=org_a,
            defaults={'slug': 'e2e-subject-a'},
        )

    def _seed_org_b_subject(self, org_b, user_b):
        """登録用リンクの E2E（I620 TC-30・I744 TC-16）: 組織 B に科目と問題を 1 つずつ置く

        リンクから初めて登録するメンバーが、登録の画面でこの科目を選び、登録の直後にクイズを始める
        """
        self._seed_subject_with_problem(
            org_b, user_b, name='E2E Org B の科目', slug='e2e-org-b-subject', question='E2E Org B の問題文です。')

    def _seed_verification_accounts(self, cat):
        """確かめ用の運営とひとりの利用者（I636。I620 の test-gate で手で作ったもの）

        運営は専用の組織に置き、組織 A・B のメンバーの一覧と件数に混ぜない。運営の権限は is_staff で決まる。
        運営はメンバー（role='user'）なのでメールアドレスを持たない（I668）。
        ひとりの利用者は /signup と同じ形（「公式」の組織の一般のメンバー・role='user'・メールアドレスあり・I668・I734）
        """
        org_staff, _ = Organization.objects.get_or_create(
            slug='e2e-org-staff',
            defaults={'name': 'E2E Org Staff', 'category': cat},
        )
        User.objects.filter(user_id='e2e_staff').delete()
        User.objects.create_user(
            user_id='e2e_staff',
            password=self.e2e_password,
            organization=org_staff,
            role='user',
            is_staff=True,
        )
        official, _ = self._official_org_and_admin()
        User.objects.filter(user_id='e2e_solo').delete()
        User.objects.create_user(
            email='e2e_solo@example.com',
            user_id='e2e_solo',
            password=self.e2e_password,
            organization=official,
            role='user',
        )
        # 中身（利用者・科目）のある組織は消さない
        Organization.objects.filter(
            slug=LEGACY_E2E_SOLO_ORG_SLUG, users__isnull=True, subjects__isnull=True).delete()

    def _seed_quiz_session(self):
        self._seed_login()
        from problems.models import Subject, Problem, Choice, UserSubjectAccess
        org_a = Organization.objects.get(slug='e2e-org-a')
        user_a = User.objects.get(user_id='e2e_user_a')

        subj, _ = Subject.objects.get_or_create(
            name='E2E Quiz Subject',
            organization=org_a,
            defaults={'slug': 'e2e-quiz-subject'},
        )
        problem, _ = Problem.objects.get_or_create(
            subject=subj,
            question='E2E テスト用の問題文です。',
            defaults={
                'problem_type': 'single',
                'difficulty': 1,
                'explanation': 'E2E テスト用の解説文です。',
                'organization': org_a,
                'created_by': user_a,
            },
        )
        # 選択肢を作成（選択問題には最低1件の正解選択肢が必要）
        Choice.objects.get_or_create(
            problem=problem,
            text='正解の選択肢',
            defaults={'is_correct': True, 'order': 0},
        )
        Choice.objects.get_or_create(
            problem=problem,
            text='不正解の選択肢',
            defaults={'is_correct': False, 'order': 1},
        )
        self._seed_problem_images(problem, org_a, subj)
        # E2E Subject A も idempotent に確保（tenant_isolation 由来だが累積実行で存在する）
        subj_a, _ = Subject.objects.get_or_create(
            name='E2E Subject A',
            organization=org_a,
            defaults={'slug': 'e2e-subject-a'},
        )
        # UserSubjectAccess: /api/user/subjects/ は UserSubjectAccess を参照するため、
        # 登録なしでは空配列が返り Dashboard でダイアログが表示されない。
        # user_a が両科目にアクセスできるよう登録し、subjects.length >= 2 を保証する。
        UserSubjectAccess.objects.get_or_create(
            user=user_a, subject=subj, defaults={'granted_by': None}
        )
        UserSubjectAccess.objects.get_or_create(
            user=user_a, subject=subj_a, defaults={'granted_by': None}
        )
        self._seed_official_subject()

    @staticmethod
    def _seed_problem_images(problem, organization, subject):
        """問題に問題の画像・解説の画像を 1 枚ずつ付ける（I776）。何度流しても増えない

        画像の行と中身は、前に流した種の古い中身（大きさを変えたときなど）を今の E2E_PNG に置き換える
        """
        from problems.models import MediaAsset, MediaAssetContent, ProblemMediaAsset
        for usage_kind, storage_key in E2E_QUIZ_IMAGE_KEYS.items():
            asset, _ = MediaAsset.objects.update_or_create(
                organization=organization,
                storage_key=storage_key,
                defaults={
                    'subject': subject,
                    'usage_kind': usage_kind,
                    'mime_type': 'image/png',
                    'original_filename': storage_key.rsplit('/', 1)[-1],
                    'file_size_bytes': len(E2E_PNG),
                },
            )
            MediaAssetContent.objects.update_or_create(asset=asset, defaults={'data': E2E_PNG})
            ProblemMediaAsset.objects.get_or_create(
                problem=problem,
                asset=asset,
                defaults={'organization': organization, 'usage_kind': usage_kind, 'position': 1},
            )

    def _seed_official_subject(self):
        """/signup の「ひとりで使う」の E2E（I666 TC-25・I665 TC-21）: 「公式」の組織に科目と問題を 1 つずつ置く

        ひとりの利用者は公式の組織の一般のメンバーで、公式の科目・問題で学ぶ（I734）。問題を作った人はその組織の管理者
        """
        official, content_admin = self._official_org_and_admin()
        self._seed_subject_with_problem(
            official, content_admin, name='E2E ひとり用の科目', slug='e2e-individual-subject',
            question='E2E ひとり用の問題文です。')

    @staticmethod
    def _seed_subject_with_problem(organization, created_by, *, name, slug, question):
        """組織に科目と、単一選択の問題 1 つ（正解と不正解の選択肢）を置く。何度流しても増えない"""
        from problems.models import Subject, Problem, Choice
        subject, _ = Subject.objects.get_or_create(name=name, organization=organization, defaults={'slug': slug})
        problem, _ = Problem.objects.get_or_create(
            subject=subject,
            question=question,
            defaults={'problem_type': 'single', 'difficulty': 1, 'organization': organization,
                      'created_by': created_by},
        )
        Choice.objects.get_or_create(problem=problem, text='正解の選択肢', defaults={'is_correct': True, 'order': 0})
        Choice.objects.get_or_create(problem=problem, text='不正解の選択肢', defaults={'is_correct': False, 'order': 1})

    def _official_org_and_admin(self):
        """「公式」の組織とその管理者（I665・I734）

        公式の組織は全体で 1 つだけで、開発の環境では E2E も同じ DB を使うので、あればそれを使い、無ければ管理コマンドと
        同じ本体（create_official_organization）で作る（登録用リンクは出さない）。管理者がいなければ E2E の管理者を足す
        """
        from accounts.services import create_official_organization
        official = Organization.objects.filter(is_official=True).first()
        if official is None:
            return create_official_organization(
                name='E2E 公式', user_id=E2E_OFFICIAL_ADMIN_ID, email=f'{E2E_OFFICIAL_ADMIN_ID}@example.com')
        content_admin = (User.objects.filter(organization=official, role='admin').order_by('created_at').first()
                         or self._official_admin_for(official))
        return official, content_admin

    def _official_admin_for(self, official):
        """管理者のいない公式の組織に、E2E の管理者（パスワード無し）を足す

        同じ ID の利用者がすでにいれば、組織を動かさずに止める
        """
        existing = User.objects.filter(user_id=E2E_OFFICIAL_ADMIN_ID).first()
        if existing is not None:
            raise CommandError(
                f'{E2E_OFFICIAL_ADMIN_ID} はすでにいますが、公式の組織の管理者ではありません。'
                '公式の組織の管理者を用意してから流してください')
        return User.objects.create_user(
            user_id=E2E_OFFICIAL_ADMIN_ID, email=f'{E2E_OFFICIAL_ADMIN_ID}@example.com', password=None,
            organization=official, role='admin')
