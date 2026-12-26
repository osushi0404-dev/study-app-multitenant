import { test, expect, Page } from '@playwright/test';
import fs from 'fs';
import path from 'path';

// I828: 本番の構成（DEBUG=False・組み立てた画面・gunicorn・nginx・https）で、中心の流れが通ること。
// 登録用リンク（create_official_organization の出力）を registration-link.txt で受け取る。1 回しか使えない。
const LINK_FILE = path.join(__dirname, 'registration-link.txt');
const IMAGE_SIZE = 1180;
// ログイン前の画面が利用者の設定を読みに行って 401 になる記録（NotificationContext。開発でも同じ）。ほかのエラーは落とす
const KNOWN_ERRORS = [/ 401 \(Unauthorized\) \/api\/settings\/$/, /^Error loading user settings for notifications: Error: No refresh token available/];
const SHOTS = path.join(__dirname, '..', 'test-results', 'prod-shots');

function takeRegistrationLink(): string {
  const link = fs.readFileSync(LINK_FILE, 'utf8').match(/https:\/\/\S+#token=\S+/)?.[0];
  fs.rmSync(LINK_FILE);
  if (!link) throw new Error('registration-link.txt に登録用リンクがありません');
  return link;
}

async function addVirtualAuthenticator(page: Page) {
  const cdp = await page.context().newCDPSession(page);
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

/** 科目と、nginx の既定の上限（1MB）を超える画像を付けた問題を、画面と同じ API で作る */
async function createProblemWithLargeImage(page: Page, subjectName: string) {
  return page.evaluate(async ({ imageSize, name }) => {
    const headers = { Authorization: `Bearer ${localStorage.getItem('accessToken')}` };
    const subject = await fetch('/api/subjects/', {
      method: 'POST',
      headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    });
    if (!subject.ok) return { subject: subject.status, problem: 0, imageBytes: 0 };

    // 乱数の点なので圧縮が効かず、約 4.8MB になる（アプリの上限は 5MB）
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = imageSize;
    const context = canvas.getContext('2d')!;
    const pixels = context.createImageData(imageSize, imageSize);
    for (let i = 0; i < pixels.data.length; i += 65536) {
      crypto.getRandomValues(pixels.data.subarray(i, i + 65536));
    }
    for (let i = 3; i < pixels.data.length; i += 4) pixels.data[i] = 255;
    context.putImageData(pixels, 0, 0);
    const image = await new Promise<Blob>((resolve) => canvas.toBlob((blob) => resolve(blob!), 'image/png'));

    const body = new FormData();
    body.append('question_text', '本番の確かめの問題文');
    body.append('subject', String((await subject.json()).id));
    body.append('difficulty', '初級');
    body.append('problem_type', 'single_choice');
    body.append('explanation', '');
    body.append('source', '');
    body.append('choices', JSON.stringify({ text: '正しい答え', is_correct: true, order: 0 }));
    body.append('choices', JSON.stringify({ text: '誤った答え', is_correct: false, order: 1 }));
    body.append('question_image_1', image, 'large.png');
    const problem = await fetch('/api/problems/', { method: 'POST', headers, body });
    return { subject: subject.status, problem: problem.status, imageBytes: image.size };
  }, { imageSize: IMAGE_SIZE, name: subjectName });
}

test('リンクで登録 → パスキーでログイン → 画像つきの問題のクイズに答える', async ({ page, baseURL }) => {
  const origins = new Set<string>();
  page.on('request', (request) => {
    if (request.url().startsWith('http')) origins.add(new URL(request.url()).origin);
  });
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(`${message.text()} ${new URL(message.location().url || 'about:blank').pathname}`);
  });
  await addVirtualAuthenticator(page);

  await page.goto(takeRegistrationLink());
  await page.getByRole('button', { name: 'パスキーを登録' }).click();
  await page.waitForURL('**/dashboard');

  await page.click('[data-testid="user-menu-button"]');
  await page.click('[data-testid="logout-button"]');
  await expect(page).toHaveURL(/login/);
  await page.getByRole('button', { name: 'パスキーでログイン' }).click();
  await page.waitForURL('**/dashboard');

  const subjectName = `本番の確かめ ${Date.now()}`;
  const created = await createProblemWithLargeImage(page, subjectName);
  expect(created.imageBytes).toBeGreaterThan(4 * 1024 * 1024);
  expect(created).toMatchObject({ subject: 201, problem: 201 });

  await page.goto('/dashboard');
  await page.getByRole('combobox', { name: '科目を選択' }).click();
  await page.getByRole('option', { name: subjectName }).click();
  await expect(page.locator('[data-testid="start-quiz-button"]')).toBeEnabled();
  await page.waitForLoadState('networkidle');
  await page.screenshot({ path: path.join(SHOTS, 'dashboard.png') });
  await page.click('[data-testid="start-quiz-button"]');
  await expect(page.getByText('本番の確かめの問題文')).toBeVisible();
  await expect
    .poll(() => page.locator('main img').first().evaluate((img: HTMLImageElement) => img.naturalWidth))
    .toBe(IMAGE_SIZE);
  await page.locator('[data-testid="choice-option"]').first().click();
  await expect(page.locator('[data-testid="answer-result"]')).toBeVisible();
  await page.getByRole('button', { name: '結果を見る' }).click();
  await expect(page.getByText('クイズ完了！')).toBeVisible();
  await expect(page.getByText('100%')).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, 'quiz-result.png') });

  expect([...origins]).toEqual([baseURL]);
  expect(errors.filter((error) => !KNOWN_ERRORS.some((known) => known.test(error)))).toEqual([]);
});

test('画面の応答のヘッダーと、backend に渡さない道筋', async ({ page }) => {
  for (const url of ['/', '/login', '/admin/users']) {
    const response = (await page.goto(url))!;
    expect(response.status(), url).toBe(200);
    expect(response.headers(), url).toMatchObject({
      'x-robots-tag': 'noindex',
      'x-frame-options': 'DENY',
      'strict-transport-security': 'max-age=31536000',
      'cache-control': 'no-cache',
    });
    expect(await response.text(), url).toContain('<div id="root">');
  }

  const script = await page.locator('script[type="module"]').first().getAttribute('src');
  const results = await page.evaluate(async (asset) => {
    const read = async (url: string, headers = {}) => {
      const response = await fetch(url, { headers, redirect: 'manual' });
      return {
        status: response.status,
        type: response.type,
        robots: response.headers.get('x-robots-tag'),
        cache: response.headers.get('cache-control'),
      };
    };
    return {
      asset: await read(asset),
      missing: await read('/assets/none.js'),
      api: await read('/api/subjects/'),
      // 偽の値が backend に届けば、https への転送（type: opaqueredirect）になる
      // X-Forwarded-For の上書きは応答に出ないので、backend の errors.jsonl の記録で見る（I828 の手動テスト 7b）
      forged: await read('/api/subjects/', { 'X-Forwarded-Proto': 'http', 'X-Forwarded-For': '203.0.113.9' }),
    };
  }, script!);
  expect(results.asset).toMatchObject({ status: 200, robots: 'noindex' });
  expect(results.asset.cache).toContain('immutable');
  expect(results.missing).toMatchObject({ status: 404, robots: 'noindex' });
  expect(results.api).toMatchObject({ status: 401, robots: 'noindex' });
  expect(results.forged).toMatchObject({ status: 401, type: 'basic' });
});
