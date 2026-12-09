/**
 * /signup で選べる組織のカテゴリー（I666）。開いている間は変わらないので取り直さない
 */
import { useQuery, UseQueryResult } from '@tanstack/react-query';
import { signupService } from '../services/signup.service';
import type { SignupCategory } from '../types/api';
import type { CategoryLoad } from '../components/signup/SignupCategoryField';

const SIGNUP_CATEGORIES_KEY = ['signup-categories'] as const;

export function useSignupCategories(enabled: boolean) {
  return useQuery({
    queryKey: SIGNUP_CATEGORIES_KEY,
    queryFn: () => signupService.categories(),
    enabled,
    staleTime: Infinity,
    retry: false,
    refetchOnWindowFocus: false,
  });
}

/** カテゴリーの欄（SignupCategoryField）に渡す読み込みの状態にする（/signup・設定の「組織の情報」・I678） */
export const toCategoryLoad = (query: UseQueryResult<SignupCategory[]>): CategoryLoad =>
  query.isError
    ? { status: 'error', retry: () => void query.refetch() }
    : query.data
      ? { status: 'ready', categories: query.data }
      : { status: 'loading' };
