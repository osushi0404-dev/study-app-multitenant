/**
 * 新しく使い始める登録の画面（ログイン不要・I666）。段 1 で使い方を選び、段 2 で入力してパスキーを登録する
 *
 * 組織・利用者は、パスキーの登録が確かめられたときにだけサーバーが作る（options の時点では何も作らない）
 */
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { browserSupportsWebAuthn } from '@simplewebauthn/browser';
import { Box, Card, CardContent, Container, Typography } from '@mui/material';

import { useAuth } from '../contexts/AuthContext';
import { showSuccessToast } from '../components/ErrorToast';
import SignupKindChooser, { SignupKind } from '../components/signup/SignupKindChooser';
import SignupForm from '../components/signup/SignupForm';
import type { CategoryLoad } from '../components/signup/SignupCategoryField';
import { useSignupCategories } from '../hooks/useSignupCategories';
import { signupService } from '../services/signup.service';
import { createPasskeyCredential } from '../services/passkey.service';
import type { SignupOptionsRequest } from '../types/api';

function Signup() {
  const navigate = useNavigate();
  const { completeSignup } = useAuth();
  const [kind, setKind] = useState<SignupKind | null>(null);
  const passkeySupported = useMemo(() => browserSupportsWebAuthn(), []);
  const categories = useSignupCategories(kind === 'organization');

  const categoryLoad: CategoryLoad = categories.isError
    ? { status: 'error', retry: () => void categories.refetch() }
    : categories.data
      ? { status: 'ready', categories: categories.data }
      : { status: 'loading' };

  const handleSubmit = async (body: SignupOptionsRequest) => {
    const options = await signupService.options(body);
    const credential = await createPasskeyCredential(options);
    await completeSignup({ challengeId: options.challenge_id, credential });
    showSuccessToast('登録しました');
    navigate('/dashboard', { replace: true });
  };

  return (
    <Container maxWidth="sm" sx={{ py: { xs: 3, sm: 6 } }}>
      <Card>
        <CardContent sx={{ p: { xs: 2, sm: 4 } }}>
          <Typography variant="h5" component="h1" gutterBottom>
            使い始める
          </Typography>
          <Box sx={{ mt: 2 }}>
            {kind === null ? (
              <SignupKindChooser onChoose={setKind} />
            ) : (
              <SignupForm
                key={kind}
                kind={kind}
                categoryLoad={kind === 'organization' ? categoryLoad : undefined}
                passkeySupported={passkeySupported}
                onSubmit={handleSubmit}
                onBack={() => setKind(null)}
              />
            )}
          </Box>
        </CardContent>
      </Card>
    </Container>
  );
}

export default Signup;
