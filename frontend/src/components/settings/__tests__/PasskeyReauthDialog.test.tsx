/**
 * 「本人の確認」のダイアログ（I619・TC-22）
 */
import type { Mock, Mocked } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AxiosError, AxiosHeaders } from 'axios';
import PasskeyReauthDialog from '../PasskeyReauthDialog';
import passkeyService, { getPasskeyAssertion } from '../../../services/passkey.service';

vi.mock('../../../services/passkey.service', () => ({
  default: { reauthWithPassword: vi.fn(), reauthOptions: vi.fn(), reauthWithPasskey: vi.fn() },
  getPasskeyAssertion: vi.fn(),
}));

const service = passkeyService as Mocked<typeof passkeyService>;
const mockAssertion = getPasskeyAssertion as Mock;
const TOKEN = { reauth_token: 'token-1', expires_in: 300 };

const badRequest = (subMessage: string) =>
  new AxiosError('failed', '400', undefined, undefined, {
    status: 400, statusText: '', headers: {}, config: { headers: new AxiosHeaders() },
    data: { error: { main_message: '入力内容にエラーがあります', sub_message: subMessage, details: {} } },
  });

const mount = (hasPasskeys: boolean) => {
  const onSuccess = vi.fn();
  const onCancel = vi.fn();
  render(<PasskeyReauthDialog open hasPasskeys={hasPasskeys} onSuccess={onSuccess} onCancel={onCancel} />);
  return { onSuccess, onCancel };
};

describe('PasskeyReauthDialog', () => {
  beforeEach(() => vi.clearAllMocks());

  it('TC-22a: パスキーが 0 個なら「パスキーで確かめる」は無く、パスワードで確かめる', async () => {
    const user = userEvent.setup();
    service.reauthWithPassword.mockResolvedValue(TOKEN);
    const { onSuccess } = mount(false);
    expect(screen.getByRole('dialog', { name: '本人の確認' })).toBeInTheDocument();
    expect(screen.getByText('続けるには、本人であることを確かめます')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'パスキーで確かめる' })).not.toBeInTheDocument();

    await user.type(screen.getByLabelText('パスワード'), 'secret');
    await user.click(screen.getByRole('button', { name: '確かめる' }));
    await waitFor(() => expect(onSuccess).toHaveBeenCalledWith(TOKEN));
    expect(service.reauthWithPassword).toHaveBeenCalledWith('secret');
  });

  it('TC-22b: パスキーがあれば「パスキーで確かめる」で options と assertion を使う', async () => {
    const user = userEvent.setup();
    service.reauthOptions.mockResolvedValue({ challenge_id: 'c-1', options: { challenge: 'abc' } });
    mockAssertion.mockResolvedValue({ id: 'cred' });
    service.reauthWithPasskey.mockResolvedValue(TOKEN);
    const { onSuccess } = mount(true);

    await user.click(screen.getByRole('button', { name: 'パスキーで確かめる' }));
    await waitFor(() => expect(onSuccess).toHaveBeenCalledWith(TOKEN));
    expect(service.reauthWithPasskey).toHaveBeenCalledWith('c-1', { id: 'cred' });
  });

  it('TC-22c: 誤ったパスワードは欄の下に理由を出し、入力を消さない', async () => {
    const user = userEvent.setup();
    service.reauthWithPassword.mockRejectedValue(badRequest('パスワードが正しくありません'));
    const { onSuccess } = mount(false);
    await user.type(screen.getByLabelText('パスワード'), 'wrong');
    await user.click(screen.getByRole('button', { name: '確かめる' }));
    expect(await screen.findByText('パスワードが正しくありません')).toBeInTheDocument();
    expect(screen.getByLabelText('パスワード')).toHaveValue('wrong');
    expect(onSuccess).not.toHaveBeenCalled();
  });

  it('TC-22d: Esc で閉じると取り消し（API を呼ばない）', async () => {
    const user = userEvent.setup();
    const { onCancel } = mount(true);
    await user.keyboard('{Escape}');
    await waitFor(() => expect(onCancel).toHaveBeenCalled());
    expect(service.reauthWithPassword).not.toHaveBeenCalled();
    expect(service.reauthOptions).not.toHaveBeenCalled();
  });
});
