import { test, expect, Page, BrowserContext } from '@playwright/test';

// I666 TC-24・TC-25: ログインしていない人が /signup で登録し、仮想の認証器でパスキーを作って使い始める。
// 共有の storageState を使わない（ログアウトで共有の refresh を失効させないため）。
// ユーザー ID・メールアドレスは毎回ちがう値にする（何度流しても同じに確かめられる）。
// ひとりで使う人の科目は、e2e-init の種データが「公式」の組織に置く「E2E ひとり用の科目」（問題 1 問）。ひとりで使う人は
// 本人だけの組織に入り、公式の科目を読むだけで学ぶ（I665 TC-21）
test.use({ storageState: { cookies: [], origins: [] } });

async function addVirtualAuthenticator(context: BrowserContext, page: Page) {
  const cdp = await context.newCDPSession(page);
  await cdp.send('WebAuthn.enable');
  await cdp.send('WebAuthn.addVirtualAuthenticator', {
    options: {
      protocol: 'ctap2',
      transport: 'internal',
      hasResidentKey: true,
      hasUserVerification: true,
      isUserVerified: true,
      automaticPresenceSimulation: true,
    },
  });
}

const uniqueId = (prefix: string) => `${prefix}_${Date.now()}`;

test('TC-24: 組織で使う — 登録してダッシュボードが開き、ログアウトの後にパスキーでログインできる', async ({ page, context }) => {
  test.setTimeout(60_000);  // 登録・ログアウト・ログインまで通すので、既定の 30 秒では足りない
  const userId = uniqueId('e2e_org');
  await addVirtualAuthenticator(context, page);

  await page.goto('/login');
  await page.getByRole('link', { name: '使い始める' }).click();
  await expect(page).toHaveURL(/\/signup$/);
  await page.getByRole('button', { name: /組織で使う/ }).click();
  await page.getByLabel('組織名').fill(`E2E 組織 ${userId}`);
  await page.getByRole('radio', { name: '学校' }).check();
  await page.getByRole('combobox', { name: 'カテゴリー' }).click();
  await page.getByRole('option').first().click();
  await page.getByLabel('ユーザーID').fill(userId);
  await page.getByLabel('メールアドレス').fill(`${userId}@example.com`);
  await page.getByRole('button', { name: 'パスキーを登録して始める' }).click();

  await page.waitForURL('**/dashboard');
  await expect(page.getByText(/まず科目と問題を作りましょう/)).toBeVisible();

  // I678 TC-15: 登録の後の「はじめにすること」と、組織の情報の編集
  const gettingStarted = page.getByRole('region', { name: 'はじめにすること' });
  await expect(gettingStarted).toBeVisible();
  await expect(gettingStarted.getByRole('link', { name: '科目を作る' })).toBeVisible();
  await expect(gettingStarted.getByRole('link', { name: '問題を取り込む' })).toHaveAttribute('aria-disabled', 'true');
  await expect(gettingStarted.getByText('準備中')).toBeVisible();
  await expect(gettingStarted.getByRole('link', { name: 'メンバーを招く' })).toBeVisible();

  const newName = `E2E 改名 ${userId}`;
  await page.goto('/settings');
  const organizationInfo = page.getByRole('region', { name: '組織の情報' });
  const nameField = organizationInfo.getByLabel('組織名');
  await expect(nameField).toHaveValue(`E2E 組織 ${userId}`);
  await nameField.fill(newName);
  await organizationInfo.getByRole('button', { name: '保存' }).click();
  await expect(page.getByText('組織の情報を保存しました')).toBeVisible();
  await page.goto('/subject-management');
  await expect(page.getByRole('heading', { name: `科目管理 — ${newName}` })).toBeVisible();

  await page.click('[data-testid="user-menu-button"]');
  await page.click('[data-testid="logout-button"]');
  await expect(page).toHaveURL(/login/);
  await page.getByRole('button', { name: 'パスキーでログイン' }).click();
  await page.waitForURL('**/dashboard');
});

test('TC-25: ひとりで使う — 用意された科目を学ぶ科目に選び、クイズの問題が出る', async ({ page, context }) => {
  test.setTimeout(60_000);
  const userId = uniqueId('e2e_solo');
  await addVirtualAuthenticator(context, page);

  await page.goto('/signup');
  await page.getByRole('button', { name: /ひとりで使う/ }).click();
  await expect(page.getByLabel('組織名')).toHaveCount(0);
  await page.getByLabel('ユーザーID').fill(userId);
  await page.getByLabel('メールアドレス').fill(`${userId}@example.com`);
  await page.getByRole('button', { name: 'パスキーを登録して始める' }).click();

  await page.waitForURL('**/dashboard');
  await page.getByRole('link', { name: '学ぶ科目を選ぶ' }).click();
  await page.getByRole('checkbox', { name: 'E2E ひとり用の科目' }).check();
  await page.getByRole('button', { name: '学ぶ科目を保存' }).click();
  await expect(page.getByText('学ぶ科目を保存しました')).toBeVisible();

  await page.goto('/dashboard');
  await page.click('[data-testid="start-quiz-button"]');
  await expect(page).toHaveURL(/\/quiz\?subject=\d+/);
  await expect(page.getByText('E2E ひとり用の問題文です。')).toBeVisible();
});
