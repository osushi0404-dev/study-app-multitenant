import apiClient from '../services/api';
import { isNotFoundError } from './apiError';

/**
 * クイズの途中で科目が消されたかの見分け（I753）
 *
 * 回は API で消せないので、開いている回そのものが 404 になるのは、科目（または利用者・組織）が消されたときだけ。
 * 答えの送信・次の問題の取得が 404 のときに回を取り直し、404 なら消されたとみなす。
 * 取り直しが成功したとき・ほかの失敗のときは false（分からないときは今までの扱い）。
 */
export const QUIZ_SUBJECT_DELETED_MESSAGE = 'この科目は削除されたため、クイズを続けられません';

export async function isQuizSessionGone(sessionId: string): Promise<boolean> {
  try {
    // 見分けのための取得なので、失敗しても共通の通知は出さない（知らせは呼ぶ側が 1 つだけ出す）
    await apiClient.get(`/api/quiz/${sessionId}/`, { skipErrorToast: true });
    return false;
  } catch (error: unknown) {
    return isNotFoundError(error);
  }
}
