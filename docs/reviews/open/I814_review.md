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
- [plan] 安全装置の 3 か所（e2e.yml に webkit・settings.json に playwright-mobile の 20 個の許可と matcher・pretooluse_guard.py の接頭辞）は、ユーザーが「BP・開発効率の観点でベストなやり方で進めて」と委ねたので、計画どおり 3 か所とも変える（12-27）— 実機に近い iPhone の土台で崩れを見つける価値が大きく、許可はパソコン用と同じ 20 個に限り、見張りも同じに当てるので守りは弱まらない
- [plan-review] 判定は HIGHRISK（安全装置 3 つ）。注意 3 件は計画に反映し、方式・範囲を変えないので再レビューしない — plan-review の決まり
- [design-security-review] Blocker・High なし（Medium 2・Low 2 は計画の TC-02・TC-03・No.3 で守る）。実装へ進む — 守りはパソコン用と同じにし、新しい広がりが無いため
- [implement] 安全装置の 5 つのファイルは、ユーザーの 2 回目の委任（12-29「BP・開発効率の観点でベストなやり方で進めて」）を受けて書き換えた — 1 回目の承認の画面は 2 時間返事がなく止まったため、画面の前にいる時に流した
- [implement] 手元の E2E の前に Redis の回数の制限のキー（rl・throttle）を消した — DB・Redis のデータの操作は承認なし（I725）。手元はログインの制限が効くため
- [implement] 4-2 の 3 件は、同じ利用者で同時に流したことが原因と分かったので、`workers: 1` にした（計画変更記録 12-29）— 利用者を分けるより範囲が小さく、決まって通る
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
