import { useEffect, useState } from 'react';
import { Box, CircularProgress } from '@mui/material';

/** 印を出すまでの待ち。一瞬で読み終わるときのちらつきを防ぐ（I693） */
export const PAGE_LOADING_DELAY_MS = 300;

interface PageLoadingProps {
  /** ログインの前の画面のように、画面全体の中央に出すとき */
  fullScreen?: boolean;
}

/** 画面のファイルを読み込む間の印（`Suspense` の fallback に使う） */
export default function PageLoading({ fullScreen = false }: PageLoadingProps) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setVisible(true), PAGE_LOADING_DELAY_MS);
    return () => clearTimeout(timer);
  }, []);

  if (!visible) {
    return null;
  }

  return (
    <Box
      sx={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        minHeight: fullScreen ? '100vh' : '50vh',
      }}
    >
      <CircularProgress aria-label="画面を読み込んでいます" />
    </Box>
  );
}
