/**
 * QuizSessionコンポーネントのテスト
 * イシュー#026: クイズ機能バグ修正のためのテスト
 */
import type { Mock } from 'vitest';
import { render, screen, waitFor, fireEvent, within, getDefaultNormalizer } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import QuizSessionPage from '../QuizSession';
import apiClient from '../../services/api';
import { toast } from 'react-hot-toast';

// APIクライアントのモック
vi.mock('../../services/api');

// 画像の取得はしない（フックを差し替え、渡された API の URL を src に出す・I587）
vi.mock('../../hooks/useMediaImage');

// react-hot-toastのモック
vi.mock('react-hot-toast', () => ({
  toast: {
    error: vi.fn(),
    success: vi.fn(),
  },
}));

// react-router-domのモック
const mockNavigate = vi.fn();
vi.mock('react-router-dom', async () => ({
  ...(await vi.importActual<typeof import('react-router-dom')>('react-router-dom')),
  useNavigate: () => mockNavigate,
  useParams: () => ({ id: 'test-session-id' }),
  // 既存セッションの URL（/quiz/<id>）には ?subject が付かない（アプリ内の遷移は /quiz?subject= だけ）
  useSearchParams: () => [new URLSearchParams('')],
}));

describe('QuizSession Component', () => {
  const mockSession = {
    id: 'test-session-id',
    subject: '1',
    total_problems: 10,
    answered_problems: 0,
    correct_answers: 0,
    is_active: true,
    started_at: new Date().toISOString(),
  };

  const mockProblem = {
    id: 'problem-1',
    question_text: 'テスト問題文',
    subject_name: 'テスト科目',
    difficulty: 'easy' as const,
    problem_type: 'single_choice' as const,
    total_problems_in_subject: 10,
    choices: [
      { id: 'choice-1', text: '選択肢1', is_correct: true },
      { id: 'choice-2', text: '選択肢2', is_correct: false },
    ],
  };


  it('問題文が正しく表示される（バグ修正の検証）', async () => {
    // モックAPIレスポンスの設定
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockSession,
    });
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockProblem,
    });

    render(
      <BrowserRouter>
        <QuizSessionPage />
      </BrowserRouter>
    );

    // 問題文が表示されるまで待機
    await waitFor(() => {
      expect(screen.getByText('テスト問題文')).toBeInTheDocument();
    });
  });

  it('問題番号が正しく表示される（バグ修正の検証）', async () => {
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockSession,
    });
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockProblem,
    });

    render(
      <BrowserRouter>
        <QuizSessionPage />
      </BrowserRouter>
    );

    // 問題番号が正しく表示される（NaNでない）
    await waitFor(() => {
      expect(screen.getByText(/問題 1 \/ 10/)).toBeInTheDocument();
    });
    const progressText = screen.getByText(/問題 1 \/ 10/);
    // NaNが含まれていないことを確認
    expect(progressText.textContent).not.toContain('NaN');
  });

  it('単一選択問題で選択肢をクリックすると即座に回答が送信される（UX改善の検証）', async () => {
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockSession,
    });
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockProblem,
    });
    (apiClient.post as Mock).mockResolvedValueOnce({
      data: {
        is_correct: true,
        explanation: 'テスト解説',
      },
    });

    render(
      <BrowserRouter>
        <QuizSessionPage />
      </BrowserRouter>
    );

    // 問題が読み込まれるまで待機
    await waitFor(() => {
      expect(screen.getByText('テスト問題文')).toBeInTheDocument();
    });

    // 選択肢をクリック
    const choice1 = screen.getByLabelText('ア 選択肢1');
    fireEvent.click(choice1);

    // 即座に回答が送信されることを確認
    await waitFor(() => {
      expect(apiClient.post).toHaveBeenCalledWith(
        expect.stringContaining('/submit_answer/'),
        expect.objectContaining({
          problem_id: 'problem-1',
          selected_choice_ids: ['choice-1'],
        }),
        { skipErrorToast: true }
      );
    });
  });

  it('TC-F14: 次の問題の取得と答えの送信は共通の通知を止める（画面が失敗の知らせを必ず 1 つ出す・I753）', async () => {
    (apiClient.get as Mock)
      .mockResolvedValueOnce({ data: mockSession })
      .mockResolvedValueOnce({ data: mockProblem });
    (apiClient.post as Mock).mockResolvedValueOnce({
      data: { is_correct: true, explanation: 'テスト解説' },
    });

    render(
      <BrowserRouter>
        <QuizSessionPage />
      </BrowserRouter>
    );
    expect(await screen.findByText('テスト問題文')).toBeInTheDocument();
    expect(apiClient.get).toHaveBeenCalledWith('/api/quiz/test-session-id/next_problem/', {
      skipErrorToast: true,
    });

    fireEvent.click(screen.getByLabelText('ア 選択肢1'));
    await waitFor(() =>
      expect(apiClient.post).toHaveBeenCalledWith(
        '/api/quiz/test-session-id/submit_answer/',
        expect.objectContaining({ problem_id: 'problem-1' }),
        { skipErrorToast: true },
      ),
    );
  });

  describe('I753: クイズの途中で科目が消されたとき', () => {
    const notFound = () => Object.assign(new Error('Request failed with status code 404'), {
      isAxiosError: true,
      response: { status: 404, data: { error: { main_message: 'リソースが見つかりません' } } },
    });

    it('TC-F10: 回答の送信が 404 で、回の取り直しも 404 なら、削除の知らせを出してダッシュボードへ戻る', async () => {
      (apiClient.get as Mock)
        .mockResolvedValueOnce({ data: mockSession })
        .mockResolvedValueOnce({ data: mockProblem })
        .mockRejectedValueOnce(notFound());
      (apiClient.post as Mock).mockRejectedValueOnce(notFound());

      render(
        <BrowserRouter>
          <QuizSessionPage />
        </BrowserRouter>
      );
      expect(await screen.findByText('テスト問題文')).toBeInTheDocument();
      fireEvent.click(screen.getByLabelText('ア 選択肢1'));

      await waitFor(() =>
        expect(toast.error).toHaveBeenCalledWith('この科目は削除されたため、クイズを続けられません'),
      );
      expect(toast.error).not.toHaveBeenCalledWith('回答の送信に失敗しました');
      expect(apiClient.get).toHaveBeenLastCalledWith('/api/quiz/test-session-id/', { skipErrorToast: true });
      expect(mockNavigate).toHaveBeenCalledWith('/dashboard');
    });

    it('TC-F10: 次の問題の取得が 404 で、回の取り直しも 404 なら、削除の知らせを出してダッシュボードへ戻る', async () => {
      (apiClient.get as Mock)
        .mockResolvedValueOnce({ data: mockSession })
        .mockRejectedValueOnce(notFound())
        .mockRejectedValueOnce(notFound());

      render(
        <BrowserRouter>
          <QuizSessionPage />
        </BrowserRouter>
      );

      await waitFor(() =>
        expect(toast.error).toHaveBeenCalledWith('この科目は削除されたため、クイズを続けられません'),
      );
      expect(toast.error).not.toHaveBeenCalledWith('この科目には問題が登録されていません');
      expect(mockNavigate).toHaveBeenCalledWith('/dashboard');
    });

    it('TC-F11: 次の問題の取得が 404 でも、回が残っていれば「問題が登録されていません」のまま', async () => {
      (apiClient.get as Mock)
        .mockResolvedValueOnce({ data: mockSession })
        .mockRejectedValueOnce(notFound())
        .mockResolvedValueOnce({ data: mockSession });

      render(
        <BrowserRouter>
          <QuizSessionPage />
        </BrowserRouter>
      );

      await waitFor(() =>
        expect(toast.error).toHaveBeenCalledWith('この科目には問題が登録されていません'),
      );
      expect(toast.error).not.toHaveBeenCalledWith('この科目は削除されたため、クイズを続けられません');
      expect(mockNavigate).toHaveBeenCalledWith('/dashboard');
    });
  });

  it('単一選択問題では「回答する」ボタンが表示されない（UX改善の検証）', async () => {
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockSession,
    });
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockProblem,
    });

    render(
      <BrowserRouter>
        <QuizSessionPage />
      </BrowserRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('テスト問題文')).toBeInTheDocument();
    });

    // 「回答する」ボタンが存在しないことを確認
    const submitButton = screen.queryByRole('button', { name: '回答する' });
    expect(submitButton).not.toBeInTheDocument();

    // 「中断」ボタンは存在することを確認
    const cancelButton = screen.getByRole('button', { name: '中断' });
    expect(cancelButton).toBeInTheDocument();
  });

  it('複数選択問題では「回答する」ボタンが表示される', async () => {
    const multipleChoiceProblem = {
      ...mockProblem,
      problem_type: 'multiple_choice' as const,
    };

    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockSession,
    });
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: multipleChoiceProblem,
    });

    render(
      <BrowserRouter>
        <QuizSessionPage />
      </BrowserRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('テスト問題文')).toBeInTheDocument();
    });

    // 「回答する」ボタンが存在することを確認
    const submitButton = screen.getByRole('button', { name: '回答する' });
    expect(submitButton).toBeInTheDocument();
  });

  it('完了画面の「もう一度挑戦」は終えたセッションの科目で Idempotency-Key 付きの新しいセッションを開始する（I158）', async () => {
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: { ...mockSession, subject: '7', is_active: false },
    });
    (apiClient.post as Mock).mockResolvedValueOnce({
      data: { ...mockSession, id: 'new-session-id' },
    });
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockProblem,
    });

    render(
      <BrowserRouter>
        <QuizSessionPage />
      </BrowserRouter>
    );

    fireEvent.click(await screen.findByRole('button', { name: 'もう一度挑戦' }));

    await waitFor(() => {
      expect(apiClient.post).toHaveBeenCalledWith(
        '/api/quiz/',
        { subject: '7' },
        {
          headers: {
            'Idempotency-Key': expect.stringMatching(
              /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
            ),
          },
        }
      );
    });
    // 完了画面から問題画面へ切り替わる
    expect(await screen.findByText('テスト問題文')).toBeInTheDocument();
    expect(screen.queryByText('クイズ完了！')).not.toBeInTheDocument();
  });

  it('difficulty と problem_type が正しく表示される', async () => {
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockSession,
    });
    (apiClient.get as Mock).mockResolvedValueOnce({
      data: mockProblem,
    });

    render(
      <BrowserRouter>
        <QuizSessionPage />
      </BrowserRouter>
    );

    // 難易度が日本語で表示される
    await waitFor(() => {
      expect(screen.getByText('初級')).toBeInTheDocument();
    });
  });

  describe('問題画像・解説画像（I472）', () => {
    const asset = (url: string) => ({
      id: url,
      url,
      usage_kind: 'explanation',
      original_filename: 'x.png',
      mime_type: 'image/png',
      file_size_bytes: 100,
      created_at: '2026-11-12T00:00:00Z',
    });

    const renderWithProblem = async (problem: object) => {
      (apiClient.get as Mock).mockResolvedValueOnce({ data: mockSession });
      (apiClient.get as Mock).mockResolvedValueOnce({ data: problem });
      render(
        <BrowserRouter>
          <QuizSessionPage />
        </BrowserRouter>
      );
      expect(await screen.findByText('テスト問題文')).toBeInTheDocument();
    };

    // 単一選択の選択肢を押して即時回答し、回答後の結果の枠を返す
    const answerWith = async (result: object) => {
      await renderWithProblem(mockProblem);
      (apiClient.post as Mock).mockResolvedValueOnce({
        data: { is_correct: true, session_complete: false, ...result },
      });
      fireEvent.click(screen.getByLabelText('ア 選択肢1'));
      return screen.findByTestId('answer-result');
    };

    it('解説画像を表示順に出す', async () => {
      const resultBox = await answerWith({
        explanation: 'テスト解説',
        explanation_images: [asset('/api/media/e1/'), asset('/api/media/e2/')],
      });

      expect(within(resultBox).getByAltText('解説画像 1')).toHaveAttribute('src', '/api/media/e1/');
      expect(within(resultBox).getByAltText('解説画像 2')).toHaveAttribute('src', '/api/media/e2/');
      expect(within(resultBox).getAllByAltText(/^解説画像/)).toHaveLength(2);
    });

    it('I652 TC-05: 解説の改行の位置で行を分けて出す', async () => {
      const resultBox = await answerWith({ explanation: 'ア：説明1\nイ：説明2' });

      const el = within(resultBox).getByText('ア：説明1\nイ：説明2', {
        normalizer: getDefaultNormalizer({ collapseWhitespace: false }),
      });
      expect(el).toHaveStyle({ whiteSpace: 'pre-line' });
    });

    it('解説文が無くても解説画像を出す', async () => {
      const resultBox = await answerWith({
        explanation: '',
        explanation_images: [asset('/api/media/e1/')],
      });

      expect(within(resultBox).getByAltText('解説画像 1')).toBeInTheDocument();
      expect(within(resultBox).queryByText('解説:')).not.toBeInTheDocument();
    });

    it('解説画像を押すと拡大の画面が開く', async () => {
      const resultBox = await answerWith({
        explanation: 'テスト解説',
        explanation_images: [asset('/api/media/e1/'), asset('/api/media/e2/')],
      });

      fireEvent.click(within(resultBox).getByAltText('解説画像 1'));

      const dialog = await screen.findByRole('dialog');
      expect(within(dialog).getByRole('img')).toHaveAttribute('src', '/api/media/e1/');
    });

    it('問題画像を出す', async () => {
      await renderWithProblem({
        ...mockProblem,
        question_images: [asset('/api/media/q1/')],
      });

      expect(screen.getByAltText('問題画像 1')).toHaveAttribute('src', '/api/media/q1/');
      expect(screen.queryByAltText('問題画像 2')).not.toBeInTheDocument();
    });

    it('問題画像が無ければ画像を出さない', async () => {
      await renderWithProblem(mockProblem);

      expect(screen.queryByAltText(/^問題画像/)).not.toBeInTheDocument();
    });
  });
});
