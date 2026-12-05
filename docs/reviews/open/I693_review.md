# I693 レビュー: 画面の分割読み込み・アプリのアイコン・Vitest のモックの後片付け

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: Vitest 39 ファイル 271 件 合格（手元・implement）・CI 成功（ad5fb923・review-gate）
- 手動: No.1〜No.6（すべて Claude）合格（2026-12-06・ad5fb923）。画面確認 4 行・画像 7 枚

## 計画との差分
- なし / あり（理由）

## ロールバック
- PR を revert する（DB・API の変更は無い）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 読み込みの失敗の表示（Error Boundary）と文言を足した — 画面を分けると新しく起きうる失敗で、規約 §10・ux-rules §1 に従う。ユーザーの「BP の観点で最善の方法で」の委任の範囲
- [plan] アイコンの組を今のブラウザで要る最小（favicon.ico・apple-touch-icon・192・512・maskable 512）にし、Microsoft のタイルの指定を消す — 古い端末向けで今は使われない
- [plan] `as Mock` → `vi.mocked` のそろえと `userEvent.setup()` の共通の補助は行わない — 規約に決まりが無く、動きの変わらない書き換えで差分が広がるだけ
- [plan] 必須のチェックの食い違い（E2E・API Types が GitHub で必須になっていない）は、手順書を「登録すべきもの」の正として残し、close で管理者に登録を頼む — GitHub の保護の設定は管理者だけが変えられる
- [plan-review] Warning 3 件（文言・debugLog の確かめ・App.test.tsx）を直し、再レビューしない — 方式・範囲・受け入れ条件を変えない対応だけ
- [implement] `Suspense` に画面の鍵（ID を伏せた道筋）を付ける方式に計画を直した — React Router 7 の遷移でメニューの移動の間に印が出ず、AC 3 を満たさなかった。React の公式の書き方。計画レビューを通し直す
- [implement] /simplify の指摘で、画面の鍵をやめて `Router` に `useTransitions={false}` を付ける方式に計画を直した — 道筋の表と別の推測が要らない公式の指定。計画レビューを通し直す
- [implement] /simplify の指摘のうち、MUI のアイコンを vendor-mui から外す案は見送った — 一時の設定で組み立てて比べ、最初に読む量が約 8 kB しか減らなかった（744 kB → 736 kB）
- [implement] /simplify の指摘のうち、読み込み中と失敗の表示の中央寄せの箱を共通の部品にまとめる案は見送った — 計画に無い部品を増やすほどの重複でない（各 6 行）
- [plan-review] 計画レビュー（4 回目・OK）の Warning: 失敗の表示（`RouteErrorBoundary`）と `useTransitions={false}` はイシューに無い挙動の追加なので、close の報告でユーザーに明示する。手動 No.1 の警告の判定を `! grep -q` の形に直した
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
- [implement] React のロゴ 2 つの削除は、`git rm` で先にステージしていたため計画の文書のコミット（ab3e448a）に入った — 中身は計画どおりで、差分は同じ。分け直さない
- [implement] コミットの前の点検（pre-commit）が作業中のファイルを一時的に退避するたびに、開発のサーバーが `vite.config.ts` の変化で再起動し、既定のポート（5173）で立ち上がって画面を開けなくなった（2 回）。`docker compose restart frontend` で直した — retro で扱う候補
STAGE_DONE: implement NEXT: review-gate
- [review-gate] コードレビュー OK（Low 4 件 F1〜F4 は台帳に残し retro で振り分ける）・敵対的レビューは対象外
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 手動 No.6 の手順の前提（ダッシュボードで debugLog が出る）が違ったので、実際に呼ぶ招待つきの登録画面で確かめ、手順を直した — debugLog の呼び出し元は usePublicSubjects だけ。retro で、計画の段階で呼び出し元を確かめなかったことを扱う
- [test-gate] 手動 No.5 はコミット前にも確かめていたが、レビュー済みの中身（ad5fb923）で流し直した
- [test-gate] favicon の 16px の層は上下差 1 画素（6.2%）。No.2 の対象（32px）外で、16px では 1 画素が 6.25% なので基準を当てない
STAGE_DONE: test-gate NEXT: retro
