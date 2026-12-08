import { test, expect } from '@playwright/test';
import { randomBytes } from 'crypto';
import * as path from 'path';

// 未認証状態を自己宣言。chromium-authed で誤実行されても auth state が混入しない（二重防御）。
// ログアウトフロー describe 内の test.use({ storageState: user_a.json }) が Playwright の
// 内側優先ルールにより上書きされるため、ログアウトテストの認証状態には影響しない。
test.use({ storageState: { cookies: [], origins: [] } });

// 未認証状態でのテスト（chromium-unauthed プロジェクトで実行）
test.describe('ログインフロー（未認証）', () => {
  test('正しい認証情報でログインしてダッシュボードに遷移する', async ({ page }) => {
    // E2E_TEST_PASSWORD は playwright.config.ts の dotenv.config() で .env.e2e から読み込まれる
    // CI では GitHub Actions Secrets から直接 process.env に注入される
    const password = process.env.E2E_TEST_PASSWORD || '';
    await page.goto('/login');
    await page.fill('[data-testid="email-input"]', 'e2e_user_a@example.com');
    await page.fill('[data-testid="password-input"]', password);
    await page.click('[data-testid="login-button"]');
    await expect(page).toHaveURL(/dashboard/);
  });

  test('誤ったパスワードでログインが拒否される', async ({ page }) => {
    await page.goto('/login');
    await page.fill('[data-testid="email-input"]', 'e2e_user_a@example.com');
    await page.fill('[data-testid="password-input"]', 'WrongPassword999!');
    await page.click('[data-testid="login-button"]');
    // エラーは react-hot-toast のトースト通知として表示される
    // バックエンドの ValidationError → custom_exception_handler → main_message='入力内容にエラーがあります'
    // ライブラリ内部クラスではなくユーザーが実際に見るテキストでアサートする（ライブラリ非依存）
    await expect(page.getByText('入力内容にエラーがあります')).toBeVisible();
    // ダッシュボードへの遷移が起きないことも確認
    await expect(page).toHaveURL(/login/);
  });
});

// I502: アクセストークンの延長と、延長もできないときの知らせ・戻り先（未認証のプロジェクトで動く）。
// テストの中で新しくログインし、ほかのテストと共有する .auth/*.json の refresh トークンを入れ替えない
test.describe('トークンの延長と期限切れ（I502）', () => {
  const loginAsUserC = async (page: import('@playwright/test').Page) => {
    await page.fill('[data-testid="email-input"]', 'e2e_user_c@example.com');
    await page.fill('[data-testid="password-input"]', process.env.E2E_TEST_PASSWORD || '');
    await page.click('[data-testid="login-button"]');
  };

  test('I502 TC-13: アクセストークンが無効でも /api/auth/refresh/ で延長して画面が続き、refresh が入れ替わる', async ({ page }) => {
    await page.goto('/login');
    await loginAsUserC(page);
    await expect(page).toHaveURL(/dashboard/);

    const refreshBefore = await page.evaluate(() => localStorage.getItem('refreshToken'));
    await page.evaluate(() => localStorage.setItem('accessToken', 'invalid-access'));
    const refreshResponse = page.waitForResponse((response) => response.url().endsWith('/api/auth/refresh/'));
    await page.goto('/dashboard');

    expect((await refreshResponse).status()).toBe(200);
    await expect(page).toHaveURL(/\/dashboard$/);
    const refreshAfter = await page.evaluate(() => localStorage.getItem('refreshToken'));
    expect(refreshAfter).toBeTruthy();
    expect(refreshAfter).not.toBe(refreshBefore);
  });

  test('I502 TC-14: 延長もできないと期限切れを知らせ、ログインし直すと元の画面に戻る', async ({ page }) => {
    await page.goto('/login');
    await loginAsUserC(page);
    await expect(page).toHaveURL(/dashboard/);

    await page.evaluate(() => {
      localStorage.setItem('accessToken', 'invalid');
      localStorage.setItem('refreshToken', 'invalid');
    });
    await page.goto('/settings');

    await expect(page).toHaveURL(/\/login\?reason=session_expired&next=%2Fsettings$/);
    await expect(page.getByText('セッションが期限切れです。再度ログインしてください。')).toBeVisible();
    await loginAsUserC(page);
    await expect(page).toHaveURL(/\/settings$/);
  });
});

// I539→I665: 招待リンクなしの会員登録（以前の /register）→ ログイン → 「公式」の組織の科目を学ぶ科目に選ぶ → クイズを始める
// （未認証のプロジェクトで動く）。I665 から、ひとりの利用者は科目・問題を作らず、公式の科目・問題を読むだけで学ぶ
// （設計確認メモ Q3）。公式の科目は e2e-init の種データの「E2E ひとり用の科目」（問題 1 問）。ユーザー ID は時刻で毎回変える
test.describe('招待なしの会員登録（I539・I665）', () => {
  test('登録して、公式の科目を学ぶ科目に選び、クイズを始められる', async ({ page }) => {
    // 登録画面のパスワードの決まり（大文字・小文字・数字）を満たす値をその場で作る。
    // CI の E2E_TEST_PASSWORD は 16 進（小文字と数字だけ）で決まりを満たさないので使わない（I539 の fix-loop）
    const password = `Aa1-${randomBytes(16).toString('hex')}`;
    const userId = `i539_${Date.now()}`;

    // 1) 会員登録の画面を開く（ログイン画面の入口は I666 で「使い始める」〔/signup〕に変えた。/register は撤去〔#668〕まで URL で開ける）
    await page.goto('/register');

    // 2) 科目選びの段は無く、「登録する」で登録を終える
    await expect(page.getByText('科目選択')).toHaveCount(0);
    await page.getByLabel('メールアドレス').fill(`${userId}@example.com`);
    await page.getByLabel('ユーザーID').fill(userId);
    await page.getByLabel('パスワード', { exact: true }).fill(password);
    await page.getByLabel('パスワード確認').fill(password);
    await page.getByRole('button', { name: '登録する' }).click();
    await expect(page.getByText('登録が完了しました。メール認証を行ってからログインしてください。')).toBeVisible();

    // 3) ログイン画面へ移り、登録した人でログインする
    await expect(page).toHaveURL(/\/login/, { timeout: 10000 });
    await page.fill('[data-testid="email-input"]', `${userId}@example.com`);
    await page.fill('[data-testid="password-input"]', password);
    await page.click('[data-testid="login-button"]');
    await expect(page).toHaveURL(/dashboard/);

    // 4) 公式の科目があるので、作る案内ではなく学ぶ科目を選ぶ案内が出て、クイズはまだ始められない
    await expect(page.getByText(/まず科目と問題を作りましょう/)).toHaveCount(0);
    await expect(page.locator('[data-testid="start-quiz-button"]')).toBeDisabled();

    // 5) 公式の科目を学ぶ科目に選んで保存する（signup.spec.ts の TC-25 と同じ操作）
    await page.getByRole('link', { name: '学ぶ科目を選ぶ' }).click();
    await page.getByRole('checkbox', { name: 'E2E ひとり用の科目' }).check();
    await page.getByRole('button', { name: '学ぶ科目を保存' }).click();
    await expect(page.getByText('学ぶ科目を保存しました')).toBeVisible();

    // 6) ダッシュボードからクイズを始めると、公式の問題が出る
    await page.goto('/dashboard');
    const startButton = page.locator('[data-testid="start-quiz-button"]');
    await expect(startButton).toBeEnabled();
    await startButton.click();
    await expect(page).toHaveURL(/\/quiz\?subject=/);
    await expect(page.getByText('E2E ひとり用の問題文です。')).toBeVisible();
  });
});

// 認証済み状態でのテスト（test.use でプロジェクト設定を上書き）
test.describe('ログアウトフロー（認証済み）', () => {
  test.use({ storageState: path.join(__dirname, '..', '.auth', 'user_a.json') });  // tests/ の親ディレクトリの .auth/

  test('ログアウト後にログイン画面に戻る', async ({ page }) => {
    await page.goto('/dashboard');
    await page.click('[data-testid="user-menu-button"]');
    await page.click('[data-testid="logout-button"]');
    await expect(page).toHaveURL(/login/);
  });
});
