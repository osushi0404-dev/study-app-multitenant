# I712 レビュー: 外で動く gh の呼び出しを許す形の一覧で守る（あわせて命令の位置の読み違い F12〜F17 を直す）

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動:
- 手動:

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] F12〜F17 と字句の読み方の範囲は「命令の位置の読み方だけ 1 つにまとめ、`_segments_ops` は変えない」にした — ユーザーは BP 任せ。`_segments_ops` は I174・I615 でも使い、作り直すと範囲の外の判定が動く（計画書 9）
- [plan] gh の `--web`・`--delete-branch`・`config`（読み取りも）・`alias set`・`extension` は一覧に入れず、読み込むファイルの値と api の URL・`--hostname` を確かめることにした — スパイクで別名・拡張・ブラウザの設定が外でコマンドを動かすと確かめた。読み取り禁止の迂回は I710 の D1 と同じ脅威（計画書 調査結果 2〜4・9）
- [plan] `.claude/settings.json` は変えない — 見張りの一覧で足り、settings の編集のユーザーの承認も要らない（計画書 9）
- [plan] I710 のマージの後の実測は計画の前に流し、手順 1・2・4 は OK、手順 3 は review-gate で確かめる — イシューのコメントの約束（manual_test No.1〜4）
- [plan-review] 計画レビューは HIGHRISK（Blocker なし）。Warning 5 件・Info 2 件は計画書とテスト文書に反映し、再レビューはしない — 方式・範囲・受け入れ条件の中身を変えないため（計画変更記録）
- [design-security-review] gh の `--jq` の `env`・`$ENV`（鍵の表示）と、作業フォルダのリポジトリの確かめ（gh が外で動かす git）を必須防御条件 G2・G3 に足し、計画レビューは通り直さない — 実測で jq が環境変数を読めた。AC4 の対象の追加で方式・範囲は変えない（計画変更記録）
- [implement] F13（`$'…'` の名前）は見張りに字の戻しを足さず、gh を名前の表に足すだけにした — 入口の `_join_continuations`（I174）が判定の前に `$'…'` を字に戻していた。同じ処理を二重に持たない（計画変更記録）
- [implement] 新しく止まる 26 件（上限 241 件）は一覧に足さない — どれも止める理由のある形（引数に変数・前置きの代入・一覧に無いサブコマンド・包みの語）か、書き方を変えれば通る形だった（auto_test の実行記録に内訳）
- [implement] `/simplify` の指摘のうち、代入の名前の取り出しの共通化・`builtin`/`command` の読み飛ばしを `_wrap_skip` に寄せる・包みの語の後ろも `_i710_cmd_pos` で読む・`f ()` の確かめを切り出さない正規表現にする・I712 の印を `_i712_gh` の中で付ける・help の分岐を読みやすくする、を直した。見送ったもの: 入口の絞り込みを語の境で見る形にする（止める側の判定を狭める変更なので、性能のためだけに変えない）・docker と gh のオプションの照らし方の共通化と、I174 の古い読み方（`_git_find`・`_strip_env`）を `_i710_cmd_pos` に寄せる（I710・I174 の範囲の作り直しで、このイシューの範囲の外。I710 の一覧が先に止めるので今は抜けにならない）・表を遅れて作る・`nonlocal` への書き換え（効果が小さい） — 範囲と効果で判断した
- [fix-loop] F1 は gh の値の確かめ（`_i712_gh_values`）で短い形の値の先頭の `=` を外す案、F2 は `gh <グループ> --help` の後ろを help の分岐と同じく読む案で直した（診断レビュー PASS） — git の読み方を変えず、止める側にだけ動く最小の直し。docker・compose（pflag）の値にも同じ読み違いがありうる点は、止める指摘でないので直さず retro で後続に回す

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
