# I776 レビュー: クイズで問題の画像を押すと画面ごと落ちる（ImageModal のアイコンの読み込み）

## 変更概要
- 拡大の画面の閉じるアイコンと、問題のプレビューの正解の印のアイコンの読み込みを、まとめて名前で読む書き方にそろえ、画像を押すと画面ごと落ちる不具合を直す。同じ書き方を ESLint で止め、E2E の問題に画像を足して流れを E2E で固定する

## 変更点
- （implement で書く）

## 影響範囲
- Backend/Frontend/DB/Config: seed_e2e（E2E・開発のデータ）・ImageModal・ProblemPreview・ESLint の設定・E2E。DB の表の変更なし

## テスト結果
- 自動:
- 手動:

## 計画との差分
- なし

## ロールバック
- PR を revert する（計画書の 7）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan-issue] テストは開発のサーバーで動く E2E にし、Vitest の単体テストは作らない — Vitest は依存の既定の読み込みで default を取り出すので再現しない（計画書の調査結果の 5）
- [plan-issue] 種の画像は今の E2E Quiz Subject の問題に足す — 新しい科目を足すと利用者 A の「すべて」で科目を選ぶダイアログが出て、今の quiz-session.spec.ts の前提が崩れる
- [plan-issue] `git push -u` の上流の設定が `.git/config` のロック（`config.lock` が残っている）で書けなかった。push は済んでいる。上流の設定は後の push で `--set-upstream` を付けずに `origin <ブランチ>` で渡す — ロックのファイルは別のワークツリーの作業のものかもしれず、消さない（ユーザーへの確認待ちのまま・記憶の I734）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
