/**
 * いつものクイズ・苦手を優先を最後まで解いたときの結果のまとめ（I540・TC-10〜TC-16）
 * 最後の問題の後の「結果を見る」・回を終える要求・「クイズ完了！」の数・中断と終了は今のまま
 */
import type { Mock } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { BrowserRouter } from 'react-router-dom';
import QuizSessionPage from '../QuizSession';
import apiClient from '../../services/api';

vi.mock('../../services/api');

vi.mock('react-hot-toast', () => ({
  toast: {
    error: vi.fn(),
    success: vi.fn(),
  },
}));

const mockNavigate = vi.fn();
let mockSearch = 'subject=1';
let mockParams: Record<string, string> = {};
vi.mock('react-router-dom', async () => ({
  ...(await vi.importActual<typeof import('react-router-dom')>('react-router-dom')),
  useNavigate: () => mockNavigate,
  useParams: () => mockParams,
  useSearchParams: () => [new URLSearchParams(mockSearch)],
}));

const mockGet = apiClient.get as Mock;
const mockPost = apiClient.post as Mock;

const session = (overrides = {}) => ({
  id: 's1',
  subject: '1',
  mode: 'normal',
  total_problems: 2,
  answered_problems: 0,
  correct_answers: 0,
  is_active: true,
  started_at: new Date().toISOString(),
  ...overrides,
});

const problem = (id: string) => ({
  id,
  question_text: `問題 ${id} の文`,
  subject_name: 'テスト科目',
  difficulty: 'easy',
  problem_type: 'multiple_choice',
  total_problems_in_subject: 2,
  choices: [
    { id: `${id}-a`, text: '選択肢A' },
    { id: `${id}-b`, text: '選択肢B' },
  ],
});

const quizComplete = (completed: number, correct: number) => ({
  quiz_complete: true,
  total_problems: 2,
  completed_problems: completed,
  correct_answers: correct,
});

/** 1 問目は正解、2 問目は不正解として答えた後の応答 */
const answerResult = (answered: number, mode = 'normal') => ({
  is_correct: answered === 1,
  explanation: '解説',
  correct_choices: [],
  session: session({ mode, answered_problems: answered, correct_answers: 1 }),
});

const renderPage = () =>
  render(
    <BrowserRouter>
      <QuizSessionPage />
    </BrowserRouter>
  );

const answerCurrent = async () => {
  const user = userEvent.setup();
  await user.click(screen.getByLabelText('ア 選択肢A'));
  await user.click(screen.getByRole('button', { name: '回答する' }));
};

const endCalls = () => mockPost.mock.calls.filter(([url]) => String(url).endsWith('/end/'));

/** 2 問に答え、「結果を見る」を押すところまで進める */
const solveToTheEnd = async (mode = 'normal', endFails = false) => {
  const user = userEvent.setup();
  mockPost.mockImplementation((url: string) => {
    if (url === '/api/quiz/') return Promise.resolve({ data: session({ mode }) });
    if (url.endsWith('/end/')) {
      return endFails ? Promise.reject(new Error('network')) : Promise.resolve({ data: {} });
    }
    const answered = mockPost.mock.calls.filter(([u]) => u.endsWith('/submit_answer/')).length;
    return Promise.resolve({ data: answerResult(answered, mode) });
  });
  mockGet
    .mockResolvedValueOnce({ data: problem('p1') })
    .mockResolvedValueOnce({ data: problem('p2') })
    .mockResolvedValueOnce({ data: quizComplete(2, 1) });

  renderPage();

  expect(await screen.findByText('問題 p1 の文')).toBeInTheDocument();
  await answerCurrent();
  await user.click(await screen.findByRole('button', { name: '次の問題' }));
  expect(await screen.findByText('問題 p2 の文')).toBeInTheDocument();
  await answerCurrent();
  expect(await screen.findByRole('button', { name: '結果を見る' })).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: '次の問題' })).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: '結果を見る' }));
};

/** 完了の画面の数（正答率・正解・不正解・問題数）を確かめる */
const expectSummary = async (accuracy: string, correct: string, wrong: string, total: string) => {
  expect(await screen.findByText('クイズ完了！')).toBeInTheDocument();
  expect(screen.getByText(accuracy)).toBeInTheDocument();
  const valueOf = (label: string) => screen.getByText(label).previousElementSibling?.textContent;
  expect(valueOf('正解')).toBe(correct);
  expect(valueOf('不正解')).toBe(wrong);
  expect(valueOf('問題数')).toBe(total);
};

describe('クイズを最後まで解いたときの結果のまとめ', () => {
  beforeEach(() => {
    mockSearch = 'subject=1';
    mockParams = {};
  });

  it('TC-10: 最後の問題の後は「結果を見る」から回を終えて「クイズ完了！」の数を出す', async () => {
    await solveToTheEnd();

    await expectSummary('50%', '1', '1', '2');
    expect(endCalls()).toEqual([['/api/quiz/s1/end/']]);
    expect(screen.getByRole('button', { name: 'もう一度挑戦' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'ダッシュボードへ' })).toBeInTheDocument();
  });

  it('TC-11: 回を終える要求が失敗しても「クイズ完了！」を出す', async () => {
    await solveToTheEnd('normal', true);

    await expectSummary('50%', '1', '1', '2');
    await waitFor(() => expect(endCalls()).toHaveLength(1));
  });

  it('TC-12: 苦手を優先でも最後の問題の後は「結果を見る」から「クイズ完了！」へ', async () => {
    mockSearch = 'subject=1&mode=weak';

    await solveToTheEnd('weak');

    await expectSummary('50%', '1', '1', '2');
    expect(endCalls()).toEqual([['/api/quiz/s1/end/']]);
  });

  it('TC-13: 途中で終えた回の正答率と不正解の数は答えた数で出す', async () => {
    mockParams = { id: 's1' };
    mockGet.mockResolvedValueOnce({
      data: session({ total_problems: 10, answered_problems: 4, correct_answers: 3, is_active: false }),
    });

    renderPage();

    await expectSummary('75%', '3', '1', '10');
  });

  it('TC-14a: 答える前の「中断」はダッシュボードへ移るだけで回を終えない', async () => {
    const user = userEvent.setup();
    mockPost.mockResolvedValue({ data: session() });
    mockGet.mockResolvedValueOnce({ data: problem('p1') });

    renderPage();
    expect(await screen.findByText('問題 p1 の文')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '中断' }));

    expect(mockNavigate).toHaveBeenCalledWith('/dashboard');
    expect(endCalls()).toHaveLength(0);
  });

  it('TC-14b: 途中の問題の後は「次の問題」と「終了」で、「終了」は回を終えない', async () => {
    const user = userEvent.setup();
    mockPost.mockImplementation((url: string) => (
      url === '/api/quiz/'
        ? Promise.resolve({ data: session() })
        : Promise.resolve({ data: answerResult(1) })
    ));
    mockGet.mockResolvedValueOnce({ data: problem('p1') });

    renderPage();
    expect(await screen.findByText('問題 p1 の文')).toBeInTheDocument();
    await answerCurrent();

    expect(await screen.findByRole('button', { name: '次の問題' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '結果を見る' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '終了' }));
    expect(mockNavigate).toHaveBeenCalledWith('/dashboard');
    expect(endCalls()).toHaveLength(0);
  });

  it('TC-15: 完了の画面の「もう一度挑戦」は同じ科目で新しい回を始め、「ダッシュボードへ」は戻る', async () => {
    const user = userEvent.setup();
    await solveToTheEnd();
    await expectSummary('50%', '1', '1', '2');

    mockGet.mockResolvedValueOnce({ data: problem('p9') });
    await user.click(screen.getByRole('button', { name: 'もう一度挑戦' }));

    expect(await screen.findByText('問題 p9 の文')).toBeInTheDocument();
    const restart = mockPost.mock.calls.filter(([url]) => url === '/api/quiz/').at(-1);
    expect(restart?.[1]).toEqual({ subject: '1' });
    expect(restart?.[2]?.headers?.['Idempotency-Key']).toEqual(expect.any(String));
  });

  it('TC-15b: 完了の画面の「ダッシュボードへ」はダッシュボードへ移る', async () => {
    const user = userEvent.setup();
    mockParams = { id: 's1' };
    mockGet.mockResolvedValueOnce({
      data: session({ answered_problems: 2, correct_answers: 1, is_active: false }),
    });

    renderPage();
    await expectSummary('50%', '1', '1', '2');
    await user.click(screen.getByRole('button', { name: 'ダッシュボードへ' }));

    expect(mockNavigate).toHaveBeenCalledWith('/dashboard');
  });

  it('TC-16: 全部答えた有効な回を開き直すと、回を終えて「クイズ完了！」を出す', async () => {
    mockParams = { id: 's1' };
    mockPost.mockResolvedValue({ data: {} });
    mockGet
      .mockResolvedValueOnce({
        data: session({ answered_problems: 2, correct_answers: 2, is_active: true }),
      })
      .mockResolvedValueOnce({ data: quizComplete(2, 2) });

    renderPage();

    await expectSummary('100%', '2', '0', '2');
    expect(endCalls()).toEqual([['/api/quiz/s1/end/']]);
    expect(screen.queryByText(/問題 .* の文/)).not.toBeInTheDocument();
  });
});
