/**
 * メンバー管理（I620・TC-20〜TC-23）
 * 一覧の 4 つの状態・自分の行・キャッシュのキー・発行と取り消し・リンクの表示・追加・パスキーの削除
 */
import type { Mock, Mocked } from 'vitest';
import React from 'react';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AxiosError, AxiosHeaders } from 'axios';
import toast from 'react-hot-toast';
import MemberManagement from '../MemberManagement';
import { credentialApi, memberService } from '../../services/member.service';
import passkeyService from '../../services/passkey.service';
import { Member } from '../../types/api';

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
}));

// QR の描き方はライブラリの責任。ここでは QR に入る値だけを確かめる
vi.mock('qrcode.react', () => ({
  QRCodeSVG: ({ value, ...rest }: { value: string; 'aria-label'?: string }) => (
    <svg data-testid="qr" data-value={value} aria-label={rest['aria-label']} />
  ),
}));

let mockUser: { id: string; role: string; can_manage_members: boolean; can_view_members?: boolean } = {
  id: 'viewer-1', role: 'admin', can_manage_members: true, can_view_members: true,
};
vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ user: mockUser }),
}));

const mockApi = {
  passkeys: vi.fn(),
  deletePasskey: vi.fn(),
  issueLink: vi.fn(),
  revokeLink: vi.fn(),
};
vi.mock('../../services/member.service', () => ({
  MEMBERS_BASE: '/api/members/',
  ADMIN_USERS_BASE: '/api/admin/users/',
  memberService: { list: vi.fn(), create: vi.fn(), remove: vi.fn(), changeRole: vi.fn() },
  credentialApi: vi.fn(() => mockApi),
}));

vi.mock('../../services/passkey.service', () => ({
  default: { list: vi.fn(), reauthWithPassword: vi.fn(), reauthOptions: vi.fn(), reauthWithPasskey: vi.fn() },
  createPasskeyCredential: vi.fn(),
  getPasskeyAssertion: vi.fn(),
}));

const members = memberService as Mocked<typeof memberService>;
const passkeys = passkeyService as Mocked<typeof passkeyService>;

const SELF: Member = {
  id: 'viewer-1', user_id: 'admin_self', email: 'admin_self@example.com', role: 'admin', is_active: true,
  last_login: null,
  created_at: '2026-11-01T00:00:00Z', passkey_count: 1, registration_link_expires_at: null, is_self: true,
};
const TARO: Member = { ...SELF, id: 'm-1', user_id: 'taro', role: 'user', passkey_count: 2, is_self: false };
const HANAKO: Member = {
  ...SELF, id: 'm-2', user_id: 'hanako', role: 'admin', passkey_count: 0, is_self: false,
  registration_link_expires_at: '2026-11-26T06:30:00Z',
};
const page = <T,>(results: T[]) => ({ count: results.length, next: null, previous: null, results });
const LINK = { url: 'http://localhost:3000/passkey-setup#token=abcdefghijklmnopqrstuvwxyz0123456789ABCDEFG', expires_at: '2026-11-26T06:30:00Z' };
const TOKEN = { reauth_token: 'reauth-1', expires_in: 300 };

const axiosError = (status: number, data: unknown = {}) =>
  new AxiosError('failed', String(status), undefined, undefined, {
    status, statusText: '', headers: {}, config: { headers: new AxiosHeaders() }, data,
  });

let queryClient: QueryClient;
const mountPage = () => {
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <MemberManagement />
    </QueryClientProvider>
  );
};

const confirmWithPassword = async () => {
  const user = userEvent.setup();
  const dialog = await screen.findByRole('dialog', { name: '本人の確認' });
  await user.type(within(dialog).getByLabelText('パスワード'), 'secret');
  await user.click(within(dialog).getByRole('button', { name: '確かめる' }));
};

const rowOf = (userId: string) =>
  screen.findByRole('row', { name: (accessibleName) => accessibleName.startsWith(`${userId} `) });

// 行の［その他の操作］（⋮）を開いて項目を選ぶ（I757 の［組織から外す］・I758 の役割の変更）
const moreButtonOf = async (userId: string) =>
  within(await rowOf(userId)).getByRole('button', { name: `${userId} さんのその他の操作` });
// メニューを開いて項目の名前を確かめ、Escape で閉じる
const chooseMenuItems = async (
  user: ReturnType<typeof userEvent.setup>, userId: string, check: (items: string[]) => void,
) => {
  await user.click(await moreButtonOf(userId));
  const menu = await screen.findByRole('menu');
  check(within(menu).getAllByRole('menuitem').map((item) => item.textContent ?? ''));
  await user.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('menu')).not.toBeInTheDocument());
};
const chooseFromMenu = async (user: ReturnType<typeof userEvent.setup>, userId: string, item: string) => {
  await user.click(await moreButtonOf(userId));
  await user.click(await screen.findByRole('menuitem', { name: item }));
};

const READ_ONLY_NOTE = 'このページは見るだけです。メンバーの学習の記録は表示されません。';

describe('MemberManagement', () => {
  beforeEach(() => {
    mockUser = { id: 'viewer-1', role: 'admin', can_manage_members: true, can_view_members: true };
    // 各テストの前に差し替えの中身を決め直す（テストごとに同じ出発点にする）
    (credentialApi as Mock).mockReturnValue(mockApi);
    members.list.mockResolvedValue(page([SELF, HANAKO, TARO]));
    passkeys.list.mockResolvedValue([]);
    passkeys.reauthWithPassword.mockResolvedValue(TOKEN);
    mockApi.issueLink.mockResolvedValue(LINK);
    mockApi.revokeLink.mockResolvedValue(undefined);
    mockApi.passkeys.mockResolvedValue(page([
      { id: 'pk-1', name: '会社の PC', created_at: '2026-11-20T00:00:00Z', last_used_at: null },
    ]));
    mockApi.deletePasskey.mockResolvedValue(undefined);
    members.remove.mockResolvedValue(undefined);
    members.changeRole.mockResolvedValue({ ...TARO, role: 'admin' });
  });

  // user-event 14 の userEvent.setup() は navigator.clipboard を自分の代わりの物に替える（読み取り専用）。
  // そのため setup() の後に、その代わりの物の writeText を差し替える
  const stubClipboardWrite = () => vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue(undefined);

  // ---------------------------------------------- I737 TC-12: 管理できる管理者 ----
  it('I737 TC-12: 管理できる管理者の見出しは「メンバー管理」のままで、見るだけの説明を出さない', async () => {
    mountPage();
    expect(screen.getByRole('heading', { level: 1, name: 'メンバー管理' })).toBeInTheDocument();
    expect(await screen.findByText('taro')).toBeInTheDocument();
    expect(screen.queryByText(READ_ONLY_NOTE)).not.toBeInTheDocument();
  });

  // ------------------------------------------------------------- TC-20 ----
  it('TC-20: 行の中身・自分の行・キャッシュのキーに見ている人が入る', async () => {
    mountPage();
    const taro = await rowOf('taro');
    expect(within(taro).getByText('メンバー')).toBeInTheDocument();
    expect(within(taro).getByText('2 個')).toBeInTheDocument();
    expect(within(taro).getByText('なし')).toBeInTheDocument();
    const hanako = await rowOf('hanako');
    expect(within(hanako).getByText('管理者')).toBeInTheDocument();
    expect(within(hanako).getByText('有効（15:30 まで）')).toBeInTheDocument();
    expect(within(hanako).getByRole('button', { name: 'リンクを取り消す' })).toBeInTheDocument();
    expect(within(taro).queryByRole('button', { name: 'リンクを取り消す' })).not.toBeInTheDocument();
    const self = await rowOf('admin_self');
    expect(within(self).getByText('（自分は操作できません）')).toBeInTheDocument();
    expect(within(self).queryByRole('button')).not.toBeInTheDocument();
    const keys = queryClient.getQueryCache().getAll().map((query) => query.queryKey);
    expect(keys).toContainEqual(['members', 'viewer-1', 1]);
  });

  it('TC-20: 読み込み中・失敗・空', async () => {
    members.list.mockReturnValue(new Promise(() => {}));
    mountPage();
    expect(await screen.findByLabelText('メンバーを読み込み中')).toBeInTheDocument();
  });

  it('TC-20: 失敗は再読み込みの操作を出す', async () => {
    const user = userEvent.setup();
    members.list.mockRejectedValueOnce(axiosError(500)).mockResolvedValue(page([TARO]));
    mountPage();
    expect(await screen.findByText('メンバーを読み込めませんでした')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '再読み込み' }));
    expect(await screen.findByText('taro')).toBeInTheDocument();
  });

  it('TC-20: 空', async () => {
    members.list.mockResolvedValue(page([]));
    mountPage();
    expect(await screen.findByText('メンバーはまだいません')).toBeInTheDocument();
  });

  it('I636 TC-10: メンバー管理を使えない管理者（無効・共有の personal の組織）には出さない', async () => {
    mockUser = { id: 'solo', role: 'admin', can_manage_members: false, can_view_members: false };
    mountPage();
    expect(screen.getByText('このページにアクセスする権限がありません')).toBeInTheDocument();
    expect(members.list).not.toHaveBeenCalled();
  });

  // --------------------------------------------- I734 TC-22: 見るだけの一覧 ----
  describe('I734 TC-22: 公式の組織の管理者（見るだけ）', () => {
    const SOLO: Member = { ...SELF, id: 'm-9', user_id: 'solo1', email: 'solo1@example.com', role: 'user', is_self: false };
    const NO_MAIL: Member = { ...SELF, id: 'm-8', user_id: 'nomail', email: null, role: 'user', is_self: false };
    // I737 TC-10: メールアドレスが空文字の人も「—」にする（F4）
    const EMPTY_MAIL: Member = { ...SELF, id: 'm-7', user_id: 'emptymail', email: '', role: 'user', is_self: false };

    beforeEach(() => {
      mockUser = { id: 'op-admin', role: 'admin', can_manage_members: false, can_view_members: true };
    });

    it('ユーザーID・メールアドレス・役割だけの表を出し、操作の入口を出さない', async () => {
      members.list.mockResolvedValue(page([SOLO, NO_MAIL, EMPTY_MAIL]));
      mountPage();
      // I737 TC-10: 見るだけのときは見出しを「メンバー一覧」にし、見るだけであることを説明する（F9）
      expect(screen.getByRole('heading', { level: 1, name: 'メンバー一覧' })).toBeInTheDocument();
      expect(screen.getByText(READ_ONLY_NOTE)).toBeInTheDocument();
      const table = await screen.findByRole('table', { name: 'メンバーの一覧' });
      const headers = within(table).getAllByRole('columnheader').map((cell) => cell.textContent);
      expect(headers).toEqual(['ユーザーID', 'メールアドレス', '役割']);
      expect(within(table).getByText('solo1@example.com')).toBeInTheDocument();
      expect(within(table).getAllByText('—')).toHaveLength(2);
      expect(screen.queryByRole('button', { name: 'メンバーを追加' })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: '登録用リンク' })).not.toBeInTheDocument();
      expect(within(table).queryByText('操作')).not.toBeInTheDocument();
    });

    it('読み込み中を出す', () => {
      members.list.mockReturnValue(new Promise(() => {}));
      mountPage();
      expect(screen.getByLabelText('メンバーを読み込み中')).toBeInTheDocument();
    });

    it('失敗（再読み込み）から 0 件の文へ', async () => {
      const user = userEvent.setup();
      members.list.mockReset();
      members.list.mockRejectedValueOnce(axiosError(500)).mockResolvedValueOnce(page([]));
      mountPage();
      const retry = await screen.findByRole('button', { name: '再読み込み' });
      expect(screen.getByText('メンバーを読み込めませんでした')).toBeInTheDocument();
      await user.click(retry);
      expect(await screen.findByText('メンバーはまだいません')).toBeInTheDocument();
    });
  });

  // ------------------------------------------------------------- TC-21 ----
  it('TC-21: 確認 → 本人確認 → リンクの表示（QR の値・期限・警告）→ コピー → 閉じると消える', async () => {
    const user = userEvent.setup();
    stubClipboardWrite();
    mountPage();
    const taro = await rowOf('taro');
    await user.click(within(taro).getByRole('button', { name: '登録用リンク' }));
    const confirm = await screen.findByRole('dialog', { name: '登録用リンクの発行' });
    expect(within(confirm).getByText('『taro』の登録用リンクを発行しますか？')).toBeInTheDocument();
    expect(within(confirm).getByText('今のパスキーはすべて使えなくなり、ログイン中の端末もログアウトされます。'))
      .toBeInTheDocument();
    await user.click(within(confirm).getByRole('button', { name: 'キャンセル' }));
    await waitFor(() => expect(screen.queryByRole('dialog', { name: '登録用リンクの発行' })).not.toBeInTheDocument());
    expect(mockApi.issueLink).not.toHaveBeenCalled();

    await user.click(within(taro).getByRole('button', { name: '登録用リンク' }));
    await user.click(within(await screen.findByRole('dialog', { name: '登録用リンクの発行' }))
      .getByRole('button', { name: '発行する' }));
    await confirmWithPassword();

    const dialog = await screen.findByRole('dialog', { name: '『taro』の登録用リンク' });
    expect(mockApi.issueLink).toHaveBeenCalledWith('reauth-1', 'm-1');
    expect(within(dialog).getByTestId('qr')).toHaveAttribute('data-value', LINK.url);
    expect(within(dialog).getByTestId('qr')).toHaveAttribute('aria-label', '登録用リンクの QR コード');
    expect(within(dialog).getByLabelText('リンク')).toHaveValue(LINK.url);
    expect(within(dialog).getByText('有効期限: 2026/11/26 15:30（1 時間・1 回だけ）')).toBeInTheDocument();
    expect(within(dialog).getByText('この画面を閉じると、リンクは二度と表示できません')).toBeInTheDocument();
    expect(toast.success).toHaveBeenCalledWith('登録用リンクを発行しました');

    await user.click(within(dialog).getByRole('button', { name: 'コピー' }));
    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledWith(LINK.url));
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('リンクをコピーしました'));

    await user.click(within(dialog).getByRole('button', { name: '閉じる' }));
    await waitFor(() => expect(screen.queryByDisplayValue(LINK.url)).not.toBeInTheDocument());
  });

  it('TC-21: コピーに失敗したら選んでコピーするよう案内する', async () => {
    const user = userEvent.setup();
    stubClipboardWrite().mockRejectedValue(new Error('denied'));
    mountPage();
    await user.click(within(await rowOf('taro')).getByRole('button', { name: '登録用リンク' }));
    await user.click(within(await screen.findByRole('dialog', { name: '登録用リンクの発行' }))
      .getByRole('button', { name: '発行する' }));
    await confirmWithPassword();
    const dialog = await screen.findByRole('dialog', { name: '『taro』の登録用リンク' });
    await user.click(within(dialog).getByRole('button', { name: 'コピー' }));
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith('コピーできませんでした。リンクを選んでコピーしてください'));
  });

  it('TC-21: リンクの取り消し', async () => {
    const user = userEvent.setup();
    mountPage();
    await user.click(within(await rowOf('hanako')).getByRole('button', { name: 'リンクを取り消す' }));
    const confirm = await screen.findByRole('dialog', { name: '登録用リンクの取り消し' });
    expect(within(confirm).getByText('『hanako』の登録用リンクを取り消しますか？')).toBeInTheDocument();
    await user.click(within(confirm).getByRole('button', { name: '取り消す' }));
    await confirmWithPassword();
    await waitFor(() => expect(mockApi.revokeLink).toHaveBeenCalledWith('reauth-1', 'm-2'));
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('登録用リンクを取り消しました'));
  });

  it('TC-21: 発行の 400 はサーバーの文を出す', async () => {
    const user = userEvent.setup();
    mockApi.issueLink.mockRejectedValue(axiosError(400, {
      error: { main_message: '入力内容にエラーがあります', sub_message: '無効の利用者には発行できません', details: {} },
    }));
    mountPage();
    await user.click(within(await rowOf('taro')).getByRole('button', { name: '登録用リンク' }));
    await user.click(within(await screen.findByRole('dialog', { name: '登録用リンクの発行' }))
      .getByRole('button', { name: '発行する' }));
    await confirmWithPassword();
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith('無効の利用者には発行できません'));
  });

  // ------------------------------------------------------------- TC-22 ----
  it('TC-22: 追加の欄の検証', async () => {
    const user = userEvent.setup();
    mountPage();
    await user.click(await screen.findByRole('button', { name: 'メンバーを追加' }));
    const dialog = await screen.findByRole('dialog', { name: 'メンバーを追加' });
    const input = within(dialog).getByLabelText('ユーザーID');
    await user.click(input);
    await user.tab();
    expect(await within(dialog).findByText('ユーザーIDを入力してください')).toBeInTheDocument();
    await user.type(input, 'ab');
    expect(await within(dialog).findByText('3文字以上で入力してください')).toBeInTheDocument();
    await user.clear(input);
    await user.type(input, 'bad-id');
    expect(await within(dialog).findByText('半角英数字とアンダースコアのみ使用できます')).toBeInTheDocument();
    expect(members.create).not.toHaveBeenCalled();
  });

  it('TC-22: サーバーの誤りは欄の下に出る', async () => {
    const user = userEvent.setup();
    members.create.mockRejectedValue(axiosError(400, {
      error: { main_message: '入力内容にエラーがあります', sub_message: 'このユーザーIDは既に使用されています', details: {} },
    }));
    mountPage();
    await user.click(await screen.findByRole('button', { name: 'メンバーを追加' }));
    const dialog = await screen.findByRole('dialog', { name: 'メンバーを追加' });
    await user.type(within(dialog).getByLabelText('ユーザーID'), 'taro');
    await user.click(within(dialog).getByRole('button', { name: '追加してリンクを発行' }));
    expect(await within(dialog).findByText('このユーザーIDは既に使用されています')).toBeInTheDocument();
  });

  it('TC-22: 追加 → 本人確認 → 発行 → リンクの表示（追加した人が今のページに無くても・F1）', async () => {
    const user = userEvent.setup();
    const NEW: Member = { ...TARO, id: 'm-9', user_id: 'zzz_member', passkey_count: 0 };
    members.create.mockResolvedValue(NEW);
    // 追加した人は別のページに載る（今のページの一覧には出てこない）
    members.list.mockResolvedValue(page([SELF, TARO]));
    mountPage();
    await user.click(await screen.findByRole('button', { name: 'メンバーを追加' }));
    const dialog = await screen.findByRole('dialog', { name: 'メンバーを追加' });
    await user.type(within(dialog).getByLabelText('ユーザーID'), 'zzz_member');
    await user.click(within(dialog).getByRole('button', { name: '追加してリンクを発行' }));
    await waitFor(() => expect(members.create).toHaveBeenCalledWith('zzz_member'));
    await confirmWithPassword();
    expect(await screen.findByRole('dialog', { name: '『zzz_member』の登録用リンク' })).toBeInTheDocument();
    expect(screen.queryByText('zzz_member', { selector: 'td' })).not.toBeInTheDocument();
    expect(mockApi.issueLink).toHaveBeenCalledWith('reauth-1', 'm-9');
  });

  // ------------------------------------------------------- I636 TC-09（F8） ----
  it('I636 TC-09: 行の発行のダイアログは、閉じる間も中身を残し、閉じ終わったら値を捨てる', async () => {
    const user = userEvent.setup();
    mountPage();
    await user.click(within(await rowOf('taro')).getByRole('button', { name: '登録用リンク' }));
    await user.click(within(await screen.findByRole('dialog', { name: '登録用リンクの発行' }))
      .getByRole('button', { name: '発行する' }));
    await confirmWithPassword();
    const dialog = await screen.findByRole('dialog', { name: '『taro』の登録用リンク' });
    // fireEvent は act の中で動くので、押した後の描き直しが終わってから確かめられる（閉じるアニメーションは終わる前）
    fireEvent.click(within(dialog).getByRole('button', { name: '閉じる' }));
    // 閉じるアニメーションの間（閉じ終わる前）も、見出しとリンクの欄が残る
    expect(screen.getByText('『taro』の登録用リンク')).toBeInTheDocument();
    expect(screen.getByDisplayValue(LINK.url)).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText('『taro』の登録用リンク')).not.toBeInTheDocument());
    expect(screen.queryByDisplayValue(LINK.url)).not.toBeInTheDocument();
  });

  it('I636 TC-09: 追加の流れの発行の間は、その人の［登録用リンク］と［メンバーを追加］を押せず、発行は 1 回', async () => {
    const user = userEvent.setup();
    const NEW: Member = { ...TARO, id: 'm-9', user_id: 'zzz_member', passkey_count: 0 };
    members.create.mockResolvedValue(NEW);
    members.list.mockResolvedValueOnce(page([SELF, TARO])).mockResolvedValue(page([SELF, TARO, NEW]));
    let resolveIssue: (link: typeof LINK) => void = () => undefined;
    mockApi.issueLink.mockReturnValue(new Promise((resolve) => { resolveIssue = resolve; }));
    mountPage();
    await user.click(await screen.findByRole('button', { name: 'メンバーを追加' }));
    const add = await screen.findByRole('dialog', { name: 'メンバーを追加' });
    await user.type(within(add).getByLabelText('ユーザーID'), 'zzz_member');
    await user.click(within(add).getByRole('button', { name: '追加してリンクを発行' }));
    await confirmWithPassword();
    await waitFor(() => expect(mockApi.issueLink).toHaveBeenCalledTimes(1));
    const row = await rowOf('zzz_member');
    expect(within(row).getByRole('button', { name: '登録用リンク' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'メンバーを追加' })).toBeDisabled();

    resolveIssue(LINK);
    const dialog = await screen.findByRole('dialog', { name: '『zzz_member』の登録用リンク' });
    expect(mockApi.issueLink).toHaveBeenCalledTimes(1);
    // ダイアログの裏（aria-hidden）にあるので hidden を付けて探す
    await waitFor(() => expect(screen.getByRole('button', { name: 'メンバーを追加', hidden: true })).toBeEnabled());

    // 閉じる間も見出しが『』にならない
    fireEvent.click(within(dialog).getByRole('button', { name: '閉じる' }));
    expect(screen.getByText('『zzz_member』の登録用リンク')).toBeInTheDocument();
    expect(screen.queryByText('『』の登録用リンク')).not.toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText('『zzz_member』の登録用リンク')).not.toBeInTheDocument());
  });

  // ------------------------------------------------------ I636 TC-11（F12） ----
  it('I636 TC-11: 表の中では操作のボタンを横に並べ、ユーザー ID の欄は最小の幅を持つ', async () => {
    mountPage();
    const taro = await rowOf('taro');
    expect(within(taro).getByRole('group', { name: '『taro』の操作' })).toHaveStyle({ flexWrap: 'nowrap' });
    expect(within(taro).getByText('taro')).toHaveStyle({ minWidth: '120px' });
    expect(screen.getByRole('region', { name: 'メンバーの一覧の表（横に動かせます）' })).toHaveAttribute('tabindex', '0');
  });

  // ------------------------------------------------------------- TC-23 ----
  it('TC-23: パスキーの一覧と削除（確認 → 本人確認）', async () => {
    const user = userEvent.setup();
    mountPage();
    await user.click(within(await rowOf('taro')).getByRole('button', { name: 'パスキー' }));
    const dialog = await screen.findByRole('dialog', { name: '『taro』のパスキー' });
    expect(await within(dialog).findByText('会社の PC')).toBeInTheDocument();
    expect(within(dialog).getByText('最後に使った日 まだ使っていません')).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: '『会社の PC』を削除' }));
    const confirm = await screen.findByRole('dialog', { name: 'パスキーの削除' });
    expect(within(confirm).getByText('『会社の PC』を削除しますか？このパスキーではログインできなくなります'))
      .toBeInTheDocument();
    await user.click(within(confirm).getByRole('button', { name: '削除' }));
    await confirmWithPassword();
    await waitFor(() => expect(mockApi.deletePasskey).toHaveBeenCalledWith('reauth-1', 'm-1', 'pk-1'));
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('パスキーを削除しました'));
    expect(credentialApi).toHaveBeenCalledWith('/api/members/');
    const keys = queryClient.getQueryCache().getAll().map((query) => query.queryKey);
    expect(keys).toContainEqual(['member-passkeys', 'viewer-1', '/api/members/', 'm-1']);
  });

  it('TC-23: パスキーの一覧が空', async () => {
    const user = userEvent.setup();
    mockApi.passkeys.mockResolvedValue(page([]));
    mountPage();
    await user.click(within(await rowOf('taro')).getByRole('button', { name: 'パスキー' }));
    const dialog = await screen.findByRole('dialog', { name: '『taro』のパスキー' });
    expect(await within(dialog).findByText('パスキーはまだありません')).toBeInTheDocument();
  });

  // ------------------------------------------------- I757: 組織から外す ----
  describe('I757: 組織から外す', () => {
    const REMOVE_TITLE = 'taro さんを組織から外しますか？';
    const REMOVE_BODY = 'この人のアカウントと学習の記録が消えます。元に戻せません。作った科目と問題は組織に残ります。';

    it('TC-12: 自分以外の行の［その他の操作］に［組織から外す］を出し、自分の行には［その他の操作］を出さない', async () => {
      const user = userEvent.setup();
      mountPage();
      for (const userId of ['taro', 'hanako']) {
        expect(within(await rowOf(userId)).queryByRole('button', { name: '外す' })).not.toBeInTheDocument();
        await chooseMenuItems(user, userId, (items) => expect(items).toContain('組織から外す'));
      }
      const self = await rowOf('admin_self');
      expect(within(self).queryByRole('button', { name: /その他の操作/ })).not.toBeInTheDocument();
      expect(within(self).getByText('（自分は操作できません）')).toBeInTheDocument();
    });

    it('TC-13: 確認 → 本人確認 → 外す → 知らせ・一覧の読み直し', async () => {
      const user = userEvent.setup();
      mountPage();
      await chooseFromMenu(user, 'taro', '組織から外す');
      const dialog = await screen.findByRole('dialog', { name: REMOVE_TITLE });
      expect(within(dialog).getByText(REMOVE_BODY)).toBeInTheDocument();
      expect(within(dialog).getByRole('button', { name: 'やめる' })).toBeInTheDocument();
      const listCalls = members.list.mock.calls.length;
      await user.click(within(dialog).getByRole('button', { name: '外す' }));
      await confirmWithPassword();
      await waitFor(() => expect(members.remove).toHaveBeenCalledWith('reauth-1', 'm-1'));
      expect(members.remove).toHaveBeenCalledTimes(1);
      await waitFor(() => expect(toast.success).toHaveBeenCalledWith('taro さんを組織から外しました'));
      await waitFor(() => expect(members.list.mock.calls.length).toBeGreaterThan(listCalls));
    });

    it('TC-14: ［やめる］では何もしない', async () => {
      const user = userEvent.setup();
      mountPage();
      await chooseFromMenu(user, 'taro', '組織から外す');
      const dialog = await screen.findByRole('dialog', { name: REMOVE_TITLE });
      await user.click(within(dialog).getByRole('button', { name: 'やめる' }));
      await waitFor(() => expect(screen.queryByRole('dialog', { name: REMOVE_TITLE })).not.toBeInTheDocument());
      expect(screen.queryByRole('dialog', { name: '本人の確認' })).not.toBeInTheDocument();
      expect(members.remove).not.toHaveBeenCalled();
    });

    it('TC-15: サーバーの 400 はその文を出す', async () => {
      const user = userEvent.setup();
      const SELF_TEXT = '自分あてには操作できません。ほかの管理者か運営に依頼してください';
      members.remove.mockRejectedValueOnce(axiosError(400, { error: { sub_message: SELF_TEXT } }));
      mountPage();
      await chooseFromMenu(user, 'taro', '組織から外す');
      await user.click(within(await screen.findByRole('dialog', { name: REMOVE_TITLE })).getByRole('button', { name: '外す' }));
      await confirmWithPassword();
      await waitFor(() => expect(toast.error).toHaveBeenCalledWith(SELF_TEXT));
      expect(toast.success).not.toHaveBeenCalled();
    });

    // 本人確認の印は画面の中で使い回すので、取り消しは新しい画面（印の無い状態）で確かめる
    it('TC-15: 本人確認を取り消すと何もしない', async () => {
      const user = userEvent.setup();
      mountPage();
      await chooseFromMenu(user, 'taro', '組織から外す');
      await user.click(within(await screen.findByRole('dialog', { name: REMOVE_TITLE })).getByRole('button', { name: '外す' }));
      const reauthDialog = await screen.findByRole('dialog', { name: '本人の確認' });
      await user.click(within(reauthDialog).getByRole('button', { name: 'キャンセル' }));
      await waitFor(() => expect(screen.queryByRole('dialog', { name: '本人の確認' })).not.toBeInTheDocument());
      expect(members.remove).not.toHaveBeenCalled();
      expect(toast.error).not.toHaveBeenCalled();
    });
  });

  // ------------------------------------- I758: 管理者にする・メンバーに戻す ----
  describe('I758: 管理者にする・メンバーに戻す', () => {
    const PROMOTE_TITLE = 'taro さんを管理者にしますか？';
    const PROMOTE_BODY = '管理者は、問題・科目・メンバーを管理できます。ほかの人を組織から外すこともできます。';
    const DEMOTE_TITLE = 'hanako さんをメンバーに戻しますか？';
    const DEMOTE_BODY = '問題・科目・メンバーの管理ができなくなります。アカウントと学習の記録はそのまま残ります。';

    it('TC-12: 役割でメニューの項目を出し分け、［組織から外す］を最後に置く。自分の行には出さない', async () => {
      const user = userEvent.setup();
      mountPage();
      for (const label of ['管理者にする', 'メンバーに戻す', '外す']) {
        expect(within(await rowOf('taro')).queryByRole('button', { name: label })).not.toBeInTheDocument();
      }
      await chooseMenuItems(user, 'taro', (items) => expect(items).toEqual(['管理者にする', '組織から外す']));
      await chooseMenuItems(user, 'hanako', (items) => expect(items).toEqual(['メンバーに戻す', '組織から外す']));
      const self = await rowOf('admin_self');
      expect(within(self).queryByRole('button', { name: /その他の操作/ })).not.toBeInTheDocument();
      expect(within(self).getByText('（自分は操作できません）')).toBeInTheDocument();
    });

    it('TC-13: 管理者にする: 確認 → 本人確認 → 変更 → 知らせ・一覧の読み直し', async () => {
      const user = userEvent.setup();
      mountPage();
      await chooseFromMenu(user, 'taro', '管理者にする');
      const dialog = await screen.findByRole('dialog', { name: PROMOTE_TITLE });
      expect(within(dialog).getByText(PROMOTE_BODY)).toBeInTheDocument();
      expect(within(dialog).getByRole('button', { name: 'やめる' })).toBeInTheDocument();
      const listCalls = members.list.mock.calls.length;
      await user.click(within(dialog).getByRole('button', { name: '管理者にする' }));
      await confirmWithPassword();
      await waitFor(() => expect(members.changeRole).toHaveBeenCalledWith('reauth-1', 'm-1', 'admin'));
      expect(members.changeRole).toHaveBeenCalledTimes(1);
      await waitFor(() => expect(toast.success).toHaveBeenCalledWith('taro さんを管理者にしました'));
      await waitFor(() => expect(members.list.mock.calls.length).toBeGreaterThan(listCalls));
    });

    it('TC-13b: メンバーに戻す: 確認 → 本人確認 → 変更 → 知らせ', async () => {
      const user = userEvent.setup();
      members.changeRole.mockResolvedValueOnce({ ...HANAKO, role: 'user' });
      mountPage();
      await chooseFromMenu(user, 'hanako', 'メンバーに戻す');
      const dialog = await screen.findByRole('dialog', { name: DEMOTE_TITLE });
      expect(within(dialog).getByText(DEMOTE_BODY)).toBeInTheDocument();
      await user.click(within(dialog).getByRole('button', { name: 'メンバーに戻す' }));
      await confirmWithPassword();
      await waitFor(() => expect(members.changeRole).toHaveBeenCalledWith('reauth-1', 'm-2', 'user'));
      await waitFor(() => expect(toast.success).toHaveBeenCalledWith('hanako さんをメンバーに戻しました'));
    });

    it('TC-14: ［やめる］では何もしない', async () => {
      const user = userEvent.setup();
      mountPage();
      await chooseFromMenu(user, 'taro', '管理者にする');
      const dialog = await screen.findByRole('dialog', { name: PROMOTE_TITLE });
      await user.click(within(dialog).getByRole('button', { name: 'やめる' }));
      await waitFor(() => expect(screen.queryByRole('dialog', { name: PROMOTE_TITLE })).not.toBeInTheDocument());
      expect(screen.queryByRole('dialog', { name: '本人の確認' })).not.toBeInTheDocument();
      expect(members.changeRole).not.toHaveBeenCalled();
      await waitFor(async () => expect(await moreButtonOf('taro')).toHaveFocus());
    });

    it('TC-15: サーバーの 400 はその文を出す', async () => {
      const user = userEvent.setup();
      const SELF_TEXT = '自分あてには操作できません。ほかの管理者か運営に依頼してください';
      members.changeRole.mockRejectedValueOnce(axiosError(400, { error: { sub_message: SELF_TEXT } }));
      mountPage();
      await chooseFromMenu(user, 'taro', '管理者にする');
      await user.click(within(await screen.findByRole('dialog', { name: PROMOTE_TITLE }))
        .getByRole('button', { name: '管理者にする' }));
      await confirmWithPassword();
      await waitFor(() => expect(toast.error).toHaveBeenCalledWith(SELF_TEXT));
      expect(toast.success).not.toHaveBeenCalled();
    });

    it('TC-15: 本人確認を取り消すと何もしない', async () => {
      const user = userEvent.setup();
      mountPage();
      await chooseFromMenu(user, 'taro', '管理者にする');
      await user.click(within(await screen.findByRole('dialog', { name: PROMOTE_TITLE }))
        .getByRole('button', { name: '管理者にする' }));
      const reauthDialog = await screen.findByRole('dialog', { name: '本人の確認' });
      await user.click(within(reauthDialog).getByRole('button', { name: 'キャンセル' }));
      await waitFor(() => expect(screen.queryByRole('dialog', { name: '本人の確認' })).not.toBeInTheDocument());
      expect(members.changeRole).not.toHaveBeenCalled();
      expect(toast.error).not.toHaveBeenCalled();
    });

    it('TC-16: 知らせはサーバーの応答の役割で決める（レビュー F3）', async () => {
      const user = userEvent.setup();
      members.changeRole.mockResolvedValueOnce({ ...TARO, role: 'user' });
      mountPage();
      await chooseFromMenu(user, 'taro', '管理者にする');
      await user.click(within(await screen.findByRole('dialog', { name: PROMOTE_TITLE }))
        .getByRole('button', { name: '管理者にする' }));
      await confirmWithPassword();
      await waitFor(() => expect(toast.success).toHaveBeenCalledWith('taro さんをメンバーに戻しました'));
      expect(toast.success).not.toHaveBeenCalledWith('taro さんを管理者にしました');
    });

    it('TC-17: 処理の間はメニューの項目だけを押せなくし、フォーカスは［その他の操作］に戻る', async () => {
      const user = userEvent.setup();
      let finish: (member: Member) => void = () => undefined;
      members.changeRole.mockImplementationOnce(() => new Promise<Member>((resolve) => { finish = resolve; }));
      mountPage();
      await chooseFromMenu(user, 'taro', '管理者にする');
      await user.click(within(await screen.findByRole('dialog', { name: PROMOTE_TITLE }))
        .getByRole('button', { name: '管理者にする' }));
      await confirmWithPassword();
      await waitFor(() => expect(members.changeRole).toHaveBeenCalledTimes(1));
      const more = await moreButtonOf('taro');
      await waitFor(() => expect(more).toHaveFocus());
      expect(more).toBeEnabled();
      await user.click(more);
      expect(await screen.findByRole('menuitem', { name: '管理者にする' })).toHaveAttribute('aria-disabled', 'true');
      await user.keyboard('{Escape}');
      finish({ ...TARO, role: 'admin' });
      await waitFor(() => expect(toast.success).toHaveBeenCalledWith('taro さんを管理者にしました'));
    });
  });
});
