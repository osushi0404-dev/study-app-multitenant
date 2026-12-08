import { lazy, Suspense } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import CssBaseline from '@mui/material/CssBaseline';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

import { AuthProvider } from './contexts/AuthContext';
import { ThemeProvider as CustomThemeProvider } from './contexts/ThemeContext';
import { NotificationProvider } from './contexts/NotificationContext';
import ProtectedRoute from './components/ProtectedRoute';
import AdminRoute from './components/AdminRoute';
import OrgAdminRoute from './components/OrgAdminRoute';
import Layout from './components/Layout';
import NavigationLogger from './components/NavigationLogger';
import PageLoading from './components/PageLoading';
import RouteErrorBoundary from './components/RouteErrorBoundary';

// Accessibility
import AccessibilityProvider from './components/AccessibilityProvider';
import './styles/accessibility.css';

import { MEMBER_MANAGEMENT_PATH, PASSKEY_SETUP_PATH, SIGNUP_PATH } from './constants/routes';
import AppToaster from './components/AppToaster';

// Pages: 最初に開く Login 以外は、開いたときに読み込む（規約 §10・I693）
import Login from './pages/Login';
const Register = lazy(() => import('./pages/Register'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const QuizManagement = lazy(() => import('./pages/QuizManagement'));
const QuizSession = lazy(() => import('./pages/QuizSession'));
const Statistics = lazy(() => import('./pages/Statistics'));
const Settings = lazy(() => import('./pages/Settings'));
const PasswordReset = lazy(() => import('./pages/PasswordReset'));
const EmailVerification = lazy(() => import('./pages/EmailVerification'));
const Monitoring = lazy(() => import('./pages/Monitoring'));
const UserManagement = lazy(() => import('./pages/UserManagement'));
const UserCreate = lazy(() => import('./pages/UserCreate'));
const UserEdit = lazy(() => import('./pages/UserEdit'));
const SubjectManagement = lazy(() => import('./pages/SubjectManagement'));
const SubjectDetail = lazy(() => import('./pages/SubjectDetail'));
const MemberManagement = lazy(() => import('./pages/MemberManagement'));
const PasskeySetup = lazy(() => import('./pages/PasskeySetup'));
const Signup = lazy(() => import('./pages/Signup'));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

/**
 * 画面の道筋。読み込み中と読み込みの失敗は画面全体の中央に出す（ログインの後の画面は Layout の中で受ける・I693）
 */
function AppRoutes() {
  const location = useLocation();
  return (
    <RouteErrorBoundary resetKey={location.pathname} fullScreen>
      <Suspense fallback={<PageLoading fullScreen />}>
        <Routes>
          {/* Public Routes - 組織別登録URLを先に配置 */}
          <Route path="/login" element={<Login />} />
          <Route path="/register/:organizationSlug" element={<Register />} />
          <Route path="/register" element={<Register />} />
          <Route path="/password-reset" element={<PasswordReset />} />
          <Route path="/verify-email" element={<EmailVerification />} />
          {/* I620: 登録用リンクで開くパスキーの登録（ログイン不要） */}
          <Route path={PASSKEY_SETUP_PATH} element={<PasskeySetup />} />
          <Route path={SIGNUP_PATH} element={<Signup />} />

          {/* Protected Routes */}
          <Route path="/" element={<ProtectedRoute><Layout /></ProtectedRoute>}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="quiz-management" element={<OrgAdminRoute><QuizManagement /></OrgAdminRoute>} />
            <Route path="quiz/:id?" element={<QuizSession />} />
            <Route path="statistics" element={<Statistics />} />
            <Route path="settings" element={<Settings />} />
            <Route path="monitoring" element={<Monitoring />} />
            <Route path="subject-management" element={<OrgAdminRoute><SubjectManagement /></OrgAdminRoute>} />
            <Route path="subject-management/:id" element={<OrgAdminRoute><SubjectDetail /></OrgAdminRoute>} />
            <Route path={MEMBER_MANAGEMENT_PATH.slice(1)} element={<OrgAdminRoute><MemberManagement /></OrgAdminRoute>} />

            {/* Admin Routes */}
            <Route path="admin/users" element={<AdminRoute><UserManagement /></AdminRoute>} />
            <Route path="admin/users/new" element={<AdminRoute><UserCreate /></AdminRoute>} />
            <Route path="admin/users/:id/edit" element={<AdminRoute><UserEdit /></AdminRoute>} />
          </Route>

          {/* Catch all route */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </RouteErrorBoundary>
  );
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <CustomThemeProvider>
        <AccessibilityProvider>
          <AuthProvider>
              <NotificationProvider>
              {/* 画面の移動を React の遷移にしない。遷移のままだと、読み込みの間も前の画面が残って読み込み中の印が出ない（I693） */}
              <Router useTransitions={false}>
              <NavigationLogger />
              <CssBaseline />
              {/* 通知の置き場所と、ほかの操作を塞がない指定は AppToaster に置く（I636） */}
              <AppToaster />

              <AppRoutes />
              </Router>
              </NotificationProvider>
            </AuthProvider>
        </AccessibilityProvider>
      </CustomThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
