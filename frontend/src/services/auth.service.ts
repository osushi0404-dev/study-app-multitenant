import { AxiosResponse } from 'axios';
import apiClient, { ApiClient, describeError, REFRESH_TOKEN_REQUEST } from './api';
import {
  LoginRequest,
  LoginResponse,
  RegisterRequest,
  User,
} from './types';

export class AuthService {
  private readonly AUTH_BASE_URL = '/api/auth';

  // 使う通信の土台（テストでは差し替えたインスタンスを持つ ApiClient を渡す・I502）
  constructor(private readonly client: ApiClient = apiClient) {}

  async login(credentials: LoginRequest): Promise<LoginResponse> {
    const response: AxiosResponse<LoginResponse> = await this.client.post(
      `${this.AUTH_BASE_URL}/login/`,
      credentials
    );
    return response.data;
  }

  async register(userData: RegisterRequest, organizationSlug?: string): Promise<{ message: string }> {
    const endpoint = organizationSlug
      ? `${this.AUTH_BASE_URL}/register/${organizationSlug}/`
      : `${this.AUTH_BASE_URL}/register/`;

    const response: AxiosResponse<{ message: string }> = await this.client.post(
      endpoint,
      userData
    );
    return response.data;
  }

  async logout(): Promise<void> {
    const refreshToken = localStorage.getItem('refreshToken');
    if (refreshToken) {
      try {
        // 窓口は refresh そのもので確かめる（AllowAny）。アクセストークンを付けると、期限切れのとき 401 → 延長で
        // refresh が入れ替わり、古い refresh でログアウトすることになるので、延長もヘッダーも無しで送る（I502）
        await this.client.post(
          `${this.AUTH_BASE_URL}/logout/`,
          { refresh: refreshToken },
          REFRESH_TOKEN_REQUEST
        );
      } catch (error) {
        // 失敗しても手元のログアウトは続ける。記録にはトークンを出さない（I502）
        console.error('Logout API call failed:', describeError(error));
      }
    }

    // Clear local storage
    localStorage.removeItem('accessToken');
    localStorage.removeItem('refreshToken');
    localStorage.removeItem('user');
    this.client.removeAuthToken();
  }

  async verifyEmail(token: string): Promise<{ message: string }> {
    const response: AxiosResponse<{ message: string }> = await this.client.post(
      `${this.AUTH_BASE_URL}/verify-email/`,
      { token }
    );
    return response.data;
  }

  async resendEmailVerification(email: string): Promise<{ message: string }> {
    const response: AxiosResponse<{ message: string }> = await this.client.post(
      `${this.AUTH_BASE_URL}/resend-verification/`,
      { email }
    );
    return response.data;
  }

  async requestPasswordReset(email: string): Promise<{ message: string }> {
    const response: AxiosResponse<{ message: string }> = await this.client.post(
      `${this.AUTH_BASE_URL}/password-reset/`,
      { email }
    );
    return response.data;
  }

  async confirmPasswordReset(
    token: string,
    newPassword: string
  ): Promise<{ message: string }> {
    const response: AxiosResponse<{ message: string }> = await this.client.post(
      `${this.AUTH_BASE_URL}/password-reset/confirm/`,
      { token, new_password: newPassword }
    );
    return response.data;
  }

  async changePassword(
    currentPassword: string,
    newPassword: string
  ): Promise<{ message: string }> {
    const response: AxiosResponse<{ message: string }> = await this.client.post(
      `${this.AUTH_BASE_URL}/change-password/`,
      {
        current_password: currentPassword,
        new_password: newPassword,
      }
    );
    return response.data;
  }

  async getCurrentUser(): Promise<User> {
    const response: AxiosResponse<User> = await this.client.get('/api/auth/me/');
    return response.data;
  }

  async updateProfile(userData: Partial<User>): Promise<User> {
    const response: AxiosResponse<User> = await this.client.patch('/api/auth/me/', userData);
    return response.data;
  }

  // Helper methods
  isAuthenticated(): boolean {
    const token = localStorage.getItem('accessToken');
    const refreshToken = localStorage.getItem('refreshToken');
    return !!(token && refreshToken);
  }

  getStoredUser(): User | null {
    const userString = localStorage.getItem('user');
    if (userString) {
      try {
        return JSON.parse(userString);
      } catch (error) {
        console.error('Error parsing stored user:', error);
        return null;
      }
    }
    return null;
  }

  getAccessToken(): string | null {
    return localStorage.getItem('accessToken');
  }
}

export const authService = new AuthService();
export default authService;
