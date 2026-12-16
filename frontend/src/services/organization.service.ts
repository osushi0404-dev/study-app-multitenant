/**
 * 組織の情報（組織名・種類・カテゴリー）の API（I678）と組織の解約（I760）。指すのはログイン中の人の組織だけ
 */
import { apiClient } from './api';
import { reauthHeaders } from './passkey.service';
import { OrganizationSettings, OrganizationSettingsUpdateRequest } from '../types/api';

const URL = '/api/organization/';

export const organizationService = {
  async get(): Promise<OrganizationSettings> {
    return (await apiClient.get<OrganizationSettings>(URL)).data;
  },

  /** 3 つの欄をまとめて直す（PUT）。応答は直した後の値 */
  async update(body: OrganizationSettingsUpdateRequest): Promise<OrganizationSettings> {
    return (await apiClient.put<OrganizationSettings>(URL, body)).data;
  },

  /** 組織の解約（I760）。直前の本人確認の印を付ける。成功しても手元の保存は呼ぶ側（AuthContext）が消す */
  async delete(reauthToken: string): Promise<void> {
    await apiClient.delete(URL, reauthHeaders(reauthToken));
  },
};
