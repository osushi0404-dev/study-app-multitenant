# I766 レビュー: 見張りの確認を「壊すもの・危ないもの以外は通す」で見直す（コンテナの中の確認を語から操作に）

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: Config/Infra（見張り・見張りのテスト・手順書）

## テスト結果
- 自動: CI（PR #775）の全部のジョブが成功。手元の決定論ゲート（新しいテスト pass=78 と関係する既存のテスト）がすべて終了コード 0（docs/tests/open/I766_auto_test.md の実行記録）
- 手動: Claude の 2 件とも OK（型の生成の分かれ道・git などの語があってもサンドボックスの中で動く）。Human の項目なし

## 計画との差分
- review-gate の指摘 F1・F4・F8 で、中身の見えないコードの見分けを「引数をコードとして動かさない道具の表（表の外は語の判定を残す）」に替え、git の設定でコードを動かす書き方を足した（計画書 4-1 の 6 の書き方の細部。方式・範囲・受け入れ条件は同じ）
- テストの的の直し（計画書の計画変更記録 implement の行）

## ロールバック
- このブランチのコミットを revert する（計画書 7）

## 自律判断の記録
- [plan] `git push -u` の後の上流の設定が `.git/config` のロック（`config.lock` が残っている・別のワークツリーの作業の残りとみられる）で失敗した。ロックのファイルは消さず（ファイルの削除は承認制）、以後の push は `git push origin feature/I766-guard-container-ask-narrowing` のようにブランチを書いて流す — ブランチは GitHub に作られ、Draft PR #775 も作れたので作業に差し支えない
- [plan] GitHub のコメント 1 の 1（I762 のマージ後の実測）は計画の調査で行った: `grep -rn SECRET_KEY .` は終了コード 0。`gh auth token` の実機の確かめは自動モードの確認役が止めた（承認なしで通ると鍵が出る）ため、ブランチの見張りを直接呼ぶ TC-04 で確認のままであることを固定する — 見張りの判定はこのイシューで変えない形で、鍵を出す操作を流さずに確かめられる
- [plan] 試作（スクラッチパッドの写しの見張りとリポジトリの写し 2 つ）で、計画の形を先に確かめた — 見張りの変更は止めすぎ・外しすぎのどちらも取り返しが重いので、計画の前に既存のテスト 22 本と過去の作業コマンドで差を全部洗い出した（計画書の調査結果 5）
- [plan] 控え: `backup_I766_before_20261215_145053.sql`（close で消す）

- [plan-review] 1 回目の Warning 3 件（.env の上書き・TC-04g/h の経路・手動テスト No.2 の false-green）を直し、AC2 の範囲が広がるので計画レビューをやり直した。2 回目の Warning 3 件（2b の失敗の注入・パスの正規化・手動テスト No.1）は確かめの追加と書き方の明記だけなので、直して計画変更記録に書き、やり直さない — plan-review のスキルの決まり（方式・範囲・受け入れ条件を変えない直しは再レビューしない）
- [plan-review] 安全装置（見張り）の変更なので、design-security-review の後、実装の前にユーザーの承認を取る — CLAUDE.md・workflow.md「止めて聞く条件」2・イシューの制約
- [design-security-review] Blocker 0 件・High 0 件。Medium は計画の必須防御条件（4-1・4-2 と TC）で覆うか、設計確認メモで受け入れ済み（R2〜R4）— 計画の変更は要らない
- [design-security-review] 安全装置の変更の承認: 2026-12-15 にユーザーが「BP の観点、開発効率の観点でベストなやり方で進めて」と回答し、計画（plan_I766.md）での実装を承認した
- [implement] テストの的の直し（I725 TC-28・TC-29 の追加と TC-FG11 の削除・I762 FG1 の (o) の削除・I766 TC-FG3・FG5 の的）を計画変更記録に書き、計画レビューはやり直さない — どれも確かめの細部で、方式・範囲・受け入れ条件を変えない（implement のスキルの決まり）
- [implement] 軽い指摘の一覧の I200 F5・I762 F7 を直したので一覧から消した — 計画書 9 の同梱の決まり
- [implement] /simplify の指摘のうち、外で動くかの読み解きを呼び出しごとに 1 回にする（lru_cache）・包みの語と代入の表を I710 の表に揃える（広がるのは外とみなす側＝確認を残す側）・Python の構文の読みを `_code_ast` に揃える・docker cp の判定を 1 行にする・TC-28/29 の並びを直したを入れた。通信のコマンドの表・pg_read_file の正規表現・名前の語の表を `_RISKY_WORDS` と 1 つにする案は、ほかの層の語の一覧に触れるので見送った。書き込みの判定の `c["toks"]` は既存のテストの置き換え元なのでそのまま — 計画の範囲を出ない整理だけ
- [fix-loop] review-gate の F1（引数でコードを渡す node・perl・ruby などが確認なしで通る）は、診断レビューを通った案A（見張りの読まない処理系は書き方によらず中身の見えないコードに数える）で直した — オプションの列挙（案B）は漏れがそのまま素通しになる。F2・F3 は止める指摘でないので直さず retro へ
- [fix-loop] review-gate の F4（処理系の表の外が素通し）は、引数をコードとして動かさない道具の表（表の外は語の判定を残す・default deny）で直した。診断レビュー役が勧めた「Python・psql 以外を全部見えないとする」案はテストで AC1 を壊したので採らず、診断し直した（1 回差し戻し: 表に git・pip が入っていた・照合が無い → git を外し、道具ごとの照合の表を診断メモに書いて通った）。診断レビューが 2 回 SKIP になったのは、起動の形にディレクトリの指定（cd）を付けてサンドボックスの中で動いたため（設定ファイルが読めなかった）。付けずに流し直して PASS。SKIP の記録 1715 は残した — 流れの記録を消さない
- [fix-loop] F5（`fs.rmSync` などが `rm` の語境界に当たらない・変更前からの穴）は止める指摘でないので直さず retro へ
- [fix-loop] review-gate の F8（AC1 の git status が確認になる）は、git を道具の表に戻し、設定でコードを動かす書き方（-c・--config-env・--exec-path）だけを中身の見えないコードに数えて直した。前の fix-loop でテストの 01n を差し替えたのは誤りだったので元に戻した — 受け入れ条件の形をテストから外さない

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
