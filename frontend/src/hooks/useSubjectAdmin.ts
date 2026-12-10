import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import SubjectService from '../services/subjectService';
import { SubjectUpdateRequest } from '../types/api';
import { DASHBOARD_OVERVIEW_KEY_ROOT } from './useDashboardOverview';
import { USER_SUBJECTS_KEY_ROOT } from './useUserSubjects';
import { AVAILABLE_SUBJECTS_KEY_ROOT } from './useAvailableSubjects';

/**
 * 組織の管理者の科目の更新・削除（I541）
 */

export const subjectDeletionSummaryKey = (subjectId: number) => ['subjectDeletionSummary', subjectId] as const;

// 科目の名前・有無が変わると古くなる、画面のキャッシュのキーの先頭（利用者の ID を問わず消す）
const SUBJECT_DEPENDENT_KEY_ROOTS = [
  USER_SUBJECTS_KEY_ROOT,
  AVAILABLE_SUBJECTS_KEY_ROOT,
  DASHBOARD_OVERVIEW_KEY_ROOT,
] as const;

/** 科目を消すと一緒に消えるものの件数。開くたびに最新を読む */
export function useSubjectDeletionSummary(subjectId: number, enabled: boolean) {
  return useQuery({
    queryKey: subjectDeletionSummaryKey(subjectId),
    queryFn: () => SubjectService.getSubjectDeletionSummary(subjectId),
    enabled,
    staleTime: 0,
    gcTime: 0,
  });
}

function useInvalidateSubjectDependents() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all(SUBJECT_DEPENDENT_KEY_ROOTS.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
}

export function useUpdateSubject() {
  const invalidate = useInvalidateSubjectDependents();
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: SubjectUpdateRequest }) => SubjectService.updateSubject(id, body),
    onSuccess: () => invalidate(),
  });
}

export function useDeleteSubject() {
  const invalidate = useInvalidateSubjectDependents();
  return useMutation({
    mutationFn: (id: number) => SubjectService.deleteSubject(id),
    onSuccess: () => invalidate(),
  });
}
