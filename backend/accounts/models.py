import uuid
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone
from django.core.validators import MinLengthValidator, RegexValidator


class OrganizationCategory(models.Model):
    # マイグレーション 0017 が作る「個人利用」カテゴリの slug（会員登録で作る個人用の組織が指す・I539）
    PERSONAL_SLUG = 'personal'

    name = models.CharField(max_length=50, verbose_name='カテゴリー名')
    slug = models.SlugField(max_length=50, unique=True, verbose_name='URL識別子')
    description = models.TextField(blank=True, verbose_name='説明')
    display_order = models.IntegerField(default=0, verbose_name='表示順')
    is_active = models.BooleanField(default=True, verbose_name='有効')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'organization_categories'
        ordering = ['display_order', 'name']
        verbose_name = '組織カテゴリー'
        verbose_name_plural = '組織カテゴリー'

    def __str__(self):
        return self.name


class OrganizationQuerySet(models.QuerySet):
    def shared_personal(self):
        """共有の「個人用」組織（#666 の「まずの形」。I668 の片付けで開発の DB から消す）

        種類（type）の既定が personal なので、種類だけでは見分けない（種類を指定せずに作った組織がある）
        """
        return self.filter(type=Organization.TYPE_PERSONAL, slug=Organization.SHARED_PERSONAL_SLUG)

    def invitable(self):
        """メンバーを招いて管理できる組織（User.can_manage_members が使う・I539・I636）

        共有の personal 組織は外す。共有の組織は I668 の片付けで開発の DB から消すが、片付けを流さない DB
        （勉強用のワークツリーなど）に中身のあるものが残りうるので外し続ける。
        「公式」の組織（is_official）も外す（I665。メンバーはひとりで使う人で、招いて迎えない・I734）
        """
        return self.filter(is_active=True, is_official=False).exclude(
            pk__in=self.model.objects.shared_personal())


class Organization(models.Model):
    TYPE_PERSONAL = 'personal'
    # 組織を指定しない登録が I539 の前に入っていた、全員で共有の組織の slug
    SHARED_PERSONAL_SLUG = 'personal'

    TYPE_CHOICES = [
        ('school', 'School'),
        ('corporate', 'Corporate'),
        (TYPE_PERSONAL, 'Personal'),
    ]

    id = models.AutoField(primary_key=True)  # organization_idから変更
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    name = models.CharField(max_length=100, verbose_name='組織名')
    slug = models.SlugField(
        max_length=50,
        unique=False,  # 重複可能に変更
        verbose_name='URL識別子',
        help_text='URL用の識別子（半角英数字とハイフンのみ）'
    )
    type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default=TYPE_PERSONAL,
        verbose_name='組織タイプ'
    )
    is_active = models.BooleanField(default=True, verbose_name='有効')
    # サービスが用意する公式の科目・問題を置く組織（全体で 1 つだけ・設計書 9.2・I665）。
    # ひとりで使う人はこの組織の一般のメンバー（role='user'）になり、自分の組織として科目・問題を読む（I734）
    is_official = models.BooleanField(
        default=False,
        db_default=False,
        verbose_name='公式の組織',
        help_text='サービスが用意する公式の科目・問題を置く組織（全体で 1 つだけ）',
    )
    category = models.ForeignKey(
        'OrganizationCategory',
        on_delete=models.PROTECT,
        related_name='organizations',
        verbose_name='カテゴリー'
    )

    objects = OrganizationQuerySet.as_manager()

    class Meta:
        verbose_name = '組織'
        verbose_name_plural = '組織'
        db_table = 'organizations'
        indexes = [
            models.Index(fields=['slug']),
        ]
        constraints = [
            # 公式の組織は全体で 1 つだけ（I665・AC5）
            models.UniqueConstraint(
                fields=['is_official'], condition=models.Q(is_official=True),
                name='unique_official_organization'),
            # 公式の組織は止めない（常に有効）。止めるとメンバー全員のパスキーが消え、
            # ひとりで使う人全員が使えなくなる（I737 F2）
            models.CheckConstraint(
                condition=models.Q(is_official=False) | models.Q(is_active=True),
                name='official_organization_always_active',
                violation_error_message='公式の組織は無効にできません',
            ),
        ]

    def __str__(self):
        return self.name


class UserManager(BaseUserManager):
    def create_user(self, email=None, user_id=None, password=None, **extra_fields):
        if not user_id:
            raise ValueError('The User ID field must be set')
        if email:
            email = self.normalize_email(email)
        user = self.model(email=email, user_id=user_id, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, user_id=None, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', 'admin')

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(email, user_id, password, **extra_fields)


# 本人の退会ができない理由（I759）。API の判定（account_deletion.withdraw・IsWithdrawableAccount）と
# 画面の出し分けが同じ値を使う
WITHDRAWAL_BLOCK_STAFF = 'staff'
WITHDRAWAL_BLOCK_LAST_ADMIN = 'last_admin'


class User(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = [
        ('user', 'User'),
        ('admin', 'Admin'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, null=True, blank=True)
    user_id = models.CharField(
        max_length=30,
        unique=True,
        null=True,  # Temporarily allow null for migration
        validators=[
            RegexValidator(
                regex=r'^[a-zA-Z0-9_]+$',
                message='ユーザーIDは半角英数字とアンダースコアのみ使用できます',
                code='invalid_user_id'
            ),
            MinLengthValidator(3, 'ユーザーIDは3文字以上で入力してください')
        ],
        help_text='半角英数字とアンダースコアのみ使用可能'
    )
    first_name = models.CharField(max_length=30, blank=True)
    last_name = models.CharField(max_length=30, blank=True)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='user')
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)
    last_login = models.DateTimeField(null=True, blank=True)
    failed_login_attempts = models.IntegerField(default=0)
    account_locked_until = models.DateTimeField(null=True, blank=True)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='users',
        null=True,
        blank=True,
        verbose_name='所属組織'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    class Meta:
        db_table = 'users'
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['last_login']),
        ]

    def __str__(self):
        return self.email

    @property
    def can_manage_members(self) -> bool:
        """メンバー管理（I620）を使えるか。権限（IsOrgMemberManager）と画面（/api/auth/me/）が同じこれを読む（I636）

        組織の条件は OrganizationQuerySet.invitable() の 1 か所だけに書く（招待の引き当て〔I539〕は I668 で撤去した）
        """
        if self.role != 'admin' or self.organization_id is None:
            return False
        return Organization.objects.invitable().filter(pk=self.organization_id).exists()

    @property
    def can_view_members(self) -> bool:
        """メンバーの一覧を見られるか（I734）。管理できる組織の管理者と、有効な「公式」の組織の管理者（見るだけ）

        権限（IsOrgMemberViewer）と画面（/api/auth/me/）が同じこれを読む
        """
        if self.can_manage_members:
            return True
        return (self.role == 'admin' and self.organization_id is not None
                and self.organization.is_official and self.organization.is_active)

    @property
    def is_individual_user(self) -> bool:
        """ひとりで使う人か（「公式」の組織の一般のメンバー・I734）

        組織の有効・無効は見ない（公式の組織を止めても、ひとりで使う人であることは変わらない）
        """
        return (self.role == 'user' and self.organization_id is not None
                and self.organization.is_official)

    @property
    def is_org_admin(self) -> bool:
        """組織に属する管理者か（退会の最後の管理者の判定・I759）"""
        return self.role == 'admin' and self.organization_id is not None

    @property
    def is_operator(self) -> bool:
        """運営のアカウントか（is_staff・is_superuser）。退会できない・メンバーとして扱えない（I759）"""
        return self.is_staff or self.is_superuser

    def other_org_admins_q(self) -> models.Q:
        """同じ組織のほかの有効な管理者（運営のアカウントは数えない）。退会の最後の管理者の判定（I759）

        組織の無い人には使わない（organization_id=None が「組織の無い管理者」全員に当たる）
        """
        return (models.Q(organization_id=self.organization_id, role='admin', is_active=True,
                         is_staff=False, is_superuser=False) & ~models.Q(pk=self.pk))

    @property
    def withdrawal_block(self) -> str | None:
        """本人の退会ができない理由（I759）。'staff'（運営）・'last_admin'（ほかに管理者がいない）・None（できる）"""
        if self.is_operator:
            return WITHDRAWAL_BLOCK_STAFF
        if self.is_org_admin and not User.objects.filter(self.other_org_admins_q()).exists():
            return WITHDRAWAL_BLOCK_LAST_ADMIN
        return None

    # パスワードの誤りでかけるロック（ログインとパスキーの本人確認で同じ・I619）
    LOCK_THRESHOLD = 5
    LOCK_MINUTES = 30

    def is_account_locked(self):
        if self.account_locked_until:
            return timezone.now() < self.account_locked_until
        return False

    def record_failed_login(self):
        """パスワードの誤りを 1 つ数え、しきい値に達したらロックする

        ロックの期限が切れていれば数え直す（期限のたびに 1 回の誤りで再ロックされない・I619 F2）
        """
        if self.account_locked_until and not self.is_account_locked():
            self.failed_login_attempts = 0
            self.account_locked_until = None
        self.failed_login_attempts += 1
        if self.failed_login_attempts >= self.LOCK_THRESHOLD:
            self.account_locked_until = timezone.now() + timezone.timedelta(minutes=self.LOCK_MINUTES)
        self.save(update_fields=['failed_login_attempts', 'account_locked_until'])

    def unlock_account(self):
        self.failed_login_attempts = 0
        self.account_locked_until = None
        self.save(update_fields=['failed_login_attempts', 'account_locked_until'])


class EmailVerification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='email_verifications')
    token = models.CharField(max_length=255, unique=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'email_verifications'
        indexes = [
            models.Index(fields=['token']),
            models.Index(fields=['expires_at']),
        ]

    def is_expired(self):
        return timezone.now() > self.expires_at

    def is_valid(self):
        return not self.is_used and not self.is_expired()


class PasswordResetToken(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_tokens')
    token = models.CharField(max_length=255, unique=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'password_reset_tokens'
        indexes = [
            models.Index(fields=['token']),
            models.Index(fields=['expires_at']),
        ]

    def is_expired(self):
        return timezone.now() > self.expires_at

    def is_valid(self):
        return not self.is_used and not self.is_expired()


class Passkey(models.Model):
    """利用者のパスキー（WebAuthn の資格情報・I619）。秘密鍵・生体の情報は端末から出ない"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # CASCADE: 利用者を消したら、その人の鍵は意味が無い
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='passkeys')
    credential_id = models.BinaryField(max_length=1023)
    public_key = models.BinaryField()  # COSE の公開鍵
    sign_count = models.PositiveBigIntegerField(default=0)
    transports = models.JSONField(default=list, blank=True)  # 例: ["internal", "hybrid"]
    name = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)  # パスキーでのログインの成功で更新

    class Meta:
        db_table = 'passkeys'
        ordering = ['created_at']
        constraints = [
            models.UniqueConstraint(fields=['credential_id'], name='passkey_credential_id_unique'),
            models.CheckConstraint(condition=~models.Q(name=''), name='passkey_name_not_empty'),
        ]
        indexes = [models.Index(fields=['user', 'created_at'])]


class WebAuthnChallenge(models.Model):
    """使い捨ての WebAuthn の challenge（I619）。使うときに行を消す"""
    class Purpose(models.TextChoices):
        REGISTER = 'register'
        LOGIN = 'login'
        REAUTH = 'reauth'
        LINK_REGISTER = 'link_register'  # 登録用リンクからの登録（I620）。ログイン済みの登録と混ぜない
        SIGNUP = 'signup'  # /signup の登録（I666）。利用者はまだいない（user は null）

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purpose = models.CharField(max_length=16, choices=Purpose.choices)
    # CASCADE: 利用者を消したら、その人の未使用の challenge も要らない。ログイン用は null（まだ誰か分からない）
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='+')
    challenge = models.BinaryField()
    # /signup の入力（I666・purpose='signup' の行だけが持つ）。options で確かめた値を complete で使い、
    # 画面から送り直させない。中身は accounts.signup の signup_options が作る
    signup_data = models.JSONField(null=True, blank=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'webauthn_challenges'
        indexes = [models.Index(fields=['expires_at'])]


class RegistrationLink(models.Model):
    """管理者が発行する、パスキーを登録するための 1 回だけのリンク（I620）。値は SHA-256 だけを持つ"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # CASCADE: 利用者を消したら、その人あてのリンクは意味が無い
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='registration_links')
    # SET_NULL: 発行した管理者を消しても、記録（いつ・誰あてに）は残す。管理コマンドからの発行は null
    issued_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    token_hash = models.CharField(max_length=64)  # リンクの値の SHA-256（16 進）
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'registration_links'
        constraints = [
            models.UniqueConstraint(fields=['token_hash'], name='registration_link_token_hash_unique'),
            # 1 人に「使っていない・失効していない」リンクは 1 つだけ（発行のときに前のものを失効にする）
            models.UniqueConstraint(
                fields=['user'], condition=models.Q(used_at__isnull=True, revoked_at__isnull=True),
                name='registration_link_one_open_per_user'),
            models.CheckConstraint(
                condition=models.Q(used_at__isnull=True) | models.Q(revoked_at__isnull=True),
                name='registration_link_not_used_and_revoked'),
        ]
        indexes = [models.Index(fields=['expires_at'])]


class UserSettings(models.Model):
    THEME_CHOICES = [
        ('light', 'Light'),
        ('dark', 'Dark'),
        ('auto', 'Auto'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='settings')
    daily_study_goal_minutes = models.IntegerField(default=30)
    study_reminders_enabled = models.BooleanField(default=True)
    reminder_time = models.TimeField(default='19:00:00')
    theme_preference = models.CharField(max_length=10, choices=THEME_CHOICES, default='light')
    notification_settings = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_settings'

    def __str__(self):
        return f"{self.user.email} Settings"


class StudyStreak(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='study_streak')
    current_streak = models.IntegerField(default=0)
    longest_streak = models.IntegerField(default=0)
    last_study_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'study_streaks'

    def __str__(self):
        return f"{self.user.email} - {self.current_streak} days"

    def update_streak(self, study_date=None):
        if study_date is None:
            study_date = timezone.now().date()

        if self.last_study_date is None:
            # First study session
            self.current_streak = 1
            self.longest_streak = 1
        elif study_date == self.last_study_date:
            # Same day, no change
            return
        elif study_date == self.last_study_date + timezone.timedelta(days=1):
            # Consecutive day
            self.current_streak += 1
            if self.current_streak > self.longest_streak:
                self.longest_streak = self.current_streak
        else:
            # Streak broken
            self.current_streak = 1

        self.last_study_date = study_date
        self.save()
