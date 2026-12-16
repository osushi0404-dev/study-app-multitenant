/**
 * 登録用リンクで開くパスキーの登録画面（I620・TC-24）
 */
import type { Mock, Mocked } from 'vitest';
import React from 'react';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { AxiosError, AxiosHeaders } from 'axios';
import toast from 'react-hot-toast';
import { browserSupportsWebAuthn } from '@simplewebauthn/browser';
import PasskeySetup from '../PasskeySetup';
import { registrationLinkService } from '../../services/member.service';
import { createPasskeyCredential } from '../../services/passkey.service';

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
}));

vi.mock('@simplewebauthn/browser', () => ({ browserSupportsWebAuthn: vi.fn() }));

const mockNavigate = vi.fn();
vi.mock('react-router-dom', async () => ({
  ...(await vi.importActual<typeof import('react-router-dom')>('react-router-dom')),
  useNavigate: () => mockNavigate,
}));

const mockComplete = vi.fn();
vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ completeRegistrationLink: mockComplete }),
}));

vi.mock('../../services/member.service', () => ({
  registrationLinkService: { options: vi.fn(), complete: vi.fn() },
}));

vi.mock('../../services/passkey.service', () => ({
  createPasskeyCredential: vi.fn(),
}));

const service = registrationLinkService as Mocked<typeof registrationLinkService>;
const mockCreate = createPasskeyCredential as Mock;
const mockSupported = browserSupportsWebAuthn as Mock;

const TOKEN = 'abcdefghijklmnopqrstuvwxyz0123456789ABCDEFG';
// 作り直しのリンク（科目を選ばない・I744）。初めての登録は SUBJECTS を足して使う
const OPTIONS = { challenge_id: 'c-1', options: { challenge: 'abc' }, user_id: 'alice', subjects: null };
const SUBJECTS = [
  { id: 1, name: '数学', description: '数の科目' },
  { id: 2, name: '英語', description: '' },
];
const SUBJECTS_GROUP = { name: '学ぶ科目' };
const AT_LEAST_ONE = '学ぶ科目を 1 つ以上選んでください';
const CREDENTIAL = { id: 'cred-1' };
const UNUSABLE = 'このリンクは使えません。管理者に新しいリンクを発行してもらってください';

const axiosError = (status: number, data: unknown = {}) =>
  new AxiosError('failed', String(status), undefined, undefined, {
    status, statusText: '', headers: {}, config: { headers: new AxiosHeaders() }, data,
  });

const mountAt = (hash: string) => {
  window.history.replaceState(null, '', `/passkey-setup${hash}`);
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <PasskeySetup />
      </MemoryRouter>
    </QueryClientProvider>
  );
};

describe('PasskeySetup', () => {
  beforeEach(() => {
    mockSupported.mockReturnValue(true);
    service.options.mockResolvedValue(OPTIONS);
    mockCreate.mockResolvedValue(CREDENTIAL);
    mockComplete.mockResolvedValue(undefined);
  });

  it('TC-24: 値を読んだらすぐアドレスバーから消し、ユーザー ID と案内を出す', async () => {
    mountAt(`#token=${TOKEN}`);
    expect(window.location.hash).toBe('');
    expect(window.location.href).not.toContain(TOKEN);
    expect(window.location.pathname).toBe('/passkey-setup');
    expect(await screen.findByText('ユーザーID『alice』のパスキーを登録します')).toBeInTheDocument();
    expect(screen.getByText(/2 台以上の端末で使えるようにしてください/)).toBeInTheDocument();
    expect(service.options).toHaveBeenCalledWith(TOKEN);
  });

  it('TC-24: 登録が通ればログインした状態でダッシュボードへ（押したときに challenge を取り直す・F2）', async () => {
    const user = userEvent.setup();
    mountAt(`#token=${TOKEN}`);
    await user.click(await screen.findByRole('button', { name: 'パスキーを登録' }));
    await waitFor(() => expect(mockComplete).toHaveBeenCalledWith(
      { token: TOKEN, challengeId: 'c-1', credential: CREDENTIAL, subjectIds: [] }));
    // 開いたときに 1 回・押したときにもう 1 回（開いたときの challenge は期限切れになりうるので使わない）
    expect(service.options).toHaveBeenCalledTimes(2);
    expect(toast.success).toHaveBeenCalledWith('パスキーを登録しました');
    expect(mockNavigate).toHaveBeenCalledWith('/dashboard', { replace: true });
  });

  it('TC-24: # が無いリンクは使えない（API も呼ばない）', async () => {
    mountAt('');
    expect(screen.getByText(UNUSABLE)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'パスキーを登録' })).not.toBeInTheDocument();
    expect(service.options).not.toHaveBeenCalled();
  });

  it('TC-24: 使えないリンク（400）', async () => {
    service.options.mockRejectedValue(axiosError(400));
    mountAt(`#token=${TOKEN}`);
    expect(await screen.findByText(UNUSABLE)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'パスキーを登録' })).not.toBeInTheDocument();
  });

  it('TC-24: 非対応のブラウザでは押せない', async () => {
    mockSupported.mockReturnValue(false);
    mountAt(`#token=${TOKEN}`);
    expect(await screen.findByRole('button', { name: 'パスキーを登録' })).toBeDisabled();
    expect(screen.getByText('このブラウザはパスキーに未対応です')).toBeInTheDocument();
  });

  it('I636 TC-08: 押したときにリンクが使えなくなっていたら（取り直しが 400）、使えないリンクの表示に切り替える', async () => {
    const user = userEvent.setup();
    service.options.mockResolvedValueOnce(OPTIONS).mockRejectedValueOnce(axiosError(400));
    mountAt(`#token=${TOKEN}`);
    await user.click(await screen.findByRole('button', { name: 'パスキーを登録' }));
    expect(await screen.findByText(UNUSABLE)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'パスキーを登録' })).not.toBeInTheDocument();
    expect(screen.queryByText('ユーザーID『alice』のパスキーを登録します')).not.toBeInTheDocument();
    expect(mockCreate).not.toHaveBeenCalled();
  });

  it.each([429, 500])('I636 TC-08: 押したときの取り直しが %i なら一般の失敗の文で、もう一度押せる', async (status) => {
    const user = userEvent.setup();
    service.options.mockResolvedValueOnce(OPTIONS).mockRejectedValueOnce(axiosError(status));
    mountAt(`#token=${TOKEN}`);
    await user.click(await screen.findByRole('button', { name: 'パスキーを登録' }));
    expect(await screen.findByText('パスキーを登録できませんでした。もう一度お試しください')).toBeInTheDocument();
    expect(screen.queryByText(UNUSABLE)).not.toBeInTheDocument();
    expect(mockCreate).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.getByRole('button', { name: 'パスキーを登録' })).toBeEnabled());
    await user.click(screen.getByRole('button', { name: 'パスキーを登録' }));
    await waitFor(() => expect(mockComplete).toHaveBeenCalled());
    expect(service.options).toHaveBeenCalledTimes(3);
  });

  it('TC-24: 取り消したら文を出し、もう一度押せる', async () => {
    const user = userEvent.setup();
    mockCreate.mockRejectedValueOnce(Object.assign(new Error('cancelled'), { name: 'NotAllowedError' }));
    mountAt(`#token=${TOKEN}`);
    await user.click(await screen.findByRole('button', { name: 'パスキーを登録' }));
    expect(await screen.findByText('パスキーを登録できませんでした。もう一度お試しください')).toBeInTheDocument();
    expect(mockComplete).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: 'パスキーを登録' })).toBeEnabled();
    // やり直しでは challenge を取り直す
    await user.click(screen.getByRole('button', { name: 'パスキーを登録' }));
    await waitFor(() => expect(mockComplete).toHaveBeenCalled());
    expect(service.options).toHaveBeenCalledTimes(3);
  });

  describe('I744: 初めての登録で学ぶ科目を選ぶ', () => {
    beforeEach(() => {
      service.options.mockResolvedValue({ ...OPTIONS, subjects: SUBJECTS });
    });

    it('TC-12: 組織の科目が「学ぶ科目」のまとまりに全部チェックされて出る', async () => {
      mountAt(`#token=${TOKEN}`);
      const group = await screen.findByRole('group', SUBJECTS_GROUP);
      expect(within(group).getByRole('checkbox', { name: '数学' })).toBeChecked();
      expect(within(group).getByRole('checkbox', { name: '英語' })).toBeChecked();
      expect(within(group).getByText('学びたい科目を選んでください。あとから設定画面で変えられます')).toBeInTheDocument();
      expect(within(group).getByText('数の科目')).toBeInTheDocument();
      expect(screen.queryByText(AT_LEAST_ONE)).not.toBeInTheDocument();
    });

    it('TC-13: 全部外すと文が出てボタンが押せず、付け直すと押せる', async () => {
      const user = userEvent.setup();
      mountAt(`#token=${TOKEN}`);
      const group = await screen.findByRole('group', SUBJECTS_GROUP);
      await user.click(within(group).getByRole('checkbox', { name: '数学' }));
      await user.click(within(group).getByRole('checkbox', { name: '英語' }));
      // フォーカスが動かずに出る文なので、読み上げソフトが自動で読む alert にする（WCAG 2.1 4.1.3）
      expect(within(group).getByRole('alert')).toHaveTextContent(AT_LEAST_ONE);
      expect(screen.getByRole('button', { name: 'パスキーを登録' })).toBeDisabled();
      await user.click(within(group).getByRole('checkbox', { name: '英語' }));
      expect(screen.queryByText(AT_LEAST_ONE)).not.toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'パスキーを登録' })).toBeEnabled();
    });

    it('TC-14: チェックした科目だけを送る', async () => {
      const user = userEvent.setup();
      mountAt(`#token=${TOKEN}`);
      const group = await screen.findByRole('group', SUBJECTS_GROUP);
      await user.click(within(group).getByRole('checkbox', { name: '数学' }));
      await user.click(screen.getByRole('button', { name: 'パスキーを登録' }));
      await waitFor(() => expect(mockComplete).toHaveBeenCalledTimes(1));
      expect(mockComplete).toHaveBeenCalledWith(
        { token: TOKEN, challengeId: 'c-1', credential: CREDENTIAL, subjectIds: [2] });
    });

    it.each([
      { label: 'null（作り直し）', subjects: null },
      { label: '0 件（科目の無い組織）', subjects: [] },
    ])('TC-15: 科目が $label なら欄を出さず、空で送る', async ({ subjects }) => {
      const user = userEvent.setup();
      service.options.mockResolvedValue({ ...OPTIONS, subjects });
      mountAt(`#token=${TOKEN}`);
      await user.click(await screen.findByRole('button', { name: 'パスキーを登録' }));
      expect(screen.queryByRole('group', SUBJECTS_GROUP)).not.toBeInTheDocument();
      await waitFor(() => expect(mockComplete).toHaveBeenCalledWith(
        { token: TOKEN, challengeId: 'c-1', credential: CREDENTIAL, subjectIds: [] }));
    });
  });
});
