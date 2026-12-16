/**
 * 設定の画面の「組織の解約」の欄（I760・TC-13〜TC-15）
 * 確認 → 本人確認 → 解約 → キャッシュを捨ててログインの画面
 */
import type { Mock, Mocked } from 'vitest';
import React from 'react';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom';
import { AxiosError, AxiosHeaders } from 'axios';
import toast from 'react-hot-toast';
import OrganizationDeletionCard from '../OrganizationDeletionCard';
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
const deleteOrganization = vi.fn();

const DESCRIPTION = '解約すると、組織と、メンバー全員のアカウント・科目・問題・画像・学習の記録が消え、元に戻せません。';
const DIALOG_BODY = '組織と、メンバー全員のアカウント・パスキー・科目・問題・画像・学習の記録が消え、元に戻せません。';
const HAS_OPERATOR = '運営のアカウントが所属しているため、この組織は解約できません';

const authWith = (canManage: boolean, user: object | null = { id: 'u-1', user_id: 'admin_a' }) =>
  mockUseAuth.mockReturnValue({ user: user && { ...user, can_manage_members: canManage }, deleteOrganization });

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
          <Route path="/settings" element={<OrganizationDeletionCard />} />
          <Route path="/login" element={<><p>ログインの画面</p><BackButton /></>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { clear };
};

const openConfirm = async () => {
  const user = userEvent.setup();
  await user.click(screen.getByRole('button', { name: '組織を解約する' }));
  return { user, dialog: await screen.findByRole('dialog', { name: '本当に組織を解約しますか？' }) };
};

const confirmWithPassword = async () => {
  const user = userEvent.setup();
  const dialog = await screen.findByRole('dialog', { name: '本人の確認' });
  await user.type(within(dialog).getByLabelText('パスワード'), 'secret');
  await user.click(within(dialog).getByRole('button', { name: '確かめる' }));
};

describe('OrganizationDeletionCard', () => {
  beforeEach(() => {
    service.list.mockResolvedValue([]);
    service.reauthWithPassword.mockResolvedValue({ reauth_token: 'reauth-1', expires_in: 300 });
    deleteOrganization.mockReset();
  });

  it('TC-13: 組織を管理できる人には説明と押せる［組織を解約する］が出る', () => {
    authWith(true);
    mountCard();

    expect(screen.getByRole('heading', { level: 2, name: '組織の解約' })).toBeInTheDocument();
    expect(screen.getByText(DESCRIPTION)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '組織を解約する' })).toBeEnabled();
  });

  it.each([
    ['組織を管理できない人', false, { id: 'u-1', user_id: 'alice' }],
    ['利用者が null（解約の直後）', true, null],
  ])('TC-13: %s には何も描かない', (_label, canManage, user) => {
    authWith(canManage, user);
    mountCard();

    expect(screen.queryByRole('heading', { name: '組織の解約' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '組織を解約する' })).not.toBeInTheDocument();
  });

  it('TC-14: 確認 → 本人確認 → 解約で、キャッシュを捨ててログインの画面へ置き直し「組織を解約しました」', async () => {
    authWith(true);
    deleteOrganization.mockResolvedValue(undefined);
    const { clear } = mountCard();

    const { user, dialog } = await openConfirm();
    expect(within(dialog).getByText(DIALOG_BODY)).toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'やめる' })).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: '解約する' }));
    await confirmWithPassword();

    expect(await screen.findByText('ログインの画面')).toBeInTheDocument();
    expect(deleteOrganization).toHaveBeenCalledTimes(1);
    expect(deleteOrganization).toHaveBeenCalledWith('reauth-1');
    expect(clear).toHaveBeenCalled();
    expect(toast.success).toHaveBeenCalledWith('組織を解約しました');

    // replace で置き直したので、一つ前は設定の画面でない
    await user.click(screen.getByRole('button', { name: '戻る' }));
    expect(await screen.findByText('ダッシュボードの画面')).toBeInTheDocument();
  });

  it('TC-15a: ダイアログの［やめる］では何もしない', async () => {
    authWith(true);
    mountCard();

    const { user, dialog } = await openConfirm();
    await user.click(within(dialog).getByRole('button', { name: 'やめる' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(deleteOrganization).not.toHaveBeenCalled();
    expect(toast.error).not.toHaveBeenCalled();
    expect(screen.getByRole('heading', { name: '組織の解約' })).toBeInTheDocument();
  });

  it('TC-15b: 本人確認を閉じると何もしない', async () => {
    authWith(true);
    mountCard();

    const { user, dialog } = await openConfirm();
    await user.click(within(dialog).getByRole('button', { name: '解約する' }));
    const reauth = await screen.findByRole('dialog', { name: '本人の確認' });
    await user.click(within(reauth).getByRole('button', { name: 'キャンセル' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(deleteOrganization).not.toHaveBeenCalled();
    expect(toast.error).not.toHaveBeenCalled();
    expect(screen.queryByText('ログインの画面')).not.toBeInTheDocument();
  });

  it('TC-15c: 400 ではサーバーの文を知らせ、設定の画面のままでまた押せる', async () => {
    authWith(true);
    deleteOrganization.mockRejectedValue(axiosError(400, { error: { sub_message: HAS_OPERATOR } }));
    mountCard();

    const { user, dialog } = await openConfirm();
    await user.click(within(dialog).getByRole('button', { name: '解約する' }));
    await confirmWithPassword();

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith(HAS_OPERATOR));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(toast.success).not.toHaveBeenCalled();
    expect(screen.queryByText('ログインの画面')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: '組織を解約する' })).toBeEnabled();
  });
});
