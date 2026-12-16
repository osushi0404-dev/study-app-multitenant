/**
 * 科目の詳細（I541・TC-F09／I753・TC-F05）
 * 編集の保存で見出しが変わる・削除で一覧へ戻る・一般の利用者にボタンが出ない・見つからない・取得の失敗
 */
import type { Mocked } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AxiosError, AxiosHeaders, AxiosResponse } from 'axios';
import SubjectDetail from '../SubjectDetail';
import SubjectService from '../../services/subjectService';

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
  toast: { error: vi.fn(), success: vi.fn() },
}));

let mockUser: { id: string; role: string } = { id: 'u1', role: 'admin' };
vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ user: mockUser }),
}));

vi.mock('../../services/subjectService', () => ({
  default: {
    getSubject: vi.fn(), updateSubject: vi.fn(), deleteSubject: vi.fn(), getSubjectDeletionSummary: vi.fn(),
  },
}));

const notFound = () => {
  const config = { headers: new AxiosHeaders() };
  const response: AxiosResponse = { data: {}, status: 404, statusText: 'Not Found', headers: {}, config };
  return new AxiosError('Request failed with status code 404', 'ERR_BAD_REQUEST', config, null, response);
};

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
    mockUser = { id: 'u1', role: 'admin' };
    service.getSubject.mockResolvedValue(SUBJECT);
  });

  it('TC-F09: 編集の保存で見出しが新しい名前になる', async () => {
    const user = userEvent.setup();
    service.updateSubject.mockResolvedValue({ ...SUBJECT, name: '科目1改' });
    mountPage();
    await screen.findByRole('heading', { name: '科目1' });
    // 保存の後の取り直しも新しい値を返す（サーバーと同じ）
    service.getSubject.mockResolvedValue({ ...SUBJECT, name: '科目1改' });

    await user.click(screen.getByRole('button', { name: '編集' }));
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
    mockUser = { id: 'u2', role: 'user' };
    mountPage();

    expect(screen.getByText('このページには組織管理者のみアクセスできます。')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '編集' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '削除' })).not.toBeInTheDocument();
  });

  it('I753 TC-F05: 科目が見つからない（404）なら「科目が見つかりません。」と一覧へ戻る導線を出す', async () => {
    service.getSubject.mockRejectedValue(notFound());
    mountPage();

    expect(await screen.findByText('科目が見つかりません。')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '科目一覧に戻る' })).toBeInTheDocument();
    expect(service.getSubject).toHaveBeenCalledWith(7);
  });

  it('I753 TC-F05: 取得の失敗（404 以外）なら、その旨を出す', async () => {
    service.getSubject.mockRejectedValue(new Error('failed'));
    mountPage();

    expect(await screen.findByText('科目情報の取得に失敗しました')).toBeInTheDocument();
  });

  it('I753 TC-F13: 取得の失敗から「再読み込み」で取り直せる', async () => {
    service.getSubject.mockRejectedValueOnce(new Error('failed')).mockResolvedValueOnce(SUBJECT);
    mountPage();

    await userEvent.setup().click(await screen.findByRole('button', { name: '再読み込み' }));

    expect(await screen.findByRole('heading', { name: '科目1' })).toBeInTheDocument();
    expect(service.getSubject).toHaveBeenCalledTimes(2);
  });

  it('I753 TC-F13: 見つからない（404）ときは「再読み込み」を出さない', async () => {
    service.getSubject.mockRejectedValue(notFound());
    mountPage();

    expect(await screen.findByText('科目が見つかりません。')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '再読み込み' })).not.toBeInTheDocument();
  });

  it('I753 TC-F05: 取得できたら名前を出す', async () => {
    mountPage();

    expect(await screen.findByRole('heading', { name: '科目1' })).toBeInTheDocument();
  });
});
