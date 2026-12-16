/**
 * 設定の画面の「退会」の欄（I759・TC-16〜TC-20）
 * 退会できない理由の出し分け・確認 → 本人確認 → 退会 → ログインの画面
 */
import type { Mock, Mocked } from 'vitest';
import React from 'react';
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom';
import { AxiosError, AxiosHeaders } from 'axios';
import toast from 'react-hot-toast';
import WithdrawalCard from '../WithdrawalCard';
import passkeyService from '../../../services/passkey.service';
import { useAuth } from '../../../contexts/AuthContext';

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
}));

vi.mock('../../../contexts/AuthContext', () => ({ useAuth: vi.fn() }));

vi.mock('../../../services/passkey.service', () => ({
  default: {
    list: vi.fn(),
    reauthWithPassword: vi.fn(),
    reauthOptions: vi.fn(),
    reauthWithPasskey: vi.fn(),
  },
  getPasskeyAssertion: vi.fn(),
}));

const service = passkeyService as Mocked<typeof passkeyService>;
const mockUseAuth = useAuth as Mock;
const withdraw = vi.fn();

// 解約できる組織の管理者（can_manage_members）と、できない組織（公式・共有の personal）の管理者で文を分ける（I760）
const LAST_ADMIN = 'ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください。';
const LAST_ADMIN_NO_DELETION = 'ほかに管理者がいないため退会できません。';
const authWith = (
  block: 'staff' | 'last_admin' | null,
  user: object | null = { id: 'u-1', user_id: 'alice', can_manage_members: true },
) => mockUseAuth.mockReturnValue({ user: user && { ...user, withdrawal_block: block }, withdraw });

const axiosError = (status: number, data: unknown = {}) =>
  new AxiosError('failed', String(status), undefined, undefined, {
    status, statusText: '', headers: {}, config: { headers: new AxiosHeaders() }, data,
  });

function BackButton() {
  const navigate = useNavigate();
  return <button type="button" onClick={() => navigate(-1)}>戻る</button>;
}

const mountCard = () => {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const clear = vi.spyOn(queryClient, 'clear');
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={['/dashboard', '/settings']} initialIndex={1}>
        <Routes>
          <Route path="/dashboard" element={<p>ダッシュボードの画面</p>} />
          <Route path="/settings" element={<WithdrawalCard />} />
          <Route path="/login" element={<><p>ログインの画面</p><BackButton /></>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { clear };
};

const openConfirm = async () => {
  const user = userEvent.setup();
  await user.click(screen.getByRole('button', { name: '退会する' }));
  return { user, dialog: await screen.findByRole('dialog', { name: '退会しますか？' }) };
};

const confirmWithPassword = async () => {
  const user = userEvent.setup();
  const dialog = await screen.findByRole('dialog', { name: '本人の確認' });
  await user.type(within(dialog).getByLabelText('パスワード'), 'secret');
  await user.click(within(dialog).getByRole('button', { name: '確かめる' }));
};

describe('WithdrawalCard', () => {
  beforeEach(() => {
    service.list.mockResolvedValue([]);
    service.reauthWithPassword.mockResolvedValue({ reauth_token: 'reauth-1', expires_in: 300 });
    withdraw.mockReset();
  });

  it('TC-16: 退会できる人には説明と押せる［退会する］が出る', () => {
    authWith(null);
    mountCard();

    expect(screen.getByRole('heading', { level: 2, name: '退会' })).toBeInTheDocument();
    expect(screen.getByText('退会すると、アカウントと学習の記録が消え、元に戻せません。')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '退会する' })).toBeEnabled();
    expect(screen.queryByText(LAST_ADMIN)).not.toBeInTheDocument();
  });

  it('TC-17: 最後の管理者は［退会する］が押せず、理由がボタンに結び付いて出る', () => {
    authWith('last_admin');
    mountCard();

    const button = screen.getByRole('button', { name: '退会する' });
    expect(button).toBeDisabled();
    expect(screen.getByText(LAST_ADMIN)).toBeInTheDocument();
    expect(button).toHaveAccessibleDescription(LAST_ADMIN);
  });

  it('I760 TC-17: 解約できない組織（公式など）の最後の管理者には、解約を案内しない文が出る', () => {
    authWith('last_admin', { id: 'u-1', user_id: 'op_admin', can_manage_members: false });
    mountCard();

    const button = screen.getByRole('button', { name: '退会する' });
    expect(button).toBeDisabled();
    expect(screen.getByText(LAST_ADMIN_NO_DELETION)).toBeInTheDocument();
    expect(button).toHaveAccessibleDescription(LAST_ADMIN_NO_DELETION);
    expect(screen.queryByText(LAST_ADMIN)).not.toBeInTheDocument();
  });

  it('TC-18: 運営のアカウントには退会の欄を出さない', () => {
    authWith('staff');
    mountCard();

    expect(screen.queryByRole('heading', { name: '退会' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '退会する' })).not.toBeInTheDocument();
  });

  it('TC-19: 確認 → 本人確認 → 退会で、キャッシュを捨ててログインの画面へ置き直し「退会しました」', async () => {
    authWith(null);
    withdraw.mockResolvedValue(undefined);
    const { clear } = mountCard();

    const { user, dialog } = await openConfirm();
    expect(within(dialog).getByText('アカウントと学習の記録・パスキーが消え、元に戻せません。組織の科目と問題は残ります。'))
      .toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'やめる' })).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: '退会する' }));
    await confirmWithPassword();

    expect(await screen.findByText('ログインの画面')).toBeInTheDocument();
    expect(withdraw).toHaveBeenCalledTimes(1);
    expect(withdraw).toHaveBeenCalledWith('reauth-1');
    expect(clear).toHaveBeenCalled();
    expect(toast.success).toHaveBeenCalledWith('退会しました');

    // replace で置き直したので、一つ前は設定の画面でない
    await user.click(screen.getByRole('button', { name: '戻る' }));
    expect(await screen.findByText('ダッシュボードの画面')).toBeInTheDocument();

  });

  it('TC-19b: 利用者が null（退会の直後）なら何も描かない（計画レビュー W2）', () => {
    authWith(null, null);
    mountCard();

    expect(screen.queryByRole('heading', { name: '退会' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '退会する' })).not.toBeInTheDocument();
    // 同じ描き方で利用者がいれば欄が出る（上の不在が、描けていないための見かけでないことを確かめる）
    cleanup();
    authWith(null);
    mountCard();
    expect(screen.getByRole('heading', { name: '退会' })).toBeInTheDocument();
  });

  it('TC-20a: ダイアログの［やめる］では何もしない', async () => {
    authWith(null);
    mountCard();

    const { user, dialog } = await openConfirm();
    await user.click(within(dialog).getByRole('button', { name: 'やめる' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(withdraw).not.toHaveBeenCalled();
    expect(toast.error).not.toHaveBeenCalled();
    expect(screen.getByRole('heading', { name: '退会' })).toBeInTheDocument();
  });

  it('TC-20b: 本人確認を閉じると何もしない', async () => {
    authWith(null);
    mountCard();

    const { user, dialog } = await openConfirm();
    await user.click(within(dialog).getByRole('button', { name: '退会する' }));
    const reauth = await screen.findByRole('dialog', { name: '本人の確認' });
    await user.click(within(reauth).getByRole('button', { name: 'キャンセル' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(withdraw).not.toHaveBeenCalled();
    expect(toast.error).not.toHaveBeenCalled();
    expect(screen.queryByText('ログインの画面')).not.toBeInTheDocument();
  });

  it('TC-20c: 400 ではサーバーの文を知らせ、設定の画面のまま', async () => {
    authWith(null);
    withdraw.mockRejectedValue(axiosError(400, { error: { sub_message: LAST_ADMIN.slice(0, -1) } }));
    mountCard();

    const { user, dialog } = await openConfirm();
    await user.click(within(dialog).getByRole('button', { name: '退会する' }));
    await confirmWithPassword();

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith(LAST_ADMIN.slice(0, -1)));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(toast.success).not.toHaveBeenCalled();
    expect(screen.queryByText('ログインの画面')).not.toBeInTheDocument();
    expect(screen.getByRole('heading', { name: '退会' })).toBeInTheDocument();
  });
});
