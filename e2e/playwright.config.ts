import { defineConfig, devices } from '@playwright/test';
import dotenv from 'dotenv';
import path from 'path';

// .env.e2e をローカル開発用に読み込む。CI では e2e.yml がジョブごとに作る値が process.env に入る（secrets は使わない・I213）。
dotenv.config({ path: path.resolve(__dirname, '.env.e2e') });

const baseURL = process.env.BASE_URL || 'http://localhost:3000';
// trace にはログイン時に入力したパスワードが残る。CI の成果物は公開リポジトリで誰でも取れるため、CI では trace を作らない（I187）
const isCI = !!process.env.CI;
// e2e コンテナは http://frontend:3000 を開くため、CI（localhost）と同じく安全なコンテキストとして扱う（I187）。
// この起動オプションは画面なし専用版（headless shell）では効かないため、通常版の chromium（新しい画面なしモード）を使う。
// channel と起動の引数は WebKit では使えないので、chromium の project にだけ広げる（I814）
const chromiumUse = {
  channel: 'chromium',
  launchOptions: { args: [`--unsafely-treat-insecure-origin-as-secure=${new URL(baseURL).origin}`] },
};
const authedState = path.join(__dirname, '.auth', 'user_a.json');  // __dirname ベース: CI/コンテナ両方で正しく解決
// スマホの端末で流す spec（I814）。管理者の画面とパスキーの登録はパソコンだけ
const mobileAuthedSpecs = ['**/dashboard-layout.spec.ts', '**/quiz-session.spec.ts', '**/image-modal.spec.ts', '**/settings.spec.ts'];
const authSpec = '**/auth.spec.ts';  // 認証なしで流す spec（パソコン・スマホとも）

export default defineConfig({
  testDir: './tests',
  globalSetup: './global-setup.ts',
  use: {
    baseURL,
    screenshot: 'only-on-failure',
    trace: isCI ? 'off' : 'retain-on-failure',
  },
  retries: 2,
  // どの project も同じ利用者（user_a）で入り、クイズを始めるとその利用者の前の回が終わるので、1 本ずつ流す（I814）。
  // 仮の手当て: project ごとに利用者を分ければ並べて流せる（plan_I814.md の後に回す項目）
  workers: 1,
  projects: [
    // 認証済みユーザーAでのテスト（auth.spec.ts を除く全 .spec.ts に適用）
    {
      name: 'chromium-authed',
      use: {
        ...devices['Desktop Chrome'],
        ...chromiumUse,
        storageState: authedState,
      },
      testIgnore: authSpec,  // glob で明示除外（旧 testMatch 負の先読み regex はバグあり: I053 fix）
    },
    // 認証不要テスト（auth.spec.ts のみ。storageState を適用しない）
    {
      name: 'chromium-unauthed',
      use: {
        ...devices['Desktop Chrome'],
        ...chromiumUse,
      },
      testMatch: authSpec,
    },
    // スマホの端末（I814）。Pixel 7 は chromium、iPhone 15 は WebKit
    {
      name: 'mobile-chrome-authed',
      use: { ...devices['Pixel 7'], ...chromiumUse, storageState: authedState },
      testMatch: mobileAuthedSpecs,
    },
    {
      name: 'mobile-chrome-unauthed',
      use: { ...devices['Pixel 7'], ...chromiumUse },
      testMatch: authSpec,
    },
    {
      name: 'mobile-safari-authed',
      use: { ...devices['iPhone 15'], storageState: authedState },
      testMatch: mobileAuthedSpecs,
    },
    {
      name: 'mobile-safari-unauthed',
      use: { ...devices['iPhone 15'] },
      testMatch: authSpec,
    },
  ],
});
