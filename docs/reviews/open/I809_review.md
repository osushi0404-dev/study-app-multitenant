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
- 自動:
- 手動:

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

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
