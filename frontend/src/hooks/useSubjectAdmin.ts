import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import SubjectService from '../services/subjectService';
import { Subject, SubjectUpdateRequest } from '../types/api';
import { USER_SUBJECTS_KEY_ROOT } from './useUserSubjects';
import { AVAILABLE_SUBJECTS_KEY_ROOT } from './useAvailableSubjects';
import { toLoadState } from './queryLoadState';
import { isNotFoundError } from '../utils/apiError';

/**
 * 組織の管理者の科目の一覧・詳細・追加・更新・削除（I541・I753）
 */

export const subjectDeletionSummaryKey = (subjectId: number) => ['subjectDeletionSummary', subjectId] as const;

// キーに利用者を入れる（ログアウトで画面の取り置きを捨てる仕組みは無く、別の利用者で入り直したときに
// 前の人の値を出さない・規約 §5）
export const ORG_SUBJECTS_KEY_ROOT = ['org-subjects'] as const;
export const orgSubjectsKey = (userId: string) => [...ORG_SUBJECTS_KEY_ROOT, userId] as const;
export const SUBJECT_DETAIL_KEY_ROOT = ['subject-detail'] as const;
export const subjectKey = (userId: string, id: number) => [...SUBJECT_DETAIL_KEY_ROOT, userId, id] as const;

// ダッシュボード・学習統計・「はじめにすること」の頭（どれも科目の名前・数を含む・I753）
const DASHBOARD_KEY_ROOT = ['dashboard'] as const;

// 科目の名前・有無が変わると古くなる、画面のキャッシュのキーの先頭（利用者の ID を問わず消す）
const SUBJECT_DEPENDENT_KEY_ROOTS = [
  USER_SUBJECTS_KEY_ROOT,
  AVAILABLE_SUBJECTS_KEY_ROOT,
  DASHBOARD_KEY_ROOT,
  ORG_SUBJECTS_KEY_ROOT,
  SUBJECT_DETAIL_KEY_ROOT,
] as const;

/** 組織の科目の一覧（科目管理の画面） */
export function useOrgSubjects(userId: string, enabled: boolean) {
  return toLoadState(useQuery({
    queryKey: orgSubjectsKey(userId),
    queryFn: () => SubjectService.getOrgSubjects(),
    enabled,
  }));
}

/** 科目 1 件（科目の詳細の画面）。404 は notFound で分ける */
export function useSubject(userId: string, id: number, enabled: boolean) {
  const query = useQuery({
    queryKey: subjectKey(userId, id),
    queryFn: () => SubjectService.getSubject(id),
    enabled,
  });
  return { ...toLoadState(query), notFound: isNotFoundError(query.error) };
}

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

// 取り直しの終わりを待たない（呼ぶ側の mutateAsync が取り直しまで待たず、ダイアログがすぐ閉じる・F10）
function useInvalidateSubjectDependents() {
  const queryClient = useQueryClient();
  return () => {
    SUBJECT_DEPENDENT_KEY_ROOTS.forEach((queryKey) => {
      void queryClient.invalidateQueries({ queryKey });
    });
  };
}

export function useCreateSubject() {
  const invalidate = useInvalidateSubjectDependents();
  return useMutation({
    mutationFn: (body: SubjectUpdateRequest) => SubjectService.createSubject(body),
    onSuccess: () => invalidate(),
  });
}

export function useUpdateSubject() {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateSubjectDependents();
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: SubjectUpdateRequest }) => SubjectService.updateSubject(id, body),
    onSuccess: (updated) => {
      // 詳細はすぐ新しい値にする（ほかは裏で取り直す）
      queryClient.setQueriesData<Subject>(
        { queryKey: SUBJECT_DETAIL_KEY_ROOT },
        (old: Subject | undefined) => (old?.id === updated.id ? updated : old),
      );
      invalidate();
    },
  });
}

export function useDeleteSubject() {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateSubjectDependents();
  return useMutation({
    mutationFn: (id: number) => SubjectService.deleteSubject(id),
    onSuccess: (_, id) => {
      // 消した科目の詳細を取り直して 404 にしない
      queryClient.removeQueries({ queryKey: SUBJECT_DETAIL_KEY_ROOT, predicate: (q) => q.queryKey[2] === id });
      invalidate();
    },
  });
}
