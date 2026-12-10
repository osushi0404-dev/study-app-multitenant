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
- 自動: （test-gate で記入）
- 手動: （test-gate で記入）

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

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
