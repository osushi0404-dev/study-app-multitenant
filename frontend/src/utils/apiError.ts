import axios from 'axios';

/**
 * バックエンドのカスタム例外ハンドラー（core/exceptions.py）が返す
 * 統一エラー形式からメッセージを抽出するユーティリティ
 *
 * レスポンス形式:
 * { error: { main_message: string, sub_message: string | null, details: {} } }
 */
export function extractApiErrorMessage(data: unknown, fallback: string): string {
  if (typeof data !== 'object' || data === null) return fallback;
  const d = data as Record<string, any>;
  return (
    (typeof d.error?.sub_message === 'string' && d.error.sub_message) ||
    (typeof d.error?.main_message === 'string' && d.error.main_message) ||
    fallback
  );
}

/**
 * 400 の error.details のうち、画面の欄に当たる理由を [画面の欄, 文] で返す（無ければ空）
 * fields はサーバーの欄の名前 → 画面の欄の名前（/signup・設定の「組織の情報」で同じ形・I666・I678）
 */
export function fieldErrorsFrom<F extends string>(error: unknown, fields: ReadonlyMap<string, F>): [F, string][] {
  if (!axios.isAxiosError(error) || error.response?.status !== 400) return [];
  const details = (error.response.data as { error?: { details?: Record<string, unknown> } })?.error?.details ?? {};
  return Object.entries(details).flatMap(([key, messages]) => {
    const field = fields.get(key);
    const message = Array.isArray(messages) ? messages[0] : messages;
    return field && typeof message === 'string' ? [[field, message] as [F, string]] : [];
  });
}
