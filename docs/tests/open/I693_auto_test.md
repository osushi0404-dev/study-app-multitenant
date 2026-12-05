# I693 自動テスト: 画面の分割読み込み・アプリのアイコン・Vitest のモックの後片付け

実行コマンド（例）: `docker compose exec -T -e CI=true frontend npm test -- src/components/__tests__/PageLoading.test.tsx src/components/__tests__/RouteErrorBoundary.test.tsx`（全体は CI の Frontend Tests・E2E Tests が正）

結果:
- backend: 変更なし
- frontend: 2026-12-05 implement（コンテナの中・`npx vitest run`）39 ファイル 271 件 合格。新しい TC-01〜TC-06 は合格。型チェック（`tsc --noEmit`）合格

## テストケース

| TC | ファイル | 前提・操作 | 期待値 |
|---|---|---|---|
| TC-01 | `frontend/src/components/__tests__/PageLoading.test.tsx` | `vi.useFakeTimers()` の下で `<PageLoading />` を描画し、時間を `PAGE_LOADING_DELAY_MS - 1`（299 ミリ秒）進める | `screen.queryByRole('progressbar')` が `null` |
| TC-02 | 同上 | TC-01 に続けて時間をさらに 1 ミリ秒（計 300 ミリ秒）進める | `screen.getByRole('progressbar', { name: '画面を読み込んでいます' })` が見つかる |
| TC-03 | `frontend/src/components/__tests__/RouteErrorBoundary.test.tsx` | `<RouteErrorBoundary resetKey="/a" onRetry={onRetry}>` の中に、描画で `new Error('chunk')` を投げる部品を置く（`console.error` は `vi.spyOn(...).mockImplementation(() => {})` で黙らせる）。「再読み込み」のボタンを `userEvent.setup()` の user で押す | `getByRole('alert')` の文が「画面を表示できませんでした。再読み込みしてください。」を含む。`onRetry` が 1 回呼ばれる（`toHaveBeenCalledTimes(1)`） |
| TC-04 | 同上 | TC-03 と同じく失敗の表示を出した後、子を投げない部品に替え、`resetKey` を `/b` にして `rerender` する | `queryByRole('alert')` が `null` になり、子の部品の文字が表示される。比較として、`resetKey` を `/a` のまま子を替えて `rerender` したときは `alert` が残る |
| TC-05 | `frontend/src/utils/__tests__/apiResponseUtils.test.ts`（新規） | `vi.spyOn(console, 'group').mockImplementation(() => {})` を付け、Vitest の既定（`import.meta.env.MODE` が `'test'`）のまま `ApiResponseUtils.debugLog('x', { a: 1 })` を呼ぶ | `console.group` が呼ばれない（`toHaveBeenCalledTimes(0)`）。変更前の条件（`DEV`）では呼ばれて落ちる（バグの再現） |
| TC-06 | 同上 | `vi.stubEnv('MODE', 'development')` の後に同じく呼ぶ（後で `vi.unstubAllEnvs()`） | `console.group` が `'🔍 x'` で 1 回呼ばれる |

- 失敗の注入の確かめ（実装のとき）: TC-05 は変更前の条件（`import.meta.env.DEV`）のままで落ちることを先に確かめる（テストを先に書く）。TC-01・TC-02 は `PAGE_LOADING_DELAY_MS` の待ちを外した（すぐ表示する）写しで TC-01 が落ちることを、TC-04 は `componentDidUpdate` の戻しを外した写しで落ちることを、一時的に書き換えて確かめ、結果をこの文書に書く（書き換えは戻す）
  - 結果（2026-12-05 implement）: TC-05 は直す前の条件（`DEV`）で `expected "group" to be called +0 times, but got 1 times` で落ちた（Red）。`PageLoading` の `useState(false)` を `useState(true)` にした写しで TC-01 が `expected <span …> to be null` で落ちた。`componentDidUpdate` の `setState` を外した写しで TC-04 が `queryByRole('alert')` が null でなく落ちた。書き換えは戻し、戻した後は合格
- 既存のテスト: Vitest 全部（36 ファイル）・E2E 全部は CI が流す

## 決定論ゲート（自動実走）
<!-- 決定論ゲートは無い（設定値の写しの照合・手順書の文言はゲートにしない。docs/runbooks/plan-writing-rules.md「決定論テストの対象の選び方」） -->

## 実行記録
- 2026-12-05 implement（フロントのコンテナ・`npx vitest run`）: exit 0・39 ファイル 271 件 合格。`npx tsc --noEmit` exit 0
- 2026-12-05 review-gate（CI・コミット ad5fb923）: `code-review.sh` が CI の完了と成功を確かめた（`CI_WAIT: OK`）
- 2026-12-06 test-gate: 決定論ゲートは無く、レビューから回された重いテストも無いので、手元では流し直さない（CI が正）
