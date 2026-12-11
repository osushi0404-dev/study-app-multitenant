import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Box,
  Typography,
  Paper,
  Button,
  CircularProgress,
  Alert,
  Divider,
} from '@mui/material';
import { ArrowBack, Delete, Edit, Replay } from '@mui/icons-material';
import { toast } from 'react-hot-toast';
import { useAuth } from '../contexts/AuthContext';
import SubjectFormDialog, {
  EMPTY_SUBJECT_FORM_VALUES,
  SubjectFormSubmitValues,
  SubjectFormValues,
} from '../components/SubjectFormDialog';
import SubjectDeleteDialog from '../components/SubjectDeleteDialog';
import { useSubject, useUpdateSubject } from '../hooks/useSubjectAdmin';

const SubjectDetail: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const isOrgAdmin = user?.role === 'admin';

  const subjectState = useSubject(user?.id ?? '', Number(id), isOrgAdmin);
  // 編集で開いた時の値（state に置き、描き直しで作り直さない）
  const [editValues, setEditValues] = useState<SubjectFormValues | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const updateSubject = useUpdateSubject();

  if (!isOrgAdmin) {
    return (
      <Box sx={{ p: 3 }}>
        <Alert severity="error">このページには組織管理者のみアクセスできます。</Alert>
      </Box>
    );
  }

  if (subjectState.status === 'loading') {
    return (
      <Box sx={{ p: 3, display: 'flex', justifyContent: 'center' }}>
        <CircularProgress />
      </Box>
    );
  }

  if (subjectState.status !== 'success') {
    return (
      <Box sx={{ p: 3 }}>
        <Alert
          severity="error"
          sx={{ mb: 2 }}
          action={
            // 見つからないときは取り直しても変わらないので出さない
            subjectState.notFound ? undefined : (
              <Button color="inherit" size="small" startIcon={<Replay />} onClick={subjectState.retry}>
                再読み込み
              </Button>
            )
          }
        >
          {subjectState.notFound ? '科目が見つかりません。' : '科目情報の取得に失敗しました'}
        </Alert>
        <Button
          startIcon={<ArrowBack />}
          onClick={() => navigate('/subject-management')}
        >
          科目一覧に戻る
        </Button>
      </Box>
    );
  }

  const subject = subjectState.data;

  const formatDate = (dateStr?: string) => {
    if (!dateStr) return '─';
    return new Date(dateStr).toLocaleDateString('ja-JP', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    });
  };

  // 失敗はダイアログが受けて、欄の誤りは欄の下に・それ以外はトーストに出す
  const handleSaveEdit = async (values: SubjectFormSubmitValues) => {
    // 詳細の表示は更新の応答で取り置きを書き換えて変わる（useUpdateSubject・I753）
    await updateSubject.mutateAsync({ id: subject.id, body: values });
    toast.success('科目を更新しました');
    setEditValues(null);
  };

  return (
    <Box sx={{ p: 3 }}>
      <Button
        startIcon={<ArrowBack />}
        onClick={() => navigate('/subject-management')}
        sx={{ mb: 2 }}
      >
        科目一覧に戻る
      </Button>

      <Paper sx={{ p: 3, maxWidth: 600 }}>
        <Typography variant="h5" gutterBottom>
          {subject.name}
        </Typography>

        <Divider sx={{ my: 2 }} />

        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          <Box>
            <Typography variant="caption" color="text.secondary">
              説明
            </Typography>
            <Typography variant="body1">
              {subject.description || '─'}
            </Typography>
          </Box>

          <Box>
            <Typography variant="caption" color="text.secondary">
              問題数
            </Typography>
            <Typography variant="body1">
              {subject.problem_count ?? '─'} 件
            </Typography>
          </Box>

          <Box>
            <Typography variant="caption" color="text.secondary">
              登録日
            </Typography>
            <Typography variant="body1">
              {formatDate(subject.created_at)}
            </Typography>
          </Box>

          <Box>
            <Typography variant="caption" color="text.secondary">
              更新日
            </Typography>
            <Typography variant="body1">
              {formatDate(subject.updated_at)}
            </Typography>
          </Box>
        </Box>

        <Box sx={{ display: 'flex', justifyContent: 'flex-end', gap: 1, mt: 3 }}>
          <Button
            variant="outlined"
            startIcon={<Edit />}
            onClick={() => setEditValues({ name: subject.name, description: subject.description ?? '' })}
          >
            編集
          </Button>
          <Button
            variant="outlined"
            color="error"
            startIcon={<Delete />}
            onClick={() => setDeleteOpen(true)}
          >
            削除
          </Button>
        </Box>
      </Paper>

      <SubjectFormDialog
        open={editValues !== null}
        mode="edit"
        initialValues={editValues ?? EMPTY_SUBJECT_FORM_VALUES}
        onClose={() => setEditValues(null)}
        onSubmit={handleSaveEdit}
      />

      {deleteOpen && (
        <SubjectDeleteDialog
          open
          subject={{ id: subject.id, name: subject.name }}
          onClose={() => setDeleteOpen(false)}
          onDeleted={() => navigate('/subject-management')}
        />
      )}
    </Box>
  );
};

export default SubjectDetail;
