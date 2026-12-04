# I551 レビュー: 画面のビルドとテストの土台を Vite・Vitest に移す

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: TC-01〜TC-05 OK（TC-05 は失敗の注入 a・b も確かめた）。CI 9 ジョブすべて成功（Vitest 33 ファイル・234 件・新しいジョブ Frontend Production Build を含む）。CI の Harness Tests の 1 回目の失敗（test_fix_review.sh の語）は fix-loop で直した
- 手動: No.1〜7 すべて OK（全部 Claude。人の手動テストは無し）。E2E は手順書の上書きを重ねて 22 passed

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
- [implement] テストの道具の入れ替え（Jest → Vitest）と依存のファイルの変更は承認済みとして進める — イシューの目的そのもので、ユーザーが `/grill-me` の回答と `/plan-issue I551` でこの範囲を決めたため
- [implement] package.json に `"type": "module"` を足す — Vite の設定を ES モジュールとして読ませる標準の形で、組み立ての警告が消える。画面のフォルダに CommonJS のファイルは無い
- [implement] MemberManagement のテストのクリップボードは `userEvent.setup()` の後に `vi.spyOn` で差し替える — user-event 14 が読み取り専用の代わりの物を置くため（前の差し替え方は 14 件が落ちた）
- [implement] 古くなった「CRA の resetMocks」の注記 5 か所を、道具に依らない文に直す（コードは変えない） — Vitest では当てはまらない説明が残ると読み手を誤らせるため
- [implement] 組み立ての「500 kB を超える塊」の警告はこのイシューでは直さない — 画面の大きさは CRA のときと同じ（約 1.5 MB）で、分割は道具の入れ替えの範囲外のため。振り返りで行き先を決める
- [implement] /simplify で直したもの: vi.mock の `__esModule: true`（23 か所・Vitest では意味が無い）を消す・Statistics のスパイを変数で持つ・`vite-env.d.ts` の `ImportMeta` の重複を消す・巻き上げの注記を直す・`.dockerignore` に `.claude` を足す・監査のテストのジョブの取り出しを test_i204 と同じ yaml の読み方にする・画面のコードで `process` を ESLint で止める（TypeScript では no-undef が切れているので `no-restricted-globals` に足す。標準入力で止まるのを確かめた） — 意図した動きを変えない整理と、移行で消えた守りの補い
- [implement] /simplify で直さないもの: モックの型の付け方を `vi.mocked` にそろえる（約 70 か所）・`react-router-dom` の差し替えの共通化・`userEvent.setup()` の共通の描画の補助・`clearMocks`/`mockReset` の設定（計画の「`mockReset` を設定しない」判断どおり）・`confusing-browser-globals` を依存に足す・CI の Docker の層のキャッシュ（計画の「docker build だけ」の範囲外）・組み立ての中の型チェックの重複（組み立て自体が型の誤りを止める形を保つ）・`api.ts` の基点と時間切れの重複（もとからある） — 範囲を大きく広げる書き換え、または計画で決めたことに反するため。振り返りで行き先を決める
- [fix-loop] CI の Harness Tests の失敗（test_fix_review.sh の TC-23 が fix-loop の手順に「Jest」の語を求めていた）は案 A（確かめの語を Vitest にする）で直す — 確かめの数と反証を保ったまま、手順の実態にそろえる最小の直し。道具に依らない形（案 B）は退行を見逃すので採らない
- [test-gate] 手元の E2E（No.6）は 1 回目の 5 件の失敗を、手順書の既知の落とし穴（e2e の origin とログインの回数の制限）として上書きのファイルを重ねて流し直し、22 passed で OK とした — 1 回目も画面は http://frontend:3000 で開けており（17 passed）、この変更の受け入れ条件（host の許可）に関わる失敗ではない。CI の E2E も成功
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
