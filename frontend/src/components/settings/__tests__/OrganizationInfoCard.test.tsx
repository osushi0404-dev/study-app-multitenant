/**
 * I678 TC-13: 設定画面の「組織の情報」のカード（組織名・種類・カテゴリーの編集）
 */
import type { Mock } from 'vitest';
import React from 'react';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AxiosError, AxiosHeaders } from 'axios';
import toast from 'react-hot-toast';

import OrganizationInfoCard from '../OrganizationInfoCard';
import { organizationService } from '../../../services/organization.service';
import { signupService } from '../../../services/signup.service';
import { OrganizationSettings } from '../../../types/api';

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
}));

const mockRefreshUser = vi.fn();
vi.mock('../../../contexts/AuthContext', () => ({
  useAuth: () => ({ user: { id: 'admin-1' }, refreshUser: mockRefreshUser }),
}));

vi.mock('../../../services/organization.service', () => ({
  organizationService: { get: vi.fn(), update: vi.fn() },
}));
vi.mock('../../../services/signup.service', () => ({
  signupService: { categories: vi.fn() },
}));

const mockGet = organizationService.get as Mock;
const mockUpdate = organizationService.update as Mock;
const mockCategories = signupService.categories as Mock;

const CATEGORIES = [
  { id: 3, name: '高校', description: '' },
  { id: 4, name: 'IT 企業', description: '' },
];
const CURRENT: OrganizationSettings = { name: '前の名前', type: 'school', category_id: 3 };

const axiosError = (status: number, data: unknown) =>
  new AxiosError('failed', String(status), undefined, undefined, {
    status, statusText: '', headers: {}, config: { headers: new AxiosHeaders() }, data,
  });

const mountCard = () => {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <OrganizationInfoCard />
    </QueryClientProvider>,
  );
};

const nameField = () => screen.findByRole('textbox', { name: '組織名' });

describe('OrganizationInfoCard', () => {
  beforeEach(() => {
    mockGet.mockReset();
    mockUpdate.mockReset();
    mockRefreshUser.mockReset();
    mockRefreshUser.mockResolvedValue(undefined);
    mockCategories.mockResolvedValue(CATEGORIES);
    mockGet.mockResolvedValue(CURRENT);
  });

  it('TC-13a: 今の値が欄に入る', async () => {
    mountCard();

    expect(screen.getByRole('heading', { name: '組織の情報' })).toBeInTheDocument();
    expect(await nameField()).toHaveValue('前の名前');
    expect(screen.getByRole('radio', { name: '学校' })).toBeChecked();
    expect(screen.getByRole('radio', { name: '企業' })).not.toBeChecked();
    expect(await screen.findByRole('combobox', { name: /カテゴリー/ })).toHaveTextContent('高校');
  });

  it('TC-13b: 直して保存すると、3 つの欄だけを送り、知らせて利用者の情報を読み直す', async () => {
    mockUpdate.mockResolvedValue({ ...CURRENT, name: '新しい名前' });
    mountCard();
    const user = userEvent.setup();

    const field = await nameField();
    await user.clear(field);
    await user.type(field, '新しい名前');
    await user.click(screen.getByRole('button', { name: '保存' }));

    await waitFor(() => expect(mockUpdate).toHaveBeenCalledTimes(1));
    expect(mockUpdate).toHaveBeenCalledWith({ name: '新しい名前', type: 'school', category_id: 3 });
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('組織の情報を保存しました'));
    expect(mockRefreshUser).toHaveBeenCalledTimes(1);
  });

  it('TC-13c: サーバーの欄ごとの理由をその欄に出す', async () => {
    mockUpdate.mockRejectedValue(axiosError(400, {
      error: { main_message: '入力内容にエラーがあります', details: { name: ['組織名を入力してください'] } },
    }));
    mountCard();
    const user = userEvent.setup();

    await nameField();
    await user.click(screen.getByRole('button', { name: '保存' }));

    expect(await screen.findByText('組織名を入力してください')).toBeInTheDocument();
    expect(mockRefreshUser).not.toHaveBeenCalled();
  });

  it('TC-13d: 今の値が選べないときは空にして、選ぶまで送らない', async () => {
    mockGet.mockResolvedValue({ name: '前の名前', type: null, category_id: null });
    mountCard();
    const user = userEvent.setup();

    await nameField();
    expect(screen.getByRole('radio', { name: '学校' })).not.toBeChecked();
    expect(screen.getByRole('radio', { name: '企業' })).not.toBeChecked();
    await user.click(screen.getByRole('button', { name: '保存' }));

    expect(await screen.findByText('組織の種類を選んでください')).toBeInTheDocument();
    expect(screen.getByText('カテゴリーを選んでください')).toBeInTheDocument();
    expect(mockUpdate).not.toHaveBeenCalled();
  });

  it('TC-13e: 組織名を空にして欄を離れると、その場で知らせる', async () => {
    mountCard();
    const user = userEvent.setup();

    const field = await nameField();
    await user.clear(field);
    await user.tab();

    expect(await screen.findByText('組織名を入力してください')).toBeInTheDocument();
  });

  it('TC-13f: 取得に失敗したら知らせて、再読み込みで取り直す', async () => {
    mockGet.mockRejectedValue(axiosError(500, {}));
    mountCard();
    const user = userEvent.setup();

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('組織の情報を読み込めませんでした');
    const before = mockGet.mock.calls.length;
    await user.click(within(alert).getByRole('button', { name: '再読み込み' }));
    await waitFor(() => expect(mockGet.mock.calls.length).toBe(before + 1));
  });
});
