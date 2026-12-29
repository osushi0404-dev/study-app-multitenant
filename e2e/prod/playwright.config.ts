import { defineConfig, devices } from '@playwright/test';
import fs from 'fs';

// 手元で動かした本番の構成（scripts/prod-local.sh）の確かめ（I828）。ふだんの E2E と CI には入らない。
// 流し方: docs/runbooks/frontend-verify.md §13
const PORT = 8443;

// パスキーは origin が一致しないと通らないので https://localhost:8443 のまま開き、行き先だけをこの機械
// （e2e コンテナから見た既定の経路の先）に向ける。/proc/net/route の住所はバイトの順が逆の 16 進
function hostAddress(): string {
  const routes = fs.readFileSync('/proc/net/route', 'utf8').split('\n').map((line) => line.split('\t'));
  const gateway = routes.find((columns) => columns[1] === '00000000')?.[2];
  if (!gateway) throw new Error('既定の経路が見つかりません（e2e コンテナの中で流してください）');
  return gateway.match(/../g)!.reverse().map((byte) => parseInt(byte, 16)).join('.');
}

export default defineConfig({
  testDir: '.',
  outputDir: '../test-results/prod',
  timeout: 120_000,
  retries: 0, // 登録用リンクは 1 回しか使えない
  use: {
    ...devices['Desktop Chrome'],
    baseURL: `https://localhost:${PORT}`,
    ignoreHTTPSErrors: true, // 手元の仮の証明書
    trace: 'off', // 登録用リンクの値が残る
    screenshot: 'off',
    launchOptions: { args: [`--host-resolver-rules=MAP localhost:${PORT} ${hostAddress()}:${PORT}`] },
  },
});
