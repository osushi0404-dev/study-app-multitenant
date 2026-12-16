/**
 * /signup の登録の画面（I666・TC-19〜TC-23）
 * API・認証の Context・ブラウザの WebAuthn は差し替える（今の画面のテストと同じ形。MSW への移行は #511）
 */
import type { Mock, Mocked } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { AxiosError, AxiosHeaders } from 'axios';
import { browserSupportsWebAuthn } from '@simplewebauthn/browser';
import Signup from '../Signup';
import { signupService } from '../../services/signup.service';
import { createPasskeyCredential } from '../../services/passkey.service';

vi.mock('@simplewebauthn/browser', () => ({ browserSupportsWebAuthn: vi.fn() }));

const mockNavigate = vi.fn();
vi.mock('react-router-dom', async () => ({
  ...(await vi.importActual<typeof import('react-router-dom')>('react-router-dom')),
  useNavigate: () => mockNavigate,
}));

const mockCompleteSignup = vi.fn();
vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ completeSignup: mockCompleteSignup }),
}));

vi.mock('../../components/ErrorToast', () => ({ showSuccessToast: vi.fn() }));

vi.mock('../../services/signup.service', () => ({
  signupService: { categories: vi.fn(), options: vi.fn() },
}));

vi.mock('../../services/passkey.service', () => ({
  createPasskeyCredential: vi.fn(),
}));

const service = signupService as Mocked<typeof signupService>;
const mockCreate = createPasskeyCredential as Mock;
const mockSupported = browserSupportsWebAuthn as Mock;

const CATEGORIES = [
  { id: 1, name: '教育', description: '' },
  { id: 2, name: '資格', description: '' },
];
const OPTIONS = { challenge_id: 'c-1', options: { challenge: 'abc' } };
const CREDENTIAL = { id: 'cred-1' };

const badRequest = (details: Record<string, string[]>, sub = '入力内容にエラーがあります') =>
  new AxiosError('bad', 'ERR_BAD_REQUEST', undefined, undefined, {
    status: 400, statusText: 'Bad Request', headers: {}, config: { headers: new AxiosHeaders() },
    data: { error: { main_message: '入力内容にエラーがあります', sub_message: sub, details } },
  });

const mount = () => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/signup']}>
        <Signup />
      </MemoryRouter>
    </QueryClientProvider>
  );
};

const chooseOrganization = async (user: ReturnType<typeof userEvent.setup>) => {
  await user.click(screen.getByRole('button', { name: /組織で使う/ }));
  await screen.findByRole('combobox', { name: 'カテゴリー' });
};

const fillOrganization = async (user: ReturnType<typeof userEvent.setup>) => {
  await user.type(screen.getByLabelText('組織名'), 'サンプル学習塾');
  await user.click(screen.getByRole('radio', { name: '学校' }));
  await user.click(screen.getByRole('combobox', { name: 'カテゴリー' }));
  await user.click(await screen.findByRole('option', { name: '教育' }));
  await user.type(screen.getByLabelText('ユーザーID'), 'new_admin');
  await user.type(screen.getByLabelText('メールアドレス'), 'admin@example.com');
};

describe('Signup', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockSupported.mockReturnValue(true);
    service.categories.mockResolvedValue(CATEGORIES);
  });

  it('TC-19: 段 1 の 2 つの選び方と、選んだ後の欄の出し分け・選び直し', async () => {
    const user = userEvent.setup();
    mount();
    expect(screen.getByRole('heading', { name: 'どのように使いますか' })).toBeInTheDocument();
    expect(screen.getByText('自分たちの問題を作って、メンバーと使います')).toBeInTheDocument();
    expect(screen.getByText('用意された問題で学びます')).toBeInTheDocument();

    await chooseOrganization(user);
    expect(screen.getByLabelText('組織名')).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: '学校' })).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: '企業' })).toBeInTheDocument();
    expect(screen.getByLabelText('ユーザーID')).toBeInTheDocument();
    expect(screen.getByLabelText('メールアドレス')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: '選び直す' }));
    await user.click(screen.getByRole('button', { name: /ひとりで使う/ }));
    expect(screen.getByLabelText('ユーザーID')).toBeInTheDocument();
    expect(screen.getByLabelText('メールアドレス')).toBeInTheDocument();
    expect(screen.queryByLabelText('組織名')).not.toBeInTheDocument();
    expect(screen.queryByRole('combobox', { name: 'カテゴリー' })).not.toBeInTheDocument();
  });

  it('TC-20: 何も入れずに送ると各欄に理由が出て、API を呼ばない', async () => {
    const user = userEvent.setup();
    mount();
    await chooseOrganization(user);
    await user.click(screen.getByRole('button', { name: 'パスキーを登録して始める' }));
    expect(await screen.findByText('組織名を入力してください')).toBeInTheDocument();
    expect(screen.getByText('組織の種類を選んでください')).toBeInTheDocument();
    expect(screen.getByText('カテゴリーを選んでください')).toBeInTheDocument();
    expect(screen.getByText('ユーザーIDを入力してください')).toBeInTheDocument();
    expect(screen.getByText('メールアドレスを入力してください')).toBeInTheDocument();
    expect(service.options).not.toHaveBeenCalled();
  });

  it('TC-21a: options の 400 の理由をその欄に出し、画面を移らない', async () => {
    const user = userEvent.setup();
    service.options.mockRejectedValue(badRequest({ user_id: ['このユーザーIDは使えません'] }, 'このユーザーIDは使えません'));
    mount();
    await chooseOrganization(user);
    await fillOrganization(user);
    await user.click(screen.getByRole('button', { name: 'パスキーを登録して始める' }));
    expect(await screen.findByText('このユーザーIDは使えません')).toBeInTheDocument();
    expect(mockCreate).not.toHaveBeenCalled();
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  it('TC-21b: complete の 400（確かめられない）はフォームの上に出す', async () => {
    const user = userEvent.setup();
    service.options.mockResolvedValue(OPTIONS);
    mockCreate.mockResolvedValue(CREDENTIAL);
    mockCompleteSignup.mockRejectedValue(
      badRequest({}, 'パスキーを確かめられませんでした。もう一度お試しください'));
    mount();
    await user.click(screen.getByRole('button', { name: /ひとりで使う/ }));
    await user.type(screen.getByLabelText('ユーザーID'), 'solo_learner');
    await user.type(screen.getByLabelText('メールアドレス'), 'solo@example.com');
    await user.click(screen.getByRole('button', { name: 'パスキーを登録して始める' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('パスキーを確かめられませんでした。もう一度お試しください');
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  it('TC-22: 成功すると入力を送り、パスキーを作って登録を終え、/dashboard へ移る', async () => {
    const user = userEvent.setup();
    let finish: () => void = () => undefined;
    service.options.mockResolvedValue(OPTIONS);
    mockCreate.mockResolvedValue(CREDENTIAL);
    mockCompleteSignup.mockReturnValue(new Promise<void>((resolve) => { finish = resolve; }));
    mount();
    await chooseOrganization(user);
    await fillOrganization(user);
    await user.click(screen.getByRole('button', { name: 'パスキーを登録して始める' }));
    await waitFor(() => expect(mockCompleteSignup).toHaveBeenCalled());
    expect(service.options).toHaveBeenCalledWith({
      kind: 'organization', organization_name: 'サンプル学習塾', organization_type: 'school',
      category_id: 1, user_id: 'new_admin', email: 'admin@example.com',
    });
    expect(mockCreate).toHaveBeenCalledWith(OPTIONS);
    expect(mockCompleteSignup).toHaveBeenCalledWith({ challengeId: 'c-1', credential: CREDENTIAL });
    expect(screen.getByRole('button', { name: /登録しています/ })).toBeDisabled();
    finish();
    await waitFor(() => expect(mockNavigate).toHaveBeenCalledWith('/dashboard', { replace: true }));
  });

  it('TC-23a: パスキーに未対応のブラウザでは送れない', async () => {
    const user = userEvent.setup();
    mockSupported.mockReturnValue(false);
    mount();
    await user.click(screen.getByRole('button', { name: /ひとりで使う/ }));
    expect(screen.getByRole('button', { name: 'パスキーを登録して始める' })).toBeDisabled();
    expect(screen.getByText('このブラウザはパスキーに未対応です')).toBeInTheDocument();
  });

  it('TC-23b: カテゴリーの読み込みの失敗と再読み込み', async () => {
    const user = userEvent.setup();
    service.categories.mockRejectedValueOnce(new Error('network'));
    mount();
    await user.click(screen.getByRole('button', { name: /組織で使う/ }));
    expect(await screen.findByText('カテゴリーを読み込めませんでした')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '再読み込み' }));
    expect(await screen.findByRole('combobox', { name: 'カテゴリー' })).toBeInTheDocument();
    expect(service.categories).toHaveBeenCalledTimes(2);
  });

  it('TC-23c: カテゴリーの読み込み中と 0 件', async () => {
    const user = userEvent.setup();
    let resolve: (value: typeof CATEGORIES) => void = () => undefined;
    service.categories.mockReturnValue(new Promise((r) => { resolve = r; }));
    mount();
    await user.click(screen.getByRole('button', { name: /組織で使う/ }));
    expect(screen.getByRole('progressbar', { name: 'カテゴリーを読み込んでいます' })).toBeInTheDocument();
    resolve([]);
    expect(await screen.findByText('選べるカテゴリーがありません')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'パスキーを登録して始める' })).toBeDisabled();
  });
});
