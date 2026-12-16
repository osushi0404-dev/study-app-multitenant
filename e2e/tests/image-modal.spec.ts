import { test, expect, Page } from '@playwright/test';

/**
 * I776: 画像を押すと拡大の画面（ImageModal）が開き、閉じられる。画面ごと落ちない。
 *
 * アイコンを 1 つずつのファイルから既定の読み込みで読むと（import CloseIcon from '@mui/icons-material/Close'）、
 * Vite 8 の開発のサーバー・本番のビルドでは部品でなく入れ物になり、描くときに画面ごと落ちていた。
 * 単体テスト（Vitest）では再現しないので、開発のサーバーで動く E2E で固定する。
 * e2e-init のシードで、E2E Quiz Subject の問題に問題の画像・解説の画像が 1 枚ずつ付く（seed_e2e.py の _seed_problem_images）。
 */
const QUESTION = 'E2E テスト用の問題文です。';
const CRASH_TEXT = '画面を表示できませんでした';

const collectPageErrors = (page: Page): string[] => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  return errors;
};

/** 画面ごと落ちていない: 全体のエラーの画面が無く、ページのエラーが 0 件 */
const expectNoCrash = async (page: Page, errors: string[]) => {
  await expect(page.getByText(CRASH_TEXT)).toHaveCount(0);
  expect(errors).toEqual([]);
};

/** 名前の画像のボタンを押して拡大の画面を開き、閉じるボタンで閉じる。拡大の画面は最後に開いたダイアログ */
const openAndCloseImage = async (page: Page, imageButtonName: string) => {
  await page.getByRole('button', { name: imageButtonName }).click();
  const enlarged = page.getByRole('img', { name: '拡大画像' });
  await expect(enlarged).toBeVisible();
  const modal = page.getByRole('dialog').filter({ has: enlarged });
  await modal.getByRole('button').click();
  await expect(enlarged).toHaveCount(0);
};

test.describe('画像の拡大の画面', () => {
  test('クイズで問題の画像・解説の画像を押すと拡大の画面が開き、閉じてクイズを続けられる', async ({ page }) => {
    const errors = collectPageErrors(page);
    await page.goto('/dashboard');
    await page.click('[data-testid="start-quiz-button"]');
    await expect(page).toHaveURL(/\/quiz\?subject=\d+/);
    await expect(page.getByText(QUESTION)).toBeVisible();

    await openAndCloseImage(page, '問題画像 1枚目。クリックで拡大表示');
    // 閉じた後も問題のまま答えられる
    await page.locator('[data-testid="choice-option"]').first().click();
    await expect(page.locator('[data-testid="answer-result"]')).toBeVisible();

    await openAndCloseImage(page, '解説画像 1枚目。クリックで拡大表示');
    await expect(page.locator('[data-testid="answer-result"]')).toBeVisible();

    await expectNoCrash(page, errors);
  });

  test('問題管理のプレビューで正解の印が出て、画像を押すと拡大の画面が開き、閉じられる', async ({ page }) => {
    const errors = collectPageErrors(page);
    await page.goto('/quiz-management');
    const row = page.getByRole('row').filter({ hasText: QUESTION });
    await row.getByRole('button', { name: 'プレビュー' }).click();

    const preview = page.getByRole('dialog').filter({ hasText: QUESTION });
    await expect(preview.locator('.MuiChip-root').filter({ hasText: '正解' }).locator('[data-testid="CheckCircleIcon"]')).toHaveCount(1);

    await openAndCloseImage(page, '問題画像 1枚目。クリックで拡大表示');
    await expect(preview).toBeVisible();

    await expectNoCrash(page, errors);
  });
});
