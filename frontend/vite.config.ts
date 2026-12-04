/// <reference types="vitest/config" />
import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// 画面の組み立て・開発のサーバー・テスト（Vitest）の設定（I551）。
// ここで読む BACKEND_URL・CHOKIDAR_USEPOLLING は設定の中だけで使い、画面には渡さない
// （画面に埋め込まれるのは VITE_ で始まる値だけ。規約 §11）。
// この設定ファイルは型チェック（tsconfig.json の include: src）の外。TypeScript 4.9 では
// vite の型を解決できないため（#560 で tsconfig.node.json を足す）。
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  return {
    plugins: [react()],
    server: {
      host: true,
      port: 3000,
      strictPort: true,
      // 手元の e2e コンテナは http://frontend:3000 で開く。localhost・IP 以外の名前は既定で断られる
      // （DNS リバインディングの守り）ので、その名前だけを許す。true（全部許す）にしない
      allowedHosts: ['frontend'],
      // Windows のフォルダを WSL の Docker で開くと変更の通知が届かないので、見回りで気づく
      watch: { usePolling: env.CHOKIDAR_USEPOLLING === 'true' },
      proxy: {
        '/api': {
          target: env.BACKEND_URL || 'http://localhost:8000',
          changeOrigin: true,
        },
      },
    },
    // 本番の Dockerfile・nginx・.gitignore と同じ置き場所。build.target は Vite の既定（I551 の設計確認メモ）
    build: { outDir: 'build' },
    test: {
      globals: true,
      environment: 'jsdom',
      setupFiles: ['./src/setupTests.ts'],
    },
  };
});
