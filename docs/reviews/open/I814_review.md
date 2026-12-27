# I814 レビュー: スマホの表示を端末の指定（Playwright の devices・WebKit）で CI と画面の確かめで見る

## 変更概要
- E2E にスマホの端末（Pixel 7・iPhone 15〔WebKit〕）の project を足し、生徒がスマホで使う 5 つの spec を CI で毎回流す
- Claude の画面の確かめに、スマホ用の Playwright MCP（`playwright-mobile`・Pixel 7）を足し、守り（許可の一覧・保存先の見張り）をパソコン用と同じにする

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: Config（E2E の設定・CI の E2E のジョブ・e2e コンテナ・MCP の設定・許可の設定・見張り）と手順書

## テスト結果
- 自動:
- 手動:

## 計画との差分
- なし

## ロールバック
- PR を revert する。`.mcp.json` を戻した後は Claude Code を開き直す

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] DB の控えを取った（backup_I814_before_20261227_154654.sql） — イシューの初めの保険（I725）
- [plan] スマホ用の MCP は別のサーバーにし、見張りの名前の当て先を 1 つ足す — `--device` は起動の時に決まるため。安全装置の変更なので、ユーザーの承認を取ってから計画レビューに進む
