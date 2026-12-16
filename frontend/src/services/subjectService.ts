import { apiClient } from './api';
import ApiResponseUtils from '../utils/apiResponseUtils';
import {
  AvailableSubject,
  Subject,
  SubjectDeletionSummary,
  SubjectUpdateRequest,
  UserSubject,
  UserSubjectSelection,
} from '../types/api';

/**
 * 科目API関連のサービス層
 * APIレスポンスの形式を統一し、型安全性を確保する
 */
export class SubjectService {
  /**
   * ユーザーが登録した科目の一覧を取得（ダッシュボード・統計画面用）
   * @returns ユーザー登録科目配列（名前の順・科目ごとの問題数つき・I539）
   */
  static async getUserSubjects(): Promise<UserSubject[]> {
    try {
      const response = await apiClient.get<UserSubject[]>('/api/user/subjects/');
      return response.data;
    } catch (error) {
      const errorMessage = ApiResponseUtils.handleApiError(error, 'ユーザー科目取得');
      throw new Error(errorMessage);
    }
  }

  /**
   * 利用者が選べる自組織の科目の一覧（設定画面の「学ぶ科目」のカード・I494）
   * @returns 自組織の科目（名前の順。組織に属さない利用者は空）
   */
  static async getAvailableSubjects(): Promise<AvailableSubject[]> {
    try {
      const response = await apiClient.get<AvailableSubject[]>('/api/user/subjects/available/');
      return response.data;
    } catch (error) {
      const errorMessage = ApiResponseUtils.handleApiError(error, '選べる科目の取得');
      throw new Error(errorMessage);
    }
  }

  /**
   * 利用者が学ぶ科目を置き換える（I494）
   * 失敗は包まずに投げ直す（画面が 400 の理由〔error.sub_message〕を読むため）
   * @param subjectIds 選んだ科目の番号（自組織の科目・1 件以上）
   * @returns 保存の後の選んだ科目（名前の順）
   */
  static async updateUserSubjects(subjectIds: number[]): Promise<UserSubject[]> {
    const body: UserSubjectSelection = { subject_ids: subjectIds };
    const response = await apiClient.put<UserSubject[]>('/api/user/subjects/', body);
    return response.data;
  }

  /**
   * 組織の科目の一覧（科目管理の画面・組織の管理者だけ・I753）
   * 応答が配列でもページの形（results）でも配列にそろえる（今の画面と同じ読み方）
   * 失敗は画面が中に出すので、共通の通知を止める
   */
  static async getOrgSubjects(): Promise<Subject[]> {
    const response = await apiClient.get<Subject[] | { results?: Subject[] }>('/api/organizations/subjects/', {
      skipErrorToast: true,
    });
    const data = response.data;
    return Array.isArray(data) ? data : data.results ?? [];
  }

  /**
   * 科目 1 件（科目の詳細の画面・I753）。404 は包まずに投げ直す（画面が「見つかりません」を出す）
   * 失敗・見つからないは画面が中に出すので、共通の通知を止める
   */
  static async getSubject(id: number): Promise<Subject> {
    const response = await apiClient.get<Subject>(`/api/subjects/${id}/`, { skipErrorToast: true });
    return response.data;
  }

  /**
   * 科目を作る（組織の管理者だけ・I753）。失敗は包まずに投げ直す（画面が 400 の理由を読むため）
   */
  static async createSubject(body: SubjectUpdateRequest): Promise<Subject> {
    const response = await apiClient.post<Subject>('/api/subjects/', body);
    return response.data;
  }

  /**
   * 科目の名前・説明を変える（組織の管理者だけ・I541）
   * 失敗は包まずに投げ直す（画面が 400 の理由〔同名の科目など〕を読むため）
   */
  static async updateSubject(id: number, body: SubjectUpdateRequest): Promise<Subject> {
    const response = await apiClient.patch<Subject>(`/api/subjects/${id}/`, body);
    return response.data;
  }

  /**
   * 科目を、その問題・解答などの記録ごと消す（元に戻せない・組織の管理者だけ・I541）
   * 失敗は包まずに投げ直す。失敗の知らせは削除のダイアログが必ず出すので、共通の通知は出さない
   * （出すと 409 などで「予期しないエラーが発生しました」が重なる・I753）
   */
  static async deleteSubject(id: number): Promise<void> {
    await apiClient.delete(`/api/subjects/${id}/`, { skipErrorToast: true });
  }

  /**
   * 科目を消すと一緒に消える問題・解答・学ぶ人の数（組織の管理者だけ・I541）
   */
  static async getSubjectDeletionSummary(id: number): Promise<SubjectDeletionSummary> {
    const response = await apiClient.get<SubjectDeletionSummary>(`/api/subjects/${id}/deletion-summary/`);
    return response.data;
  }
}

// デフォルトエクスポート
export default SubjectService;
