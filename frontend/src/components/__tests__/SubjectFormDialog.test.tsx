/**
 * 科目の追加・編集のダイアログ（I541・TC-F07）
 */
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import SubjectFormDialog from '../SubjectFormDialog';

describe('SubjectFormDialog', () => {
  it('TC-F07: 編集では今の値が入っていて、保存で変えた値を渡す', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(
      <SubjectFormDialog
        open
        mode="edit"
        initialValues={{ name: '科目1', description: '説明' }}
        saving={false}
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

  it('追加では題が「科目を追加」で、欄が空', () => {
    render(
      <SubjectFormDialog
        open
        mode="create"
        initialValues={{ name: '', description: '' }}
        saving={false}
        onClose={vi.fn()}
        onSubmit={vi.fn()}
      />,
    );

    expect(screen.getByText('科目を追加')).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: /科目名/ })).toHaveValue('');
  });
});
