/**
 * 確認のダイアログ（メンバー管理の［組織から外す］I757・［管理者にする］［メンバーに戻す］I758）
 * 開閉は呼ぶ側が持つ。閉じた後のフォーカスは MUI が開く前の要素（行の［その他の操作］）へ戻す。確定を押したら呼ぶ側がダイアログを閉じてから処理を呼ぶ（続く本人確認のダイアログと重ねない）
 */
import { useId } from 'react';
import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
} from '@mui/material';

type Props = {
  open: boolean;
  title: string;
  body: string;
  confirmLabel: string;
  color?: 'primary' | 'error';
  onCancel: () => void;
  onConfirm: () => void;
};

function ConfirmActionDialog({
  open, title, body, confirmLabel, color = 'primary', onCancel, onConfirm,
}: Props) {
  const titleId = useId();
  return (
    <Dialog open={open} onClose={onCancel} aria-labelledby={titleId}>
      <DialogTitle id={titleId}>{title}</DialogTitle>
      <DialogContent>
        <DialogContentText>{body}</DialogContentText>
      </DialogContent>
      <DialogActions>
        <Button onClick={onCancel} sx={{ minHeight: 44 }}>やめる</Button>
        <Button color={color} variant="contained" onClick={onConfirm} sx={{ minHeight: 44 }}>
          {confirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

export default ConfirmActionDialog;
