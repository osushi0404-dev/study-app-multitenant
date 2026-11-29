# I652 レビュー: 解説の改行を画面に出す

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
- [plan] 3 か所を共通の部品 `ExplanationText` に置き換え、`white-space: pre-line`・`overflow-wrap: anywhere` で出す — 出し方をそろえ、改行の無い解説の見た目を変えないため（計画書 9）
- [plan] AI の問題作成の画面は部品のテストを足さず、画面の確かめで応答を差し替えて見る — 今テストが無く、作ると範囲に比べて重いため（計画書 6）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
