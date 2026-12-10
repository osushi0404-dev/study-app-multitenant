import React, { useState, useEffect } from 'react';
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
import { ArrowBack, Delete, Edit } from '@mui/icons-material';
import { toast } from 'react-hot-toast';
import { Subject } from '../services/types';
import apiClient from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { extractApiErrorMessage } from '../utils/apiError';
import SubjectFormDialog, {
  EMPTY_SUBJECT_FORM_VALUES,
  SubjectFormSubmitValues,
  SubjectFormValues,
} from '../components/SubjectFormDialog';
import SubjectDeleteDialog from '../components/SubjectDeleteDialog';
import { useUpdateSubject } from '../hooks/useSubjectAdmin';

const SubjectDetail: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const isOrgAdmin = user?.role === 'admin';

  const [subject, setSubject] = useState<Subject | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  // 編集で開いた時の値（state に置き、描き直しで作り直さない）
  const [editValues, setEditValues] = useState<SubjectFormValues | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const updateSubject = useUpdateSubject();

  useEffect(() => {
    if (!isOrgAdmin) {
      setLoading(false);
      return;
    }
    const fetchSubject = async () => {
      setLoading(true);
      try {
        const response = await apiClient.get(`/api/subjects/${id}/`);
        setSubject(response.data);
      } catch (e: any) {
        if (e?.response?.status === 404) {
          setNotFound(true);
        } else {
          toast.error('科目情報の取得に失敗しました');
        }
      } finally {
        setLoading(false);
      }
    };
    fetchSubject();
  }, [id, isOrgAdmin]);

  if (!isOrgAdmin) {
    return (
      <Box sx={{ p: 3 }}>
        <Alert severity="error">このページには組織管理者のみアクセスできます。</Alert>
      </Box>
    );
  }

  if (loading) {
    return (
      <Box sx={{ p: 3, display: 'flex', justifyContent: 'center' }}>
        <CircularProgress />
      </Box>
    );
  }

  if (notFound || !subject) {
    return (
      <Box sx={{ p: 3 }}>
        <Alert severity="error" sx={{ mb: 2 }}>
          科目が見つかりません。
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

  const formatDate = (dateStr?: string) => {
    if (!dateStr) return '─';
    return new Date(dateStr).toLocaleDateString('ja-JP', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    });
  };

  const handleSaveEdit = (values: SubjectFormSubmitValues) => {
    updateSubject.mutate(
      { id: subject.id, body: values },
      {
        onSuccess: (updated) => {
          toast.success('科目を更新しました');
          setSubject((prev) => (prev ? { ...prev, ...updated } : prev));
          setEditValues(null);
        },
        onError: (e: any) => {
          toast.error(extractApiErrorMessage(e?.response?.data, '科目の更新に失敗しました'));
        },
      },
    );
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
        saving={updateSubject.isPending}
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
