/**
 * /signup の「カテゴリー」の欄（I666）。読み込み中・失敗・0 件・ありを出し分ける（規約 §7）
 */
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  FormControl,
  FormHelperText,
  InputLabel,
  MenuItem,
  Select,
} from '@mui/material';

import type { SignupCategory } from '../../types/api';

export type CategoryLoad =
  | { status: 'loading' }
  | { status: 'error'; retry: () => void }
  | { status: 'ready'; categories: SignupCategory[] };

type Props = {
  load: CategoryLoad;
  value: string;
  onChange: (value: string) => void;
  onBlur: () => void;
  error?: string;
};

const LABEL_ID = 'signup-category-label';

function SignupCategoryField({ load, value, onChange, onBlur, error }: Props) {
  if (load.status === 'loading') {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', py: 1 }}>
        <CircularProgress size={24} aria-label="カテゴリーを読み込んでいます" />
      </Box>
    );
  }
  if (load.status === 'error') {
    return (
      <Alert
        severity="error"
        role="status"
        action={<Button color="inherit" size="small" onClick={load.retry}>再読み込み</Button>}
      >
        カテゴリーを読み込めませんでした
      </Alert>
    );
  }
  if (load.categories.length === 0) {
    return <Alert severity="warning" role="status">選べるカテゴリーがありません</Alert>;
  }
  return (
    <FormControl fullWidth error={Boolean(error)}>
      <InputLabel id={LABEL_ID}>カテゴリー</InputLabel>
      <Select
        labelId={LABEL_ID}
        label="カテゴリー"
        value={value}
        onChange={(event) => onChange(String(event.target.value))}
        onBlur={onBlur}
      >
        {load.categories.map((category) => (
          <MenuItem key={category.id} value={String(category.id)}>
            {category.name}
          </MenuItem>
        ))}
      </Select>
      {error && <FormHelperText>{error}</FormHelperText>}
    </FormControl>
  );
}

export default SignupCategoryField;
