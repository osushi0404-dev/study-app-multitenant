import React, { createContext, useContext, useState, useEffect, useCallback, ReactNode, useRef } from 'react';
import authService from '../services/auth.service';
import passkeyService, { CredentialJSON, getPasskeyAssertion } from '../services/passkey.service';
import { registrationLinkService } from '../services/member.service';
import { signupService } from '../services/signup.service';
import { organizationService } from '../services/organization.service';
import { PASSKEY_LOGIN_FAILED } from '../utils/passkeyErrors';
import apiClient, { describeError } from '../services/api';
import { User } from '../services/types';
import { toast } from 'react-hot-toast';
import { showErrorToast, showSuccessToast } from '../components/ErrorToast';

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  loginWithPasskey: () => Promise<void>;
  completeRegistrationLink: (args: {
    token: string; challengeId: string; credential: CredentialJSON; subjectIds: number[];
  }) => Promise<void>;
  completeSignup: (args: { challengeId: string; credential: CredentialJSON }) => Promise<void>;
  logout: () => Promise<void>;
  /** 本人の退会（I759）。成功したら手元の保存だけを消してログアウトの状態にする。知らせと移動は呼ぶ側 */
  withdraw: (reauthToken: string) => Promise<void>;
  /** 組織の解約（I760）。成功したら退会と同じく手元の保存だけを消す。知らせと移動は呼ぶ側 */
  deleteOrganization: (reauthToken: string) => Promise<void>;
  verifyEmail: (token: string) => Promise<void>;
  resendEmailVerification: (email: string) => Promise<void>;
  requestPasswordReset: (email: string) => Promise<void>;
  confirmPasswordReset: (token: string, newPassword: string) => Promise<void>;
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>;
  updateProfile: (userData: Partial<User>) => Promise<void>;
  /** ログイン中の人の情報（組織名など）をサーバーから読み直す（組織の情報を直した後・I678） */
  refreshUser: () => Promise<void>;
  extendSession: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

interface AuthProviderProps {
  children: ReactNode;
}

export const AuthProvider: React.FC<AuthProviderProps> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  // Auto-logout functionality
  const timeoutRef = useRef<NodeJS.Timeout | null>(null);
  const warningTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const warningShownRef = useRef(false);
  const TIMEOUT_MINUTES = 30;
  const WARNING_MINUTES = 5;

  // Initialize auth state on app load
  useEffect(() => {
    const initializeAuth = async () => {
      setLoading(true);

      // Check if user data is stored
      const storedUser = authService.getStoredUser();
      const accessToken = authService.getAccessToken();

      if (storedUser && accessToken) {
        setUser(storedUser);
        apiClient.setAuthToken(accessToken);

        // Verify token is still valid by fetching current user
        try {
          const currentUser = await authService.getCurrentUser();
          setUser(currentUser);
          localStorage.setItem('user', JSON.stringify(currentUser));
        } catch (error) {
          // 延長もできずにログイン画面への読み込み直しが始まっている。ここでログアウトの状態にすると
          // ProtectedRoute がルーターで先に移り、期限切れの知らせと戻り先が消えるので、読み込み中のまま待つ（I502）
          if (apiClient.isRedirectingToLogin) return;
          console.error('Token validation failed:', describeError(error));
          // Silent logout without showing error message
          localStorage.removeItem('accessToken');
          localStorage.removeItem('refreshToken');
          localStorage.removeItem('user');
          setUser(null);
          apiClient.removeAuthToken();
        }
      }

      setLoading(false);
    };

    initializeAuth();
  }, []);

  const clearLogoutTimers = useCallback(() => {
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
    }
    if (warningTimeoutRef.current) {
      clearTimeout(warningTimeoutRef.current);
    }
  }, []);

  const handleLogout = useCallback(async () => {
    clearLogoutTimers();
    await authService.logout();
    setUser(null);
    apiClient.removeAuthToken();
  }, [clearLogoutTimers]);

  // 退会・解約の後は refresh がもう失効しているので、ログアウトの API は呼ばず手元の保存だけを消す（I759・I760）
  const endDeletedSession = useCallback(() => {
    clearLogoutTimers();
    authService.clearLocalSession();
    setUser(null);
  }, [clearLogoutTimers]);

  const withdraw = useCallback(async (reauthToken: string) => {
    await authService.withdraw(reauthToken);
    endDeletedSession();
  }, [endDeletedSession]);

  const deleteOrganization = useCallback(async (reauthToken: string) => {
    await organizationService.delete(reauthToken);
    endDeletedSession();
  }, [endDeletedSession]);

  const resetAutoLogoutTimer = useCallback(() => {
    // Clear existing timers
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
    }
    if (warningTimeoutRef.current) {
      clearTimeout(warningTimeoutRef.current);
    }

    // Reset warning flag
    warningShownRef.current = false;

    if (!user) return;

    const timeoutMs = TIMEOUT_MINUTES * 60 * 1000;
    const warningMs = (TIMEOUT_MINUTES - WARNING_MINUTES) * 60 * 1000;

    // Set warning timer
    warningTimeoutRef.current = setTimeout(() => {
      if (!warningShownRef.current && user) {
        warningShownRef.current = true;
        toast((t) => (
          <div>
            <strong>セッション期限警告</strong>
            <br />
            {WARNING_MINUTES}分後に自動ログアウトします
            <br />
            <button
              onClick={() => {
                toast.dismiss(t.id);
                resetAutoLogoutTimer();
              }}
              style={{
                marginTop: '8px',
                padding: '4px 8px',
                backgroundColor: '#007bff',
                color: 'white',
                border: 'none',
                borderRadius: '4px',
                cursor: 'pointer',
              }}
            >
              セッション延長
            </button>
          </div>
        ), {
          duration: WARNING_MINUTES * 60 * 1000,
          icon: '⚠️',
        });
      }
    }, warningMs);

    // Set logout timer
    timeoutRef.current = setTimeout(async () => {
      if (user) {
        showErrorToast({ response: { data: { error: { main_message: 'セッションタイムアウト', sub_message: '再度ログインしてください' } } } });
        await handleLogout();
      }
    }, timeoutMs);
  }, [user, handleLogout]);

  const extendSession = () => {
    resetAutoLogoutTimer();
    showSuccessToast('セッションを延長しました');
  };

  // ログインの応答を保存して、ログインした状態にする（パスワード・パスキーで同じ・I619）
  const establishSession = (loginResponse: { access: string; refresh: string; user: User }) => {
    localStorage.setItem('accessToken', loginResponse.access);
    localStorage.setItem('refreshToken', loginResponse.refresh);
    localStorage.setItem('user', JSON.stringify(loginResponse.user));

    apiClient.setAuthToken(loginResponse.access);
    setUser(loginResponse.user);

    // Start auto-logout timer
    setTimeout(() => resetAutoLogoutTimer(), 100);

    showSuccessToast('ログインしました');
  };

  const login = async (email: string, password: string) => {
    try {
      establishSession(await authService.login({ email, password }));
    } catch (error: any) {
      showErrorToast(error);
      throw error;
    }
  };

  // パスキーでログイン（I619）。失敗の理由は見分けず、次にすることを書いた決まった文を出す
  const loginWithPasskey = async () => {
    try {
      const options = await passkeyService.loginOptions();
      const credential = await getPasskeyAssertion(options);
      const loginResponse = await passkeyService.login(options.challenge_id, credential);
      establishSession({ ...loginResponse, user: loginResponse.user as unknown as User });
    } catch (error) {
      toast.error(PASSKEY_LOGIN_FAILED);
      throw error;
    }
  };

  // 登録用リンクでパスキーを登録し、その利用者としてログインする（I620）。
  // リンクの値は引数でだけ受け、保存領域・console に置かない。失敗の文は呼ぶ画面が出す。
  // subjectIds は初めての登録で選んだ学ぶ科目（作り直しでは空・I744）
  const completeRegistrationLink = async ({ token, challengeId, credential, subjectIds }: {
    token: string; challengeId: string; credential: CredentialJSON; subjectIds: number[];
  }) => {
    const loginResponse = await registrationLinkService.complete(token, challengeId, credential, subjectIds);
    establishSession({ ...loginResponse, user: loginResponse.user as unknown as User });
  };

  // /signup でパスキーを登録し、作った利用者としてログインする（I666）。失敗の文は呼ぶ画面が出す
  const completeSignup = async ({ challengeId, credential }: { challengeId: string; credential: CredentialJSON }) => {
    const loginResponse = await signupService.complete(challengeId, credential);
    establishSession({ ...loginResponse, user: loginResponse.user as unknown as User });
  };

  const logout = async () => {
    try {
      await handleLogout();
      showSuccessToast('ログアウトしました');
    } catch (error) {
      console.error('Logout error:', error);
      // Still proceed with local logout even if API call fails
      await handleLogout();
    }
  };

  const verifyEmail = async (token: string) => {
    try {
      await authService.verifyEmail(token);
      showSuccessToast('メールアドレスが確認されました');
    } catch (error: any) {
      showErrorToast(error);
      throw error;
    }
  };

  const resendEmailVerification = async (email: string) => {
    try {
      await authService.resendEmailVerification(email);
      showSuccessToast('確認メールを再送信しました');
    } catch (error: any) {
      showErrorToast(error);
      throw error;
    }
  };

  const requestPasswordReset = async (email: string) => {
    try {
      await authService.requestPasswordReset(email);
      showSuccessToast('パスワードリセットのメールを送信しました');
    } catch (error: any) {
      showErrorToast(error);
      throw error;
    }
  };

  const confirmPasswordReset = async (token: string, newPassword: string) => {
    try {
      await authService.confirmPasswordReset(token, newPassword);
      showSuccessToast('パスワードがリセットされました');
    } catch (error: any) {
      showErrorToast(error);
      throw error;
    }
  };

  const changePassword = async (currentPassword: string, newPassword: string) => {
    try {
      await authService.changePassword(currentPassword, newPassword);
      showSuccessToast('パスワードが変更されました');
    } catch (error: any) {
      showErrorToast(error);
      throw error;
    }
  };

  const refreshUser = async () => {
    const currentUser = await authService.getCurrentUser();
    setUser(currentUser);
    localStorage.setItem('user', JSON.stringify(currentUser));
  };

  const updateProfile = async (userData: Partial<User>) => {
    try {
      const updatedUser = await authService.updateProfile(userData);
      setUser(updatedUser);
      localStorage.setItem('user', JSON.stringify(updatedUser));
      showSuccessToast('プロフィールが更新されました');
    } catch (error: any) {
      showErrorToast(error);
      throw error;
    }
  };

  // Add activity listeners when user is logged in
  useEffect(() => {
    if (!user) return;

    const events = [
      'mousedown',
      'mousemove',
      'keypress',
      'scroll',
      'touchstart',
      'click',
    ];

    const resetOnActivity = () => {
      resetAutoLogoutTimer();
    };

    // Add event listeners for user activity
    events.forEach(event => {
      document.addEventListener(event, resetOnActivity, true);
    });

    // Handle page visibility change
    const handleVisibilityChange = () => {
      if (!document.hidden && user) {
        resetAutoLogoutTimer();
      }
    };

    // Handle window focus
    const handleWindowFocus = () => {
      if (user) {
        resetAutoLogoutTimer();
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    window.addEventListener('focus', handleWindowFocus);

    // Start initial timer
    resetAutoLogoutTimer();

    // Cleanup function
    return () => {
      events.forEach(event => {
        document.removeEventListener(event, resetOnActivity, true);
      });
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      window.removeEventListener('focus', handleWindowFocus);

      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
      if (warningTimeoutRef.current) {
        clearTimeout(warningTimeoutRef.current);
      }
    };
  }, [user, resetAutoLogoutTimer]);

  return (
    <AuthContext.Provider value={{
      user,
      loading,
      login,
      loginWithPasskey,
      completeRegistrationLink,
      completeSignup,
      logout,
      withdraw,
      deleteOrganization,
      verifyEmail,
      resendEmailVerification,
      requestPasswordReset,
      confirmPasswordReset,
      changePassword,
      updateProfile,
      refreshUser,
      extendSession,
    }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
