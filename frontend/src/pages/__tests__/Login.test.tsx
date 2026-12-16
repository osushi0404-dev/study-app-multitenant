/**
 * ログイン画面の「パスキーでログイン」（I619・TC-20）
 * 失敗の知らせの文は AuthContext のテスト（contexts/__tests__/AuthContext.passkey.test.tsx）で確かめる
 */
import type { Mock } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { toast } from 'react-hot-toast';
import { browserSupportsWebAuthn } from '@simplewebauthn/browser';
import Login from '../Login';

const mockLoginWithPasskey = vi.fn();
const mockLogin = vi.fn();

vi.mock('react-hot-toast', () => ({ toast: { error: vi.fn(), success: vi.fn() } }));

vi.mock('@simplewebauthn/browser', () => ({ browserSupportsWebAuthn: vi.fn() }));

vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ login: mockLogin, loginWithPasskey: mockLoginWithPasskey }),
}));

const mockSupported = browserSupportsWebAuthn as Mock;

const mount = () =>
  render(
    <MemoryRouter initialEntries={['/login']}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/dashboard" element={<p>ダッシュボードの画面</p>} />
      </Routes>
    </MemoryRouter>
  );

describe('Login のパスキー', () => {
  beforeEach(() => {
    mockSupported.mockReturnValue(true);
  });

  it('TC-20a: 「パスキーでログイン」が ID・パスワードの欄より前にあり、間に「または」', () => {
    mount();
    const button = screen.getByRole('button', { name: 'パスキーでログイン' });
    const idField = screen.getByLabelText('ユーザーIDまたはメールアドレス');
    const divider = screen.getByText('または');
    expect(button.compareDocumentPosition(divider) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(divider.compareDocumentPosition(idField) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('TC-20b: 成功すると /dashboard へ移る', async () => {
    const user = userEvent.setup();
    mockLoginWithPasskey.mockResolvedValue(undefined);
    mount();
    await user.click(screen.getByRole('button', { name: 'パスキーでログイン' }));
    expect(await screen.findByText('ダッシュボードの画面')).toBeInTheDocument();
  });

  it('TC-20c・d・f: 押している間は押せず、失敗しても画面は移らず入力欄の値は消えない', async () => {
    const user = userEvent.setup();
    let fail: (error: Error) => void = () => undefined;
    mockLoginWithPasskey.mockReturnValue(new Promise((_, reject) => { fail = reject; }));
    mount();
    await user.type(screen.getByLabelText('ユーザーIDまたはメールアドレス'), 'alice');
    await user.click(screen.getByRole('button', { name: 'パスキーでログイン' }));
    await waitFor(() => expect(screen.getByTestId('passkey-login-button')).toBeDisabled());

    fail(new Error('NotAllowedError'));
    await waitFor(() => expect(screen.getByTestId('passkey-login-button')).toBeEnabled());
    expect(screen.queryByText('ダッシュボードの画面')).not.toBeInTheDocument();
    expect(screen.getByLabelText('ユーザーIDまたはメールアドレス')).toHaveValue('alice');
  });

  it('TC-20e: 非対応のブラウザではボタンを押せず、理由を出す', () => {
    mockSupported.mockReturnValue(false);
    mount();
    expect(screen.getByRole('button', { name: 'パスキーでログイン' })).toBeDisabled();
    expect(screen.getByText('このブラウザはパスキーに未対応です')).toBeInTheDocument();
  });
});

/** 移った先のパスとクエリを文字で出す（I502） */
function CurrentPath() {
  const location = useLocation();
  return <p>{`いまの画面: ${location.pathname}${location.search}`}</p>;
}

const mountAt = (entry: string | { pathname: string; search?: string; state?: unknown }) =>
  render(
    <MemoryRouter initialEntries={[entry]}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/dashboard" element={<p>ダッシュボードの画面</p>} />
        <Route path="/quiz" element={<CurrentPath />} />
      </Routes>
    </MemoryRouter>
  );

const submitLogin = async () => {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText('ユーザーIDまたはメールアドレス'), 'alice');
  await user.type(screen.getByTestId('password-input'), 'secret-password');
  await user.click(screen.getByTestId('login-button'));
};

describe('Login の期限切れの知らせと戻り先（I502）', () => {
  beforeEach(() => {
    mockSupported.mockReturnValue(true);
    mockLogin.mockResolvedValue(undefined);
  });

  it('I502 TC-10: reason=session_expired で期限切れを知らせ、ログインの後に next の画面へ戻る', async () => {
    mountAt('/login?reason=session_expired&next=%2Fquiz%3Fsubject%3D1');
    expect(toast.error).toHaveBeenCalledWith('セッションが期限切れです。再度ログインしてください。', {
      id: 'session-expired',
      duration: 5000,
    });
    await submitLogin();
    expect(await screen.findByText('いまの画面: /quiz?subject=1')).toBeInTheDocument();
  });

  it.each([
    ['%2F%2Fevil.example'],
    ['https%3A%2F%2Fevil.example'],
    ['javascript%3Aalert(1)'],
  ])('I502 TC-11: よそのサイトの戻り先 %s ではダッシュボードへ移る', async (next) => {
    mountAt(`/login?reason=session_expired&next=${next}`);
    await submitLogin();
    expect(await screen.findByText('ダッシュボードの画面')).toBeInTheDocument();
  });

  it('I502 TC-12: ログイン前に開いた画面（state.from）のパスとクエリへ戻り、期限切れは知らせない', async () => {
    mountAt({ pathname: '/login', state: { from: { pathname: '/quiz', search: '?subject=2' } } });
    await submitLogin();
    expect(await screen.findByText('いまの画面: /quiz?subject=2')).toBeInTheDocument();
    expect(toast.error).not.toHaveBeenCalled();
  });
});

describe('Login の新規登録の入口（I666）', () => {
  beforeEach(() => {
    mockSupported.mockReturnValue(true);
  });

  it('TC-18: 「使い始める」が /signup を指し、古い登録の入口の文は出ない', () => {
    mount();
    expect(screen.getByRole('link', { name: '使い始める' })).toHaveAttribute('href', '/signup');
    expect(screen.queryByText('アカウントをお持ちでない方はこちら')).not.toBeInTheDocument();
  });
});
