/**
 * 組織の情報（組織名・種類・カテゴリー）の取得と保存（I678）
 *
 * キーに利用者を入れる（別の利用者で入り直したときに前の組織の値を出さない・規約 §5）。
 * 保存の応答（直した後の値）で同じキーを書き換える
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { organizationService } from '../services/organization.service';
import { OrganizationSettingsUpdateRequest } from '../types/api';
import { toLoadState } from './queryLoadState';

export const organizationSettingsKey = (userId: string) => ['organization-settings', userId] as const;

export function useOrganizationSettings(userId: string) {
  const queryClient = useQueryClient();
  const settings = toLoadState(useQuery({
    queryKey: organizationSettingsKey(userId),
    queryFn: () => organizationService.get(),
    // 欄を直している途中に取り直して入力を上書きしない
    refetchOnWindowFocus: false,
  }));
  const save = useMutation({
    mutationFn: (body: OrganizationSettingsUpdateRequest) => organizationService.update(body),
    // 応答は直した後の値（GET と同じ形）なので、取り直さずにキャッシュへ入れる
    onSuccess: (saved) => queryClient.setQueryData(organizationSettingsKey(userId), saved),
  });
  return { settings, save };
}
