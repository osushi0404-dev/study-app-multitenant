# I652 自動テスト: 解説の改行を画面に出す

実行コマンド（例）: `docker compose exec frontend npm test -- --watchAll=false src/components/__tests__/ExplanationText.test.tsx src/components/__tests__/ProblemPreview.test.tsx src/pages/__tests__/QuizSession.test.tsx`（正は CI）

結果:
- backend: 変更なし
- frontend: 実装前のため未実行

## テストケース

| TC | 対象 | 入力・操作 | 期待値 | 結果 |
|---|---|---|---|---|
| TC-01 | `ExplanationText.test.tsx` | `render(<ExplanationText text={'1行目\n2行目'} />)` | 文の要素の `textContent` が `'1行目\n2行目'`（改行が残る）・`toHaveStyle({ whiteSpace: 'pre-line' })` | 実装前のため未実行 |
| TC-02 | `ExplanationText.test.tsx` | `render(<ExplanationText text={'<b>太字</b>の解説'} />)` | `screen.getByText('<b>太字</b>の解説')` が見つかる・`container.querySelector('b')` が `null`（HTML として読み込まない） | 実装前のため未実行 |
| TC-03 | `ExplanationText.test.tsx` | TC-01 と同じ描画 | `toHaveStyle({ overflowWrap: 'anywhere' })` | 実装前のため未実行 |
| TC-04 | `ProblemPreview.test.tsx` | `explanation: 'ア：説明1\nイ：説明2'` の問題を描画 | `textContent` が `'ア：説明1\nイ：説明2'` の要素が 1 つあり、`toHaveStyle({ whiteSpace: 'pre-line' })`。置き換えの前のコードでは `white-space` が `pre-line` でなく落ちる（再発防止） | 実装前のため未実行 |
| TC-05 | `QuizSession.test.tsx`（解説画像の `describe` の `answerWith` を使う） | `answerWith({ explanation: 'ア：説明1\nイ：説明2' })` | 結果の枠（`answer-result`）の中に `textContent` が `'ア：説明1\nイ：説明2'` の要素が 1 つあり、`toHaveStyle({ whiteSpace: 'pre-line' })`。置き換えの前のコードでは落ちる（再発防止） | 実装前のため未実行 |
| TC-06 | `docs/runbooks/worktree.md` | 古い文の不在 | 決定論ゲートの 1 行目が exit 0 | 実装前のため未実行（FG 済み: 今の文書で exit 1） |
| TC-07 | `docs/runbooks/worktree.md` | 新しい文の存在 | 決定論ゲートの 2 行目が exit 0 | 実装前のため未実行（FG 済み: 今の文書で exit 1） |

- TC-01〜TC-05 の要素の探し方: 既定の文字の詰め方（空白・改行を 1 つにする）を通すと改行を確かめられないので、`getByText((_, el) => el?.textContent === '<期待の文>' && el.children.length === 0)` のように関数で探す
- TC-04・TC-05 の FG: 実装の後、置き換えの前の `Typography` に戻した写しで落ちることを implement で 1 回確かめて結果に書く

## 決定論ゲート（自動実走）
```bash
! grep -q "画面は今のところ解説の改行を出さない" docs/runbooks/worktree.md
grep -q "画面は解説の改行をそのまま改行として出す（#652）" docs/runbooks/worktree.md
```

### FG（失敗の注入）の記録
- 2026-11-29 plan: 直す前の `docs/runbooks/worktree.md` に 2 行を流した。1 行目は古い文があるので exit 1、2 行目は新しい文が無いので exit 1（どちらも不合格になることを確かめた）
