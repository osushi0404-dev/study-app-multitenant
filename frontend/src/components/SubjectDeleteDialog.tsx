import { useState } from 'react';
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  TextField,
  Typography,
} from '@mui/material';
import { toast } from 'react-hot-toast';
import { useDeleteSubject, useSubjectDeletionSummary } from '../hooks/useSubjectAdmin';
import { extractApiErrorMessage } from '../utils/apiError';

interface SubjectDeleteDialogProps {
  open: boolean;
  subject: { id: number; name: string };
  onClose: () => void;
  onDeleted: () => void;
}

/**
 * 科目の削除の確認（I541）
 * 消える件数と「元に戻せません」を見せ、問題か解答がある科目は科目名を打ち終えるまで削除を押せない
 */
function SubjectDeleteDialog({ open, subject, onClose, onDeleted }: SubjectDeleteDialogProps) {
  const [confirmName, setConfirmName] = useState('');
  const summary = useSubjectDeletionSummary(subject.id, open);
  const deletion = useDeleteSubject();

  const close = () => {
    // 削除の通信中は閉じない（閉じると親が部品を外し、終わった後の onDeleted が呼ばれない）
    if (deletion.isPending) return;
    setConfirmName('');
    onClose();
  };

  const data = summary.data;
  const needsName = !!data && (data.problem_count > 0 || data.answer_count > 0);
  const canDelete = !!data && !deletion.isPending && (!needsName || confirmName === subject.name);

  const handleDelete = () => {
    deletion.mutate(subject.id, {
      onSuccess: () => {
        toast.success('科目を削除しました');
        setConfirmName('');
        onDeleted();
      },
      onError: (e: unknown) => {
        const body = (e as { response?: { data?: unknown } })?.response?.data;
        toast.error(extractApiErrorMessage(body, '科目の削除に失敗しました'));
      },
    });
  };

  return (
    <Dialog open={open} onClose={close} maxWidth="sm" fullWidth>
      <DialogTitle>{`科目「${subject.name}」を削除`}</DialogTitle>
      <DialogContent>
        {summary.isError ? (
          <Alert severity="error">
            削除で消えるものを確かめられませんでした。時間をおいてやり直してください
          </Alert>
        ) : !data ? (
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, py: 2 }}>
            <CircularProgress size={24} />
            <Typography>消えるものを確かめています</Typography>
          </Box>
        ) : (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            <Alert severity="warning">この科目と、次のものがすべて削除されます。元に戻せません。</Alert>
            <Box component="ul" sx={{ m: 0, pl: 3 }}>
              <li>{`問題: ${data.problem_count} 問（削除済みの問題を含む）`}</li>
              <li>{`解答の記録: ${data.answer_count} 件`}</li>
              <li>{`この科目を学んでいる人: ${data.learner_count} 人`}</li>
            </Box>
            {needsName ? (
              <TextField
                label="確認のため、科目名を入力してください"
                helperText={`「${subject.name}」と入力すると削除できます`}
                value={confirmName}
                onChange={(e) => setConfirmName(e.target.value)}
                fullWidth
                autoComplete="off"
              />
            ) : (
              <Typography>削除してよろしいですか？</Typography>
            )}
          </Box>
        )}
      </DialogContent>
      <DialogActions>
        {summary.isError ? (
          <Button onClick={close}>閉じる</Button>
        ) : (
          <>
            <Button onClick={close} disabled={deletion.isPending}>
              キャンセル
            </Button>
            <Button variant="contained" color="error" onClick={handleDelete} disabled={!canDelete}>
              削除する
            </Button>
          </>
        )}
      </DialogActions>
    </Dialog>
  );
}

export default SubjectDeleteDialog;
