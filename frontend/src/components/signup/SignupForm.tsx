/**
 * /signup の段 2: 入力して、パスキーを登録して始める（I666・設計書 4.2 の手順 2・3）
 *
 * 画面の検証の文はサーバーと同じにする。サーバーの 400 の欄ごとの理由はその欄に、欄に当たらない誤りはフォームの上に出す
 */
import { useState } from 'react';
import axios from 'axios';
import { Controller, useForm } from 'react-hook-form';
import { yupResolver } from '@hookform/resolvers/yup';
import * as yup from 'yup';
import {
  Alert,
  Button,
  CircularProgress,
  FormControl,
  FormControlLabel,
  FormHelperText,
  FormLabel,
  Radio,
  RadioGroup,
  Stack,
  TextField,
  Typography,
} from '@mui/material';

import type { SignupOptionsRequest } from '../../types/api';
import { MULTI_DEVICE_GUIDE, PASSKEY_UNSUPPORTED, registrationErrorText } from '../../utils/passkeyErrors';
import { signupKindLabel, SignupKind } from './SignupKindChooser';
import SignupCategoryField, { CategoryLoad } from './SignupCategoryField';

const ORGANIZATION_TYPES = [
  { value: 'school', label: '学校' },
  { value: 'corporate', label: '企業' },
] as const;

const accountFields = {
  userId: yup
    .string()
    .trim()
    .required('ユーザーIDを入力してください')
    .min(3, 'ユーザーIDは3文字以上で入力してください')
    .max(30, 'ユーザーIDは30文字以内で入力してください')
    .matches(/^[a-zA-Z0-9_]+$/, 'ユーザーIDは半角英数字とアンダースコアのみ使用できます'),
  email: yup
    .string()
    .trim()
    .required('メールアドレスを入力してください')
    .email('メールアドレスの形式が正しくありません')
    .max(254, 'メールアドレスは254文字以内で入力してください'),
};
const ORGANIZATION_SCHEMA = yup.object({
  organizationName: yup.string().trim().required('組織名を入力してください').max(100, '組織名は100文字以内で入力してください'),
  organizationType: yup.string().required('組織の種類を選んでください'),
  categoryId: yup.string().required('カテゴリーを選んでください'),
  ...accountFields,
});
const INDIVIDUAL_SCHEMA = yup.object(accountFields);
type FormValues = {
  organizationName?: string;
  organizationType?: string;
  categoryId?: string;
  userId: string;
  email: string;
};

/** サーバーの欄の名前 → 画面の欄の名前 */
const SERVER_FIELDS = new Map<string, keyof FormValues>([
  ['organization_name', 'organizationName'],
  ['organization_type', 'organizationType'],
  ['category_id', 'categoryId'],
  ['user_id', 'userId'],
  ['email', 'email'],
]);

/** 400 の error.details のうち、画面の欄に当たる理由（無ければ空） */
const fieldErrors = (error: unknown): [keyof FormValues, string][] => {
  if (!axios.isAxiosError(error) || error.response?.status !== 400) return [];
  const details = (error.response.data as { error?: { details?: Record<string, unknown> } })?.error?.details ?? {};
  return Object.entries(details).flatMap(([key, messages]) => {
    const field = SERVER_FIELDS.get(key);
    const message = Array.isArray(messages) ? messages[0] : messages;
    return field && typeof message === 'string' ? [[field, message] as [keyof FormValues, string]] : [];
  });
};

const toRequest = (kind: SignupKind, values: FormValues): SignupOptionsRequest =>
  kind === 'organization'
    ? {
        kind,
        organization_name: values.organizationName ?? '',
        organization_type: values.organizationType as SignupOptionsRequest['organization_type'],
        category_id: Number(values.categoryId),
        user_id: values.userId,
        email: values.email,
      }
    : { kind, user_id: values.userId, email: values.email };

type Props = {
  kind: SignupKind;
  /** 組織で使うときだけ渡す */
  categoryLoad?: CategoryLoad;
  passkeySupported: boolean;
  onSubmit: (body: SignupOptionsRequest) => Promise<void>;
  onBack: () => void;
};

function SignupForm({ kind, categoryLoad, passkeySupported, onSubmit, onBack }: Props) {
  const [formError, setFormError] = useState<string | null>(null);
  const { control, register, handleSubmit, setError, formState } = useForm<FormValues>({
    resolver: yupResolver(kind === 'organization' ? ORGANIZATION_SCHEMA : INDIVIDUAL_SCHEMA) as never,
    mode: 'onTouched',
    defaultValues: { organizationName: '', organizationType: '', categoryId: '', userId: '', email: '' },
  });
  const { errors, isSubmitting } = formState;
  const categoriesReady = kind === 'individual' || (categoryLoad?.status === 'ready' && categoryLoad.categories.length > 0);

  const submit = async (values: FormValues) => {
    setFormError(null);
    try {
      await onSubmit(toRequest(kind, values));
    } catch (caught) {
      const byField = fieldErrors(caught);
      byField.forEach(([field, message]) => setError(field, { message }));
      if (byField.length === 0) setFormError(registrationErrorText(caught));
    }
  };

  return (
    <form onSubmit={handleSubmit(submit)} noValidate>
      <Stack spacing={2}>
        <Typography variant="h6" component="h2">
          {signupKindLabel(kind)}
        </Typography>
        {formError && <Alert severity="error" role="alert">{formError}</Alert>}
        {kind === 'organization' && (
          <>
            <TextField
              label="組織名"
              fullWidth
              error={Boolean(errors.organizationName)}
              helperText={errors.organizationName?.message}
              {...register('organizationName')}
            />
            <Controller
              name="organizationType"
              control={control}
              render={({ field }) => (
                <FormControl error={Boolean(errors.organizationType)}>
                  <FormLabel id="signup-organization-type-label">組織の種類</FormLabel>
                  <RadioGroup row aria-labelledby="signup-organization-type-label" {...field}>
                    {ORGANIZATION_TYPES.map(({ value, label }) => (
                      <FormControlLabel key={value} value={value} control={<Radio />} label={label} />
                    ))}
                  </RadioGroup>
                  {errors.organizationType && <FormHelperText>{errors.organizationType.message}</FormHelperText>}
                </FormControl>
              )}
            />
            {categoryLoad && (
              <Controller
                name="categoryId"
                control={control}
                render={({ field }) => (
                  <SignupCategoryField
                    load={categoryLoad}
                    value={field.value ?? ''}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    error={errors.categoryId?.message}
                  />
                )}
              />
            )}
          </>
        )}
        <TextField
          label="ユーザーID"
          fullWidth
          autoComplete="username"
          error={Boolean(errors.userId)}
          helperText={errors.userId?.message ?? '半角英数字と _（アンダースコア）の 3〜30 文字。ログインした後の画面に出ます'}
          {...register('userId')}
        />
        <TextField
          label="メールアドレス"
          type="email"
          fullWidth
          autoComplete="email"
          error={Boolean(errors.email)}
          helperText={errors.email?.message ?? '大事なお知らせに使います'}
          {...register('email')}
        />
        <Typography variant="body2" color="text.secondary">
          {MULTI_DEVICE_GUIDE}
        </Typography>
        {!passkeySupported && <Alert severity="warning">{PASSKEY_UNSUPPORTED}</Alert>}
        <Button
          type="submit"
          variant="contained"
          size="large"
          disabled={!passkeySupported || !categoriesReady || isSubmitting}
          startIcon={isSubmitting ? <CircularProgress size={20} color="inherit" aria-hidden /> : undefined}
          sx={{ minHeight: 48 }}
        >
          {isSubmitting ? '登録しています…' : 'パスキーを登録して始める'}
        </Button>
        <Button onClick={onBack} disabled={isSubmitting} sx={{ minHeight: 44 }}>
          選び直す
        </Button>
      </Stack>
    </form>
  );
}

export default SignupForm;
