# I551 レビュー: 画面のビルドとテストの土台を Vite・Vitest に移す

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動:
- 手動:

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] ESLint は 10 系にし、10 に対応をうたわない `react`・`jsx-a11y`・`jest` の規則（40 個）は #517・#560 に回す — 9 系は保守が終わっていて、規約 §0 は公式が対応をうたう組み合わせを求めるため
- [plan] CI と定期の監査から `--omit=dev` も外す — 移行の後は組み立ての道具が devDependencies にあり、受け入れ条件（全部で 0 件）と範囲をそろえるため（強める向き）
- [plan] `@testing-library/react` を 16、`@types/node` を 24 にする — user-event 14 と同じ dom 10 にそろえ、TypeScript 4.9 で型チェックが通る組み合わせにするため（写しで確かめた）
- [plan] CI の変更（テストの手順・監査の水準・本番の組み立てのジョブ）は、イシューの実装対象と grill-me の決定の範囲の承認に当たるとみなし、この 3 つだけにする — 「止めて聞く条件」2 の GitHub Actions の変更の扱い（I683 と同じ）
- [plan-review] 2 回続けて BLOCKER だったが止めずに 3 回目を流す — 1 回目（監査の条件のテストの漏れ）と 2 回目（No.3 の確かめ方）は別の指摘で、どちらも計画を直して解消でき、範囲を広げずに済んだため（止める条件 3 に当たらない）
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
