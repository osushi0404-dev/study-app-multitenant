from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import RegexValidator
from django.db import transaction
from problems.serializers import MAX_SELECTABLE_SUBJECTS, TOO_MANY_SUBJECTS, AvailableSubjectSerializer
from .models import (
    WITHDRAWAL_BLOCK_LAST_ADMIN, WITHDRAWAL_BLOCK_STAFF,
    Organization, OrganizationCategory, Passkey, User, UserSettings, StudyStreak,
)
from .services import (
    SIGNUP_DUPLICATE_EMAIL,
    SIGNUP_DUPLICATE_USER_ID,
    SIGNUP_KIND_INDIVIDUAL,
    SIGNUP_KINDS,
    SIGNUP_UNSELECTABLE_CATEGORY,
    email_in_use,
    selectable_categories,
    user_id_in_use,
)


class UserRegistrationSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)
    user_id = serializers.CharField(
        required=True,
        min_length=3,
        max_length=30,
        validators=[
            RegexValidator(
                regex=r'^[a-zA-Z0-9_]+$',
                message='ユーザーIDは半角英数字とアンダースコアのみ使用できます',
                code='invalid_user_id'
            )
        ]
    )
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)

    # 学ぶ科目。組織に科目があるときだけ 1 つ以上が必須（validate で見る・I539）
    subject_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False,
        default=list,
    )

    class Meta:
        model = User
        fields = (
            'email', 'user_id', 'password', 'password_confirm',
            'first_name', 'last_name', 'subject_ids'
        )

    def _registration_target(self):
        """登録先の組織（入力から受け取らず、ビューが context で渡す・I539）

        渡し忘れは設定の誤りとして止める。本人ひとりの組織を作る道は I734 で消した（ひとりで使う人は
        /signup で「公式」の組織に入る）
        """
        organization = self.context.get('organization')
        if organization is None:
            raise ImproperlyConfigured('UserRegistrationSerializer には context の organization が要ります')
        return organization

    def validate(self, attrs):
        organization = self._registration_target()

        # パスワード確認
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({
                'password_confirm': 'パスワードが一致しません'
            })

        subject_ids = attrs.get('subject_ids', [])
        from problems.models import Subject
        org_subjects = Subject.objects.filter(organization=organization)
        if not subject_ids:
            if org_subjects.exists():
                raise serializers.ValidationError({
                    'subject_ids': '科目を最低1つ選択してください'
                })
            return attrs

        # 科目が組織に属することを確認
        if org_subjects.filter(id__in=subject_ids).count() != len(subject_ids):
            raise serializers.ValidationError({
                'subject_ids': '選択された科目の一部が無効です'
            })

        return attrs

    def validate_email(self, value):
        if value and User.objects.filter(email=value).exists():
            raise serializers.ValidationError(
                'このメールアドレスは既に使用されています'
            )
        return value

    def validate_user_id(self, value):
        if User.objects.filter(user_id=value).exists():
            raise serializers.ValidationError(
                'このユーザーIDは既に使用されています'
            )
        return value

    @transaction.atomic
    def create(self, validated_data):
        subject_ids = validated_data.pop('subject_ids', [])
        validated_data.pop('password_confirm')

        organization = self._registration_target()
        user = User.objects.create_user(**validated_data, organization=organization, role='user')

        # 科目アクセス権限を設定
        if subject_ids:
            from problems.models import UserSubjectAccess
            UserSubjectAccess.objects.bulk_create([
                UserSubjectAccess(user=user, subject_id=subject_id)
                for subject_id in subject_ids
            ])

        # 既存の関連オブジェクト作成
        UserSettings.objects.get_or_create(user=user)
        StudyStreak.objects.get_or_create(user=user)

        return user


class UserLoginSerializer(serializers.Serializer):
    email = serializers.CharField()  # ユーザーIDまたはメールアドレス
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email_or_user_id = attrs.get('email')  # フィールド名はemailだが、実際はユーザーIDまたはメールアドレス
        password = attrs.get('password')

        if email_or_user_id and password:
            try:
                # メールアドレス形式かどうかチェック
                if '@' in email_or_user_id:
                    user = User.objects.get(email=email_or_user_id)
                else:
                    user = User.objects.get(user_id=email_or_user_id)

                # Check if account is locked
                if user.is_account_locked():
                    raise serializers.ValidationError(
                        f"アカウントがロックされています。{user.account_locked_until}まで待ってから再試行してください。"
                    )

                # Authenticate user
                user = authenticate(
                    request=self.context.get('request'),
                    username=email_or_user_id,
                    password=password,
                )

                if not user:
                    # Handle failed login attempt - get the user again to update failed attempts
                    if '@' in email_or_user_id:
                        failed_user = User.objects.get(email=email_or_user_id)
                    else:
                        failed_user = User.objects.get(user_id=email_or_user_id)

                    # Lock account after LOCK_THRESHOLD failed attempts（パスキーの本人確認と同じ規則・I619）
                    failed_user.record_failed_login()
                    raise serializers.ValidationError("ユーザーIDまたはパスワードが正しくありません。")

                if not user.is_active:
                    raise serializers.ValidationError("このアカウントは無効化されています。")

                # Reset failed login attempts on successful login
                if user.failed_login_attempts > 0:
                    user.unlock_account()

                attrs['user'] = user
                return attrs

            except User.DoesNotExist:
                raise serializers.ValidationError("ユーザーIDまたはパスワードが正しくありません。")

        raise serializers.ValidationError("ユーザーIDとパスワードを入力してください。")


class UserSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(
        source='organization.name', read_only=True, default=None
    )
    # メンバー管理を使えるか（画面がメニューと入口を出し分ける。API の権限と同じ判定・I636）
    can_manage_members = serializers.BooleanField(read_only=True)
    # メンバーの一覧を見られるか（画面がメニューと入口を出し分ける。API の権限と同じ判定・I734）
    can_view_members = serializers.BooleanField(read_only=True)
    # ひとりで使う人か（「公式」の組織の一般のメンバー。画面が、公式の科目が無いときの文を出し分ける・I734）
    is_individual_user = serializers.BooleanField(read_only=True)
    # 退会できない理由（画面が退会の欄を出し分ける。API の判定と同じ・I759）
    withdrawal_block = serializers.ChoiceField(
        choices=[WITHDRAWAL_BLOCK_STAFF, WITHDRAWAL_BLOCK_LAST_ADMIN], allow_null=True, read_only=True)

    class Meta:
        model = User
        fields = (
            'id', 'email', 'user_id', 'role',
            'is_email_verified', 'is_staff', 'is_superuser',
            'last_login', 'created_at',
            'organization_name', 'can_manage_members', 'can_view_members', 'is_individual_user',
            'withdrawal_block',
        )
        read_only_fields = (
            'id', 'user_id', 'role', 'is_staff', 'is_superuser',
            'last_login', 'created_at', 'organization_name', 'can_manage_members',
            'can_view_members', 'is_individual_user', 'withdrawal_block',
        )


# ---------------------------------------------------------------- メンバー管理（I620） ----
class MemberSerializer(serializers.ModelSerializer):
    """組織の管理者が見るメンバーの行。数と期限は get_queryset の注釈から読む"""
    passkey_count = serializers.IntegerField(read_only=True)
    registration_link_expires_at = serializers.DateTimeField(read_only=True, allow_null=True)
    is_self = serializers.SerializerMethodField()

    class Meta:
        model = User
        # email: 「公式」の組織の運営の管理者が一覧で見る（I734。登録用リンクのメンバーは持たない＝null）
        fields = ('id', 'user_id', 'email', 'role', 'is_active', 'last_login', 'created_at',
                  'passkey_count', 'registration_link_expires_at', 'is_self')
        read_only_fields = fields

    def get_is_self(self, obj) -> bool:
        request = self.context.get('request')
        return request is not None and obj.pk == request.user.pk


DUPLICATE_USER_ID = 'このユーザーIDは既に使用されています'


class MemberCreateSerializer(serializers.Serializer):
    """メンバーの作成はユーザー ID だけ（役割・組織・有効は受け取らない）"""
    # エラー文はすべて日本語にそろえる（DRF の既定の英語を出さない・I636 F6）
    user_id = serializers.CharField(
        min_length=3, max_length=30,
        error_messages={'required': 'ユーザーIDを入力してください',
                        'null': 'ユーザーIDを入力してください',
                        'blank': 'ユーザーIDを入力してください',
                        'invalid': 'ユーザーIDは文字で入力してください',
                        'min_length': 'ユーザーIDは3文字以上で入力してください',
                        'max_length': 'ユーザーIDは30文字以内で入力してください'},
        validators=[RegexValidator(regex=r'^[a-zA-Z0-9_]+$',
                                   message='ユーザーIDは半角英数字とアンダースコアのみ使用できます',
                                   code='invalid_user_id')])

    def validate_user_id(self, value):
        if User.objects.filter(user_id=value).exists():
            raise serializers.ValidationError(DUPLICATE_USER_ID)
        return value


class MemberRoleSerializer(serializers.Serializer):
    """役割の変更（I758）。受け取るのは role だけ（組織・有効などは受け取らない）"""
    role = serializers.ChoiceField(
        choices=User.ROLE_CHOICES,
        error_messages={'required': '役割を指定してください',
                        'null': '役割を指定してください',
                        'invalid_choice': '役割は admin か user で指定してください'})


class RegistrationLinkIssuedSerializer(serializers.Serializer):
    url = serializers.CharField()
    expires_at = serializers.DateTimeField()


class RegistrationLinkTokenSerializer(serializers.Serializer):
    """リンクの値。形の確かめはサービスが行い、使えないリンクと同じ文にそろえる（理由を見分けさせない）"""
    token = serializers.CharField(allow_blank=True, trim_whitespace=False)


class RegistrationLinkOptionsSerializer(serializers.Serializer):
    challenge_id = serializers.UUIDField()
    options = serializers.DictField()
    user_id = serializers.CharField()
    # 設定画面の「学ぶ科目」と同じ形（I744）。ログインの前に出すので、名前と説明だけ
    subjects = AvailableSubjectSerializer(
        many=True, allow_null=True,
        help_text='初めての登録で選べる、その人の組織の科目（名前の順）。作り直しのリンクでは null')


class RegistrationLinkCompleteSerializer(RegistrationLinkTokenSerializer):
    challenge_id = serializers.UUIDField()
    credential = serializers.DictField()
    # 形と上限だけを確かめる。0 件・自組織かは、初めての登録かで変わるのでサービスが決める（I744）
    subject_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, default=list,
        max_length=MAX_SELECTABLE_SUBJECTS, error_messages={'max_length': TOO_MANY_SUBJECTS},
        help_text='初めての登録で学ぶ科目にする科目の番号。作り直しのリンクでは使わない')


class AdminUserSerializer(serializers.ModelSerializer):
    """管理者用の詳細なユーザーシリアライザー"""
    is_admin = serializers.BooleanField(source='is_staff', required=False)
    # ひとりで使う人か（運営の画面が登録用リンクの欄を出し分ける・I620・I734）
    is_individual_user = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = (
            'id', 'email', 'user_id', 'first_name', 'last_name',
            'role', 'is_active', 'is_admin', 'is_superuser',
            'is_email_verified', 'last_login', 'created_at', 'updated_at',
            'failed_login_attempts', 'account_locked_until', 'is_individual_user',
        )
        read_only_fields = ('id', 'created_at', 'updated_at', 'last_login')


class UserSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserSettings
        fields = (
            'daily_study_goal_minutes',
            'study_reminders_enabled',
            'reminder_time',
            'theme_preference',
            'notification_settings',
        )

    def validate_daily_study_goal_minutes(self, value):
        if value < 5 or value > 480:  # 5 minutes to 8 hours
            raise serializers.ValidationError("学習目標時間は5分から480分の間で設定してください。")
        return value


class StudyStreakSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudyStreak
        fields = ('current_streak', 'longest_streak', 'last_study_date')
        read_only_fields = ('current_streak', 'longest_streak', 'last_study_date')


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        try:
            User.objects.get(email=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("このメールアドレスのユーザーは存在しません。")
        return value


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password = serializers.CharField(validators=[validate_password])

    def validate_new_password(self, value):
        try:
            validate_password(value)
        except ValidationError as e:
            raise serializers.ValidationError(list(e.messages))
        return value


class PasskeySerializer(serializers.ModelSerializer):
    """パスキーの一覧・名前の変更（I619）。鍵・認証器の ID・署名回数は出さない"""
    name = serializers.CharField(max_length=64, trim_whitespace=True)

    class Meta:
        model = Passkey
        fields = ('id', 'name', 'created_at', 'last_used_at')
        read_only_fields = ('id', 'created_at', 'last_used_at')

    def validate_name(self, value):
        from .passkeys import clean_passkey_name  # passkeys が serializers を読むので、ここで読む
        return clean_passkey_name(value)

    def validate(self, attrs):
        # 書ける項目は名前だけ。PATCH（partial）で名前が無い本文は入力の誤り（I619 F1）
        if 'name' not in attrs:
            raise serializers.ValidationError({'name': '名前を入力してください'})
        return attrs


class WebAuthnOptionsSerializer(serializers.Serializer):
    """WebAuthn の options と、検証のときに送り返す challenge の番号（I619）"""
    challenge_id = serializers.UUIDField()
    options = serializers.DictField()


class WebAuthnCredentialSerializer(serializers.Serializer):
    """ブラウザの PublicKeyCredential.toJSON() の結果（中身の検証は py_webauthn に任せる・I619）"""
    challenge_id = serializers.UUIDField()
    credential = serializers.DictField()


class PasskeyReauthSerializer(serializers.Serializer):
    """本人確認: パスワードか、パスキー（challenge_id と credential）のちょうど片方（I619）"""
    password = serializers.CharField(required=False, write_only=True, trim_whitespace=False)
    challenge_id = serializers.UUIDField(required=False)
    credential = serializers.DictField(required=False)

    def validate(self, attrs):
        present = attrs.keys() & {'password', 'challenge_id', 'credential'}
        if present not in ({'password'}, {'challenge_id', 'credential'}):
            raise serializers.ValidationError('パスワードか、パスキーのどちらか一方で確かめてください')
        return attrs


class ReauthTokenSerializer(serializers.Serializer):
    reauth_token = serializers.CharField()
    expires_in = serializers.IntegerField()


class LoginResponseSerializer(serializers.Serializer):
    """ログインの応答（パスワード・パスキーで同じ形・I619）"""
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserSerializer()


# ---------------------------------------------------------------- /signup（I666） ----
class SignupCategorySerializer(serializers.ModelSerializer):
    """/signup で選べる組織のカテゴリー（公開の情報だけ）"""
    class Meta:
        model = OrganizationCategory
        fields = ['id', 'name', 'description']


ORGANIZATION_NAME_REQUIRED = '組織名を入力してください'
# 組織の種類のうち、利用者が選べるもの（personal は本人だけの組織・共有の組織の印なので選ばせない）。
# /signup と組織の情報の編集が使う
# （OpenAPI の OrganizationTypeEnum の 1 つの名前にそろえる・settings の ENUM_NAME_OVERRIDES）
ORGANIZATION_TYPE_CHOICES = [t for t, _ in Organization.TYPE_CHOICES if t != Organization.TYPE_PERSONAL]
ORGANIZATION_NAME_MAX_LENGTH = Organization._meta.get_field('name').max_length


def validate_selectable_category_id(value: int) -> int:
    """組織が選べるカテゴリーか（/signup と組織の情報の編集で同じ確かめ・I678）"""
    if not selectable_categories().filter(pk=value).exists():
        raise serializers.ValidationError(SIGNUP_UNSELECTABLE_CATEGORY)
    return value


class SignupOptionsSerializer(serializers.Serializer):
    """/signup の入力。決まった欄だけを受ける（role・organization などは受けない＝サーバーが決める）"""

    kind = serializers.ChoiceField(choices=SIGNUP_KINDS)
    # 形の検証は User.user_id と同じもの（3 文字以上・半角英数字と _）を使う
    user_id = serializers.CharField(max_length=30, validators=User._meta.get_field('user_id').validators)
    email = serializers.EmailField(max_length=254)
    organization_name = serializers.CharField(max_length=ORGANIZATION_NAME_MAX_LENGTH, required=False,
                                              allow_blank=True, trim_whitespace=True)
    organization_type = serializers.ChoiceField(choices=ORGANIZATION_TYPE_CHOICES, required=False)
    category_id = serializers.IntegerField(required=False)

    def validate_user_id(self, value):
        if user_id_in_use(value):
            raise serializers.ValidationError(SIGNUP_DUPLICATE_USER_ID)
        return value

    def validate_email(self, value):
        value = User.objects.normalize_email(value)
        if email_in_use(value):
            raise serializers.ValidationError(SIGNUP_DUPLICATE_EMAIL)
        return value

    def validate_category_id(self, value):
        return validate_selectable_category_id(value)

    def validate(self, attrs):
        if attrs['kind'] == SIGNUP_KIND_INDIVIDUAL:
            # ひとりで使うときは組織の欄を使わない（送られても捨てる）
            return {**attrs, 'organization_name': None, 'organization_type': None, 'category_id': None}
        errors = {}
        if not attrs.get('organization_name'):
            errors['organization_name'] = [ORGANIZATION_NAME_REQUIRED]
        if not attrs.get('organization_type'):
            errors['organization_type'] = ['組織の種類を選んでください']
        if attrs.get('category_id') is None:
            errors['category_id'] = ['カテゴリーを選んでください']
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


# ------------------------------------------------------------ 組織の情報（I678） ----
class OrganizationSettingsSerializer(serializers.Serializer):
    """組織の情報（出力）

    今の値が選べる値に無いとき（種類 personal・選べないカテゴリー）は null（画面で選び直させる）
    """
    name = serializers.CharField(read_only=True)
    type = serializers.SerializerMethodField()
    category_id = serializers.SerializerMethodField()

    @extend_schema_field(serializers.ChoiceField(choices=ORGANIZATION_TYPE_CHOICES, allow_null=True))
    def get_type(self, obj) -> str | None:
        return obj.type if obj.type in ORGANIZATION_TYPE_CHOICES else None

    def get_category_id(self, obj) -> int | None:
        if obj.category_id is None:
            return None
        return obj.category_id if selectable_categories().filter(pk=obj.category_id).exists() else None


class OrganizationSettingsUpdateSerializer(serializers.Serializer):
    """組織の情報（入力）。この 3 つの欄だけを受ける（slug・印の欄・組織の指定は持たない＝送られても使わない）"""
    name = serializers.CharField(max_length=ORGANIZATION_NAME_MAX_LENGTH, trim_whitespace=True,
                                 error_messages={'blank': ORGANIZATION_NAME_REQUIRED})
    type = serializers.ChoiceField(choices=ORGANIZATION_TYPE_CHOICES)
    category_id = serializers.IntegerField()

    def validate_category_id(self, value):
        return validate_selectable_category_id(value)


class EmailVerificationSerializer(serializers.Serializer):
    token = serializers.CharField()


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField()
    new_password = serializers.CharField(validators=[validate_password])
    confirm_password = serializers.CharField()

    def validate_current_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("現在のパスワードが正しくありません。")
        return value

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError("新しいパスワードが一致しません。")
        return attrs
