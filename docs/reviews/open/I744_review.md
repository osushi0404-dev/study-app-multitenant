# I744 レビュー: 登録用リンクから登録する生徒が、登録の画面で学ぶ科目を選べるようにする

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: CI（pytest・Vitest・E2E を含む）が f4e35c66 で成功（review-gate の CI_WAIT: OK）。手元: test_I744 16 件・Vitest PasskeySetup 14 件・npm run build 成功。決定論ゲートは無し
- 手動: 4 項目すべて Claude（Playwright MCP）で OK。人の手動テストは無し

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
- [implement] Playwright MCP で画面を確かめ（手動テスト No.1〜4 の内容）、確かめ用に組織 B に科目「I744 確かめの科目」とメンバー `i744_check_1` を開発の DB に作った（リンクは取り消し・パスキーは 0 個）— 計画の画面確認の手順どおり。開発の DB の確かめ用のデータ
- [implement] 0 件のとき見出し「学ぶ科目」も赤くなる（MUI の FormLabel の誤りの色）。文とボタンは計画どおりなのでそのままにした — 誤りに気づきやすく、設計確認メモと矛盾しない
- [implement] E2E の TC-16 のクイズの開始は、登録の直後ではなく、TC-30 のログインし直した後のダッシュボードで確かめる — 登録の直後の通知とメニューの重なりの確かめ（I636）を崩さないため。学ぶ科目はログインし直しても変わらない
- [implement] /simplify の 4 つの観点の指摘のうち、戻り値の形・上限の文の定数・準備データの重複・画面の要らない分岐を直した。科目の番号の確かめの関数の共通化と、チェックの一覧の部品の共通化は範囲外のファイルの作り直しになるので「後に回す項目」へ。登録の画面の文（「学ぶ科目を 1 つ以上選んでください」）は設計確認メモで決めた文なので変えない。効率の 2 件（押すたびの科目の再取得・確かめの照合の 2 回目）は量が小さく、守りを二重にする意図なので見送り
- [implement] 手元でバックエンドのテストをまとめて流すと、毎回違う 1〜2 件（I104 の科目の参照・I744 の発行の 403）が落ちた。単独・小さな組み合わせでは通る。手元は並列の道具が無く、キャッシュの Redis を開発のアプリと共有して前の実行の値が残るため、と判断した — CI（`pytest -n 4`・毎回まっさらな Redis）が正。review-gate で CI の結果を見る
- [test-gate] 画面確認はコミット 36a52e69 で行い、その後の /simplify（207ba03c）で画面は送る値の分岐を消しただけ（科目の無い画面でも送る値は同じ空）。見た目と流れは変わらないので画面を確かめ直さず、Vitest の TC-15 と CI の E2E を根拠にした — 振る舞いが同じ整理のため

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement

STAGE_DONE: implement NEXT: review-gate

STAGE_DONE: review-gate NEXT: test-gate

STAGE_DONE: test-gate NEXT: retro
