/**
 * 組織の情報（組織名・種類・カテゴリー）の API（I678）。指すのはログイン中の人の組織だけ
 */
import { apiClient } from './api';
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
};
