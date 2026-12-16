/**
 * 組織の管理者の「はじめにすること」の済みの判定の取得（I678）
 *
 * キーに利用者を入れる（別の利用者で入り直したときに前の人の値を出さない・規約 §5）。
 * 画面を開くたびに取り直す既定のまま（科目・問題・メンバーを足して戻ってきたときに新しい値になる）
 */
import { useQuery } from '@tanstack/react-query';
import dashboardService from '../services/dashboard.service';
import { toLoadState } from './queryLoadState';

export const gettingStartedKey = (userId: string) => ['dashboard', 'getting-started', userId] as const;

// 出すかどうか（組織の情報を直せる管理者か）は呼ぶ側（Dashboard）がカードを置くかで決める
export const useGettingStarted = (userId: string) =>
  toLoadState(useQuery({
    queryKey: gettingStartedKey(userId),
    queryFn: () => dashboardService.getGettingStarted(),
  }));
