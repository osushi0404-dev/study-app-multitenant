/**
 * 1 人分の［外す］と、その確認のダイアログ（I757）
 * 呼び出しと本人確認は画面の側（MemberManagement）が持ち、この部品は確認と押せる状態だけを持つ。
 * 運営の画面と共有している MemberCredentialActions には入れない（運営の画面に［外す］を出さない）
 */
import { useId, useState } from 'react';
import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
} from '@mui/material';
import { PersonRemove } from '@mui/icons-material';

type Props = {
  userId: string;
  removing: boolean;
  onRemove: () => void;
};

const REMOVE_BODY = 'この人のアカウントと学習の記録が消えます。元に戻せません。作った科目と問題は組織に残ります。';

function RemoveMemberAction({ userId, removing, onRemove }: Props) {
  const [open, setOpen] = useState(false);
  const titleId = useId();

  // 本人確認のダイアログと重ねないよう、先に閉じてから呼ぶ（リンクの取り消しと同じ）
  const handleConfirm = () => {
    setOpen(false);
    onRemove();
  };

  return (
    <>
      <Button
        size="small"
        variant="outlined"
        color="error"
        startIcon={<PersonRemove />}
        onClick={() => setOpen(true)}
        disabled={removing}
        sx={{ minHeight: 44 }}
      >
        外す
      </Button>
      <Dialog open={open} onClose={() => setOpen(false)} aria-labelledby={titleId}>
        <DialogTitle id={titleId}>{`${userId} さんを組織から外しますか？`}</DialogTitle>
        <DialogContent>
          <DialogContentText>{REMOVE_BODY}</DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpen(false)} sx={{ minHeight: 44 }}>やめる</Button>
          <Button color="error" variant="contained" onClick={handleConfirm} sx={{ minHeight: 44 }}>
            外す
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}

export default RemoveMemberAction;
