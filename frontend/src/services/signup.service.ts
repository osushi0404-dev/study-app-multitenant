/**
 * /signup の登録の API（I666）。ログインの前に使う（認証のヘッダーは要らない）
 */
import { apiClient } from './api';
import type { CredentialJSON } from './passkey.service';
import {
  LoginResponse,
  PaginatedSignupCategoryList,
  SignupCategory,
  SignupOptionsRequest,
  WebAuthnOptions,
} from '../types/api';

const BASE = '/api/auth/signup/';

export const signupService = {
  /** 選べる組織のカテゴリー（数件なので 1 ページ目だけを使う） */
  async categories(): Promise<SignupCategory[]> {
    return (await apiClient.get<PaginatedSignupCategoryList>(`${BASE}categories/`)).data.results;
  },

  /** 入力を確かめ、パスキーの登録の options を受け取る（まだ何も作らない） */
  async options(body: SignupOptionsRequest): Promise<WebAuthnOptions> {
    return (await apiClient.post<WebAuthnOptions>(`${BASE}options/`, body)).data;
  },

  /** パスキーを登録し、組織と利用者を作ってログインの応答を受け取る */
  async complete(challengeId: string, credential: CredentialJSON): Promise<LoginResponse> {
    return (await apiClient.post<LoginResponse>(`${BASE}complete/`, { challenge_id: challengeId, credential })).data;
  },
};
