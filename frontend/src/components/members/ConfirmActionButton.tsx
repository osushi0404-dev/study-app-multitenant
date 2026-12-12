/**
 * 行のボタンと、その確認のダイアログ（メンバー管理の［外す］I757・［管理者にする］［メンバーに戻す］I758）
 * 確定を押すとダイアログを閉じてから onConfirm を呼ぶ（続く本人確認のダイアログと重ねない）
 */
import { ReactNode, useId, useState } from 'react';
import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
} from '@mui/material';

type Props = {
  label: string;
  icon: ReactNode;
  color?: 'primary' | 'error';
  title: string;
  body: string;
  busy: boolean;
  onConfirm: () => void;
};

function ConfirmActionButton({ label, icon, color = 'primary', title, body, busy, onConfirm }: Props) {
  const [open, setOpen] = useState(false);
  const titleId = useId();

  const handleConfirm = () => {
    setOpen(false);
    onConfirm();
  };

  return (
    <>
      <Button
        size="small"
        variant="outlined"
        color={color}
        startIcon={icon}
        onClick={() => setOpen(true)}
        disabled={busy}
        sx={{ minHeight: 44 }}
      >
        {label}
      </Button>
      <Dialog open={open} onClose={() => setOpen(false)} aria-labelledby={titleId}>
        <DialogTitle id={titleId}>{title}</DialogTitle>
        <DialogContent>
          <DialogContentText>{body}</DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpen(false)} sx={{ minHeight: 44 }}>やめる</Button>
          <Button color={color} variant="contained" onClick={handleConfirm} sx={{ minHeight: 44 }}>
            {label}
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}

export default ConfirmActionButton;
