/**
 * 設定の画面の「組織の解約」の欄（I760）
 *
 * - 枠を赤にする（元に戻せない操作）。置き場所は Settings.tsx が決める
 * - 組織を管理できる人（can_manage_members。公式の組織・共有の personal 組織の管理者と一般のメンバーは偽）にだけ出す
 * - ［組織を解約する］→ 確認のダイアログ → 本人確認 → 解約 → キャッシュを捨ててログインの画面へ（流れは useSessionEndingAction）
 * - 運営のアカウントが属する組織は API が 400 で断り、その文を知らせる
 */
import { Box, Button, Card, CardContent, Typography } from '@mui/material';
import { useAuth } from '../../contexts/AuthContext';
import { usePasskeys } from '../../hooks/usePasskeys';
import { useSessionEndingAction } from '../../hooks/useSessionEndingAction';
import ConfirmActionDialog from '../members/ConfirmActionDialog';
import PasskeyReauthDialog from './PasskeyReauthDialog';
import { dangerCardProps } from './dangerCard';

const DELETE_FAILED = '解約できませんでした。もう一度お試しください';

function OrganizationDeletionCard() {
  const { user, deleteOrganization } = useAuth();
  const { list: passkeys } = usePasskeys(user?.id ?? '');
  const action = useSessionEndingAction({
    run: deleteOrganization, successMessage: '組織を解約しました', failedMessage: DELETE_FAILED,
  });

  if (!user?.can_manage_members) return null;

  return (
    <Card {...dangerCardProps}>
      <CardContent>
        <Typography variant="h6" component="h2" gutterBottom>
          組織の解約
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          解約すると、組織と、メンバー全員のアカウント・科目・問題・画像・学習の記録が消え、元に戻せません。
        </Typography>
        <Box>
          <Button
            color="error"
            variant="outlined"
            disabled={action.running}
            onClick={action.open}
            sx={{ minHeight: 44 }}
          >
            組織を解約する
          </Button>
        </Box>
      </CardContent>
      <ConfirmActionDialog
        open={action.confirming}
        title="本当に組織を解約しますか？"
        body="組織と、メンバー全員のアカウント・パスキー・科目・問題・画像・学習の記録が消え、元に戻せません。"
        confirmLabel="解約する"
        color="error"
        onCancel={action.cancel}
        onConfirm={action.confirm}
      />
      <PasskeyReauthDialog
        open={action.reauth.dialogOpen}
        hasPasskeys={passkeys.status === 'success' && passkeys.data.length > 0}
        onSuccess={action.reauth.complete}
        onCancel={action.reauth.cancel}
      />
    </Card>
  );
}

export default OrganizationDeletionCard;
