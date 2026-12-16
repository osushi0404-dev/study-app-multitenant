/**
 * アカウントが消える操作の流れ（退会・I759、組織の解約・I760）
 *
 * 確認のダイアログ → 本人確認 → 呼び出し → キャッシュを捨てる → ログインの画面へ置き換え（戻り先を残さない）→ 知らせ。
 * 本人確認を閉じたら何もしない。ほかの失敗はサーバーの文（無ければ failedMessage）を知らせ、画面はそのまま
 */
import { useState } from 'react';
import toast from 'react-hot-toast';
import { useNavigate } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { LOGIN_PATH } from '../constants/routes';
import { apiErrorText } from '../utils/passkeyErrors';
import { ReauthCancelledError, usePasskeyReauth } from './usePasskeyReauth';

type Options = {
  /** 本人確認の印を受け取って消す操作を呼ぶ（AuthContext の withdraw・deleteOrganization） */
  run: (reauthToken: string) => Promise<void>;
  successMessage: string;
  failedMessage: string;
};

export function useSessionEndingAction({ run, successMessage, failedMessage }: Options) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const reauth = usePasskeyReauth();
  const [confirming, setConfirming] = useState(false);
  const [running, setRunning] = useState(false);

  const confirm = async () => {
    setConfirming(false);  // 本人確認のダイアログと重ねない
    setRunning(true);
    try {
      await reauth.withReauth(run);
      queryClient.clear();  // 前の利用者の値を残さない（React 規約 §5）
      navigate(LOGIN_PATH, { replace: true });
      toast.success(successMessage);
    } catch (error) {
      if (!(error instanceof ReauthCancelledError)) toast.error(apiErrorText(error, failedMessage));
      setRunning(false);
    }
  };

  return {
    confirming,
    running,
    reauth,
    open: () => setConfirming(true),
    cancel: () => setConfirming(false),
    confirm,
  };
}
