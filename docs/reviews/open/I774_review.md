# I774 レビュー: 守りの層の分担の見直し（被害 × 層の表・重なりの削減）

## 変更概要
- 防ぎたい被害（ア〜オ）ごとに、どの守りの層が守っているかの表を手順書に書き、見張りの判定のうち公式の層と重なるもの（サンドボックスの中の外部への送信の確認）を外す。安全だと言い切れる形（一時の場所だけの `rm -r`・上流の設定・コンテナの `/tmp/` からの取り出し・`os.environ` への代入）を通し、#766 の残り（F5・F6・F10）を直す

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: Config/Infra（見張り・見張りのテスト・手順書・計画レビュー役）

## テスト結果
- CI: 全ジョブ成功（review-gate 4 回目・CI_WAIT: OK）
- 決定論ゲート（手元・fix-loop 3 回目の後）: `test_i774_guard_layer_split.sh` PASS=99 FAIL=0 ほか（`docs/tests/open/I774_auto_test.md` の再発防止記録）
- 手動テスト: Claude の 4 件すべて OK（Human の項目なし）

## 計画との差分
-

## ロールバック
- このブランチのコミットを revert する（計画書 7）

## 自律判断の記録
- [plan] 外す判定はサンドボックスの中の外部への送信の確認だけにした — 外す条件（ほかの層が止めることを流して確かめた・事故の例が無い）をどちらも満たすのはこれだけ（計画書の調査結果 7・8）
- [plan] 安全な形として通すのは 4 つ（一時の場所だけの rm -r・上流の設定・コンテナの /tmp/ からの取り出し・os.environ への代入）にした — 流し直しで回数があり、外のコマンドを動かさず、書くのは一時の場所・上流の名前だけ。docker run などはホストのフォルダをつなぐので言い切れない
- [plan] .claude/settings.json は変えない — deny とサンドボックスの重なりはどちらも公式の層で、見張りの保守の重さが減らない
- [plan] #766 のマージ後の実測の 1 件（コンテナの中の Python に git の語）は check-permission-prompt.sh が 2 回とも 2 で判定できなかった — 見張りに直接流すと通す。手動テスト No.4 で引用符の無い形で測り直す
- [plan] git push -u の上流の設定が .git/config.lock で失敗した（push は成功）— 上流が無くても PR・push に支障は無い。lock は別のワークツリーの作業の残りとみられ、消すのは承認制（ファイルの削除）なので触らない
- [plan-review] 計画レビュー 1 回目の Blocker 2（中のコードから docker に届くか）は流して確かめた（届かない）ので、調査結果 10・TC-01 の 01g・手動 No.5 を足した。Warning は直した（手動 No.3 をマージの後の実測へ・V2 の分割・AC1 の時点）— 指摘のとおり
- [plan-review] Blocker 1（rm -r の一時の場所・上流の設定が設計確認メモの条件の例外になる）は、止めて聞く条件 1 に当たるのでユーザーに確かめる
- [plan-review] Blocker 1 はユーザーに確かめ、2 つを例外として通す・8 つの変更全部で進めると決まった（2026-12-16・委任の返答）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] Blocker 0・High 0。Medium 2 件（同じ呼び出しで作るリンクを通る rm -r・代わりの層の設定を広げたとき）は必須防御条件 D1・D2 として計画に足した — 守りを足す追記で範囲は変えないので計画レビューはやり直さない
STAGE_DONE: design-security-review NEXT: implement
- [implement] TC-03n・03r のリンクの先を `/tmp/` の外（作業ツリーの `backend/`）にした — 一時のフォルダの中を指すリンクは一時の場所の中なので通るのが正しく、守るべき形は外を指すリンク
- [implement] TC-FG6 は 06f（キーが秘密の名前でない読み出し）で見る — 06c はキーの文字 `SECRET_KEY` の層でも確認になり、注入を当てても通らない
- [implement] /simplify の指摘のうち、コマンドの文字の取り出しの共通化（`_input_command`）・`$TMPDIR` の正規表現を定数に・二重の `/tmp/` の確かめの削減・テストの `has` で見張りを 1 回だけ呼ぶ形を直した。見送り: 理由の文の一致から種別へ・rm の判定を I710 のパスの判定へ・削除の語の接頭辞一致・`_SANDBOX_COVERED_RE` を 2 つに分ける・上流の値の確かめを `_git_pos_branch` へ（どれも計画の 4-2 の範囲・決めた方式を変える）。`$TMPDIR` を `_i710_expand` で展開する案は、フックがサンドボックスの外で動き `TMPDIR` が中と同じとは限らないので見送った
- [implement] 一覧 I766 F7 は直す行が無かったので一覧から消すだけにした — I766 の fix-loop（34c6e9b5 の前）で `$D git status` が T01 に戻っていた
STAGE_DONE: implement NEXT: review-gate
- [review-gate] 1 回目は組み込みの /security-review が動かず HIGH（OFFICIAL_SECURITY: FAILED）だったので 1 回だけ流し直した（記録のコミットを送り忘れた NOT_PUSHED を挟んだ）。2 回目は CI OK・止める指摘 F1・F2・F6〜F9（一時の場所の rm -r の判定の抜け道と、テストの SKIP）で HIGH
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] 案 A（単純な規則で通す形を狭める・コンテナの中の rm -r を例外から外す）で直した — 診断レビュー PASS（docs/reviews/I774_fix_diagnosis_review_20261216_1005.md）。AC4 を狭めたので計画レビューを流し直した（HIGHRISK・Blocker なし。高リスクはもとから）
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 2 回目（差分のレビュー）: CI OK・止める指摘 F2（TMPDIR の付け替えの別の書き方）・F10（リンクを作る別の書き方）で HIGH
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] 2 回目: 案 A（呼び出し全体が rm 1 つだけのときだけ通す・語の一覧をやめる）で直した — 同じ種類の穴（同じ呼び出しで状態を変える書き方の列挙漏れ）が 2 周続いたので、列挙をやめて形を狭めた。診断レビュー PASS（docs/reviews/I774_fix_diagnosis_review_20261216_1027.md）。計画レビューを流し直した（HIGHRISK・Blocker なし）
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 3 回目（差分のレビュー）: CI OK・止める指摘 F11（引用符・\ で展開されない $TMPDIR）・F12（コンテナの /tmp/ からの取り出しがリンクで外を指せる）で HIGH
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] 3 回目: 案 A（引用符・\ を含む呼び出しは通さない・コンテナの /tmp/ からの取り出しの例外をやめる）で直した — 診断レビューは 1 回目に同型の `_i710_expand` の扱いで差し戻し（範囲の外として後に回す項目に足して PASS）。計画レビューは 1 回目にテスト文書の食い違いで Blocker、直して HIGHRISK（Blocker なし）
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 4 回目（差分のレビュー）: CI OK・止める指摘 0 件で OK。敵対的レビュー 1 周目 OK（docs/reviews/I774_adversarial_review_20261216_1103.md・未検証 0・新しい Critical/High 0）。Medium（TC-FG2 が strip の消し忘れを見つけない など）は retro に回す
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
