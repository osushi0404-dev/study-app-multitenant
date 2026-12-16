/**
 * 科目の更新・削除の後に捨てる画面の取り置き（I753・TC-F01・TC-F02）
 */
import type { Mocked } from 'vitest';
import React from 'react';
import { act, renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { useDeleteSubject, useUpdateSubject } from '../useSubjectAdmin';
import SubjectService from '../../services/subjectService';

vi.mock('../../services/subjectService', () => ({
  default: { updateSubject: vi.fn(), deleteSubject: vi.fn() },
}));

const service = SubjectService as Mocked<typeof SubjectService>;
const SUBJECT = {
  id: 1, name: '科目1改', description: '', problem_count: 0,
  created_at: '2026-12-01T00:00:00Z', updated_at: '2026-12-01T00:00:00Z',
};

// 科目の名前・有無が変わると古くなる画面の取り置き（学習統計・はじめにすること・ダッシュボード・科目管理・学ぶ科目）
const DEPENDENT_KEYS = [
  ['dashboard', 'analytics', 'u1', 30, null],
  ['dashboard', 'getting-started', 'u1'],
  ['dashboard', 'overview', 'u1', 'all'],
  ['org-subjects', 'u1'],
  ['user-subjects'],
];

const makeClient = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });

const wrapperFor = (queryClient: QueryClient) =>
  function Wrapper({ children }: { children: React.ReactNode }) {
    return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
  };

const invalidated = (queryClient: QueryClient) =>
  DEPENDENT_KEYS.map((key) => queryClient.getQueryState(key)?.isInvalidated);

describe('useSubjectAdmin', () => {
  it('TC-F01: 更新の後、学習統計・はじめにすること・ダッシュボード・科目管理の取り置きを捨てる', async () => {
    service.updateSubject.mockResolvedValue(SUBJECT);
    const queryClient = makeClient();
    DEPENDENT_KEYS.forEach((key) => queryClient.setQueryData(key, { cached: true }));
    const { result } = renderHook(() => useUpdateSubject(), { wrapper: wrapperFor(queryClient) });

    await act(() => result.current.mutateAsync({ id: 1, body: { name: '科目1改', description: '' } }));

    await waitFor(() => expect(invalidated(queryClient)).toEqual(DEPENDENT_KEYS.map(() => true)));
  });

  it('TC-F01: 削除の後、学習統計・はじめにすること・ダッシュボード・科目管理の取り置きを捨てる', async () => {
    service.deleteSubject.mockResolvedValue();
    const queryClient = makeClient();
    DEPENDENT_KEYS.forEach((key) => queryClient.setQueryData(key, { cached: true }));
    const { result } = renderHook(() => useDeleteSubject(), { wrapper: wrapperFor(queryClient) });

    await act(() => result.current.mutateAsync(1));

    await waitFor(() => expect(invalidated(queryClient)).toEqual(DEPENDENT_KEYS.map(() => true)));
  });

  it('TC-F02: 更新は取り直しの終わりを待たずに終わり、詳細の取り置きは新しい値になる', async () => {
    service.updateSubject.mockResolvedValue(SUBJECT);
    const queryClient = makeClient();
    queryClient.setQueryData(['subject-detail', 'u1', 1], { ...SUBJECT, name: '科目1' });
    const wrapper = wrapperFor(queryClient);
    // 取り直しが終わらない一覧（開いている画面の取得）
    renderHook(
      () => useQuery({ queryKey: ['org-subjects', 'u1'], queryFn: () => new Promise<never>(() => {}) }),
      { wrapper },
    );
    const { result } = renderHook(() => useUpdateSubject(), { wrapper });

    await act(() => result.current.mutateAsync({ id: 1, body: { name: '科目1改', description: '' } }));

    expect(queryClient.getQueryData(['subject-detail', 'u1', 1])).toEqual(SUBJECT);
  });
});
