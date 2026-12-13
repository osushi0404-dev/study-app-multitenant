/**
 * 設定の画面の「退会」の欄（I759）
 *
 * - 退会できない理由（/api/auth/me/ の withdrawal_block。API の判定と同じ）で出し分ける:
 *   運営のアカウントには出さない・最後の管理者はボタンを押せず理由を出す（押してから断られる前に分かるように）
 * - ［退会する］→ 確認のダイアログ → 本人確認 → 退会 → キャッシュを捨ててログインの画面へ（戻り先を残さない）
 */
import { useId, useState } from 'react';
import toast from 'react-hot-toast';
import { useNavigate } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { Alert, Box, Button, Card, CardContent, Typography } from '@mui/material';
import { useAuth } from '../../contexts/AuthContext';
import { usePasskeys } from '../../hooks/usePasskeys';
import { ReauthCancelledError, usePasskeyReauth } from '../../hooks/usePasskeyReauth';
import { LOGIN_PATH } from '../../constants/routes';
import { apiErrorText } from '../../utils/passkeyErrors';
import ConfirmActionDialog from '../members/ConfirmActionDialog';
import PasskeyReauthDialog from './PasskeyReauthDialog';

const LAST_ADMIN_REASON = 'ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください。';
const WITHDRAW_FAILED = '退会できませんでした。もう一度お試しください';

function WithdrawalCard() {
  const { user, withdraw } = useAuth();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const reauth = usePasskeyReauth();
  const { list: passkeys } = usePasskeys(user?.id ?? '');
  const [confirming, setConfirming] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);
  const reasonId = useId();

  if (!user || user.withdrawal_block === 'staff') return null;
  const isLastAdmin = user.withdrawal_block === 'last_admin';

  const handleWithdraw = async () => {
    setConfirming(false);  // 本人確認のダイアログと重ねない
    setWithdrawing(true);
    try {
      await reauth.withReauth((token) => withdraw(token));
      queryClient.clear();  // 前の利用者の値を残さない（React 規約 §5）
      navigate(LOGIN_PATH, { replace: true });
      toast.success('退会しました');
    } catch (error) {
      if (!(error instanceof ReauthCancelledError)) toast.error(apiErrorText(error, WITHDRAW_FAILED));
      setWithdrawing(false);
    }
  };

  return (
    <Card>
      <CardContent>
        <Typography variant="h6" component="h2" gutterBottom>
          退会
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          退会すると、アカウントと学習の記録が消え、元に戻せません。
        </Typography>
        {isLastAdmin && (
          <Alert severity="info" id={reasonId} sx={{ mb: 2 }}>
            {LAST_ADMIN_REASON}
          </Alert>
        )}
        <Box>
          <Button
            color="error"
            variant="outlined"
            disabled={isLastAdmin || withdrawing}
            aria-describedby={isLastAdmin ? reasonId : undefined}
            onClick={() => setConfirming(true)}
            sx={{ minHeight: 44 }}
          >
            退会する
          </Button>
        </Box>
      </CardContent>
      <ConfirmActionDialog
        open={confirming}
        title="退会しますか？"
        body="アカウントと学習の記録・パスキーが消え、元に戻せません。組織の科目と問題は残ります。"
        confirmLabel="退会する"
        color="error"
        onCancel={() => setConfirming(false)}
        onConfirm={handleWithdraw}
      />
      <PasskeyReauthDialog
        open={reauth.dialogOpen}
        hasPasskeys={passkeys.status === 'success' && passkeys.data.length > 0}
        onSuccess={reauth.complete}
        onCancel={reauth.cancel}
      />
    </Card>
  );
}

export default WithdrawalCard;
