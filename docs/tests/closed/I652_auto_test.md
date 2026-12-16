# I652 自動テスト: 解説の改行を画面に出す

実行コマンド（例）: `docker compose exec frontend npm test -- --watchAll=false src/components/__tests__/ExplanationText.test.tsx src/components/__tests__/ProblemPreview.test.tsx src/pages/__tests__/QuizSession.test.tsx`（正は CI）

結果:
- backend: 変更なし
- frontend: 2026-11-30 implement で手元で流した（対象 3 ファイル・26 件すべて合格）。正は CI

## テストケース

| TC | 対象 | 入力・操作 | 期待値 | 結果 |
|---|---|---|---|---|
| TC-01 | `ExplanationText.test.tsx` | `render(<ExplanationText text={'1行目\n2行目'} />)` | 文の要素の `textContent` が `'1行目\n2行目'`（改行が残る）・`toHaveStyle({ whiteSpace: 'pre-line' })` | 合格（FG 済み）|
| TC-02 | `ExplanationText.test.tsx` | `render(<ExplanationText text={'<b>太字</b>の解説'} />)` | `screen.getByText('<b>太字</b>の解説')` が見つかり、その要素が `not.toContainHTML('<b>太字</b>')`（HTML として読み込まない） | 合格（FG 済み）|
| TC-03 | `ExplanationText.test.tsx` | TC-01 と同じ描画 | `toHaveStyle({ overflowWrap: 'anywhere' })` | 合格（FG 済み）|
| TC-04 | `ProblemPreview.test.tsx` | `explanation: 'ア：説明1\nイ：説明2'` の問題を描画 | `textContent` が `'ア：説明1\nイ：説明2'` の要素が 1 つあり、`toHaveStyle({ whiteSpace: 'pre-line' })`。置き換えの前のコードでは `white-space` が `pre-line` でなく落ちる（再発防止） | 合格（FG 済み）|
| TC-05 | `QuizSession.test.tsx`（解説画像の `describe` の `answerWith` を使う） | `answerWith({ explanation: 'ア：説明1\nイ：説明2' })` | 結果の枠（`answer-result`）の中に `textContent` が `'ア：説明1\nイ：説明2'` の要素が 1 つあり、`toHaveStyle({ whiteSpace: 'pre-line' })`。置き換えの前のコードでは落ちる（再発防止） | 合格（FG 済み）|
| TC-06 | `docs/runbooks/worktree.md` | 古い文の不在 | 決定論ゲートの 1 行目が exit 0 | 合格（exit 0・FG 済み） |
| TC-07 | `docs/runbooks/worktree.md` | 新しい文の存在 | 決定論ゲートの 2 行目が exit 0 | 合格（exit 0・FG 済み） |

- TC-01・TC-03〜TC-05 の要素の探し方: 既定の文字の詰め方（空白・改行を 1 つにする）を通すと改行を確かめられないので、`getByText('<期待の文>', { normalizer: getDefaultNormalizer({ collapseWhitespace: false }) })` で探す（Testing Library の公式の指定）

## 決定論ゲート（自動実走）
```bash
! grep -q "画面は今のところ解説の改行を出さない" docs/runbooks/worktree.md
grep -q "画面は解説の改行をそのまま改行として出す（#652）" docs/runbooks/worktree.md
```

### FG（失敗の注入）の記録
- 2026-11-30 implement: 部品が無い状態で TC-01〜TC-03 が落ち、置き換えの前のコード（`Typography` に直に置く）で TC-04・TC-05 が落ちた（Red）。整理の後に、部品の `sx` を一時的に外すと TC-01・TC-03・TC-04・TC-05 の 4 件が落ち、部品を一時的に `dangerouslySetInnerHTML` にすると TC-02 が落ちた（どちらも元に戻して 26 件合格）
- 2026-11-29 plan: 直す前の `docs/runbooks/worktree.md` に 2 行を流した。1 行目は古い文があるので exit 1、2 行目は新しい文が無いので exit 1（どちらも不合格になることを確かめた）

## 実行記録
- 2026-11-30 test-gate: `bash scripts/claude/gate-check.sh I652` → exit 0。決定論ゲート（TC-06・TC-07）は review-gate の code-review.sh が実走して exit 0（`docs/reviews/I652_code_review_20261130_1338.md`）。pytest・Jest・E2E は CI が成功（`CI_WAIT: OK`）で、手元では流し直さない
