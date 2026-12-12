/**
 * 科目管理の一覧（I541・TC-F08／I753・TC-F03・TC-F04）
 * 管理者には編集・削除のボタンが押せる形で出る・一般の利用者にはボタンが出ない・編集の保存・
 * 保存の後は取り置きを捨てて取り直す・取得の失敗
 */
import type { Mocked } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import SubjectManagement from '../SubjectManagement';
import SubjectService from '../../services/subjectService';

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
  toast: { error: vi.fn(), success: vi.fn() },
}));

let mockUser: { id: string; role: string; organization_name: string } = { id: 'u1', role: 'admin', organization_name: '組織A' };
vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ user: mockUser }),
}));

vi.mock('../../services/subjectService', () => ({
  default: {
    getOrgSubjects: vi.fn(), createSubject: vi.fn(), updateSubject: vi.fn(),
    deleteSubject: vi.fn(), getSubjectDeletionSummary: vi.fn(),
  },
}));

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
    mockUser = { id: 'u1', role: 'admin', organization_name: '組織A' };
    service.getOrgSubjects.mockResolvedValue([SUBJECT]);
  });

  it('TC-F08: 管理者には編集・削除のボタンが押せる形で出る', async () => {
    mountPage();

    expect(await screen.findByText('科目1')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '編集' })).toBeEnabled();
    expect(screen.getByRole('button', { name: '削除' })).toBeEnabled();
    expect(screen.queryByText('この機能は近日対応予定です')).not.toBeInTheDocument();
  });

  it('TC-F08・I753 TC-F03: 編集の保存で updateSubject を呼び、取り置きを捨てて一覧を取り直す', async () => {
    const user = userEvent.setup();
    service.updateSubject.mockResolvedValue({ ...SUBJECT, name: '科目1改' });
    mountPage();
    await screen.findByText('科目1');
    service.getOrgSubjects.mockResolvedValue([{ ...SUBJECT, name: '科目1改' }]);

    await user.click(await screen.findByRole('button', { name: '編集' }));
    const name = screen.getByRole('textbox', { name: /科目名/ });
    await user.clear(name);
    await user.type(name, '科目1改');
    await user.click(screen.getByRole('button', { name: '保存' }));

    await waitFor(() =>
      expect(service.updateSubject).toHaveBeenCalledWith(7, { name: '科目1改', description: '説明' }),
    );
    await waitFor(() => expect(service.getOrgSubjects).toHaveBeenCalledTimes(2));
    expect(await screen.findByText('科目1改')).toBeInTheDocument();
  });

  it('I753 TC-F03: 追加の保存で createSubject を呼び、取り置きを捨てて一覧を取り直す', async () => {
    const user = userEvent.setup();
    const added = { ...SUBJECT, id: 8, name: '科目2' };
    service.createSubject.mockResolvedValue(added);
    mountPage();
    await screen.findByText('科目1');
    service.getOrgSubjects.mockResolvedValue([SUBJECT, added]);

    await user.click(screen.getByRole('button', { name: '科目を追加' }));
    await user.type(screen.getByRole('textbox', { name: /科目名/ }), '科目2');
    await user.click(screen.getByRole('button', { name: '保存' }));

    await waitFor(() => expect(service.createSubject).toHaveBeenCalledWith({ name: '科目2', description: '' }));
    expect(await screen.findByText('科目2')).toBeInTheDocument();
    expect(service.getOrgSubjects).toHaveBeenCalledTimes(2);
  });

  it('I753 TC-F04: 一覧の取得に失敗したら、画面にその旨を出す', async () => {
    service.getOrgSubjects.mockRejectedValue(new Error('failed'));
    mountPage();

    expect(await screen.findByRole('alert')).toHaveTextContent('科目一覧の取得に失敗しました');
  });

  it('I753 TC-F13: 一覧の取得の失敗から「再読み込み」で取り直せる', async () => {
    service.getOrgSubjects.mockRejectedValueOnce(new Error('failed')).mockResolvedValueOnce([SUBJECT]);
    mountPage();

    await userEvent.setup().click(await screen.findByRole('button', { name: '再読み込み' }));

    expect(await screen.findByText('科目1')).toBeInTheDocument();
    expect(service.getOrgSubjects).toHaveBeenCalledTimes(2);
  });

  it('TC-F08: 一般の利用者には編集・削除のボタンが出ない', () => {
    mockUser = { id: 'u2', role: 'user', organization_name: '組織A' };
    mountPage();

    expect(screen.getByText('このページには組織管理者のみアクセスできます。')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '編集' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '削除' })).not.toBeInTheDocument();
  });
});
