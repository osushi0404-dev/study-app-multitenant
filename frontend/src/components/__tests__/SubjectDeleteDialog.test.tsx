/**
 * 科目の削除の確認のダイアログ（I541・TC-F01〜TC-F06）
 * 消える件数の表示・科目名の入力が一致するまで押せない・0 件なら押せる・件数の取得の失敗
 */
import type { Mocked } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { toast } from 'react-hot-toast';
import SubjectDeleteDialog from '../SubjectDeleteDialog';
import SubjectService from '../../services/subjectService';
import { SubjectDeletionSummary } from '../../types/api';

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
  toast: { error: vi.fn(), success: vi.fn() },
}));

vi.mock('../../services/subjectService', () => ({
  default: { getSubjectDeletionSummary: vi.fn(), deleteSubject: vi.fn() },
}));

const service = SubjectService as Mocked<typeof SubjectService>;
const SUBJECT = { id: 7, name: '科目1' };
const summary = (p: number, a: number, l: number): SubjectDeletionSummary => ({
  problem_count: p, answer_count: a, learner_count: l,
});

const mountDialog = (onDeleted = vi.fn()) => {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <SubjectDeleteDialog open subject={SUBJECT} onClose={vi.fn()} onDeleted={onDeleted} />
    </QueryClientProvider>,
  );
  return { onDeleted };
};

const deleteButton = () => screen.getByRole('button', { name: '削除する' });

describe('SubjectDeleteDialog', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('TC-F01: 消える件数と「元に戻せません」を出す', async () => {
    service.getSubjectDeletionSummary.mockResolvedValue(summary(3, 12, 5));
    mountDialog();

    expect(await screen.findByText('問題: 3 問（削除済みの問題を含む）')).toBeInTheDocument();
    expect(screen.getByText('解答の記録: 12 件')).toBeInTheDocument();
    expect(screen.getByText('この科目を学んでいる人: 5 人')).toBeInTheDocument();
    expect(screen.getByText(/元に戻せません/)).toBeInTheDocument();
    expect(screen.getByText('科目「科目1」を削除')).toBeInTheDocument();
    expect(service.getSubjectDeletionSummary).toHaveBeenCalledWith(7);
  });

  it('TC-F02: 件数の取得中は「削除する」が押せない', async () => {
    service.getSubjectDeletionSummary.mockReturnValue(new Promise(() => {}));
    mountDialog();

    expect(await screen.findByText('消えるものを確かめています')).toBeInTheDocument();
    expect(deleteButton()).toBeDisabled();
  });

  it('TC-F03: 問題・解答があると、科目名を打ち終えるまで押せない', async () => {
    const user = userEvent.setup();
    service.getSubjectDeletionSummary.mockResolvedValue(summary(3, 12, 5));
    service.deleteSubject.mockResolvedValue();
    const { onDeleted } = mountDialog();

    const input = await screen.findByLabelText('確認のため、科目名を入力してください');
    expect(deleteButton()).toBeDisabled();
    await user.type(input, '科目');
    expect(deleteButton()).toBeDisabled();
    await user.type(input, '1');
    expect(deleteButton()).toBeEnabled();

    await user.click(deleteButton());
    await waitFor(() => expect(service.deleteSubject).toHaveBeenCalledWith(7));
    await waitFor(() => expect(onDeleted).toHaveBeenCalledTimes(1));
  });

  it('TC-F04: 解答だけがあっても、科目名の入力を求める', async () => {
    service.getSubjectDeletionSummary.mockResolvedValue(summary(0, 1, 0));
    mountDialog();

    expect(await screen.findByLabelText('確認のため、科目名を入力してください')).toBeInTheDocument();
    expect(deleteButton()).toBeDisabled();
  });

  it('TC-F05: 何も無い科目は、入力なしで削除できる', async () => {
    const user = userEvent.setup();
    service.getSubjectDeletionSummary.mockResolvedValue(summary(0, 0, 0));
    service.deleteSubject.mockResolvedValue();
    const { onDeleted } = mountDialog();

    expect(await screen.findByText('削除してよろしいですか？')).toBeInTheDocument();
    expect(screen.queryByLabelText('確認のため、科目名を入力してください')).not.toBeInTheDocument();
    await user.click(deleteButton());

    await waitFor(() => expect(service.deleteSubject).toHaveBeenCalledTimes(1));
    expect(service.deleteSubject).toHaveBeenCalledWith(7);
    await waitFor(() => expect(onDeleted).toHaveBeenCalledTimes(1));
  });

  it('TC-F10: 削除の通信中は「キャンセル」で閉じられない', async () => {
    const user = userEvent.setup();
    service.getSubjectDeletionSummary.mockResolvedValue(summary(0, 0, 0));
    service.deleteSubject.mockReturnValue(new Promise<void>(() => {}));
    const onClose = vi.fn();
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <SubjectDeleteDialog open subject={SUBJECT} onClose={onClose} onDeleted={vi.fn()} />
      </QueryClientProvider>,
    );

    await screen.findByText('削除してよろしいですか？');
    await user.click(deleteButton());
    await waitFor(() => expect(service.deleteSubject).toHaveBeenCalledTimes(1));

    const cancel = screen.getByRole('button', { name: 'キャンセル' });
    await waitFor(() => expect(cancel).toBeDisabled());
    await user.keyboard('{Escape}');
    expect(onClose).not.toHaveBeenCalled();
  });

  it('TC-F06: 件数の取得に失敗したら、削除のボタンを出さない', async () => {
    service.getSubjectDeletionSummary.mockRejectedValue(new Error('failed'));
    mountDialog();

    expect(await screen.findByText(/削除で消えるものを確かめられませんでした/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '削除する' })).not.toBeInTheDocument();
  });

  it('I753 TC-F08: 削除の通信中は背景をクリックしても閉じない', async () => {
    const user = userEvent.setup();
    service.getSubjectDeletionSummary.mockResolvedValue(summary(0, 0, 0));
    service.deleteSubject.mockReturnValue(new Promise<void>(() => {}));
    const onClose = vi.fn();
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <SubjectDeleteDialog open subject={SUBJECT} onClose={onClose} onDeleted={vi.fn()} />
      </QueryClientProvider>,
    );

    await screen.findByText('削除してよろしいですか？');
    await user.click(deleteButton());
    await waitFor(() => expect(service.deleteSubject).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.getByRole('button', { name: 'キャンセル' })).toBeDisabled());

    // ダイアログの外側（背景のクリックを受ける MUI の入れ物・role="presentation" のいちばん内側）を押す
    const outside = screen.getAllByRole('presentation').at(-1);
    expect(outside).toBeDefined();
    await user.click(outside as HTMLElement);

    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByRole('dialog')).toBeInTheDocument();
  });

  it('I753 TC-F09: 画像の参照で消せない（409）ときは、サーバーの文をトーストに出して閉じない', async () => {
    const user = userEvent.setup();
    service.getSubjectDeletionSummary.mockResolvedValue(summary(0, 0, 0));
    service.deleteSubject.mockRejectedValue({
      response: {
        status: 409,
        data: {
          error: {
            main_message: '操作を完了できません',
            sub_message: 'ほかの科目の問題がこの科目の画像を使っているため、削除できません',
            details: {},
          },
        },
      },
    });
    const { onDeleted } = mountDialog();

    await screen.findByText('削除してよろしいですか？');
    await user.click(deleteButton());

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith('ほかの科目の問題がこの科目の画像を使っているため、削除できません'),
    );
    expect(onDeleted).not.toHaveBeenCalled();
    expect(screen.getByRole('dialog')).toBeInTheDocument();
  });
});
