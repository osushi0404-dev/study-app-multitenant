# I753 レビュー: 科目の更新・削除の後に古い表示を残さない

## 変更概要
- 利用者ごとのキャッシュ（復習のカード・統計・分析）の消去のパターンを直し、科目の名前の変更・削除の後に、その科目のカードを持つ人の取り置きを確定の後に消す
- 画像の参照で科目を消せないとき 500 でなく 409 で決まった文を返す
- 画面: 科目の変更の後にダッシュボード・学習統計・「はじめにすること」の取り置きを捨てる。科目管理の取得を TanStack Query に移す。クイズの途中で科目が消されたときの知らせ。ダイアログの細部（F9・F10・F6・F11）

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: 計画書の 3 のとおり（DB・Config の変更なし）

## テスト結果
- 自動（手元・implement）: backend は I753 の TC-B01〜B09 と core/tests・I541・I104・I073・studylogs のテストが通った（/simplify の後に I753 と core/tests を流し直して 172 passed）。frontend は I753 の TC-F01〜F11 と変えた画面・ダイアログのテストが通った（72 passed）。`npm run build`（型チェック＋ビルド）は通った
- 直す前に落ちることの確認（FG）: TC-B01・B02・B03・B04・B07・B08（B08 は 1==3 で落ちた）は直す前に落ちた。TC-B09 は直す前は UUID がキーに入らず落ちる形。frontend は TC-F01（3 件とも）・F02・F06・F10（2 件）が直す前に落ちた。F07・F08（背景のクリックで閉じない）は直す前から通るので、ダイアログの守り（`if (isSubmitting) return;`・`if (deletion.isPending) return;`）を外して落ちることを確かめ、元に戻した。F11 は今までの動きを守るテスト（直す前から通る）
- 手動: `docs/tests/open/I753_manual_test.md` の 1〜4 を Claude が Playwright MCP で行い、すべて OK。test-gate でレビュー済みの HEAD（9bb6ad5a）で削除の流れを確かめ直した（OK・コンソールのエラー 0 件）
- CI: PR #754 で全部通った（review-gate が確かめた）。gate-check は OK
- fix-loop: TC-F12（削除の通信の `skipErrorToast`）を足し、外すと落ちることを確かめた

## 計画との差分
- `isQuizSessionGone` の取得に `skipErrorToast: true` を足した（画面の確かめで見分けの取得が共通の 404 の通知を余分に出した。計画変更記録に書いた・範囲と受け入れ条件は変えない）

## ロールバック
- PR を revert する（DB の変更なし。キャッシュは期限で自然に消える）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [grill-me] 全科目のクイズの回の数はそのまま・5・6 はこのイシューでやる（文言は設計確認メモ） — ユーザーの「BP で進めて」に沿ってイシューの推奨を採った
- [plan] 画面の新しいクエリのキーに利用者の ID を入れる — ログアウトで画面のキャッシュを捨てる仕組みが無く、ほかのフックも利用者をキーに入れている（規約 §5）
- [plan] クイズの途中の 404 は回を取り直して見分ける — 回は API で消せないので、回の 404 は科目などの削除のときだけ。応答の文言で見分けるより壊れにくい
- [plan] 全科目の回で答えている問題だけが消えたときの知らせ・世代の番号での無効化・`core/views.py` のキャッシュの全消しの既存の不具合は後に回す — 幹を先に（I708）／範囲の外
- [plan] ブランチの上流（upstream）の設定が `.git/config` のロック中で失敗し、見張りが `git branch --set-upstream-to` を許さない — push は `git push origin <ブランチ>` と明示して流すので支障なし
- [plan-review] 1 回目の Blocker（後に回す項目の表の漏れ）と Warning 3 件を直し、2 回目で OK。2 回目の Warning（FG の結果の記録）は計画のステップ 1 に足し、再レビューはしない — 方式・範囲・受け入れ条件を変えない追記
- [plan-review] 高リスクの判定が 1 回目 Yes・2 回目 No と割れた。2 回目の判定（OK）に従い implement へ進む — 認証・認可・テナントの境界のロジックは変えず、テナントの境界は TC-B05 で確かめる。コードレビューの段階で path・LLM の判定がもう一度かかる
- [plan-review] Info「`_delete_by_pattern` の失敗が `print`」は直さない — 実装の前からの書き方で、このイシューの範囲（消去のパターンの直し）の外。規約 §11 の移行は #563

STAGE_DONE: plan NEXT: plan-review

STAGE_DONE: plan-review NEXT: implement
- [implement] TC-B03・B04 が直した後も落ちた原因を調べ、`_generate_key` が UUID の利用者の ID を捨て、取り置き（復習のカード・統計）をほかの人・ほかの組織の人と共有していた漏れを見つけた（TC-B08 で再現）。範囲に足して計画レビューをやり直す — 組織の境界は幹を先に（I708）でも省かない側。要件の価値判断でなく技術の直しなので止めない
- [plan-review] 計画変更の後の計画レビュー（3 回目）は HIGHRISK。Warning 2 件（TC-B09 の None・TC-F02 の入力）はテスト文書に反映し、再レビューはしない — 方式・範囲を変えない追記
- [plan-review] Info「`subject_learner_ids` を削除の直前に取る競合」は受け入れる — 取り置きの期限で収まり、データは壊れない

STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] Blocker 0・High 1（既存の取り置きの共有・4-0 で直す）・Medium 1（消去の相手を選ぶ組織で絞らないクエリ・TC-B05）。設計の変更は要らない — どれも計画の 4-0・4-2 とテストで防いでいる

STAGE_DONE: design-security-review NEXT: implement
- [implement] 画面の確かめで、科目を消した後のクイズの回答で、共通の通知「要求されたリソースが見つかりません」が 2 つ重なって出た。見分けの取得の分は `skipErrorToast` で止め、元の通信（答えの送信）の分は直す前からある重なり（クイズの画面のどの失敗でも出る）なので計画 9 の後に回す表へ — 共通の通知の出し方の見直しはクイズの画面の失敗の全部に関わり、このイシューの範囲の外
- [implement] クイズの画面のコンソールの `ImageModal.tsx:48`「type is invalid」は直さない — このブランチで変えていないファイルで、開発のサーバーの依存の事前の束ねの食い違い（読み込みの版の番号が揃っていない）による。`npm run build` とテストは通る
- [implement] /simplify の 4 観点の指摘のうち、直したもの: 消去のパターンを `_generate_key` で作る（区切りの規則を 1 か所に）・404 の判定 `isNotFoundError` を `utils/apiError.ts` に置いて画面・hook から使う・400 の `details` の取り出しを内部の関数にまとめる・詳細の画面の失敗と 404 の表示を 1 つにまとめる・何もしない `handleDeleted` をその場に書く
- [implement] /simplify の指摘のうち、直さないもの: 学ぶ人ごとの SCAN（3N 回）・同期での消去・説明だけの更新でも消す — 計画 9 の後に回す表（世代の番号・本番の規模での見直し）にある。詳細の取り置きの無効化（4-5 の計画どおり・開いている詳細 1 つの取り直しだけ）。問題の無い 404 にサーバーで決まったコードを付ける案 — 計画で「サーバーを変えない見分け」を選んだ（9 の理由）。409 以外の例外の文の扱いの一般化 — ほかの状態の応答を変える。ダッシュボードのキーの頭の定数を出どころの 3 ファイルで共有・`predicate` の添字・テストの用意の共通化 — 軽微で、差分の外のファイルを変える
- [implement] 科目管理の一覧の取得が 1 ページ目（20 件）だけを読む（`/api/organizations/subjects/` にページ分けが効く）のは直さず、計画 9 の後に回す表へ — 移す前の画面と同じ読み方で、直す前からある

STAGE_DONE: implement NEXT: review-gate

STAGE_DONE: review-gate NEXT: fix-loop
- [review-gate] 1 回目のコードレビューは HIGH（止める指摘は F1〔Medium・受け入れ条件 5〕だけ）。CI は通った。F2〜F4（Low）は止めない指摘で台帳に残し retro に回す
- [fix-loop] F1 は案 A（削除の通信に `skipErrorToast`）で直した — ダイアログが失敗の知らせを必ず出し、範囲が削除の通信だけで済む。案 B（共通の通知で 409 を出さない）は画面全体の 409 の扱いを変えるので採らない。診断レビューは PASS（`docs/reviews/I753_fix_diagnosis_review_20261210_1857.md`）
- [fix-loop] 同じ形の重なり（科目の追加・更新の通信が 403・500 などで共通の通知とダイアログの知らせを重ねて出す・I541 からある）は止める指摘に入っていないので直さず、retro に回す
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 2 回目のコードレビュー（F1 の修正の差分）は OK。敵対的レビュー 1 周目は OK（未検証 0・新しい High 0・`docs/reviews/I753_adversarial_review_20261210_1905.md`）

STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 画面確認の行の画像は、implement の時点の 3 行は残しておらず「理由: …」（スナップショットで確かめ、同じ動きを自動テストで固定）にし、test-gate の確かめ直しの行は画像を残した — 前の流れの画面を作り直す（問題を作ってクイズを解き直す）より、レビュー済みの HEAD で変わった削除の流れを確かめ直すほうが要る確かめに当たる

STAGE_DONE: test-gate NEXT: retro
