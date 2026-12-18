# I809 レビュー: 守りの設定の確かめを Claude と実験役が自分で流せるようにする

## 変更概要
- 試しのセッションの見張りの判定から承認をなくし、通すか止めて `!` を案内するかにする。設定ファイルは、絞る方向の違いだけを通す
- `test-session.sh` に `--branch-settings`、`check-permission-prompt.sh` に `read`・`--auto`・拒否の種類の見分けを足す
- 外に出す型の語の決まり（Claude Code 本体の動き）を手順書と起動役の案内に書く

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: ハーネスのみ

## テスト結果
- 自動: test_check_permission_prompt.sh pass=40・test_settings_permissions.sh pass=87（FG で写しを壊すと落ちることを確かめた）。CI OK。コードレビュー OK・敵対的レビュー OK（1 周・新しい High 以上なし）
- 手動: 1 件（Claude）OK — 作り置きの 4 つの形が本物の出力と一致

## 計画との差分
- なし

## ロールバック
- 戻す PR を作る（データは触らない）

## 自律判断の記録
- [plan] 原因をイシューの記載（承認と付け替え）から、外に出す型の語の決まりに改めた — 試しで、付け替えは効き、引数の語で中に残ることを確かめた（計画の調査結果 1・2）
- [plan] 試しのセッションの判定で承認を求めない形にした — ユーザーの指示「承認待ちで止めたくない」（2026-12-18）
- [plan] 設定ファイルは permissions の中でも絞る方向の違いだけを通す — 設計確認メモの範囲の中で、許す形の一覧にした
- [plan] 実機の確かめはマージの後に回した — 見張りは写しで動き、入口はブランチで変えると 75 になる
- [plan] DB の控え backup_I809_before_20261218_162029.sql を取った（close で消す）
- [plan-review] 計画レビュー 1 回目は HIGHRISK（Blocker なし）。Warning 2 件（i599_cases.py の列挙・語の判定の関数化）を計画に足し、再レビューはしない — 方式・範囲・受け入れ条件を変えないため。Warning 3（permissions の中をさらに絞った）は実装前のユーザーの承認で伝える
- [design-security-review] Blocker 0・High 0。Medium の必須防御（JSON の同じキーの重複を止める・read で中身を出さない）と Low（大きさの上限・止める理由に中身を書かない）を計画とテスト文書に足した — 計画レビューのやり直しは不要（方式・範囲を変えない）
- [design-security-review] 安全装置の変更として、実装の前にユーザーの承認をもらった（2026-12-18「BP の観点、開発効率の観点でベストなやり方で進めて」・permissions の中をさらに絞ったことも伝えた）
- [implement] 一覧の I430 F4 は I710 で直っていたので、テストは変えず一覧の行だけを消した — `test_settings_permissions.sh:63` の `DENY_READ` に `~/.cache/github-app` があり、S27 が 1 つずつ抜いて確かめている
- [implement] ユーザーの指示「見張りは後で」（2026-12-18・実装中）を受け、見張りに関係しない部分（check-permission-prompt.sh とそのテスト・test_settings_permissions.sh・review-gate の手順）を先に実装した。見張りの部分（4-1・4-2・4-4・4-5 の一部）の扱いはユーザーに確かめる

- [implement] 見張りの部分（試しのセッションの判定・入口・実験役の手順）を I813（#813）に分けて起票した — ユーザーの指示「見張りは後で」と進め方の委任。計画の範囲と受け入れ条件を直したので計画レビューをやり直す

- [plan-review] 分けた後の計画レビュー: 2 回目は BLOCKER（後に回す項目の表が壊れていた）→ 直して 3 回目は HIGHRISK（Blocker なし）。Warning 3 件（--auto のエラーを 0 と読まない・手動テスト 1 の突き合わせの相手・イシューの写しの実装対象）は直し、再レビューはしない — 方式・範囲・受け入れ条件を変えないため
- [design-security-review] 分けた後の範囲で見直し、新しいリスクなし（Blocker・High 0）

- [implement] /simplify: テストの重複 2 つ（R13 の偽物の claude を Q18 のものに・res_txt を res の第 2 引数に）をまとめた。見送り: 拒否の見分けを decision_reason_type の表だけにする（deny・Read・見張りの形は本物の出力で型が無いか共通なので、文で見分けるしかない）・自動モードの見分けられない形を 2 にする（R5 で 13 と決めた）・bash の出力の先頭も出さない（今の使い方を変える）・detect-secrets の除外を .pre-commit-config.yaml に足す（計画の範囲の外で ask の設定。retro で改善案として扱う）・モードの値の受け渡しと指示の文の末尾の重複（小さく、今の書き方に合わせた）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
