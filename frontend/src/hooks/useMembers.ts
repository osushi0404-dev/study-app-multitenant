/**
 * 組織の管理者のメンバーの一覧と作成（I620）・組織から外す（I757）・役割の変更（I758）
 * キーに見ている人を入れる（別の人に替わったとき前の人の一覧を見せない・規約 §5）
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { memberService } from '../services/member.service';
import { Member } from '../types/api';
import { toLoadState } from './queryLoadState';

export const membersKeyRoot = (viewerId: string) => ['members', viewerId] as const;

export const useMembers = (viewerId: string, page: number) => {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: [...membersKeyRoot(viewerId), page],
    queryFn: () => memberService.list(page),
  });

  const refresh = () => queryClient.invalidateQueries({ queryKey: membersKeyRoot(viewerId) });

  const create = useMutation({
    mutationFn: (userId: string) => memberService.create(userId),
    onSuccess: refresh,
  });

  const remove = useMutation({
    mutationFn: ({ reauthToken, memberId }: { reauthToken: string; memberId: string }) =>
      memberService.remove(reauthToken, memberId),
    onSuccess: refresh,
  });

  const changeRole = useMutation({
    mutationFn: ({ reauthToken, memberId, role }: { reauthToken: string; memberId: string; role: Member['role'] }) =>
      memberService.changeRole(reauthToken, memberId, role),
    onSuccess: refresh,
  });

  return { list: toLoadState(query), create, remove, changeRole };
};
