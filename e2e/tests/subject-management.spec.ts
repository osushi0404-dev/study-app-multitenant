import { test, expect } from '@playwright/test';
import * as path from 'path';

// I541（TC-E01）: 組織の管理者（e2e_user_a）が、科目を作り・名前を変え・削除する。
// 作った科目は問題も解答も無いので、削除の確認は科目名の入力なしで通る。
const authDir = path.join(__dirname, '..', '.auth');

test.describe('科目の編集・削除（I541）', () => {
  test('管理者が科目の名前を変え、削除できる', async ({ browser }) => {
    const ctx = await browser.newContext({ storageState: path.join(authDir, 'user_a.json') });
    const page = await ctx.newPage();
    const stamp = Date.now();
    const original = `E2E科目-${stamp}`;
    const renamed = `E2E科目改-${stamp}`;

    await page.goto('/subject-management');
    await page.getByRole('button', { name: '科目を追加' }).click();
    await page.getByRole('textbox', { name: /科目名/ }).fill(original);
    await page.getByRole('button', { name: '保存' }).click();
    const row = page.getByRole('row').filter({ hasText: original });
    await expect(row).toBeVisible();

    await row.getByRole('button', { name: '編集' }).click();
    const nameField = page.getByRole('textbox', { name: /科目名/ });
    await expect(nameField).toHaveValue(original);
    await nameField.fill(renamed);
    await page.getByRole('button', { name: '保存' }).click();
    const renamedRow = page.getByRole('row').filter({ hasText: renamed });
    await expect(renamedRow).toBeVisible();
    await expect(page.getByRole('row').filter({ hasText: original })).toHaveCount(0);

    await renamedRow.getByRole('button', { name: '削除' }).click();
    await expect(page.getByText('削除してよろしいですか？')).toBeVisible();
    await page.getByRole('button', { name: '削除する' }).click();
    await expect(page.getByRole('row').filter({ hasText: renamed })).toHaveCount(0);

    await ctx.close();
  });
});
