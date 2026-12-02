# I662 レビュー: 画面の依存の致命的な脆弱性を 0 件にする（npm audit）

## 変更概要
- 画面（`frontend/`）の依存の監査で致命的（critical）を 0 件にし、PR ゲートと定期の依存監査を通る状態に戻す

## 変更点
- `frontend/package.json`: `overrides` に `"websocket-driver": ">=0.8.1"` を足した
- `frontend/package-lock.json`: `npm audit fix --package-lock-only --omit=dev` と `npm install --package-lock-only` の結果。版が変わったのは計画書の調査結果 3 の 12 個。ほかに、sucrase 3.35.1 が glob を使わなくなったため、その下の 22 個（glob 10・minimatch 9・foreground-child・jackspeak・path-scurry ほか）がロックファイルから消えた

## 影響範囲
- Backend/Frontend/DB/Config: Frontend の依存のファイル（`frontend/package.json`・`frontend/package-lock.json`）だけ

## テスト結果
- 自動: TC-01（監査の判定 exit 0・手元と CI）・TC-02（CI の型チェック・ESLint・Jest・E2E）とも OK
- 手動: 1（Node.js 18 で本番の組み立て）OK。本番の Dockerfile が前から落ちる不具合を見つけた（後に回す表）

## 計画との差分
- あり: 手動テスト 1 の手順を、本番の Dockerfile から「同じ Node.js 18 のイメージで `npm ci && npm run build`」に替えた（本番の Dockerfile が前から落ちるため。計画変更記録）

## ロールバック
- この PR の revert（DB・データに触れない）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] React Router の版上げと CRA → Vite は新しく起票せず、すでにある #562・#551 で扱う — 規約 §16 の表に両イシューが載っていた（grill-me の回答の「別イシューとして起票」をイシュー本文で訂正した）
- [plan] 本番の組み立ては CI にジョブが無いので test-gate で Claude が確かめる（手動テスト 1） — terser の更新が CI を通らないため。CI にジョブを足すのはイシューの範囲の外
- [plan-review] 計画レビュー 1 回目の Blocker（CI に本番の組み立てを足す項目が後に回す表に無い）に、行き先 #551 の行を足して対応。Warning には R5 を足した。Info（イシュー本文の「本番ビルドが CI で通る」との食い違い）は計画書 9 に理由があるので直さない — 写しは同期しない決まりで、計画書が正
- [plan-review] 2 回目は OK。Warning（0.x のマイナー上げの扱い）は計画書の言い直しと R3 の追記で直し、再レビューはしない — 方式・範囲・受け入れ条件を変えないため
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
- [implement] TC-01 を手元で 1 回流した: `npm audit --audit-level=critical --omit=dev` が exit 0 — 計画のステップ 3
- [implement] `/simplify` の 4 つの整理役は起こさず、4 つの観点を自分で確かめた（直すところ無し） — 差分は package.json の 1 行と npm が作ったロックファイルだけで、整理役を起こす手間に見合わないため
- [implement] 手元での本番の組み立て（react-scripts build）はここで流さず、test-gate の手動テスト 1（Node.js 18 の本番のイメージ）で確かめる — ロックファイルだけを変えて手元の node_modules は古いままなので、手元の組み立ては新しい依存を確かめにならないため
- [implement] ロックファイルから消えた 22 個は計画書の 12 個の一覧の外だが、sucrase の上げに伴う依存の削除だけで、新しく入る部品ではないので計画の範囲内とした
STAGE_DONE: implement NEXT: review-gate
- [review-gate] CI は全部通り、コードレビューは OK（高リスクでないので敵対的レビューは無し）。Low 3 件（F1 E2E が websocket-driver の道を通らない可能性・F2 overrides の上限なし・F3 TC-01 の結果欄）は台帳に残し retro に回す — 止める指摘ではないため
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 手動テスト 1 の手順を替えた（本番の Dockerfile は develop でも devDependencies の欠けで落ちる・I013 から）。同じ指紋の Node.js 18 で全部の依存を入れて組み立て、Compiled successfully を確かめた — 確かめる中身は変えずに、前からの不具合を切り離すため。不具合は後に回す表に足し、retro で行き先を決める
STAGE_DONE: test-gate NEXT: retro
