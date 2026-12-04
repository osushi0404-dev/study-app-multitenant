# I693 自動テスト: 画面の分割読み込み・アプリのアイコン・Vitest のモックの後片付け

実行コマンド（例）: `docker compose exec -T -e CI=true frontend npm test -- src/components/__tests__/PageLoading.test.tsx src/components/__tests__/RouteErrorBoundary.test.tsx`（全体は CI の Frontend Tests・E2E Tests が正）

結果:
- backend: 変更なし
- frontend: 実装前のため未実行

## テストケース

| TC | ファイル | 前提・操作 | 期待値 |
|---|---|---|---|
| TC-01 | `frontend/src/components/__tests__/PageLoading.test.tsx` | `vi.useFakeTimers()` の下で `<PageLoading />` を描画し、時間を `PAGE_LOADING_DELAY_MS - 1`（299 ミリ秒）進める | `screen.queryByRole('progressbar')` が `null` |
| TC-02 | 同上 | TC-01 に続けて時間をさらに 1 ミリ秒（計 300 ミリ秒）進める | `screen.getByRole('progressbar', { name: '画面を読み込んでいます' })` が見つかる |
| TC-03 | `frontend/src/components/__tests__/RouteErrorBoundary.test.tsx` | `<RouteErrorBoundary resetKey="/a" onRetry={onRetry}>` の中に、描画で `new Error('chunk')` を投げる部品を置く（`console.error` は `vi.spyOn(...).mockImplementation(() => {})` で黙らせる）。「再読み込み」のボタンを `userEvent.setup()` の user で押す | `getByRole('alert')` の文が「画面を読み込めませんでした。通信の状態を確かめてから、再読み込みしてください。」を含む。`onRetry` が 1 回呼ばれる（`toHaveBeenCalledTimes(1)`） |
| TC-04 | 同上 | TC-03 と同じく失敗の表示を出した後、子を投げない部品に替え、`resetKey` を `/b` にして `rerender` する | `queryByRole('alert')` が `null` になり、子の部品の文字が表示される。比較として、`resetKey` を `/a` のまま子を替えて `rerender` したときは `alert` が残る |

- 失敗の注入の確かめ（実装のとき）: TC-01・TC-02 は `PAGE_LOADING_DELAY_MS` の待ちを外した（すぐ表示する）写しで TC-01 が落ちることを、TC-04 は `componentDidUpdate` の戻しを外した写しで落ちることを、一時的に書き換えて確かめ、結果をこの文書に書く（書き換えは戻す）
- 既存のテスト: Vitest 全部（36 ファイル）・E2E 全部は CI が流す

## 決定論ゲート（自動実走）
<!-- 決定論ゲートは無い（設定値の写しの照合・手順書の文言はゲートにしない。docs/runbooks/plan-writing-rules.md「決定論テストの対象の選び方」） -->
