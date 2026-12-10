# I744 レビュー: 登録用リンクから登録する生徒が、登録の画面で学ぶ科目を選べるようにする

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
- [plan] 「初めての登録」を `User.last_login is None` で決め、科目の一覧は options の応答に足す — 新しい列・新しい API を足さずに済み、使えないリンクで一覧を返さない条件も 1 か所になる（計画書 9）
- [plan] 画面の配置・文言は grill-me でユーザーに任され、設計確認メモに記録した内容で計画した — 設定画面の「学ぶ科目」と同じ並び・見え方にそろえる
- [plan] git の設定の鍵ファイル（`.git/config.lock`・12-09 22:40・読み取り専用・空）があり、push の上流の記録を書けなかった。push は宛先を明示して行う — 他のセッションかサンドボックスの物の可能性があり、消さない
- [plan-review] 判定 HIGHRISK（認証の前の API・テナント境界）。Info 1 件（MSW の文）を直し、残り 2 件は対応不要・実装時に TC-10 の失敗の注入を記録する — 方式・範囲を変えないので再レビューしない
- [design-security-review] Blocker・High 0 件。Medium 3・Low 2（設計）、Medium 5・Low 3（シナリオ）はどれも計画の設計と TC-01〜TC-10 で防いでおり、計画を変えない — 組織はリンクの対象の利用者から決め、番号は消費の前に自組織で確かめ、作り直しでは使わない

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
