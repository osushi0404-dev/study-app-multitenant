# I652 計画書: 解説の改行を画面に出す

## 基本情報
- **計画書ID**: plan_I652
- **関連イシュー**: #652
- **Draft PR**: #655
- **作成根拠資料**: docs/issues/open/I652.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I652_review.md
- **作成日**: 2026-11-29

## 1. 背景/目的
- I586 で勉強用のワークツリーに登録した過去問 25 問の解説は、選択肢ごとの行に分けて入れてある。しかし画面は改行を空白 1 つとして出すので、選択肢ごとの説明がつながって読みにくい
- クイズの画面・問題管理のプレビュー・AI の問題作成の画面で、解説の改行をそのまま改行として出す

### 調査結果
**原因の概要**: 解説の文を出す部品に「改行をそのまま出す」指定が無く、ブラウザの決まりで改行が空白 1 つに置き換わっている。

**詳細**:
1. 解説を出しているのは 3 か所で、どれも `Typography variant="body2"` の中に文をそのまま置いている:
   - `frontend/src/pages/QuizSession.tsx:564`（`{result.explanation}`・回答後の結果の枠）
   - `frontend/src/components/ProblemPreview.tsx:137`（`{problem.explanation}`・問題管理のプレビュー）
   - `frontend/src/components/AIQuestionGenerator.tsx:396`（`{problem.explanation}`・生成された問題の一覧）
2. `frontend/src` に `pre-line`・`pre-wrap` は 0 件（`whiteSpace` は表の `nowrap`・`normal` だけ・2026-11-29 の grep）。HTML は改行を空白 1 つとして出す
3. 解説の入力欄（`frontend/src/pages/QuizManagement.tsx:891` の `multiline rows={2}`）はもう改行を入れられる。入力側は変えなくてよい
4. `docs/runbooks/worktree.md:270` は I653 で「画面は今のところ解説の改行を出さない（空白 1 つで出る。直すのは #652）」に直してある。このイシューで「出る」に書き換える
5. スパイク（2026-11-29）: frontend のコンテナの jsdom で、`<style>` の `white-space:pre-line; overflow-wrap:anywhere` を `getComputedStyle` が `pre-line`・`anywhere` と読めた。部品のテストの `toHaveStyle` で確かめられる
6. 高リスク判定のパス（`scripts/claude/code-review.sh` の `path_risk_trigger`）: 変えるのは `frontend/src` と `docs/runbooks/worktree.md` だけで当たらない

## 2. 受け入れ条件
- [ ] 改行を含む解説が、クイズの画面・問題管理のプレビュー・AI の問題作成の画面で、改行の位置で行が分かれて出る
- [ ] 改行の無い解説の見た目は変わらない（連続した空白は今までどおり 1 つに詰まる）
- [ ] 解説の文は HTML として読み込まない（`<b>` などを含む解説も、その文字のまま出る）
- [ ] 幅 360px で長い行（区切りの無い長い英数字を含む）が折り返し、横にはみ出さない
- [ ] `docs/runbooks/worktree.md` の「画面は今のところ解説の改行を出さない」が無くなり、画面が改行を出すと書いてある

## 3. 影響範囲
- Backend: なし
- Frontend: `QuizSession`（回答後の解説）・`ProblemPreview`（問題管理のプレビュー）・`AIQuestionGenerator`（生成された問題の解説）。新しい部品 `ExplanationText` を 1 つ足す
- DB: なし
- Config/Infra: なし
- Docs: `docs/runbooks/worktree.md`（11 の 1 文）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 解説の文を出す小さな部品を 1 つ作り、3 か所をそれに置き換える。出し方を 1 か所にまとめ、3 画面で同じになるようにする
- 改行は CSS の `white-space: pre-line`（改行は残し、連続した空白は今までどおり詰める）で出す。文は React の子として渡すので、HTML としては読み込まれない（`dangerouslySetInnerHTML` を使わない・規約 §11）
- 長い英数字は `overflow-wrap: anywhere` で折り返す

### 4-1. 新しい部品 `frontend/src/components/ExplanationText.tsx`
何を達成するか: 解説の文の出し方（改行・折り返し・文字の大きさ）を 1 か所で決める。
```tsx
import Typography from '@mui/material/Typography';

type ExplanationTextProps = {
  text: string;
};

// 解説の文を、改行の位置で行を分けて出す（I652）。文字のまま出し、HTML として読み込まない
function ExplanationText({ text }: ExplanationTextProps) {
  return (
    <Typography variant="body2" sx={{ whiteSpace: 'pre-line', overflowWrap: 'anywhere' }}>
      {text}
    </Typography>
  );
}

export default ExplanationText;
```
- import の書き方（`@mui/material` からのまとめ読みか個別か）は、同じフォルダの部品の今の書き方に合わせる
- 「解説:」の見出しと外側の枠は 3 か所で違う（背景色・余白）ので、部品に入れず各画面に残す

### 4-2. `frontend/src/pages/QuizSession.tsx:564`
- `<Typography variant="body2">{result.explanation}</Typography>` を `<ExplanationText text={result.explanation} />` に替える

### 4-3. `frontend/src/components/ProblemPreview.tsx:137`
- `<Typography variant="body2">{problem.explanation}</Typography>` を `<ExplanationText text={problem.explanation} />` に替える

### 4-4. `frontend/src/components/AIQuestionGenerator.tsx:396`
- `<Typography variant="body2">{problem.explanation}</Typography>` を `<ExplanationText text={problem.explanation} />` に替える（`generatedProblems` は `any[]` のまま。型付けはこのイシューの範囲外）

### 4-5. `docs/runbooks/worktree.md:270`
- 「画面は今のところ解説の改行を出さない（空白 1 つで出る。直すのは #652）」を「画面は解説の改行をそのまま改行として出す（#652）」に替える

### 4-6. テスト
- `frontend/src/components/__tests__/ExplanationText.test.tsx`（新規）: TC-01〜TC-03
- `frontend/src/components/__tests__/ProblemPreview.test.tsx`: TC-04 を足す
- `frontend/src/pages/__tests__/QuizSession.test.tsx`: TC-05 を足す（既存の `answerWith` を使う）

## 5. 実装手順（ステップ）
1. 4-1 の部品と 4-6 の `ExplanationText.test.tsx` を書く（テストを先に書き、部品が無い状態で落ちることを確かめてから部品を書く）→ TC-01〜TC-03
2. 4-2〜4-4 で 3 か所を置き換え、4-6 の TC-04・TC-05 を足す → TC-04・TC-05（ステップ 1 の後）
3. 4-5 で手順書を直す → TC-06・TC-07（ステップ 1・2 と並べてよい）
4. 画面で確かめる → 手動テスト 1〜5（ステップ 2 の後）

## 6. テスト計画
### 自動
- 部品のテスト（Jest＋React Testing Library）: 部品が改行と折り返しの指定を持ち、HTML を読み込まないこと（TC-01〜TC-03）。クイズの画面とプレビューが解説をその部品で出すこと（TC-04・TC-05）。CI が PR ごとに流す
- AI の問題作成の画面は部品のテストを足さない — 今テストが無く、生成の API の差し替えから作ると範囲に比べて重い。同じ部品を使うので TC-01〜TC-03 が出し方を守り、置き換えは画面の確かめ（手動テスト 3）で 1 回見る
- E2E は足さない — 変えるのは表示の指定だけで、部品のテストが指定を、画面の確かめが実際の見え方を確かめる
- 手順書の文言は review-gate で 1 回流す決定論の TC（TC-06・TC-07）。常設のテストにしない（意図的な変更でしか消えない・`plan-writing-rules.md`「決定論テストの対象の選び方」）
- 再発防止: TC-04・TC-05 は、置き換えの前のコード（`Typography` に直に置く）では `white-space` が `normal` で落ちる
### 手動
- `docs/tests/open/I652_manual_test.md`。Playwright MCP で 3 画面と幅 360px を Claude が確かめる

## 7. ロールバック
- PR を戻す（revert）。DB・設定は変えない

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: `pre-wrap` にすると、改行の無い解説でも連続した空白・先頭の字下げが残り、見た目が変わる | `pre-line` を使う（空白は今までどおり詰まる）。手動テスト 4 で改行の無い解説を見る | 回避 |
| R2: 長い英数字（URL など）が幅 360px で横にはみ出す | `overflow-wrap: anywhere`。手動テスト 5 で確かめる | 回避 |
| R3: 解説の文を HTML として読み込み、悪意のある文が動く（XSS） | 文は React の子として渡すだけにする。TC-02 で `<b>` を含む文が文字のまま出て要素ができないことを確かめる | 回避 |
| R4: 解説の先頭・末尾の改行で、上下に空の行が出る | 受け入れる。今ある解説（25 問・開発のデータ）は先頭・末尾に改行を入れていない。入れたときは書いた人の意図として出す | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている:
- 3 か所（クイズ・プレビュー・AI の問題作成）を同じ出し方にする。`dangerouslySetInnerHTML` を使わない。`white-space: pre-line` 相当を MUI の `sx` で付ける
- 問題文・選択肢の改行、Markdown、解説の中身は範囲外
- `docs/runbooks/worktree.md` の記述を直す
- grill-me: 疑問点なし（2026-11-29）
Claude が決めた（技術的な選択と理由）:
- 共通の部品 `ExplanationText`（`frontend/src/components/`）にする — 3 か所の出し方を 1 か所で決め、ずれを防ぐ。見出し・枠は画面ごとに違うので部品に入れない
- `pre-line` を選び `pre-wrap` にしない — 改行の無い解説の見た目を変えないため（受け入れ条件 2・R1）
- `overflow-wrap: anywhere` を足す — 受け入れ条件 4。`break-word` より、狭い枠の中で確実に折れる
- AI の問題作成の画面には部品のテストを足さない・E2E を足さない（6 の理由）
- 手順書の文言の TC は review-gate の 1 回だけ（6）
- 一覧 `docs/reviews/backlog/I586.md` F2・F3: 残す — `STUDY_USER_PASSWORD` の扱いで、解説の表示と関係が無い
- 一覧 `docs/reviews/backlog/I653.md` F5: 残す — 問題管理の画面で選択肢を保存すると解答履歴のつながりが消えるおそれの話で、解説の表示と関係が無い
- 一覧 `docs/reviews/backlog/I223.md` B1〜B4・`docs/reviews/backlog/I224.md` F9（`FILE=-`）: 残す — ハーネスの別の話
- 要件適合性: 受け入れ条件はイシューのとおり（足したのは手順書の受け入れ条件 5 と、受け入れ条件 2・3・4 の具体化だけ）。マルチテナント・状態の遷移は関係しない（表示の指定だけで、取得する範囲は変えない）
- セキュリティ: 入力の検証・認可・機密データの扱いは変えない。XSS は R3 のとおり文字のまま出す（規約 §11）。依存は足さない。npm audit の基準（high/critical を直す）は今までどおり
- P3/P5/P8 影響なし（DB・外部 API・非同期・依存の変更なし）
- P6: 13 に書く
- P9 影響なし（個人情報を扱わない）
- 設計品質: 小さな表示の部品を足すだけ。props は `text: string` 1 つ（3 か所とも、解説が空でないときだけ部品を出す今の条件はそのまま）。色・間隔の値は書かない
- UI の配置・順序・ラベルは変えない（「解説:」の見出し・枠・画像の位置はそのまま。文の中の改行だけが変わる）
Danger Ops（無）:
- 無

## 13. 性能・UX設計
- 性能: 表示の指定を足すだけで、取得・再描画は変わらない
- 読み込み中・空・エラーの表示: 変えない（解説が空なら今までどおり部品を出さない）
- 確認の導線: 削除などの操作は無い
- アクセシビリティ: 文字の色・大きさは変えない。改行は文の中の改行のままなので、読み上げも今までどおり文として読む

## 14. 学習効果設計
- 選択肢ごとの解説が行で分かれ、なぜその選択肢が違うかを振り返りやすくなる（品質基準 C1）。指標・出題順は変えない

## 計画変更記録
- 2026-11-30 implement: 計画書の記載: 自動テスト文書の「`getByText((_, el) => el?.textContent === …)` のように関数で探す」・TC-02「`container.querySelector('b')` が `null`」 → 採った方法: `getDefaultNormalizer({ collapseWhitespace: false })` で探す・TC-02 は `not.toContainHTML('<b>太字</b>')` — 理由: /simplify（同じ関数が 3 か所に重なる）と ESLint（testing-library/no-container・no-node-access）。どちらも公式の書き方で、確かめる中身は同じ（FG で落ちることを確かめ直した）。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は変わらない）

## レビュー結果
- [20261129_2044 判定: ✅ 完了](../../reviews/closed/I652_plan_review_20261129_2044.md)
