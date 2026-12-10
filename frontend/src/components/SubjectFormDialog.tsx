import { useEffect } from 'react';
import { Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, TextField } from '@mui/material';
import { Controller, useForm } from 'react-hook-form';
import { yupResolver } from '@hookform/resolvers/yup';
import * as yup from 'yup';

// フォームは yup のまま（Zod への移行は #552）
const schema = yup.object({
  name: yup.string().required('科目名は必須です').max(100, '100文字以内で入力してください'),
  description: yup.string().max(500, '500文字以内で入力してください').optional(),
});

export type SubjectFormValues = yup.InferType<typeof schema>;
/** 保存で渡す値（説明は空の文字列にそろえる） */
export type SubjectFormSubmitValues = { name: string; description: string };

/** 追加のときの空の値（描き直しで作り直さない定数） */
export const EMPTY_SUBJECT_FORM_VALUES: SubjectFormValues = { name: '', description: '' };

interface SubjectFormDialogProps {
  open: boolean;
  mode: 'create' | 'edit';
  /** 開いた時に入れる値。描き直しのたびに作り直さない値（state・定数）を渡す（変わると入力を入れ直す） */
  initialValues: SubjectFormValues;
  saving: boolean;
  onClose: () => void;
  onSubmit: (values: SubjectFormSubmitValues) => void;
}

/** 科目の追加・編集のダイアログ（I541 で追加の画面から切り出し、編集にも使う） */
function SubjectFormDialog({ open, mode, initialValues, saving, onClose, onSubmit }: SubjectFormDialogProps) {
  const {
    control,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<SubjectFormValues>({
    resolver: yupResolver(schema),
    defaultValues: initialValues,
  });

  // 開くたびに、その時の値で入れ直す
  useEffect(() => {
    if (open) reset(initialValues);
  }, [open, initialValues, reset]);

  const submit = (values: SubjectFormValues) =>
    onSubmit({ name: values.name, description: values.description ?? '' });

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{mode === 'create' ? '科目を追加' : '科目を編集'}</DialogTitle>
      <DialogContent>
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, mt: 1 }}>
          <Controller
            name="name"
            control={control}
            render={({ field }) => (
              <TextField
                {...field}
                label="科目名"
                required
                fullWidth
                error={!!errors.name}
                helperText={errors.name?.message}
                autoFocus
              />
            )}
          />
          <Controller
            name="description"
            control={control}
            render={({ field }) => (
              <TextField
                {...field}
                label="説明（任意）"
                fullWidth
                multiline
                rows={3}
                error={!!errors.description}
                helperText={errors.description?.message}
              />
            )}
          />
        </Box>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>キャンセル</Button>
        <Button variant="contained" onClick={handleSubmit(submit)} disabled={saving}>
          保存
        </Button>
      </DialogActions>
    </Dialog>
  );
}

export default SubjectFormDialog;
