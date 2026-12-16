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
    build: {
      outDir: 'build',
      rolldownOptions: {
        output: {
          // 画面は App.tsx の lazy で分ける。どの画面も使う React 系と MUI 系は別の塊にして、
          // 入口の塊を 500 kB の警告の内に収める（I693）。警告の上限（chunkSizeWarningLimit）は上げない
          codeSplitting: {
            groups: [
              {
                name: 'vendor-react',
                test: /node_modules[\\/](react|react-dom|react-router|react-router-dom|scheduler)[\\/]/,
              },
              { name: 'vendor-mui', test: /node_modules[\\/](@mui|@emotion)[\\/]/ },
            ],
          },
        },
      },
    },
    test: {
      globals: true,
      environment: 'jsdom',
      setupFiles: ['./src/setupTests.ts'],
      // 各テストの前にモックを片付ける（I693）。mockReset は呼び出しの記録と一度だけの値・後から付けた実装を消す
      // （CRA の Jest の既定 resetMocks に当たる）。restoreMocks は vi.spyOn の差し替えを元に戻す
      mockReset: true,
      restoreMocks: true,
    },
  };
});
