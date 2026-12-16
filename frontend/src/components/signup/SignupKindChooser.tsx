/**
 * /signup の段 1: 「組織で使う」「ひとりで使う」を選ぶ（I666・設計書 4.2 の手順 1）
 */
import { Link as RouterLink } from 'react-router-dom';
import { Button, Link, Stack, Typography } from '@mui/material';
import { Groups, Person } from '@mui/icons-material';

import { LOGIN_PATH } from '../../constants/routes';

export type SignupKind = 'organization' | 'individual';

/** 使い方の名前（段 1 のボタンと段 2 の見出しで同じ文を使う） */
export const signupKindLabel = (kind: SignupKind): string => (kind === 'organization' ? '組織で使う' : 'ひとりで使う');

const CHOICES: { kind: SignupKind; description: string; icon: JSX.Element }[] = [
  { kind: 'organization', description: '自分たちの問題を作って、メンバーと使います', icon: <Groups /> },
  { kind: 'individual', description: '用意された問題で学びます', icon: <Person /> },
];

type Props = { onChoose: (kind: SignupKind) => void };

function SignupKindChooser({ onChoose }: Props) {
  return (
    <Stack spacing={2}>
      <Typography variant="h6" component="h2">
        どのように使いますか
      </Typography>
      {CHOICES.map(({ kind, description, icon }) => (
        <Button
          key={kind}
          variant="outlined"
          startIcon={icon}
          onClick={() => onChoose(kind)}
          sx={{ minHeight: 64, justifyContent: 'flex-start', textAlign: 'left', textTransform: 'none' }}
        >
          <Stack component="span">
            <Typography component="span" variant="subtitle1" fontWeight="bold">
              {signupKindLabel(kind)}
            </Typography>
            <Typography component="span" variant="body2" color="text.secondary">
              {description}
            </Typography>
          </Stack>
        </Button>
      ))}
      <Typography variant="body2" sx={{ textAlign: 'center' }}>
        アカウントをお持ちの方は{' '}
        <Link component={RouterLink} to={LOGIN_PATH}>
          ログイン
        </Link>
      </Typography>
    </Stack>
  );
}

export default SignupKindChooser;
