/**
 * AuthContext の loginWithPasskey（I619・TC-20 の知らせの文と保存）
 * 成功はパスワードのログインと同じ保存（establishSession）を通り、失敗は決まった文を出す
 */
import type { Mock, Mocked } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { toast } from 'react-hot-toast';
import { AuthProvider, useAuth } from '../AuthContext';
import passkeyService, { getPasskeyAssertion } from '../../services/passkey.service';
import apiClient from '../../services/api';
import { showSuccessToast } from '../../components/ErrorToast';

vi.mock('react-hot-toast', () => ({ toast: Object.assign(vi.fn(), { error: vi.fn(), dismiss: vi.fn() }) }));
vi.mock('../../components/ErrorToast', () => ({ showErrorToast: vi.fn(), showSuccessToast: vi.fn() }));
vi.mock('../../services/api', () => ({
  default: { setAuthToken: vi.fn(), removeAuthToken: vi.fn() },
}));
vi.mock('../../services/auth.service', () => ({
  default: { getStoredUser: () => null, getAccessToken: () => null },
}));
vi.mock('../../services/passkey.service', () => ({
  default: { loginOptions: vi.fn(), login: vi.fn() },
  getPasskeyAssertion: vi.fn(),
}));

const service = passkeyService as Mocked<typeof passkeyService>;
const mockAssertion = getPasskeyAssertion as Mock;
const USER = { id: 'u-1', user_id: 'alice', email: null, role: 'user' };

function Probe() {
  const { user, loginWithPasskey } = useAuth();
  return (
    <>
      <p>{user ? `ログイン中: ${user.user_id}` : '未ログイン'}</p>
      <button type="button" onClick={() => loginWithPasskey().catch(() => undefined)}>試す</button>
    </>
  );
}

const mount = () => render(<AuthProvider><Probe /></AuthProvider>);

describe('AuthContext.loginWithPasskey', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    service.loginOptions.mockResolvedValue({ challenge_id: 'c-1', options: { challenge: 'abc' } });
    mockAssertion.mockResolvedValue({ id: 'cred' });
  });

  it('TC-20b: 成功するとパスワードのログインと同じく保存し「ログインしました」', async () => {
    const user = userEvent.setup();
    service.login.mockResolvedValue({ access: 'a', refresh: 'r', user: USER as never });
    mount();
    await user.click(await screen.findByRole('button', { name: '試す' }));

    expect(await screen.findByText('ログイン中: alice')).toBeInTheDocument();
    expect(service.login).toHaveBeenCalledWith('c-1', { id: 'cred' });
    expect(localStorage.getItem('accessToken')).toBe('a');
    expect(localStorage.getItem('refreshToken')).toBe('r');
    expect(apiClient.setAuthToken).toHaveBeenCalledWith('a');
    expect(showSuccessToast).toHaveBeenCalledWith('ログインしました');
  });

  it('TC-20c・d: 取り消し・API の失敗はどちらも決まった文を出し、ログインしない', async () => {
    const user = userEvent.setup();
    mockAssertion.mockRejectedValueOnce(Object.assign(new Error('cancel'), { name: 'NotAllowedError' }));
    service.login.mockRejectedValueOnce(new Error('400'));
    mount();
    const button = await screen.findByRole('button', { name: '試す' });

    await user.click(button);
    await waitFor(() => expect(toast.error).toHaveBeenCalledTimes(1));
    await user.click(button);
    await waitFor(() => expect(toast.error).toHaveBeenCalledTimes(2));

    expect(toast.error).toHaveBeenCalledWith(
      'パスキーでログインできませんでした。もう一度試すか、パスワードでログインしてください');
    expect(screen.getByText('未ログイン')).toBeInTheDocument();
    expect(localStorage.getItem('accessToken')).toBeNull();
  });
});
