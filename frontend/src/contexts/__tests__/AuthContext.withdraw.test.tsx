/**
 * AuthContext の withdraw（I759・TC-21）
 * 退会の API を呼び、成功したら手元の保存だけを消してログアウトの状態にする（ログアウトの API は呼ばない）
 */
import type { Mocked } from 'vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AuthProvider, useAuth } from '../AuthContext';
import authService from '../../services/auth.service';

vi.mock('react-hot-toast', () => ({ toast: Object.assign(vi.fn(), { error: vi.fn(), dismiss: vi.fn() }) }));
vi.mock('../../components/ErrorToast', () => ({ showErrorToast: vi.fn(), showSuccessToast: vi.fn() }));
vi.mock('../../services/api', () => ({
  default: { setAuthToken: vi.fn(), removeAuthToken: vi.fn(), isRedirectingToLogin: false },
  describeError: () => 'error',
}));
vi.mock('../../services/auth.service', () => ({
  default: {
    getStoredUser: vi.fn(),
    getAccessToken: vi.fn(),
    getCurrentUser: vi.fn(),
    withdraw: vi.fn(),
    clearLocalSession: vi.fn(),
    logout: vi.fn(),
  },
}));
vi.mock('../../services/passkey.service', () => ({
  default: { loginOptions: vi.fn(), login: vi.fn() },
  getPasskeyAssertion: vi.fn(),
}));

const service = authService as Mocked<typeof authService>;
const USER = { id: 'u-1', user_id: 'alice', role: 'user', withdrawal_block: null };

function Probe() {
  const { user, withdraw } = useAuth();
  return (
    <>
      <p>{user ? `ログイン中: ${user.user_id}` : '未ログイン'}</p>
      <button type="button" onClick={() => withdraw('reauth-1').catch(() => undefined)}>退会</button>
    </>
  );
}

describe('AuthContext.withdraw', () => {
  beforeEach(() => {
    service.getStoredUser.mockReturnValue(USER as never);
    service.getAccessToken.mockReturnValue('a');
    service.getCurrentUser.mockResolvedValue(USER as never);
  });

  it('TC-21: 成功すると手元の保存だけを消して未ログインになる', async () => {
    const user = userEvent.setup();
    service.withdraw.mockResolvedValue(undefined);
    render(<AuthProvider><Probe /></AuthProvider>);
    expect(await screen.findByText('ログイン中: alice')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: '退会' }));

    expect(await screen.findByText('未ログイン')).toBeInTheDocument();
    expect(service.withdraw).toHaveBeenCalledTimes(1);
    expect(service.withdraw).toHaveBeenCalledWith('reauth-1');
    expect(service.clearLocalSession).toHaveBeenCalledTimes(1);
    expect(service.logout).not.toHaveBeenCalled();
  });

  it('TC-21b: 退会の API が失敗したら、保存もログインの状態もそのまま', async () => {
    const user = userEvent.setup();
    service.withdraw.mockRejectedValue(new Error('400'));
    render(<AuthProvider><Probe /></AuthProvider>);
    expect(await screen.findByText('ログイン中: alice')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: '退会' }));

    await vi.waitFor(() => expect(service.withdraw).toHaveBeenCalledTimes(1));
    expect(screen.getByText('ログイン中: alice')).toBeInTheDocument();
    expect(service.clearLocalSession).not.toHaveBeenCalled();
  });
});
