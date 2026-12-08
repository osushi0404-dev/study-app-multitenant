/**
 * /signup で選べる組織のカテゴリー（I666）。開いている間は変わらないので取り直さない
 */
import { useQuery } from '@tanstack/react-query';
import { signupService } from '../services/signup.service';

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
