# I683 レビュー: 画面の Node.js を 26 に上げ、React Router を 7 に上げて本番の high の脆弱性を消す

## 変更概要
- 画面の Node.js を 18 から 26 に（CI・定期の監査・Docker）、`react-router-dom` を 6 から 7.18.7 に上げ、本番の画面に入る React Router の high の脆弱性を消す。Jest 27 が 7 系を読めるようにする設定を足し、規約 §16 と #551・#562 の範囲を直す

## 変更点
- `.github/workflows/ci.yml`（4 か所）・`.github/workflows/dependency-audit.yml`: `node-version` を '18' → '26'
- `frontend/Dockerfile`・`frontend/Dockerfile.dev`: 土台を `node:26-alpine@sha256:0b8e30…129f` に
- `frontend/package.json`・`package-lock.json`: `react-router-dom` `^7.18.7`（`react-router` 7.18.7・`cookie`・`set-cookie-parser` が入り、`@remix-run/router` が抜けた）。Jest の `moduleNameMapper`（`^react-router/dom$`）
- `frontend/src/setupTests.ts`: jsdom に無い `TextEncoder`・`TextDecoder` を補う
- `rules/react-coding-standards-integrated.md` §16: Node.js の行から Node.js 18 を外し、React Router の行を 7 に
- GitHub #551・#562 のタイトルと本文: 済んだ分を範囲から外した

## 影響範囲
- Backend/Frontend/DB/Config: Frontend（依存・Jest の設定）・Config（CI・Docker）・文書（規約 §16）

## テスト結果
- 自動: CI すべて合格（e41d8eb9・Frontend Type Check・Lint & Security・Tests 234 件・API Types・Backend 2 つ・Harness Tests・E2E）。1 回目は Harness Tests の 1 本が実時間の揺れで落ち、流し直しで合格（fix-loop）。手元で Node.js 26 の Docker の中の TC-01〜03 OK
- 手動: No.1〜7 すべて OK（実施者はすべて Claude）。監査の react-router 0 件・本番の Dockerfile は前からの理由だけで落ちる（develop と同じ）・開発の Docker が Node.js 26・画面の道筋（戻り先・移動・知らない道筋・守られたページ）が変わらない・#551・#562 の本文

## 計画との差分
- あり（小さい・計画変更記録）: `setupTests.ts` の補いを既存の Web Crypto の補いと同じ形にした・lock に React Router 7 の依存 2 つが入った

## ロールバック
- PR を revert する（DB・データの変更は無い）。#551・#562 の本文は GitHub の編集の履歴から戻す

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] Node.js は 26 にする（24 に下げない）— Node.js 26 の Docker の中で型チェック・Jest・組み立て・ESLint・API の型の道具が通った（計画書の調査結果 2）
- [plan] Jest のつなぎ（`moduleNameMapper`・`TextEncoder`）で 7 系を読ませる — Jest を上げる案・`react-router` の import に変える案は #551・#562 の範囲と重なる。つなぎは #551 で消える
- [plan] ワークフローの `node-version` の書き換えは、イシューの実装対象（ユーザーが選んだ範囲）として止めずに進める — 値だけに限り、権限・secrets・トリガーは変えない（計画書 V1）
- [plan] 新しい自動テストは足さない — 振る舞いを変えない版上げで、壊れたら既存の Jest・E2E が CI で落とす
- [plan-review] 1 回目の Blocker 2 件（TC-03 の合否の向き・後に回す項目の表の漏れ）を直してやり直し、2 回目で完了（高リスク: Yes・`.github/*` の変更）。2 回目の Warning 2 件はテスト文書だけ直し、やり直さない — 方式・範囲・受け入れ条件を変えないため
- [design-security-review] Blocker・High なし（Low 4 件・シナリオ Low 4 件）。新しい自動テストは足さず、V1〜V4 と手動 No.1・No.4 で確かめる — 画面の動き・認証・API を変えない版上げで、守りの要は版（V3）と差分の範囲（V1・V4）
- [implement] `setupTests.ts` の `TextEncoder` の補いは、同じファイルの Web Crypto の補いと同じ形（`globalThis`・無いときだけ）にした — 書き方をそろえ、将来 jsdom が持ったときに上書きしない（計画変更記録）
- [implement] lock は作業用の写しで `npm install --package-lock-only` で作り直し、差が `react-router`・`react-router-dom`・その依存（`cookie`・`set-cookie-parser`・抜けた `@remix-run/router`）だけであることを確かめてから入れた — 手元の `frontend/node_modules` は開発の Docker の保存領域で空のため
- [implement] `/simplify` は 4 人のレビュー役を立てず、4 つの観点を自分で見た（直す点なし）— 差分がコード 6 行と版の書き換えだけで、立てる手間に見合わない
- [implement] #551・#562 のタイトルと本文を、I683 で済んだ分（Node.js 26・React Router 6→7）を外す形に書き換えた。#551 には I683 のつなぎの設定を消すことを実装対象に足した — 受け入れ条件 4
- [fix-loop] CI の Harness Tests（`test_i202_ledger_cleanup.sh` の L6 通し・W4）の失敗は、I683 の変更によらない実時間の揺れと判断し、コードを変えずに CI を流し直す — 手元の同じコミットで合格・I683 はハーネスのスクリプトに触れない・同じ種類の揺れが一覧（I210 F2・F3）にある。落ちたジョブだけの流し直しは App の権限が無く使えないので、review-gate の push で全体を流し直す（診断レビュー PASS）
- [review-gate] CI は流し直しで全部合格（Harness Tests を含む）。基本レビュー OK（止める指摘なし・台帳は Low 3 件で retro へ）、敵対的レビュー 1 周目 OK（V1〜V4 確認済み・未検証 0）→ test-gate へ
- [test-gate] 手動 No.5 の「コンソールに error が無い」は、開発用サーバーの自動再読み込みの接続（`ws://localhost:3000/ws`）のエラーが出たが OK とした — ワークツリーの画面のポート（3030）と開発用サーバーの既定の違いによる前からのもので（Node.js 18 のころの I431・I446 の記録にもある）、道筋・React Router によるエラーではない
- [test-gate] 確かめ用の利用者が DB にいなかったので、決まりどおりユーザーに `seed_e2e` を頼み、流してもらってから続けた

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
