/**
 * ログインの後の戻り先（I502）
 * 戻り先は URL のクエリから来るので、同じサイトの中のパスだけを通す（よそのサイトへ飛ばさない）
 */
import { LOGIN_PATH } from '../constants/routes';

/** 期限切れでログイン画面に移ったことを示す `reason` の値 */
export const SESSION_EXPIRED_REASON = 'session_expired';

/** 戻り先に使ってよい値なら、そのパス（パス＋クエリ＋#）を返す。だめなら null */
export function safeNextPath(value: string | null | undefined): string | null {
  if (!value || !value.startsWith('/') || value.startsWith('//') || value.startsWith('/\\')) {
    return null;
  }
  try {
    // タブ・改行を混ぜた形（/\t/evil.example）は URL の読み取りで //evil.example になるので、origin で比べて落とす
    const url = new URL(value, window.location.origin);
    if (url.origin !== window.location.origin) return null;
    // `.` の区間を畳むと `/.//evil.example` が `//evil.example` になるので、畳んだ後のパスも確かめ直す
    if (url.pathname.startsWith('//')) return null;
    if (url.pathname === LOGIN_PATH) return null; // ログインの後にログイン画面へ戻さない
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return null;
  }
}

/** 期限切れでログイン画面に移るときの道筋（戻り先が使えなければ next を付けない） */
export function buildSessionExpiredLoginPath(next: string): string {
  const params = new URLSearchParams({ reason: SESSION_EXPIRED_REASON });
  const safe = safeNextPath(next);
  if (safe) params.set('next', safe);
  return `${LOGIN_PATH}?${params.toString()}`;
}
