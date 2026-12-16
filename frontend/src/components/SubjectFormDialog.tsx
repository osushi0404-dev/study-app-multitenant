import { useEffect } from 'react';
import { Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, TextField } from '@mui/material';
import { Controller, useForm } from 'react-hook-form';
import { yupResolver } from '@hookform/resolvers/yup';
import * as yup from 'yup';
import { isAxiosError } from 'axios';
import toast from 'react-hot-toast';
import { extractApiErrorMessage, fieldErrorsFrom, nonFieldErrorMessagesFrom } from '../utils/apiError';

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

// サーバーの欄の名前 → フォームの欄（欄の誤りは欄の下に出す・/signup・組織の情報と同じ形）
const SERVER_FIELDS = new Map<string, keyof SubjectFormValues>([
  ['name', 'name'],
  ['description', 'description'],
]);

const CREATE_FAILED = '科目の追加に失敗しました';
const UPDATE_FAILED = '科目の更新に失敗しました';

interface SubjectFormDialogProps {
  open: boolean;
  mode: 'create' | 'edit';
  /** 開いた時に入れる値。描き直しのたびに作り直さない値（state・定数）を渡す（変わると入力を入れ直す） */
  initialValues: SubjectFormValues;
  onClose: () => void;
  /** 保存。失敗したら投げる（欄の誤りは欄の下に、それ以外はトーストに出す） */
  onSubmit: (values: SubjectFormSubmitValues) => Promise<void>;
}

/** 科目の追加・編集のダイアログ（I541 で追加の画面から切り出し、編集にも使う） */
function SubjectFormDialog({ open, mode, initialValues, onClose, onSubmit }: SubjectFormDialogProps) {
  const {
    control,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<SubjectFormValues>({
    resolver: yupResolver(schema),
    defaultValues: initialValues,
  });

  // 開くたびに、その時の値で入れ直す
  useEffect(() => {
    if (open) reset(initialValues);
  }, [open, initialValues, reset]);

  // 保存の通信中は閉じない（閉じると、後から届いた結果が次に開いたフォームに出てしまう）
  const close = () => {
    if (isSubmitting) return;
    onClose();
  };

  const submit = async (values: SubjectFormValues) => {
    try {
      await onSubmit({ name: values.name, description: values.description ?? '' });
    } catch (caught: unknown) {
      const byField = fieldErrorsFrom(caught, SERVER_FIELDS);
      if (byField.length > 0) {
        byField.forEach(([field, message], i) => setError(field, { message }, { shouldFocus: i === 0 }));
        // 欄に当たらない誤り（non_field_errors など）も残さず出す（I753・F9）
        const others = nonFieldErrorMessagesFrom(caught, SERVER_FIELDS);
        if (others.length > 0) toast.error(others.join(' '));
        return;
      }
      const data = isAxiosError(caught) ? caught.response?.data : undefined;
      toast.error(extractApiErrorMessage(data, mode === 'create' ? CREATE_FAILED : UPDATE_FAILED));
    }
  };

  return (
    <Dialog open={open} onClose={close} maxWidth="sm" fullWidth>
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
        <Button onClick={close} disabled={isSubmitting}>
          キャンセル
        </Button>
        <Button variant="contained" onClick={handleSubmit(submit)} disabled={isSubmitting}>
          保存
        </Button>
      </DialogActions>
    </Dialog>
  );
}

export default SubjectFormDialog;
