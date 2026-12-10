/**
 * 科目の追加・編集のダイアログ（I541・TC-F07・TC-F11）
 */
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AxiosError, AxiosHeaders, AxiosResponse } from 'axios';
import toast from 'react-hot-toast';
import SubjectFormDialog from '../SubjectFormDialog';

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
  toast: { error: vi.fn(), success: vi.fn() },
}));

const badRequest = (data: unknown) => {
  const config = { headers: new AxiosHeaders() };
  const response: AxiosResponse = { data, status: 400, statusText: 'Bad Request', headers: {}, config };
  return new AxiosError('Request failed with status code 400', 'ERR_BAD_REQUEST', config, null, response);
};

describe('SubjectFormDialog', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('TC-F07: 編集では今の値が入っていて、保存で変えた値を渡す', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <SubjectFormDialog
        open
        mode="edit"
        initialValues={{ name: '科目1', description: '説明' }}
        onClose={vi.fn()}
        onSubmit={onSubmit}
      />,
    );

    expect(screen.getByText('科目を編集')).toBeInTheDocument();
    const name = screen.getByRole('textbox', { name: /科目名/ });
    expect(name).toHaveValue('科目1');
    expect(screen.getByRole('textbox', { name: /説明/ })).toHaveValue('説明');

    await user.clear(name);
    await user.type(name, '科目1改');
    await user.click(screen.getByRole('button', { name: '保存' }));

    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    expect(onSubmit.mock.calls[0][0]).toEqual({ name: '科目1改', description: '説明' });
  });

  it('TC-F11: 保存が欄の誤り（同名）で失敗したら、科目名の欄の下に出してトーストは出さない', async () => {
    const user = userEvent.setup();
    const onSubmit = vi
      .fn()
      .mockRejectedValue(badRequest({ error: { details: { name: ['同名の科目が既に存在します'] } } }));
    render(
      <SubjectFormDialog
        open
        mode="edit"
        initialValues={{ name: '科目1', description: '' }}
        onClose={vi.fn()}
        onSubmit={onSubmit}
      />,
    );

    await user.click(screen.getByRole('button', { name: '保存' }));

    const name = screen.getByRole('textbox', { name: /科目名/ });
    await waitFor(() => expect(name).toHaveAccessibleDescription('同名の科目が既に存在します'));
    expect(name).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByText('科目を編集')).toBeInTheDocument();
    expect(toast.error).not.toHaveBeenCalled();
  });

  it('TC-F12: 保存の通信中は「キャンセル」・Esc で閉じられない', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockReturnValue(new Promise<void>(() => {}));
    const onClose = vi.fn();
    render(
      <SubjectFormDialog
        open
        mode="create"
        initialValues={{ name: '科目', description: '' }}
        onClose={onClose}
        onSubmit={onSubmit}
      />,
    );

    await user.click(screen.getByRole('button', { name: '保存' }));
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));

    await waitFor(() => expect(screen.getByRole('button', { name: 'キャンセル' })).toBeDisabled());
    await user.keyboard('{Escape}');
    expect(onClose).not.toHaveBeenCalled();
  });

  it('欄に当たらない失敗は、トーストに出す', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockRejectedValue(new Error('network'));
    render(
      <SubjectFormDialog
        open
        mode="create"
        initialValues={{ name: '科目', description: '' }}
        onClose={vi.fn()}
        onSubmit={onSubmit}
      />,
    );

    await user.click(screen.getByRole('button', { name: '保存' }));

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith('科目の追加に失敗しました'));
  });

  it('追加では題が「科目を追加」で、欄が空', () => {
    render(
      <SubjectFormDialog
        open
        mode="create"
        initialValues={{ name: '', description: '' }}
        onClose={vi.fn()}
        onSubmit={vi.fn()}
      />,
    );

    expect(screen.getByText('科目を追加')).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: /科目名/ })).toHaveValue('');
  });

  it('I753 TC-F06: 欄の誤りと欄に当たらない誤りが両方返ったら、欄の下とトーストの両方に出す', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockRejectedValue(
      badRequest({
        error: { details: { name: ['同名の科目が既に存在します'], non_field_errors: ['ほかの誤り'] } },
      }),
    );
    render(
      <SubjectFormDialog
        open
        mode="edit"
        initialValues={{ name: '科目1', description: '' }}
        onClose={vi.fn()}
        onSubmit={onSubmit}
      />,
    );

    await user.click(screen.getByRole('button', { name: '保存' }));

    expect(await screen.findByText('同名の科目が既に存在します')).toBeInTheDocument();
    expect(toast.error).toHaveBeenCalledTimes(1);
    expect(toast.error).toHaveBeenCalledWith('ほかの誤り');
  });

  it('I753 TC-F07: 保存の通信中は背景をクリックしても閉じない', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockReturnValue(new Promise<void>(() => {}));
    const onClose = vi.fn();
    render(
      <SubjectFormDialog
        open
        mode="create"
        initialValues={{ name: '科目', description: '' }}
        onClose={onClose}
        onSubmit={onSubmit}
      />,
    );

    await user.click(screen.getByRole('button', { name: '保存' }));
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.getByRole('button', { name: 'キャンセル' })).toBeDisabled());

    // ダイアログの外側（背景のクリックを受ける MUI の入れ物・role="presentation" のいちばん内側）を押す
    const outside = screen.getAllByRole('presentation').at(-1);
    expect(outside).toBeDefined();
    await user.click(outside as HTMLElement);

    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByRole('dialog')).toBeInTheDocument();
  });
});
