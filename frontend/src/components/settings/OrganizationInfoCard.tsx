/**
 * 設定画面の「組織の情報」の欄（I678）。組織名・種類・カテゴリーを直す
 *
 * - 出すのは組織の情報を直せる管理者だけ（Settings が can_manage_members で出し分ける。API も同じ判定で断る）
 * - 検証の文は /signup と同じ。サーバーの 400 の欄ごとの理由はその欄に、ほかの失敗はカードの上に出す
 * - 今の値が選べる値に無いとき（種類・カテゴリーが null）は空にして選び直させる
 * - 保存の後は、組織名を使う画面（科目管理の見出しなど）のため、ログイン中の人の情報を読み直す
 */
import { useState } from 'react';
import axios from 'axios';
import toast from 'react-hot-toast';
import { Controller, useForm } from 'react-hook-form';
import { yupResolver } from '@hookform/resolvers/yup';
import * as yup from 'yup';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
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
import { Replay, Save } from '@mui/icons-material';

import { useAuth } from '../../contexts/AuthContext';
import { useOrganizationSettings } from '../../hooks/useOrganizationSettings';
import { toCategoryLoad, useSignupCategories } from '../../hooks/useSignupCategories';
import { ORGANIZATION_TYPES, organizationFieldRules } from '../../constants/organization';
import { OrganizationSettings, OrganizationSettingsUpdateRequest, OrganizationType } from '../../types/api';
import { extractApiErrorMessage, fieldErrorsFrom } from '../../utils/apiError';
import SignupCategoryField, { CategoryLoad } from '../signup/SignupCategoryField';

const HEADING_ID = 'organization-info-heading';
const TYPE_LABEL_ID = 'organization-info-type-label';
const SAVE_FAILED = '組織の情報を保存できませんでした。時間をおいてもう一度お試しください';

const SCHEMA = yup.object(organizationFieldRules);
type FormValues = { name: string; type: string; categoryId: string };

/** サーバーの欄の名前 → 画面の欄の名前 */
const SERVER_FIELDS = new Map<string, keyof FormValues>([
  ['name', 'name'],
  ['type', 'type'],
  ['category_id', 'categoryId'],
]);

const toFormValues = (settings: OrganizationSettings): FormValues => ({
  name: settings.name,
  type: settings.type ?? '',
  categoryId: settings.category_id === null ? '' : String(settings.category_id),
});

const toRequest = (values: FormValues): OrganizationSettingsUpdateRequest => ({
  name: values.name.trim(),
  type: values.type as OrganizationType,
  category_id: Number(values.categoryId),
});

type FormProps = {
  initial: OrganizationSettings;
  categoryLoad: CategoryLoad;
  onSave: (body: OrganizationSettingsUpdateRequest) => Promise<void>;
};

function OrganizationInfoForm({ initial, categoryLoad, onSave }: FormProps) {
  const [formError, setFormError] = useState<string | null>(null);
  const { control, register, handleSubmit, setError, formState } = useForm<FormValues>({
    resolver: yupResolver(SCHEMA),
    mode: 'onTouched',
    defaultValues: toFormValues(initial),
  });
  const { errors, isSubmitting } = formState;

  const submit = async (values: FormValues) => {
    setFormError(null);
    try {
      await onSave(toRequest(values));
    } catch (caught) {
      const byField = fieldErrorsFrom(caught, SERVER_FIELDS);
      byField.forEach(([field, message]) => setError(field, { message }));
      if (byField.length === 0) {
        setFormError(axios.isAxiosError(caught) ? extractApiErrorMessage(caught.response?.data, SAVE_FAILED) : SAVE_FAILED);
      }
    }
  };

  return (
    <form onSubmit={handleSubmit(submit)} noValidate>
      <Stack spacing={2}>
        {formError && <Alert severity="error" role="alert">{formError}</Alert>}
        <TextField
          label="組織名"
          fullWidth
          error={Boolean(errors.name)}
          helperText={errors.name?.message}
          {...register('name')}
        />
        <Controller
          name="type"
          control={control}
          render={({ field }) => (
            <FormControl error={Boolean(errors.type)}>
              <FormLabel id={TYPE_LABEL_ID}>組織の種類</FormLabel>
              <RadioGroup row aria-labelledby={TYPE_LABEL_ID} {...field}>
                {ORGANIZATION_TYPES.map(({ value, label }) => (
                  <FormControlLabel key={value} value={value} control={<Radio />} label={label} />
                ))}
              </RadioGroup>
              {errors.type && <FormHelperText>{errors.type.message}</FormHelperText>}
            </FormControl>
          )}
        />
        <Controller
          name="categoryId"
          control={control}
          render={({ field }) => (
            <SignupCategoryField
              load={categoryLoad}
              value={field.value}
              onChange={field.onChange}
              onBlur={field.onBlur}
              error={errors.categoryId?.message}
            />
          )}
        />
        <Box>
          <Button
            type="submit"
            variant="contained"
            startIcon={isSubmitting ? <CircularProgress size={16} color="inherit" /> : <Save />}
            disabled={isSubmitting}
          >
            保存
          </Button>
        </Box>
      </Stack>
    </form>
  );
}

function OrganizationInfoCard() {
  const { user, refreshUser } = useAuth();
  const { settings, save } = useOrganizationSettings(user?.id ?? '');
  const categoryLoad = toCategoryLoad(useSignupCategories(true));

  const handleSave = async (body: OrganizationSettingsUpdateRequest) => {
    await save.mutateAsync(body);
    toast.success('組織の情報を保存しました');
    // 保存はできている。読み直しの失敗を保存の失敗として出さない
    refreshUser().catch(() => toast.error('組織名の表示を新しくできませんでした。画面を読み直してください'));
  };

  return (
    <Card component="section" aria-labelledby={HEADING_ID}>
      <CardContent>
        <Typography variant="h6" component="h2" gutterBottom id={HEADING_ID}>
          組織の情報
        </Typography>
        {settings.status === 'loading' && (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 2 }}>
            <CircularProgress size={24} aria-label="組織の情報を読み込んでいます" />
          </Box>
        )}
        {settings.status === 'error' && (
          <Alert
            severity="error"
            action={
              <Button color="inherit" size="small" startIcon={<Replay />} onClick={settings.retry}>
                再読み込み
              </Button>
            }
          >
            組織の情報を読み込めませんでした
          </Alert>
        )}
        {settings.status === 'success' && (
          <OrganizationInfoForm initial={settings.data} categoryLoad={categoryLoad} onSave={handleSave} />
        )}
      </CardContent>
    </Card>
  );
}

export default OrganizationInfoCard;
