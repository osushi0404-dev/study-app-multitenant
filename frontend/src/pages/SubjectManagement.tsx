import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box,
  Typography,
  Button,
  CircularProgress,
  Alert,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  IconButton,
  Tooltip,
} from '@mui/material';
import { Add, InfoOutlined, Edit, Delete } from '@mui/icons-material';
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

// 開いているフォーム（追加か、どの科目の編集か）。値は state に置き、描き直しで作り直さない
type FormTarget = { mode: 'create' } | { mode: 'edit'; id: number; values: SubjectFormValues };

const SubjectManagement: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const isOrgAdmin = user?.role === 'admin';

  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [loading, setLoading] = useState(true);
  const [formTarget, setFormTarget] = useState<FormTarget | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Subject | null>(null);
  const updateSubject = useUpdateSubject();

  useEffect(() => {
    if (isOrgAdmin) fetchSubjects();
    else setLoading(false);
  }, [isOrgAdmin]);

  const fetchSubjects = async () => {
    setLoading(true);
    try {
      const response = await apiClient.get('/api/organizations/subjects/');
      const data = Array.isArray(response.data)
        ? response.data
        : response.data.results ?? [];
      setSubjects(data);
    } catch {
      toast.error('科目一覧の取得に失敗しました');
    } finally {
      setLoading(false);
    }
  };

  const handleOpenModal = () => {
    setFormTarget({ mode: 'create' });
  };

  const handleOpenEdit = (subject: Subject) => {
    setFormTarget({
      mode: 'edit',
      id: subject.id,
      values: { name: subject.name, description: subject.description ?? '' },
    });
  };

  const handleCloseModal = () => {
    setFormTarget(null);
  };

  const createSubject = async (values: SubjectFormSubmitValues) => {
    setSaving(true);
    try {
      await apiClient.post('/api/subjects/', values);
      toast.success('科目を追加しました');
      setFormTarget(null);
      await fetchSubjects();
    } catch (e: any) {
      toast.error(extractApiErrorMessage(e?.response?.data, '科目追加に失敗しました'));
    } finally {
      setSaving(false);
    }
  };

  const onSubmit = (values: SubjectFormSubmitValues) => {
    if (!formTarget) return;
    if (formTarget.mode === 'create') {
      createSubject(values);
      return;
    }
    updateSubject.mutate(
      { id: formTarget.id, body: values },
      {
        onSuccess: () => {
          toast.success('科目を更新しました');
          setFormTarget(null);
          fetchSubjects();
        },
        onError: (e: any) => {
          toast.error(extractApiErrorMessage(e?.response?.data, '科目の更新に失敗しました'));
        },
      },
    );
  };

  const handleDeleted = () => {
    setDeleteTarget(null);
    fetchSubjects();
  };

  const formatDate = (dateStr?: string) => {
    if (!dateStr) return '─';
    return new Date(dateStr).toLocaleDateString('ja-JP', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    });
  };

  if (!isOrgAdmin) {
    return (
      <Box sx={{ p: 3 }}>
        <Alert severity="error">このページには組織管理者のみアクセスできます。</Alert>
      </Box>
    );
  }

  return (
    <Box sx={{ p: 3 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h5">
          科目管理 — {user?.organization_name ?? ''}
        </Typography>
        <Button
          variant="contained"
          startIcon={<Add />}
          onClick={handleOpenModal}
        >
          科目を追加
        </Button>
      </Box>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
          <CircularProgress />
        </Box>
      ) : subjects.length === 0 ? (
        <Paper sx={{ p: 4, textAlign: 'center' }}>
          <Typography color="text.secondary" sx={{ mb: 2 }}>
            科目が登録されていません
          </Typography>
          <Button variant="contained" startIcon={<Add />} onClick={handleOpenModal}>
            最初の科目を追加
          </Button>
        </Paper>
      ) : (
        <TableContainer component={Paper}>
          <Table>
            <TableHead>
              <TableRow>
                <TableCell>科目名</TableCell>
                <TableCell>説明</TableCell>
                <TableCell align="center">問題数</TableCell>
                <TableCell>登録日</TableCell>
                <TableCell align="center">操作</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {subjects.map(subject => (
                <TableRow
                  key={subject.id}
                  sx={{ '&:hover': { backgroundColor: 'action.hover' } }}
                >
                  <TableCell>
                    <Typography
                      component="span"
                      sx={{
                        cursor: 'pointer',
                        color: 'primary.main',
                        '&:hover': { textDecoration: 'underline' },
                      }}
                      onClick={() => navigate(`/subject-management/${subject.id}`)}
                    >
                      {subject.name}
                    </Typography>
                  </TableCell>
                  <TableCell
                    sx={{
                      maxWidth: 240,
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                      whiteSpace: 'nowrap',
                    }}
                  >
                    <Tooltip title={subject.description || ''} placement="top" disableHoverListener={!subject.description}>
                      <span>{subject.description || '─'}</span>
                    </Tooltip>
                  </TableCell>
                  <TableCell align="center">{subject.problem_count ?? '─'}</TableCell>
                  <TableCell>{formatDate(subject.created_at)}</TableCell>
                  <TableCell align="center">
                    <Box sx={{ display: 'flex', justifyContent: 'center', gap: 0.5 }}>
                      <Tooltip title="詳細">
                        <IconButton
                          size="small"
                          color="info"
                          aria-label="詳細"
                          onClick={() => navigate(`/subject-management/${subject.id}`)}
                        >
                          <InfoOutlined fontSize="small" />
                        </IconButton>
                      </Tooltip>
                      <Tooltip title="編集">
                        <IconButton
                          size="small"
                          color="primary"
                          aria-label="編集"
                          onClick={() => handleOpenEdit(subject)}
                        >
                          <Edit fontSize="small" />
                        </IconButton>
                      </Tooltip>
                      <Tooltip title="削除">
                        <IconButton
                          size="small"
                          color="error"
                          aria-label="削除"
                          onClick={() => setDeleteTarget(subject)}
                        >
                          <Delete fontSize="small" />
                        </IconButton>
                      </Tooltip>
                    </Box>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}

      {/* 追加・編集のダイアログ */}
      <SubjectFormDialog
        open={formTarget !== null}
        mode={formTarget?.mode ?? 'create'}
        initialValues={formTarget?.mode === 'edit' ? formTarget.values : EMPTY_SUBJECT_FORM_VALUES}
        saving={saving || updateSubject.isPending}
        onClose={handleCloseModal}
        onSubmit={onSubmit}
      />

      {/* 削除の確認のダイアログ */}
      {deleteTarget && (
        <SubjectDeleteDialog
          open
          subject={deleteTarget}
          onClose={() => setDeleteTarget(null)}
          onDeleted={handleDeleted}
        />
      )}
    </Box>
  );
};

export default SubjectManagement;
