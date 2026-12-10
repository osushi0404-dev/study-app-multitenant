# I540 レビュー: 通常のクイズを最後まで解いたら結果のまとめを出す

## 変更概要
- 通常のクイズ・苦手を優先で最後の問題に答えたら「結果を見る」→ 回を終える →「クイズ完了！」の画面を出す
- 全問に答えた後に既出の問題を出し直す仕組みを無くす（サーバーは `quiz_complete` を返す）
- 完了の画面の正答率・不正解数を答えた数で出す

## 変更点
- （実装後に記入）

## 影響範囲
- Backend/Frontend/DB/Config: Backend（`problems/services/quiz_service.py`・`problems/views.py`）・Frontend（`pages/QuizSession.tsx`・`hooks/useQuizDisplayStats.ts`・`types/quiz.ts`）・E2E。DB・Config なし

## テスト結果
- 自動: CI（pytest・Vitest・E2E）が 2e6f01c6 で成功（review-gate の `CI_WAIT: OK`）。決定論ゲートは無し。手元では実装中に関係するテストを流して合格
- 手動: Claude が Playwright MCP で No.1〜4 を確かめて全部 OK（画面確認 5 行・`check-frontend-evidence.sh`・`check-manual-test-executor.sh` 合格）。人の手動テストは無し

## 計画との差分
- なし

## ロールバック
- PR の revert だけで戻る（DB・設定の変更なし）

## 自律判断の記録
- [plan] 終わりの判定をサーバーの応答 `quiz_complete`（200）にし、画面は今日の復習と同じ流れで回を終える — 開き直した回・問題数の増減でもサーバーの判定で正しく終わり、問題の無い科目の 404 と区別できるため
- [plan] 応答の鍵を `quiz_complete` にし、今日の復習の `review_complete` は変えない — 今日の復習の画面とテストを変えずに済むため
- [plan] 不正解数を「答えた数 − 正解数」にし、ラベルは変えない — 正答率の分母（答えた数）と数を合わせるため
- [plan] #471・#536 を待たずに進める — どちらも未着手で、衝突は後に入るほうが合わせれば足りるため
- [plan] ブランチの上流の設定（`git branch --set-upstream-to`）は見張りの許す形の一覧に無く止められた。push はブランチ名を明示して送る — 上流が無くても `git push origin <branch>` で送れるため
- [plan-review] 計画レビューの Warning（R4 の #706 の行き先が後に回す項目の表に無い）に、R4 から #706 の文言を外して対応した — 今は起きていない仮定の話で、行き先を約束しないため
- [implement] `/simplify` の指摘を反映: 終わりの応答（views.py）と回を終える処理（QuizSession.tsx）を 1 つにまとめた・画面の「問題 N / M」の M をフックから返して 1 か所で計算・テストの問題作りは `i466_data.make_problem` を使う・古いコメントを直した・`types/quiz.ts` と `useQuizDisplayStats.ts` の改行を元の CRLF に戻した — 重複と差分の膨らみを減らすため
- [implement] `/simplify` の指摘のうち見送り: 「結果を見る」の後に次の問題を 1 回求める往復を省く案・ボタンの文言をサーバーの応答から決める案（どちらも計画で決めた「終わりの判定はサーバーの応答」の設計を変えるため）／`NextProblem` に終わりの印を足す案（view の判定 1 か所で足り、docstring に決まりを書いたため）／正答率をサーバーの `accuracy` に寄せる案（サーバーは小数 2 桁で、画面の整数の表示と変わるため）／苦手を優先の最後の 1 回の余分な 2 クエリ（回に 1 度だけで、先に空を確かめると毎回 1 クエリ増えるため）
- [implement] 画面の確かめで、開発の画面のコンソールに `ImageModal.tsx:48` の「type is invalid」の警告を見つけた。今回変えていない部品で I540 の前から出るので、後に回す項目に入れた
- [review-gate] コードレビューは OK（RISK: NO・敵対的レビューは不要）。台帳の Low 2 件（F1: 完了の画面がサーバーの数でなく画面の session の数を使う・F2: submit_answer の古いコメント）は止める指摘でないので直さず、retro に回す — review-gate の決まり（止めない指摘は台帳に残し retro が振り分ける）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
