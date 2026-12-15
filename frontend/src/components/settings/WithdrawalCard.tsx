/**
 * 設定の画面の「退会」の欄（I759）
 *
 * - 退会できない理由（/api/auth/me/ の withdrawal_block。API の判定と同じ）で出し分ける:
 *   運営のアカウントには出さない・最後の管理者はボタンを押せず理由を出す（押してから断られる前に分かるように）
 * - 最後の管理者の理由の文は、組織を解約できる人（can_manage_members）なら解約も案内し、できない組織（公式など）では案内しない（I760）
 * - ［退会する］→ 確認のダイアログ → 本人確認 → 退会 → キャッシュを捨ててログインの画面へ（流れは useSessionEndingAction）
 */
import { useId } from 'react';
import { Alert, Box, Button, Card, CardContent, Typography } from '@mui/material';
import { useAuth } from '../../contexts/AuthContext';
import { usePasskeys } from '../../hooks/usePasskeys';
import { useSessionEndingAction } from '../../hooks/useSessionEndingAction';
import ConfirmActionDialog from '../members/ConfirmActionDialog';
import PasskeyReauthDialog from './PasskeyReauthDialog';
import { dangerCardProps } from './dangerCard';

const LAST_ADMIN_REASON = 'ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください。';
const LAST_ADMIN_NO_DELETION_REASON = 'ほかに管理者がいないため退会できません。';
const WITHDRAW_FAILED = '退会できませんでした。もう一度お試しください';

function WithdrawalCard() {
  const { user, withdraw } = useAuth();
  const { list: passkeys } = usePasskeys(user?.id ?? '');
  const action = useSessionEndingAction({
    run: withdraw, successMessage: '退会しました', failedMessage: WITHDRAW_FAILED,
  });
  const reasonId = useId();

  if (!user || user.withdrawal_block === 'staff') return null;
  const isLastAdmin = user.withdrawal_block === 'last_admin';
  const reason = user.can_manage_members ? LAST_ADMIN_REASON : LAST_ADMIN_NO_DELETION_REASON;

  return (
    <Card {...dangerCardProps}>
      <CardContent>
        <Typography variant="h6" component="h2" gutterBottom>
          退会
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          退会すると、アカウントと学習の記録が消え、元に戻せません。
        </Typography>
        {isLastAdmin && (
          <Alert severity="info" id={reasonId} sx={{ mb: 2 }}>
            {reason}
          </Alert>
        )}
        <Box>
          <Button
            color="error"
            variant="outlined"
            disabled={isLastAdmin || action.running}
            aria-describedby={isLastAdmin ? reasonId : undefined}
            onClick={action.open}
            sx={{ minHeight: 44 }}
          >
            退会する
          </Button>
        </Box>
      </CardContent>
      <ConfirmActionDialog
        open={action.confirming}
        title="退会しますか？"
        body="アカウントと学習の記録・パスキーが消え、元に戻せません。組織の科目と問題は残ります。"
        confirmLabel="退会する"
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

export default WithdrawalCard;
