import secrets
import uuid
from datetime import timedelta

from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.http import Http404
from rest_framework import mixins, status, generics, permissions, viewsets
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAdminUser
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from django_ratelimit.decorators import ratelimit
from django.utils.decorators import method_decorator
from drf_spectacular.utils import extend_schema
from core.throttling import AppScopedRateThrottle

from django.db.models import Count, OuterRef, Subquery

from . import account_deletion, member_management, passkeys, registration_links, signup
from .models import (
    User, EmailVerification, PasswordResetToken, UserSettings, StudyStreak,
    Passkey, RegistrationLink,
)
from .services import selectable_categories, update_organization_settings
from .permissions import (
    HasRecentReauth, IsOrgMemberManager, IsOrgMemberViewer, IsOrgSettingsManager, IsWithdrawableAccount,
)
from .serializers import (
    UserRegistrationSerializer,
    UserLoginSerializer,
    UserSerializer,
    AdminUserSerializer,
    PasskeySerializer,
    PasskeyReauthSerializer,
    ReauthTokenSerializer,
    LoginResponseSerializer,
    MemberCreateSerializer,
    MemberRoleSerializer,
    MemberSerializer,
    OrganizationSettingsSerializer,
    OrganizationSettingsUpdateSerializer,
    RegistrationLinkCompleteSerializer,
    RegistrationLinkIssuedSerializer,
    RegistrationLinkOptionsSerializer,
    RegistrationLinkTokenSerializer,
    SignupCategorySerializer,
    SignupOptionsSerializer,
    WebAuthnCredentialSerializer,
    WebAuthnOptionsSerializer,
    UserSettingsSerializer,
    StudyStreakSerializer,
    PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer,
    EmailVerificationSerializer,
    ChangePasswordSerializer,
)


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = UserLoginSerializer

    @method_decorator(ratelimit(key='ip', rate='5/5m', method='POST'))
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data['user']

        # 最後のログインの日時の更新と応答は、パスキーのログインと同じ処理（I619）
        return Response(passkeys.complete_login(user=user))


# ------------------------------------------------------------ パスキー（I619） ----
def _options_response(challenge, options):
    return Response(WebAuthnOptionsSerializer({'challenge_id': challenge.id, 'options': options}).data)


@extend_schema(tags=['passkeys'])
class PasskeyLoginOptionsView(generics.GenericAPIView):
    """パスキーでのログインの options。ログインの前に呼ぶので AllowAny"""
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AppScopedRateThrottle]
    throttle_scope = 'passkey_login_options'
    serializer_class = WebAuthnOptionsSerializer

    @extend_schema(request=None, responses={200: WebAuthnOptionsSerializer})
    def post(self, request):
        return _options_response(*passkeys.authentication_options())


@extend_schema(tags=['passkeys'])
class PasskeyLoginView(generics.GenericAPIView):
    """パスキーでのログイン。ログインの前に呼ぶので AllowAny"""
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AppScopedRateThrottle]
    throttle_scope = 'passkey_login'
    serializer_class = WebAuthnCredentialSerializer

    @extend_schema(request=WebAuthnCredentialSerializer, responses={200: LoginResponseSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        passkey = passkeys.authenticate_passkey(
            challenge_id=serializer.validated_data['challenge_id'],
            credential=serializer.validated_data['credential'])
        return Response(passkeys.complete_login(user=passkey.user))


@extend_schema(tags=['passkeys'])
class PasskeyReauthOptionsView(generics.GenericAPIView):
    """本人確認をパスキーで行うときの options（本人のパスキーだけを許す）"""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = WebAuthnOptionsSerializer

    @extend_schema(request=None, responses={200: WebAuthnOptionsSerializer})
    def post(self, request):
        return _options_response(*passkeys.authentication_options(user=request.user))


@extend_schema(tags=['passkeys'])
class PasskeyReauthView(generics.GenericAPIView):
    """本人確認（パスワードかパスキー）。通れば 5 分有効の印を返す"""
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [AppScopedRateThrottle]
    throttle_scope = 'passkey_reauth'
    serializer_class = PasskeyReauthSerializer

    @extend_schema(request=PasskeyReauthSerializer, responses={200: ReauthTokenSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if 'password' in data:
            passkeys.verify_password_for_reauth(user=request.user, password=data['password'])
        else:
            passkeys.authenticate_passkey(
                challenge_id=data['challenge_id'], credential=data['credential'], user=request.user)
        return Response(ReauthTokenSerializer({
            'reauth_token': passkeys.issue_reauth_token(user=request.user),
            'expires_in': settings.PASSKEY_REAUTH_MAX_AGE_SECONDS,
        }).data)


@extend_schema(tags=['passkeys'])
class PasskeyViewSet(mixins.ListModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin,
                     viewsets.GenericViewSet):
    """本人のパスキーの一覧・名前の変更・削除・登録（他人・別の組織の物は 404）"""
    serializer_class = PasskeySerializer
    http_method_names = ['get', 'post', 'patch', 'delete']
    lookup_value_regex = '[0-9a-f-]{36}'  # UUID の形だけ（login などが詳細の <pk> に当たらない）

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):  # OpenAPI を作るとき（利用者がいない）
            return Passkey.objects.none()
        return Passkey.objects.filter(user=self.request.user)

    def get_permissions(self):
        if self.action in ('destroy', 'register_options', 'register'):
            return [permissions.IsAuthenticated(), HasRecentReauth()]
        return [permissions.IsAuthenticated()]

    def perform_update(self, serializer):
        passkeys.rename_passkey(passkey=serializer.instance, name=serializer.validated_data['name'])

    def perform_destroy(self, instance):
        passkeys.delete_passkey(passkey=instance)

    @extend_schema(request=None, responses={200: WebAuthnOptionsSerializer})
    @action(detail=False, methods=['post'], url_path='register/options')
    def register_options(self, request):
        return _options_response(*passkeys.registration_options(user=request.user))

    @extend_schema(request=WebAuthnCredentialSerializer, responses={201: PasskeySerializer})
    @action(detail=False, methods=['post'])
    def register(self, request):
        serializer = WebAuthnCredentialSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        passkey = passkeys.register_passkey(
            user=request.user, challenge_id=serializer.validated_data['challenge_id'],
            credential=serializer.validated_data['credential'],
            user_agent=request.headers.get('User-Agent', ''))
        return Response(PasskeySerializer(passkey).data, status=status.HTTP_201_CREATED)


# ------------------------------------------------------------ 登録用リンク（I620） ----
@extend_schema(tags=['registration-links'])
class RegistrationLinkOptionsView(generics.GenericAPIView):
    """登録用リンクを開いたときの options。ログインの前に開くので AllowAny（本人はリンクの値で決める）"""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # 発行で失効した古いトークンが付いていても 401 にしない（本人はリンクの値で決める）
    throttle_classes = [AppScopedRateThrottle]
    throttle_scope = 'registration_link_options'
    serializer_class = RegistrationLinkTokenSerializer

    @extend_schema(request=RegistrationLinkTokenSerializer, responses={200: RegistrationLinkOptionsSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        challenge, options, user = registration_links.link_registration_options(
            token=serializer.validated_data['token'])
        return Response(RegistrationLinkOptionsSerializer(
            {'challenge_id': challenge.id, 'options': options, 'user_id': user.user_id,
             'subjects': registration_links.link_subjects(user)}).data)


@extend_schema(tags=['registration-links'])
class RegistrationLinkCompleteView(generics.GenericAPIView):
    """登録用リンクでパスキーを登録し、ログインした状態にする。AllowAny（同上）"""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # 同上
    throttle_classes = [AppScopedRateThrottle]
    throttle_scope = 'registration_link'
    serializer_class = RegistrationLinkCompleteSerializer

    @extend_schema(request=RegistrationLinkCompleteSerializer, responses={200: LoginResponseSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response(registration_links.complete_link_registration(
            token=data['token'], challenge_id=data['challenge_id'], credential=data['credential'],
            user_agent=request.headers.get('User-Agent', ''), subject_ids=data['subject_ids']))


# ------------------------------------------------------------ /signup（I666） ----
# 3 本とも、ログインの前に使う登録の入口なので AllowAny。古いトークンが付いていても 401 にしないよう、
# 認証を読まない（authentication_classes = []。登録用リンクと同じ・この 3 本だけ）
@extend_schema(tags=['signup'])
class SignupCategoryListView(generics.ListAPIView):
    """/signup で選べる組織のカテゴリー（有効なもので、個人利用を除く）"""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [AppScopedRateThrottle]
    throttle_scope = 'signup_options'
    serializer_class = SignupCategorySerializer
    filter_backends = []

    def get_queryset(self):
        return selectable_categories()


@extend_schema(tags=['signup'])
class SignupOptionsView(generics.GenericAPIView):
    """入力を確かめ、パスキーの登録の options を返す（組織・利用者はまだ作らない）"""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [AppScopedRateThrottle]
    throttle_scope = 'signup_options'
    serializer_class = SignupOptionsSerializer

    @extend_schema(request=SignupOptionsSerializer, responses={200: WebAuthnOptionsSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        challenge, options = signup.signup_options(data=serializer.validated_data)
        return Response(WebAuthnOptionsSerializer({'challenge_id': challenge.id, 'options': options}).data)


@extend_schema(tags=['signup'])
class SignupCompleteView(generics.GenericAPIView):
    """パスキーを登録し、組織（組織で使うときだけ）と利用者を作って、ログインした状態にする"""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [AppScopedRateThrottle]
    throttle_scope = 'signup'
    serializer_class = WebAuthnCredentialSerializer

    @extend_schema(request=WebAuthnCredentialSerializer, responses={200: LoginResponseSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response(signup.complete_signup(
            challenge_id=data['challenge_id'], credential=data['credential'],
            user_agent=request.headers.get('User-Agent', '')))


class MemberCredentialActionsMixin:
    """1 人分のパスキーの一覧・削除と、登録用リンクの発行・失効（メンバー管理と運営で共通・I620）

    相手は get_object()（＝ get_queryset で絞った範囲）から取るので、範囲の外は 404 になる。
    credential_scope が 'staff' のときは、運営のアカウントとひとりで使う人
    （「公式」の組織の一般のメンバー・I734）を 400 で拒む。
    """
    credential_scope = 'org'
    credential_write_actions = ('delete_member_passkey', 'registration_link')

    def get_permissions(self):
        """書き込みの action だけ、各 ViewSet の permission_classes に直前の本人確認を足す"""
        perms = super().get_permissions()
        return perms + [HasRecentReauth()] if self.action in self.credential_write_actions else perms

    def _credential_target(self, *, for_issue=False):
        target = self.get_object()
        registration_links.ensure_target(
            actor=self.request.user, target=target, scope=self.credential_scope, for_issue=for_issue)
        return target

    @extend_schema(request=None, responses={200: PasskeySerializer(many=True)})
    @action(detail=True, methods=['get'], url_path='passkeys', filter_backends=[])
    def member_passkeys(self, request, pk=None):
        # 組織の管理者は自分のパスキーの一覧も見てよい（相手の確かめは運営の範囲だけ）
        target = self._credential_target() if self.credential_scope == 'staff' else self.get_object()
        queryset = Passkey.objects.filter(user=target)
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(PasskeySerializer(page, many=True).data)

    @extend_schema(request=None, responses={204: None})
    @action(detail=True, methods=['delete'], url_path=r'passkeys/(?P<passkey_id>[0-9a-f-]{36})')
    def delete_member_passkey(self, request, pk=None, passkey_id=None):
        target = self._credential_target()
        try:  # URL の正規表現は UUID の形までは保証しない（`-` が 36 個など）。形の誤りは 404（I636 M1）
            passkey_uuid = uuid.UUID(passkey_id)
        except ValueError:
            raise Http404
        registration_links.delete_passkey_of(target=target, passkey_id=passkey_uuid, deleted_by=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(methods=['POST'], request=None, responses={201: RegistrationLinkIssuedSerializer})
    @extend_schema(methods=['DELETE'], request=None, responses={204: None})
    @action(detail=True, methods=['post', 'delete'], url_path='registration-link')
    def registration_link(self, request, pk=None):
        if request.method == 'DELETE':
            target = self._credential_target()
            registration_links.revoke_link(target=target, revoked_by=request.user)
            return Response(status=status.HTTP_204_NO_CONTENT)
        target = self._credential_target(for_issue=True)
        link, token = registration_links.issue_link(target=target, issued_by=request.user)
        return Response(RegistrationLinkIssuedSerializer(
            {'url': registration_links.link_url(token), 'expires_at': link.expires_at}).data,
            status=status.HTTP_201_CREATED)


@extend_schema(tags=['members'])
class MemberViewSet(MemberCredentialActionsMixin, mixins.ListModelMixin, mixins.CreateModelMixin,
                    mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """組織の管理者のメンバー管理（I620）。自分の組織の利用者だけ（運営のアカウントは出さない）

    一覧は「公式」の組織の管理者も見られる（見るだけ・I734）。作成・登録用リンク・パスキーは管理できる組織の管理者だけ。
    削除（組織から外す）も管理できる組織の管理者だけで、本人確認つき（I757）。
    役割の変更（管理者にする・メンバーに戻す）も同じく、管理できる組織の管理者だけで本人確認つき（I758）
    """
    serializer_class = MemberSerializer
    permission_classes = [permissions.IsAuthenticated, IsOrgMemberManager]
    # 外す（destroy）にも本人確認を求める。mixin の側に足すと運営の AdminUserViewSet の削除も変わるので、
    # ここだけ（I757）。運営の画面を撤去する（#677）ときに、'destroy' を mixin の既定へ移す。
    # 役割の変更（I758）は運営の画面に無い操作なので、ここだけに足す
    credential_write_actions = (*MemberCredentialActionsMixin.credential_write_actions, 'destroy', 'change_role')
    lookup_value_regex = '[0-9a-f-]{36}'
    filter_backends = []  # 並びはユーザー ID 順に固定（検索・並べ替えのクエリは受けない）

    def get_permissions(self):
        """一覧だけを見る権限に替える。ほかの action は permission_classes と、mixin の書き込みの本人確認のまま"""
        if self.action == 'list':
            return [permissions.IsAuthenticated(), IsOrgMemberViewer()]
        return super().get_permissions()

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):  # OpenAPI を作るとき（利用者がいない）
            return User.objects.none()
        members = User.objects.filter(
            organization_id=self.request.user.organization_id, is_staff=False, is_superuser=False)
        if self.action == 'destroy':  # 外すときは一覧の集計を使わない（I757）
            return members
        open_link = RegistrationLink.objects.filter(
            user=OuterRef('pk'), used_at__isnull=True, revoked_at__isnull=True,
            expires_at__gt=timezone.now()).values('expires_at')[:1]
        return (members
                .annotate(passkey_count=Count('passkeys'),
                          registration_link_expires_at=Subquery(open_link))
                .order_by('user_id'))

    @extend_schema(request=MemberCreateSerializer, responses={201: MemberSerializer})
    def create(self, request, *args, **kwargs):
        serializer = MemberCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = registration_links.create_member(
            organization=request.user.organization, user_id=serializer.validated_data['user_id'])
        # 作ったばかりの人はパスキー 0 個・開いたリンク無し（集計の問い合わせを流し直さない）
        user.passkey_count = 0
        user.registration_link_expires_at = None
        return Response(MemberSerializer(user, context=self.get_serializer_context()).data,
                        status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses={204: None})
    def destroy(self, request, *args, **kwargs):
        """組織から外す（I757）。範囲の外は 404・自分は 400（ensure_target）。消す処理は account_deletion"""
        target = self._credential_target()
        account_deletion.remove_member(actor=request.user, target=target)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=MemberRoleSerializer, responses={200: MemberSerializer})
    @action(detail=True, methods=['patch'], url_path='role')
    def change_role(self, request, pk=None):
        """役割を変える（I758）。範囲の外は 404・自分は 400（ensure_target）。書き換えは member_management

        相手を先に確かめてから入力を確かめる（範囲の外の人には入力の誤りの 400 より先に 404 を返す）
        """
        target = self._credential_target()
        serializer = MemberRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role = serializer.validated_data['role']
        member_management.change_role(actor=request.user, target=target, role=role)
        target.role = role  # 一覧の集計（パスキーの数・リンクの期限）は get_object の注釈のまま返す
        return Response(MemberSerializer(target, context=self.get_serializer_context()).data)


class EmailVerificationView(APIView):
    permission_classes = [permissions.AllowAny]

    @method_decorator(ratelimit(key='ip', rate='10/5m', method='POST'))
    def post(self, request):
        serializer = EmailVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        token = serializer.validated_data['token']

        try:
            verification = EmailVerification.objects.get(token=token)

            if not verification.is_valid():
                return Response({
                    'error': '認証トークンが無効または期限切れです。'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Mark as verified
            verification.is_used = True
            verification.save()

            verification.user.is_email_verified = True
            verification.user.save(update_fields=['is_email_verified'])

            return Response({
                'message': 'メール認証が完了しました。'
            })

        except EmailVerification.DoesNotExist:
            return Response({
                'error': '無効な認証トークンです。'
            }, status=status.HTTP_400_BAD_REQUEST)


@method_decorator(ratelimit(key='ip', rate='3/15m', method='POST'), name='post')
class PasswordResetRequestView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email']
        user = User.objects.get(email=email)

        # Generate reset token
        token = secrets.token_urlsafe(32)
        expires_at = timezone.now() + timedelta(hours=1)

        PasswordResetToken.objects.create(
            user=user,
            token=token,
            expires_at=expires_at
        )

        # Send reset email
        reset_url = f"{settings.FRONTEND_URL}/password-reset-confirm?token={token}"

        subject = "学習アプリ - パスワードリセット"
        message = f"""
        こんにちは、

        パスワードリセットのリクエストを受け付けました。

        以下のリンクをクリックして新しいパスワードを設定してください：
        {reset_url}

        このリンクは1時間有効です。

        もしこのリクエストに心当たりがない場合は、このメールを無視してください。

        学習アプリチーム
        """

        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=False,
        )

        return Response({
            'message': 'パスワードリセット用のメールを送信しました。'
        })


class PasswordResetConfirmView(APIView):
    permission_classes = [permissions.AllowAny]

    @method_decorator(ratelimit(key='ip', rate='5/5m', method='POST'))
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        token = serializer.validated_data['token']
        new_password = serializer.validated_data['new_password']

        try:
            reset_token = PasswordResetToken.objects.get(token=token)

            if not reset_token.is_valid():
                return Response({
                    'error': 'リセットトークンが無効または期限切れです。'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Reset password
            user = reset_token.user
            user.set_password(new_password)
            user.save()

            # Mark token as used
            reset_token.is_used = True
            reset_token.save()

            return Response({
                'message': 'パスワードがリセットされました。'
            })

        except PasswordResetToken.DoesNotExist:
            return Response({
                'error': '無効なリセットトークンです。'
            }, status=status.HTTP_400_BAD_REQUEST)


class UserProfileView(generics.RetrieveUpdateDestroyAPIView):
    """本人の情報の参照・更新と、本人の退会（DELETE・I759）。指すのはログイン中の本人だけ"""
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        """退会（DELETE）だけ、運営を断り・直前の本人確認を求める（I759）。参照・更新は今のまま"""
        if self.request.method == 'DELETE':
            return [permissions.IsAuthenticated(), IsWithdrawableAccount(), HasRecentReauth()]
        return [permissions.IsAuthenticated()]

    def get_object(self):
        return self.request.user

    @extend_schema(request=None, responses={204: None})
    def destroy(self, request, *args, **kwargs):
        """本人の退会（I759）。最後の管理者は 400（account_deletion.withdraw）"""
        account_deletion.withdraw(user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=['organization'])
class OrganizationSettingsView(APIView):
    """組織の情報（組織名・種類・カテゴリー）の取得と編集（I678）と、組織の解約（DELETE・I760）

    指すのはログイン中の人の組織だけ（URL・本文で組織を指さない）
    """

    def get_permissions(self):
        """解約（DELETE）だけ、直前の本人確認を求める（I760）。参照・編集は今のまま"""
        if self.request.method == 'DELETE':
            return [permissions.IsAuthenticated(), IsOrgSettingsManager(), HasRecentReauth()]
        return [permissions.IsAuthenticated(), IsOrgSettingsManager()]

    @extend_schema(responses={200: OrganizationSettingsSerializer})
    def get(self, request):
        return Response(OrganizationSettingsSerializer(request.user.organization).data)

    @extend_schema(request=OrganizationSettingsUpdateSerializer, responses={200: OrganizationSettingsSerializer})
    def put(self, request):
        serializer = OrganizationSettingsUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organization = update_organization_settings(
            organization=request.user.organization, **serializer.validated_data)
        return Response(OrganizationSettingsSerializer(organization).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request):
        """組織の解約（I760）。処理は account_deletion.delete_organization（運営のいる組織は 400）"""
        account_deletion.delete_organization(actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserSettingsView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSettingsSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        settings, created = UserSettings.objects.get_or_create(user=self.request.user)
        return settings


class StudyStreakView(generics.RetrieveAPIView):
    serializer_class = StudyStreakSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        streak, created = StudyStreak.objects.get_or_create(user=self.request.user)
        return streak


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @method_decorator(ratelimit(key='user', rate='5/5m', method='POST'))
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        user = request.user
        new_password = serializer.validated_data['new_password']

        user.set_password(new_password)
        user.save()

        return Response({
            'message': 'パスワードが変更されました。'
        })


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@ratelimit(key='ip', rate='5/5m', method='POST')
def logout_view(request):
    try:
        refresh_token = request.data["refresh"]
        token = RefreshToken(refresh_token)
        token.blacklist()
        return Response({'message': 'ログアウトしました。'})
    except Exception:
        return Response(
            {'error': 'ログアウトに失敗しました。'},
            status=status.HTTP_400_BAD_REQUEST,
        )


class AdminUserViewSet(MemberCredentialActionsMixin, viewsets.ModelViewSet):
    """
    管理者用ユーザー管理API
    """
    queryset = User.objects.select_related('organization')  # is_individual_user（I620・I734）で N+1 にしない
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdminUser]
    credential_scope = 'staff'  # 登録用リンク・パスキー（I620）: 運営・ひとりで使う人は 400（I734）

    def create(self, request, *args, **kwargs):
        """管理者による新規ユーザー作成"""
        data = request.data.copy()

        # パスワードが提供されていない場合はランダムパスワードを生成
        if 'password' not in data:
            data['password'] = secrets.token_urlsafe(16)

        # 管理者フラグの設定を許可
        is_admin = data.get('is_admin', False)
        is_superuser = data.get('is_superuser', False)

        # ユーザーを作成
        serializer = UserRegistrationSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # 管理者権限を設定
        if is_admin:
            user.is_staff = True
        if is_superuser:
            user.is_superuser = True
        user.save()

        return Response(
            AdminUserSerializer(user).data,
            status=status.HTTP_201_CREATED
        )

    def update(self, request, *args, **kwargs):
        """管理者によるユーザー情報更新"""
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        data = request.data.copy()

        # パスワードの更新
        if 'password' in data:
            instance.set_password(data.pop('password'))

        # 管理者権限の更新
        if 'is_admin' in data:
            instance.is_staff = data.pop('is_admin')
        if 'is_superuser' in data:
            instance.is_superuser = data.pop('is_superuser')

        serializer = self.get_serializer(instance, data=data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        instance.save()

        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def reset_password(self, request, pk=None):
        """管理者によるパスワードリセット"""
        user = self.get_object()
        new_password = secrets.token_urlsafe(16)
        user.set_password(new_password)
        user.save()

        return Response({
            'message': 'パスワードをリセットしました',
            'temporary_password': new_password
        })

    @action(detail=True, methods=['post'])
    def toggle_active(self, request, pk=None):
        """ユーザーのアクティブ状態を切り替え"""
        user = self.get_object()
        user.is_active = not user.is_active
        user.save()

        return Response({
            'message': f'ユーザーを{"有効化" if user.is_active else "無効化"}しました',
            'is_active': user.is_active
        })

    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """ユーザー統計情報を取得"""
        from datetime import timedelta

        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        admin_users = User.objects.filter(is_staff=True).count()
        verified_users = User.objects.filter(is_email_verified=True).count()

        # 過去30日間のログイン数
        thirty_days_ago = timezone.now() - timedelta(days=30)
        recent_logins = User.objects.filter(
            last_login__gte=thirty_days_ago
        ).count()

        return Response({
            'total_users': total_users,
            'active_users': active_users,
            'admin_users': admin_users,
            'verified_users': verified_users,
            'recent_logins': recent_logins
        })
