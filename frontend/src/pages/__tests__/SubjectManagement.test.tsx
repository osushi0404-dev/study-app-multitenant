/**
 * 科目管理の一覧（I541・TC-F08）
 * 管理者には編集・削除のボタンが押せる形で出る・一般の利用者にはボタンが出ない・編集の保存
 */
import type { Mocked } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AxiosHeaders } from 'axios';
import SubjectManagement from '../SubjectManagement';
import apiClient from '../../services/api';
import SubjectService from '../../services/subjectService';

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
  toast: { error: vi.fn(), success: vi.fn() },
}));

let mockUser: { role: string; organization_name: string } = { role: 'admin', organization_name: '組織A' };
vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ user: mockUser }),
}));

vi.mock('../../services/api', () => ({
  default: { get: vi.fn(), post: vi.fn() },
}));

vi.mock('../../services/subjectService', () => ({
  default: { updateSubject: vi.fn(), deleteSubject: vi.fn(), getSubjectDeletionSummary: vi.fn() },
}));

const api = apiClient as Mocked<typeof apiClient>;
const service = SubjectService as Mocked<typeof SubjectService>;
const SUBJECT = {
  id: 7, name: '科目1', description: '説明', problem_count: 0,
  created_at: '2026-12-01T00:00:00Z', updated_at: '2026-12-01T00:00:00Z',
};

const mountPage = () => {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <SubjectManagement />
      </MemoryRouter>
    </QueryClientProvider>,
  );
};

describe('SubjectManagement', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUser = { role: 'admin', organization_name: '組織A' };
    api.get.mockResolvedValue({
      data: { count: 1, next: null, previous: null, results: [SUBJECT] },
      status: 200, statusText: 'OK', headers: {}, config: { headers: new AxiosHeaders() },
    });
  });

  it('TC-F08: 管理者には編集・削除のボタンが押せる形で出る', async () => {
    mountPage();

    expect(await screen.findByText('科目1')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '編集' })).toBeEnabled();
    expect(screen.getByRole('button', { name: '削除' })).toBeEnabled();
    expect(screen.queryByText('この機能は近日対応予定です')).not.toBeInTheDocument();
  });

  it('TC-F08: 編集の保存で updateSubject を呼び、一覧を読み直す', async () => {
    const user = userEvent.setup();
    service.updateSubject.mockResolvedValue({ ...SUBJECT, name: '科目1改' });
    mountPage();

    await user.click(await screen.findByRole('button', { name: '編集' }));
    const name = screen.getByRole('textbox', { name: /科目名/ });
    await user.clear(name);
    await user.type(name, '科目1改');
    await user.click(screen.getByRole('button', { name: '保存' }));

    await waitFor(() =>
      expect(service.updateSubject).toHaveBeenCalledWith(7, { name: '科目1改', description: '説明' }),
    );
    await waitFor(() => expect(api.get).toHaveBeenCalledTimes(2));
  });

  it('TC-F08: 一般の利用者には編集・削除のボタンが出ない', () => {
    mockUser = { role: 'user', organization_name: '組織A' };
    mountPage();

    expect(screen.getByText('このページには組織管理者のみアクセスできます。')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '編集' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '削除' })).not.toBeInTheDocument();
  });
});
