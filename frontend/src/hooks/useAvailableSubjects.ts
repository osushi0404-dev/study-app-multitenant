/**
 * 利用者が選べる自組織の科目（I494）
 * 取得は React Query（規約 6.3）。失敗を「0 件」と取り違えないよう、3 つの状態（toLoadState）で返す
 */
import { useQuery } from '@tanstack/react-query';
import SubjectService from '../services/subjectService';
import { AvailableSubject } from '../types/api';
import { LoadState, toLoadState } from './queryLoadState';

export type AvailableSubjectsState = LoadState<AvailableSubject[]>;

// 利用者の ID を問わず消すときの先頭（科目の更新・削除の後・I541）
export const AVAILABLE_SUBJECTS_KEY_ROOT = ['available-subjects'] as const;
export const availableSubjectsKey = (userId: string) => [...AVAILABLE_SUBJECTS_KEY_ROOT, userId] as const;

export const useAvailableSubjects = (userId: string, { enabled = true }: { enabled?: boolean } = {}) =>
  toLoadState(
    useQuery({
      queryKey: availableSubjectsKey(userId),
      queryFn: () => SubjectService.getAvailableSubjects(),
      enabled,
    })
  );
