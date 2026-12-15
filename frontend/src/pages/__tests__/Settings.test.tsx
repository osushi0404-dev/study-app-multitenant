/**
 * 設定画面の項目名（I487・TC-17）と、保存のときの設定のキャッシュ（TC-10d・F7）
 * 裏側（UserSettingsSerializer）の名前で読み、同じ名前で保存する
 */
import type { Mock } from 'vitest';
import React from 'react';
import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import userEvent from '@testing-library/user-event';
import toast from 'react-hot-toast';
import Settings from '../Settings';
import apiClient from '../../services/api';
import SubjectService from '../../services/subjectService';

vi.mock('../../services/api');

// 「学ぶ科目」のカード（I494）の取得は、このファイルでは中身を見ない（TC-29 で置かれていることだけを見る）
vi.mock('../../services/subjectService', () => ({
  default: {
    getUserSubjects: vi.fn(),
    getAvailableSubjects: vi.fn(),
    updateUserSubjects: vi.fn(),
  },
}));

vi.mock('react-hot-toast', () => ({
  default: { error: vi.fn(), success: vi.fn() },
}));

// 「パスキー」の欄（I619）の中身は PasskeysCard のテストで見る。ここでは置き場所だけを見る（TC-23）
vi.mock('../../components/settings/PasskeysCard', () => ({
  default: () => <section data-testid="passkeys-card">パスキー</section>,
}));

// 「組織の情報」の欄（I678）の中身は OrganizationInfoCard のテストで見る。ここでは出し分けだけを見る（TC-14）
vi.mock('../../components/settings/OrganizationInfoCard', () => ({
  default: () => <section data-testid="organization-card"><h2>組織の情報</h2></section>,
}));

const DEFAULT_USER = { id: 'user-1', email: 'u@example.com', role: 'user', can_manage_members: false };
let mockUser = DEFAULT_USER;
vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ user: mockUser }),
}));

vi.mock('../../contexts/ThemeContext', () => ({
  useTheme: () => ({ darkMode: false, toggleDarkMode: vi.fn() }),
}));

vi.mock('../../contexts/NotificationContext', () => ({
  useNotifications: () => ({
    permission: 'default',
    isEnabled: false,
    requestPermission: vi.fn(),
    scheduleReminders: vi.fn(),
    testNotification: vi.fn(),
    activeRemindersCount: 0,
  }),
}));

const mockGet = apiClient.get as Mock;
const mockPatch = apiClient.patch as Mock;

const SAVED = {
  daily_study_goal_minutes: 45,
  study_reminders_enabled: false,
  reminder_time: '19:00:00',
  theme_preference: 'dark',
  notification_settings: { email: false, push: true, achievements: true, reminders: false },
};

// 取得のキャッシュ（React Query）の中で描く。QueryClient はテストごとに新しくする。
// 「学ぶ科目」のカードが URL のハッシュを読むので Router の中で描く（I494）
const renderSettings = (queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })) =>
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <Settings />
      </MemoryRouter>
    </QueryClientProvider>
  );

// 「組織の解約」の欄（I760）の中身は OrganizationDeletionCard のテストで見る。ここでは出し分けと置き場所だけを見る（TC-18）
vi.mock('../../components/settings/OrganizationDeletionCard', () => ({
  default: () => <section data-testid="organization-deletion-card">組織の解約の欄</section>,
}));

// 「退会」の欄（I759）の中身は WithdrawalCard のテストで見る。ここでは置き場所だけを見る（TC-22）
vi.mock('../../components/settings/WithdrawalCard', () => ({
  default: () => <section data-testid="withdrawal-card">退会の欄</section>,
}));

describe('Settings', () => {
  beforeEach(() => {
    // 各テストの前にモックの実装を決め直す（テストごとに同じ出発点にする）
    mockUser = DEFAULT_USER;
    (SubjectService.getUserSubjects as Mock).mockResolvedValue([]);
    (SubjectService.getAvailableSubjects as Mock).mockResolvedValue([]);
    mockGet.mockResolvedValue({ data: SAVED });
    mockPatch.mockImplementation((_url: string, body: object) =>
      Promise.resolve({ data: { ...SAVED, ...body } })
    );
  });

  it('TC-17: 裏側の項目名で読み、同じ名前で保存する', async () => {
    const user = userEvent.setup();
    renderSettings();

    const goal = await screen.findByLabelText('1日の学習目標時間（分）');
    expect(goal).toHaveValue(45);

    await user.clear(goal);
    await user.type(goal, '50');
    await user.click(screen.getByRole('button', { name: '保存' }));

    await waitFor(() => expect(mockPatch).toHaveBeenCalledTimes(1));
    const [url, body] = mockPatch.mock.calls[0];
    expect(url).toBe('/api/settings/');
    expect(body).toEqual({
      daily_study_goal_minutes: 50,
      study_reminders_enabled: false,
      reminder_time: '19:00',
      theme_preference: 'dark',
      notification_settings: { email: false, push: true, achievements: true, reminders: false },
    });
    expect(body).not.toHaveProperty('daily_study_goal');
    expect(body).not.toHaveProperty('study_reminder_enabled');
    expect(body).not.toHaveProperty('theme');
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('設定を保存しました'));
  });

  it('TC-10d: 保存すると、ダッシュボードが持つ設定のキャッシュを保存した値にする（古い目標で判定させない・F7）', async () => {
    const user = userEvent.setup();
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    // ダッシュボードで読んだ古い設定（目標 30 分）がキャッシュにある
    queryClient.setQueryData(['user-settings', 'user-1'], { ...SAVED, daily_study_goal_minutes: 30 });
    renderSettings(queryClient);

    const goal = await screen.findByLabelText('1日の学習目標時間（分）');
    await user.clear(goal);
    await user.type(goal, '60');
    await user.click(screen.getByRole('button', { name: '保存' }));
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('設定を保存しました'));

    // 取り直しを待たずに、キャッシュは保存の応答（60 分）になっている
    const cached = queryClient.getQueryData<{ daily_study_goal_minutes: number }>(['user-settings', 'user-1']);
    expect(cached?.daily_study_goal_minutes).toBe(60);
  });

  it('TC-10d（競合）: 保存の前に始まった設定の取得が後から古い値を返しても、キャッシュは保存した値のまま（F10）', async () => {
    const user = userEvent.setup();
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const key = ['user-settings', 'user-1'];
    queryClient.setQueryData(key, { ...SAVED, daily_study_goal_minutes: 30 });
    // ダッシュボードで始まった、まだ終わっていない設定の取得
    let resolveOld: (value: unknown) => void = () => {};
    const pendingFetch = queryClient
      .fetchQuery({ queryKey: key, queryFn: () => new Promise((resolve) => { resolveOld = resolve; }) })
      .catch(() => undefined);
    renderSettings(queryClient);

    const goal = await screen.findByLabelText('1日の学習目標時間（分）');
    await user.clear(goal);
    await user.type(goal, '60');
    await user.click(screen.getByRole('button', { name: '保存' }));
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('設定を保存しました'));

    // 古い取得の応答（30 分）が保存の後に届く
    resolveOld({ ...SAVED, daily_study_goal_minutes: 30 });
    await pendingFetch;

    const cached = queryClient.getQueryData<{ daily_study_goal_minutes: number }>(key);
    expect(cached?.daily_study_goal_minutes).toBe(60);
  });

  it('TC-29: 「学ぶ科目」のカードが置かれている（I494）', async () => {
    renderSettings();

    expect(await screen.findByRole('heading', { name: '学ぶ科目' })).toBeInTheDocument();
    expect(screen.getByTestId('learning-subjects-card')).toBeInTheDocument();
  });

  it('I619 TC-23: 「パスキー」の欄が「学習設定」の後・「学ぶ科目」の前にある', async () => {
    renderSettings();

    const studyForm = await screen.findByRole('form', { name: '学習設定' });
    const passkeys = screen.getByTestId('passkeys-card');
    const subjects = screen.getByTestId('learning-subjects-card');
    expect(studyForm.compareDocumentPosition(passkeys) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(passkeys.compareDocumentPosition(subjects) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('I759 TC-22: 「退会」の欄が画面のいちばん下（「学ぶ科目」と表示・通知の設定の後）にある', async () => {
    renderSettings();

    const subjects = await screen.findByTestId('learning-subjects-card');
    const withdrawal = screen.getByTestId('withdrawal-card');
    expect(subjects.compareDocumentPosition(withdrawal) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const cards = screen.getAllByRole('heading', { level: 2 });
    const lastCard = cards[cards.length - 1];
    expect(lastCard.compareDocumentPosition(withdrawal) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('TC-29b: 「学習設定」の form に名前があり、その中の「保存」だけを指せる。見出しは h1・各カード h2（I494）', async () => {
    renderSettings();

    const form = await screen.findByRole('form', { name: '学習設定' });
    expect(within(form).getByRole('button', { name: '保存' })).toBeInTheDocument();
    expect(within(form).queryByRole('button', { name: '学ぶ科目を保存' })).not.toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: '設定' })).toBeInTheDocument();
    for (const name of ['アカウント情報', '学習設定', '学ぶ科目', '表示設定', '通知設定']) {
      expect(screen.getByRole('heading', { level: 2, name })).toBeInTheDocument();
    }
  });

  it('I636 TC-15: StrictMode で 2 回走る読み込みの、遅れて届いた古い応答が入力を戻さない', async () => {
    const user = userEvent.setup();
    // 1 回目の取得（後片付けされる方）は解決を待たせ、2 回目はすぐ 30 で返す
    let resolveFirst: (value: { data: typeof SAVED }) => void = () => undefined;
    let settingsCalls = 0;
    mockGet.mockImplementation((url: string) => {
      if (url === '/api/settings/') {
        settingsCalls += 1;
        if (settingsCalls === 1) return new Promise((resolve) => { resolveFirst = resolve; });
        return Promise.resolve({ data: { ...SAVED, daily_study_goal_minutes: 30 } });
      }
      return Promise.resolve({ data: SAVED });
    });
    render(
      <React.StrictMode>
        <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
          <MemoryRouter>
            <Settings />
          </MemoryRouter>
        </QueryClientProvider>
      </React.StrictMode>
    );
    const goal = await screen.findByLabelText('1日の学習目標時間（分）');
    expect(goal).toHaveValue(30);
    expect(settingsCalls).toBe(2);
    await user.clear(goal);
    await user.type(goal, '45');
    expect(goal).toHaveValue(45);

    resolveFirst({ data: { ...SAVED, daily_study_goal_minutes: 50 } });
    // 古い応答が届いても、入力した 45 のまま（50 に戻らない）
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.getByLabelText('1日の学習目標時間（分）')).toHaveValue(45);
  });

  it('TC-14 (I678): 「組織の情報」は、組織の情報を直せる管理者（can_manage_members）にだけ出る', async () => {
    mockUser = { ...DEFAULT_USER, role: 'admin', can_manage_members: true };
    const { unmount } = renderSettings();
    expect(await screen.findByRole('heading', { name: '組織の情報' })).toBeInTheDocument();
    unmount();

    mockUser = { ...DEFAULT_USER, role: 'admin', can_manage_members: false };
    renderSettings();
    await screen.findByLabelText('1日の学習目標時間（分）');
    expect(screen.queryByRole('heading', { name: '組織の情報' })).not.toBeInTheDocument();
  });

  it('I760 TC-18: 「組織の解約」は組織を管理できる人にだけ、いちばん下の「退会」のすぐ上に出る', async () => {
    mockUser = { ...DEFAULT_USER, role: 'admin', can_manage_members: true };
    const { unmount } = renderSettings();
    const deletion = await screen.findByTestId('organization-deletion-card');
    // 本物の欄（見出し h2 がある）は全部「組織の解約」より前
    const headings = screen.getAllByRole('heading', { level: 2 });
    expect(headings.map((h) => h.textContent)).toContain('通知設定');
    for (const heading of headings) {
      expect(heading.compareDocumentPosition(deletion) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
    // 差し替えの欄（見出しの無いものを含む）を文書の順に並べると、最後の 2 つが「組織の解約」「退会」（間にほかの欄が無い）
    const cards = screen.getAllByTestId(/-card$/).map((el) => el.dataset.testid);
    expect(cards.slice(-2)).toEqual(['organization-deletion-card', 'withdrawal-card']);
    unmount();

    mockUser = { ...DEFAULT_USER, role: 'admin', can_manage_members: false };
    renderSettings();
    await screen.findByLabelText('1日の学習目標時間（分）');
    expect(screen.queryByTestId('organization-deletion-card')).not.toBeInTheDocument();
  });
});
