/**
 * 科目の詳細（I541・TC-F09）
 * 編集の保存で見出しが変わる・削除で一覧へ戻る・一般の利用者にボタンが出ない
 */
import type { Mocked } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AxiosHeaders } from 'axios';
import SubjectDetail from '../SubjectDetail';
import apiClient from '../../services/api';
import SubjectService from '../../services/subjectService';

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
  toast: { error: vi.fn(), success: vi.fn() },
}));

let mockUser: { role: string } = { role: 'admin' };
vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ user: mockUser }),
}));

vi.mock('../../services/api', () => ({
  default: { get: vi.fn() },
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
      <MemoryRouter initialEntries={['/subject-management/7']}>
        <Routes>
          <Route path="/subject-management/:id" element={<SubjectDetail />} />
          <Route path="/subject-management" element={<div>一覧の画面</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
};

describe('SubjectDetail', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUser = { role: 'admin' };
    api.get.mockResolvedValue({
      data: SUBJECT, status: 200, statusText: 'OK', headers: {}, config: { headers: new AxiosHeaders() },
    });
  });

  it('TC-F09: 編集の保存で見出しが新しい名前になる', async () => {
    const user = userEvent.setup();
    service.updateSubject.mockResolvedValue({ ...SUBJECT, name: '科目1改' });
    mountPage();

    await user.click(await screen.findByRole('button', { name: '編集' }));
    const name = screen.getByRole('textbox', { name: /科目名/ });
    await user.clear(name);
    await user.type(name, '科目1改');
    await user.click(screen.getByRole('button', { name: '保存' }));

    expect(await screen.findByRole('heading', { name: '科目1改' })).toBeInTheDocument();
    expect(service.updateSubject).toHaveBeenCalledWith(7, { name: '科目1改', description: '説明' });
  });

  it('TC-F09: 削除の後、一覧の画面へ戻る', async () => {
    const user = userEvent.setup();
    service.getSubjectDeletionSummary.mockResolvedValue({ problem_count: 0, answer_count: 0, learner_count: 0 });
    service.deleteSubject.mockResolvedValue();
    mountPage();

    await user.click(await screen.findByRole('button', { name: '削除' }));
    await user.click(await screen.findByRole('button', { name: '削除する' }));

    expect(await screen.findByText('一覧の画面')).toBeInTheDocument();
    await waitFor(() => expect(service.deleteSubject).toHaveBeenCalledWith(7));
  });

  it('TC-F09: 一般の利用者には編集・削除のボタンが出ない', () => {
    mockUser = { role: 'user' };
    mountPage();

    expect(screen.getByText('このページには組織管理者のみアクセスできます。')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '編集' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '削除' })).not.toBeInTheDocument();
  });
});
