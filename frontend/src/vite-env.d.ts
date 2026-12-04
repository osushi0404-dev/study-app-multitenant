/// <reference types="vite/client" />
/// <reference types="vitest/globals" />

// 画面に埋め込まれる環境変数（誰でも読めるので秘密を入れない。規約 §11）
interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_API_TIMEOUT?: string;
  readonly VITE_ENABLE_API_LOGGING?: string;
}
