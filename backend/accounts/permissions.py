from rest_framework.permissions import BasePermission

from .passkeys import has_valid_reauth

REAUTH_HEADER = 'X-Reauth-Token'


class HasRecentReauth(BasePermission):
    """パスキーの登録・削除の前に、5 分以内の本人確認の印（ヘッダー X-Reauth-Token）を求める（I619）"""
    message = '続けるには、本人であることを確かめてください'

    def has_permission(self, request, view):
        return has_valid_reauth(user=request.user, token=request.headers.get(REAUTH_HEADER))


class IsWithdrawableAccount(BasePermission):
    """本人の退会（I759）: 運営のアカウント（is_staff・is_superuser）は退会できない

    User.is_operator（withdrawal_block の運営の条件と同じ）だけを見る（管理者の数の問い合わせをしない）
    """
    message = '運営のアカウントは退会できません'

    def has_permission(self, request, view):
        return not request.user.is_operator


class IsOrgMemberManager(BasePermission):
    """メンバー管理（I620）: 招待で人を迎えられる組織（「公式」の組織・共有の personal 組織を除く）の管理者"""
    message = 'メンバーを管理する権限がありません'

    def has_permission(self, request, view):
        user = request.user
        return getattr(user, 'is_authenticated', False) and user.can_manage_members


class IsOrgMemberViewer(BasePermission):
    """メンバーの一覧（I734）: メンバー管理の管理者と、「公式」の組織の管理者（見るだけ）"""
    message = IsOrgMemberManager.message

    def has_permission(self, request, view):
        user = request.user
        return getattr(user, 'is_authenticated', False) and user.can_view_members


class IsOrgSettingsManager(IsOrgMemberManager):
    """組織の情報の編集・はじめにすること（I678）

    メンバー管理と同じ組織の管理者（can_manage_members）。断る文だけを変える
    """
    message = '組織の情報を扱う権限がありません'
