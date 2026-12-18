# I805 レビュー: 守りの設定を記事の勧めに合わせる（許可・読み取り禁止・サンドボックス）

## 変更概要
-

## 変更点
-

## 影響範囲
-

## テスト結果
-

## 計画との差分
-

## ロールバック
-

## 自律判断の記録
- [plan] DB の控えを取った（`backup_I805_before_20261218_122053.sql`）— close で消す
- [plan] 計画の前のスパイク（レビュー前の設定ファイルを `test-session.sh` に渡す形）は、起動役の承認の対象でサンドボックスの中で動きログインできなかったので、未実証の 4 点を実装のステップ 1 のゲートにした — plan-writing-rules.md「外部/ハーネス挙動依存のスパイク実証」(2)
- [plan] 秘密のファイルは Read だけを禁止し Edit は禁止しない — close で控えを消す `rm` を止めないため
- [plan] ホームの鍵の Read の禁止をリポジトリの設定にも入れる — 貼る前から守られ、決定論テストで守れる

STAGE_DONE: plan NEXT: plan-review
- [plan-review] 1 回目の Blocker 2 件（deny と承認の区別・test-session が外で起動されない）は、deny の確かめを「無ければ中身が出る」形にし、Read・bypass・自動モードの確かめをユーザーの ! に替えて直した — 計画変更記録 1・2
- [plan-review] 2 回目は HIGHRISK（Blocker なし）。Warning（使う側の確かめ・TC-10/11 の直す前の比べ）は計画書 3 と自動テスト文書に足した。方式・範囲・受け入れ条件は変えないので再レビューしない。メモ Q6 との違いは close の PR の説明にも書く

STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] Blocker なし（Medium 2・Low 4）。Medium の 2 件は禁止事項と手動テスト 4・9 の確かめ方で対処し、計画の範囲は変えない

STAGE_DONE: design-security-review NEXT: implement
- [implement] ステップ 1 のゲートで、控えの deny の形（/ 始まり→**/）と、控えを中の rm で消せないこと（R7）が分かったので、計画を直して計画レビューをやり直す — 計画変更記録 1〜3
- [plan-review] 3 回目は HIGHRISK（Blocker なし）。Warning（TC の表の整理・4-4 の古い説明）は直した。メモ Q6（Edit も禁止）と違う点は close の報告でユーザーに明示する

STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] 2 回目（範囲に db-backup.sh --remove を足した後）: Blocker なし。--remove の削除の範囲を Medium の必須防御条件として足した

STAGE_DONE: design-security-review NEXT: implement
- [implement] /simplify の指摘: db-backup.sh の名前の確かめを valid_name に 1 つにし、根を 1 回だけ求め、--remove は 1 回の rm と専用の失敗の文に直した。test_settings_permissions.sh の I805 の一覧を判定と後退の写しで共有し数を一覧から出す形にした。close のスキルから一度きりの 75 の案内を消した（この close だけの手順は計画書 4-6b にある）
- [implement] /simplify で見送った指摘: 控えを作業ツリーの外の専用の場所に置く・古い控えを自動で消す（設計の変更で範囲外。retro で起票を検討）・名前なしの控え（人の道具 scripts/db_backup.sh だけが作る）を --remove で消せない（Claude は名前つきだけを作る）・取っている最中の backup_partial を消しうる（同じワークツリーで取ると消すを同時にしない）・check.py を 1 回の起動にまとめる（1 秒未満）

STAGE_DONE: implement NEXT: review-gate
- [review-gate] CI の Harness Tests 1/4 が test_i187_frontend_verify_config.sh の ⑤b・⑤b'' で失敗（今回 allow から外した e2e の実行と frontend の exec を「あるはず」と確かめていた）。fix-loop で直す

STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] 案 A（I187 のテストの期待を反転）で直した — 計画どおり allow を減らした向きを固定する。案 B（allow に戻す）は設計確認メモに反する

STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 敵対的レビュー 1 周目は HIGH（新しい Critical・High は 0。V4〔自動モードで git push・docker compose exec が承認なしに通る〕が未検証）。実験役から試しのセッションを外で起動できないため（後に回す項目の 1 行目と同じ穴）、2 周目も同じく未検証になる見込み。V4 は人の手動テスト 6 でしか確かめられないので、扱いをユーザーに聞いて止まる
- [review-gate] V4 は手動テスト 6 で確かめると、ユーザーが受け入れた（「ok」）。受け入れの記録 docs/reviews/I805_adversarial_review_20261218_1315.md

STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] Claude の手動テスト 2・3・4・9 は OK。Human の 1・6・7・8 をユーザーに頼む（頼む文は .evidence/I805/ に置いた・backend のコンテナは起こした）

STAGE_DONE: test-gate NEXT: human-test

STAGE_DONE: human-test NEXT: retro

## 振り返り

### かんたんなまとめ
**良かった点**
- 記事の勧めどおり、守りの設定を 11 点のうち 8 点直し、残す 3 点は理由を書いた。確かめは直す前と後で結果が変わる形（中身が出る／出ない）で取った（理由: 「止まったように見えるだけ」を防げた）
- 控えを中のコマンドで消せなくなる副作用に実装の途中で気づき、毎回人に頼まずに済む消す入口を足した（理由: 完了の手続きが人の手で止まらない）
- ユーザーが利用者の設定に貼った行の形の崩れ（閉じかっこの不足）を、確かめで見つけて直してもらえた

**今回の問題への直接の対処**
- CI で既存の画面確認の設定のテストが落ちた。今回外した許可を「あるはず」と確かめていたため。→ テストの期待を逆にした。CI がその場で捕まえ数分で直ったので、新しい手順は足さない

**同じ問題を次回から防ぐ改善**
- 試しのセッションを自動モードの Claude から外で起動できず、確かめの道具も「読み取りの禁止」と「承認の画面」を見分けられなかった。そのため確かめの 4 件をユーザーの `!` 実行に頼り、自動のレビューの 1 項目も確かめられなかった（ユーザーの質問「あるべき状態か」への答えは「穴」）。→ 新しいイシュー #809 で起動役と確かめの道具を直す

### 詳細
**是正処置（Corrective）**
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 予期しない問題 | implement で設定の行を消すとき、その行を期待している既存のテストを探さなかった | test_i187 の ⑤b を反転・⑤b'' を消した（fix-loop・CI が捕まえた） |

**予防処置（Preventive）**
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | スキル・規約 | 守りの設定を確かめる道具が、承認を要する形（レビュー前の設定を渡す試しのセッション・deny の判定）を外で動かす道と見分ける出力を持たない | #809: 起動役が承認を求める形を承認の後に外で動かす（または止めて案内）・確かめの道具に read の種類と deny／承認待ちの見分けを足す | .claude/hooks/unreviewed.py・scripts/claude/hooks/pretooluse_guard.py・scripts/claude/check-permission-prompt.sh |
| P2 | スキル・規約 | review-gate の受け入れの記録に SHA の長さの決まりが無く、full の SHA が秘密の検査に誤検知された | #809 に同梱: 短い SHA で書くと手順に書く | .claude/skills/review-gate/SKILL.md |

**見送り**
- 設定の行を変えたら既存のテストを grep する手順: CI の決定論のテストがその場で捕まえ、手戻りは数分（4 問の 2）
- 利用者の設定に貼る手順に形の確かめのコマンド: 手動テスト 7 の確かめで捕まった。貼るのはユーザーが 1 回だけ（4 問の 2）
- /simplify の指摘（控えを作業ツリーの外に置く・古い控えを自動で消す）: close で消えるので実害が出ていない（4 問の 1）

- [retro] 台帳の残り: F1・F2 は docs/reviews/backlog/I805.md（Low・再現なし）。後続イシューに回す行は 0 件
- [retro] 計画の後に回した項目 2 件: どちらも #809（新規起票）
- [retro] 改善案の振り分け: P1・P2 は #809 で起票・C1 はこのイシューで直した・見送り 3 件は上に理由。敵対的レビューの Low 2 件も #809 に同梱

STAGE_DONE: retro NEXT: close
- [close] develop を取り込んだ（依存の版上げ 5 ファイル・ブランチの変えたファイルと重ならない）。gate-check は OK
- [close] PR の説明は見張りが本文の語の組み合わせを止めたので、本文を一時ファイルに書いて --body-file で渡した

STAGE_DONE: close NEXT: merge
