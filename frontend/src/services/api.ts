import axios, { AxiosInstance, AxiosRequestConfig, AxiosResponse, AxiosError } from 'axios';
import { toast } from 'react-hot-toast';
import { userActionLogger } from '../utils/userActionLogger';
import { buildSessionExpiredLoginPath } from '../utils/redirect';
import { LOGIN_PATH, PASSKEY_SETUP_PATH, SIGNUP_PATH } from '../constants/routes';
import { TokenRefreshRequest, TokenRefreshResponse } from './types';

declare module 'axios' {
  interface AxiosRequestConfig {
    /** true なら失敗しても共通の通知（トースト）を出さない。呼ぶ側が画面の中に出す（I587: 画像の取得） */
    skipErrorToast?: boolean;
    /** true なら 401 でトークンの延長をしない（延長そのもの・延長の後のやり直し・ログアウト。I502） */
    _retry?: boolean;
    /** true ならアクセストークンのヘッダーを付けない（refresh そのもので確かめる窓口。I502） */
    skipAuthHeader?: boolean;
  }
}

/** トークンの延長の窓口（backend/accounts/urls.py の auth/refresh/。I502） */
export const TOKEN_REFRESH_URL = '/api/auth/refresh/';

/**
 * refresh トークンそのもので確かめる窓口（延長・ログアウト）に送るときの設定。
 * アクセストークンのヘッダーを付けず、401 でも延長しない（2 つは必ず一緒に使う・I502）
 */
export const REFRESH_TOKEN_REQUEST = { _retry: true, skipAuthHeader: true } as const;

/**
 * 失敗の記録に出してよい中身だけを返す（HTTP の status か短い文）。
 * axios のエラーは送った本文・ヘッダー（トークン・パスワード）を持つので、丸ごと console に出さない（規約 §11・I502）
 */
export function describeError(error: unknown): number | string {
  if (axios.isAxiosError(error)) {
    return error.response?.status ?? error.code ?? 'network';
  }
  return 'unknown';
}

/** 開発の通信の記録に出す中身。認証の通信（パスワード・トークンを運ぶ）は出さない（規約 §11・I502） */
const loggableData = (url: string | undefined, data: unknown): unknown =>
  url?.includes('/auth/') ? '(認証の通信は中身を出さない)' : data;

export class ApiClient {
  private instance: AxiosInstance;
  private refreshPromise: Promise<string> | null = null;
  private redirectingToLogin = false;
  private readonly redirect: (url: string) => void;

  constructor(instance?: AxiosInstance, redirect: (url: string) => void = (url) => window.location.assign(url)) {
    this.redirect = redirect;
    this.instance =
      instance ??
      axios.create({
        baseURL: import.meta.env.VITE_API_BASE_URL ?? '',
        timeout: parseInt(import.meta.env.VITE_API_TIMEOUT || '10000'),
        headers: {
          'Content-Type': 'application/json',
        },
      });

    this.setupInterceptors();
  }

  private setupInterceptors() {
    // Request interceptor to add auth token
    this.instance.interceptors.request.use(
      (config) => {
        if (config.skipAuthHeader) {
          // setAuthToken が既定に入れたヘッダーも外す（I502）
          config.headers.delete('Authorization');
        } else {
          const token = localStorage.getItem('accessToken');
          if (token) {
            config.headers.Authorization = `Bearer ${token}`;
          }
        }

        // ユーザー操作履歴をヘッダーに追加
        const recentActions = userActionLogger.getActionsForAPI();
        config.headers['X-User-Actions'] = recentActions;

        // 削除: キャッシュ制御はサーバー側（Django）のレスポンスヘッダーで管理
        // Reactコンポーネントの再マウント時に自動的にAPIを再呼び出しするため、
        // クライアント側でのキャッシュ制御ヘッダー送信は不要

        // Log requests in development
        if (import.meta.env.VITE_ENABLE_API_LOGGING === 'true') {
          console.log(`🚀 API Request: ${config.method?.toUpperCase()} ${config.url}`, {
            data: loggableData(config.url, config.data),
            params: config.params,
          });
        }

        return config;
      },
      (error) => {
        console.error('Request interceptor error:', error);
        return Promise.reject(error);
      }
    );

    // Response interceptor for error handling and token refresh
    this.instance.interceptors.response.use(
      (response: AxiosResponse) => {
        // Log responses in development
        if (import.meta.env.VITE_ENABLE_API_LOGGING === 'true') {
          console.log(`✅ API Response: ${response.config.method?.toUpperCase()} ${response.config.url}`, {
            status: response.status,
            data: loggableData(response.config.url, response.data),
          });
        }

        return response;
      },
      async (error: AxiosError) => {
        const originalRequest = error.config;

        // Log errors in development
        if (import.meta.env.VITE_ENABLE_API_LOGGING === 'true') {
          console.error(`❌ API Error: ${originalRequest?.method?.toUpperCase()} ${originalRequest?.url}`, {
            status: error.response?.status,
            data: loggableData(originalRequest?.url, error.response?.data),
          });
        }

        // アクセストークンの期限切れ（401）: 延長して 1 回だけやり直す。同時の 401 は 1 回の延長を待つ（I502）
        if (error.response?.status === 401 && originalRequest && !originalRequest._retry) {
          originalRequest._retry = true;
          try {
            const newToken = await this.refreshAccessTokenOnce();
            originalRequest.headers.Authorization = `Bearer ${newToken}`;
            return this.instance(originalRequest);
          } catch (refreshError) {
            this.handleAuthFailure();
            return Promise.reject(refreshError);
          }
        }

        // Handle other errors
        this.handleApiError(error);
        return Promise.reject(error);
      }
    );
  }

  /** 延長を 1 回にまとめる（走っている延長があればそれを待つ） */
  private refreshAccessTokenOnce(): Promise<string> {
    if (!this.refreshPromise) {
      this.refreshPromise = this.refreshAccessToken().finally(() => {
        this.refreshPromise = null;
      });
    }
    return this.refreshPromise;
  }

  /** refresh で延長し、新しい access と refresh を保存する（ROTATE_REFRESH_TOKENS で refresh も入れ替わる） */
  private async refreshAccessToken(): Promise<string> {
    const usedRefresh = localStorage.getItem('refreshToken');
    if (!usedRefresh) {
      throw new Error('No refresh token available');
    }
    try {
      const body: TokenRefreshRequest = { refresh: usedRefresh };
      const { data } = await this.instance.post<TokenRefreshResponse>(TOKEN_REFRESH_URL, body, REFRESH_TOKEN_REQUEST);
      localStorage.setItem('accessToken', data.access);
      if (data.refresh) {
        localStorage.setItem('refreshToken', data.refresh);
      }
      return data.access;
    } catch (error) {
      // 別のタブが先に延長して refresh を入れ替えていたら、そのタブが保存した access を使う
      const currentRefresh = localStorage.getItem('refreshToken');
      const currentAccess = localStorage.getItem('accessToken');
      if (currentRefresh && currentRefresh !== usedRefresh && currentAccess) {
        return currentAccess;
      }
      console.error('Token refresh failed:', describeError(error));
      throw error;
    }
  }

  /** ログイン画面への読み込み直しを始めたか（読み込み直しの直後の初期化がルーターで移らないように。I502） */
  public get isRedirectingToLogin(): boolean {
    return this.redirectingToLogin;
  }

  private handleAuthFailure() {
    localStorage.removeItem('accessToken');
    localStorage.removeItem('refreshToken');
    localStorage.removeItem('user');

    // ログインの前に開く画面では移らない（登録用リンクで開く画面〔I620〕・新しく使い始める登録の画面〔I666〕も）
    const publicPaths = [LOGIN_PATH, '/register', PASSKEY_SETUP_PATH, SIGNUP_PATH];
    if (publicPaths.some((path) => window.location.pathname.includes(path)) || this.redirectingToLogin) {
      return;
    }
    // 読み込み直しで画面の状態と取得の控えを捨てる。期限切れの知らせはログイン画面が reason を見て出す
    this.redirectingToLogin = true;
    this.redirect(buildSessionExpiredLoginPath(window.location.pathname + window.location.search));
  }

  private handleApiError(error: AxiosError) {
    const status = error.response?.status;

    // 呼ぶ側が画面の中に出す失敗（I587: 画像の取得）は通知を出さない
    if (error.config?.skipErrorToast) {
      return;
    }

    // Don't show error for auth endpoints (handled by auth context)
    if (error.config?.url?.includes('/auth/')) {
      return;
    }

    // 400 (validation/business errors) are handled by the calling component
    if (status === 400) return;

    // Handle common error cases
    switch (status) {
      case 403:
        toast.error('この操作を実行する権限がありません');
        break;
      case 404:
        toast.error('要求されたリソースが見つかりません');
        break;
      case 429:
        toast.error('リクエストが多すぎます。しばらく待ってから再試行してください');
        break;
      case 500:
        toast.error('サーバーエラーが発生しました');
        break;
      case 502:
      case 503:
      case 504:
        toast.error('サーバーが一時的に利用できません');
        break;
      default:
        if (error.code === 'ECONNABORTED') {
          toast.error('リクエストがタイムアウトしました');
        } else if (error.message === 'Network Error') {
          toast.error('ネットワークエラーが発生しました');
        } else {
          toast.error('予期しないエラーが発生しました');
        }
    }
  }

  // Public methods
  public get<T = any>(url: string, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.instance.get<T>(url, config);
  }

  public post<T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.instance.post<T>(url, data, config);
  }

  public put<T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.instance.put<T>(url, data, config);
  }

  public patch<T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.instance.patch<T>(url, data, config);
  }

  public delete<T = any>(url: string, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> {
    return this.instance.delete<T>(url, config);
  }

  public setAuthToken(token: string) {
    this.instance.defaults.headers.common['Authorization'] = `Bearer ${token}`;
  }

  public removeAuthToken() {
    delete this.instance.defaults.headers.common['Authorization'];
  }
}

// Create and export a singleton instance
export const apiClient = new ApiClient();
export default apiClient;
