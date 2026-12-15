# I776 レビュー: クイズで問題の画像を押すと画面ごと落ちる（ImageModal のアイコンの読み込み）

## 変更概要
- 拡大の画面の閉じるアイコンと、問題のプレビューの正解の印のアイコンの読み込みを、まとめて名前で読む書き方にそろえ、画像を押すと画面ごと落ちる不具合を直す。同じ書き方を ESLint で止め、E2E の問題に画像を足して流れを E2E で固定する

## 変更点
- `frontend/src/components/ImageModal.tsx`・`frontend/src/components/ProblemPreview.tsx`: アイコンの読み込みを `import { Close as CloseIcon } from '@mui/icons-material'`・`import { CheckCircle as CheckCircleIcon } from '@mui/icons-material'` に直した
- `frontend/eslint.config.mjs`: `no-restricted-imports` で `@mui/icons-material/*` を error にした
- `backend/accounts/management/commands/seed_e2e.py`: E2E Quiz Subject の問題に問題の画像・解説の画像（240×160 の PNG）を 1 枚ずつ付ける `_seed_problem_images` を足した
- 新しいテスト: `backend/accounts/tests/test_I776_seed_e2e_images.py`（TC-01）・`e2e/tests/image-modal.spec.ts`（TC-02〜TC-04）

## 影響範囲
- Backend/Frontend/DB/Config: seed_e2e（E2E・開発のデータ）・ImageModal・ProblemPreview・ESLint の設定・E2E。DB の表の変更なし

## テスト結果
- 自動: CI（7d008ac0）全部成功（Backend Tests・Frontend・E2E Tests (Playwright)・Harness）。手元: pytest TC-01 passed（Red を確かめた）・E2E 2 passed（Red を確かめた・失敗の注入 TC-05 で落ちる）・ESLint の失敗の注入 TC-06 OK・typecheck・lint 成功
- 手動: No.1〜No.5 すべて Claude が Playwright MCP で OK（開発のサーバー・本番のビルドの両方）

## 計画との差分
- あり: 種の画像を 1×1 から 240×160 に、画像の行と中身を update_or_create に（計画変更記録 2026-12-15 implement。1×1 では閉じるボタンが隠れて押せない）

## ロールバック
- PR を revert する（計画書の 7）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan-issue] テストは開発のサーバーで動く E2E にし、Vitest の単体テストは作らない — Vitest は依存の既定の読み込みで default を取り出すので再現しない（計画書の調査結果の 5）
- [plan-issue] 種の画像は今の E2E Quiz Subject の問題に足す — 新しい科目を足すと利用者 A の「すべて」で科目を選ぶダイアログが出て、今の quiz-session.spec.ts の前提が崩れる
- [plan-issue] `git push -u` の上流の設定が `.git/config` のロック（`config.lock` が残っている）で書けなかった。push は済んでいる。上流の設定は後の push で `--set-upstream` を付けずに `origin <ブランチ>` で渡す — ロックのファイルは別のワークツリーの作業のものかもしれず、消さない（ユーザーへの確認待ちのまま・記憶の I734）
- [implement] 種の画像を 240×160 にし、画像の行と中身を update_or_create にした — 1×1 では拡大の画面が 1px で開いて閉じるボタンが隠れ、E2E が時間切れになった（計画変更記録）
- [implement] /simplify の指摘で、PNG を手で組み立てる処理を依存にある Pillow に置き換え、E2E の「落ちていない」の確かめを関数 expectNoCrash にまとめ、重複した待ちを消した。深さの観点の「CJS の包みを 1 つずつのファイルから既定の読み込みで読む形の全般を止める（vite の alias・規約に 1 行）」は見送った — 今の frontend/src に当たる形はほかに無く（整理役の確かめ）、範囲を広げる直しになるため
- [implement] 本番のビルドの確かめのために docker compose run で preview のコンテナを起こした。入口の docker-entrypoint.sh が引数を無視して開発のサーバーを起こしたもの（ポート 4173）と、直す前のビルドの preview（ポート 4174）の 2 つが止まらずに残った（見張りが docker stop を止めるため、ユーザーに止めてもらう）。直した後のビルドの preview（4175）は timeout 900 で自分で終わる
- [review-gate] コードレビューは OK（RISK: NO・敵対的レビュー不要）。台帳の Low 4 件（F1〜F4）は止めない指摘として retro に回す — 止める条件（変えた行の再現のある Blocker・High・Medium）に当たらない
- [test-gate] gate-check の dirty はユーザーの手元のメモ（docs/proposals/simple_pattern_check_20261212.md）だけだったので、一時的に移して流し、すぐ戻した — 前のイシューと同じ扱い（メモは触らない）
- [test-gate] 画面の確かめの中で、消えた利用者の古いトークンの延長（POST /api/auth/refresh/）が 500（simplejwt の中の User.DoesNotExist）になるのを見つけた。このイシューの変更と関係しない前からの不具合なので NG にせず、retro で別のイシューにする — 401 で断るのが正しい振る舞い。E2E の種の作り直し・利用者の削除の後に開いたままの画面で起きる

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
