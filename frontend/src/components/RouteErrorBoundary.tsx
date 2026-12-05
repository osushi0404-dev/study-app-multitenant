import { Component, type ErrorInfo, type ReactNode } from 'react';
import { Alert, Box, Button } from '@mui/material';

interface RouteErrorBoundaryProps {
  children: ReactNode;
  /** 今の道筋。変わったら失敗の表示を消す（同じ画面の中の移動で画面の状態を失わないよう、作り直しには使わない） */
  resetKey: string;
  /** ログインの前の画面のように、画面全体の中央に出すとき */
  fullScreen?: boolean;
  /** 「再読み込み」で呼ぶ。既定はページの読み直し（公開し直しで画面のファイルの名前が変わっても、新しい index.html から読み直せる） */
  onRetry?: () => void;
}

interface RouteErrorBoundaryState {
  hasError: boolean;
}

const reloadPage = () => window.location.reload();

/**
 * 画面の読み込みの失敗と描画の例外を受け、その場所に理由と「再読み込み」を出す（規約 §10・ux-rules §1・I693）。
 * React の Error Boundary はクラスの部品でしか書けない。
 */
export default class RouteErrorBoundary extends Component<RouteErrorBoundaryProps, RouteErrorBoundaryState> {
  state: RouteErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): RouteErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('画面の表示に失敗しました:', error, info.componentStack);
  }

  componentDidUpdate(prevProps: RouteErrorBoundaryProps) {
    if (this.state.hasError && prevProps.resetKey !== this.props.resetKey) {
      this.setState({ hasError: false });
    }
  }

  render() {
    const { children, fullScreen = false, onRetry = reloadPage } = this.props;
    if (!this.state.hasError) {
      return children;
    }

    return (
      <Box
        sx={{
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          minHeight: fullScreen ? '100vh' : undefined,
          p: 2,
        }}
      >
        <Alert
          severity="error"
          action={
            <Button color="inherit" onClick={onRetry}>
              再読み込み
            </Button>
          }
        >
          画面を表示できませんでした。再読み込みしてください。
        </Alert>
      </Box>
    );
  }
}
