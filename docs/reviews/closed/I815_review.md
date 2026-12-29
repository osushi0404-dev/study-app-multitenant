# I815 レビュー: 依存の監査の例外

## 変更概要
- 修正版が無く、このアプリに当たらない Pillow の CVE-2026-137940 だけを、依存の監査（PR の CI・毎日の監査）で見逃す

## 変更点
- 計画書の 4 のとおり

## 影響範囲
- Config: GitHub Actions の 2 つのワークフロー

## テスト結果
- 自動: 合格（TC-01〜03・CI 全部 pass）
- 手動: 合格（No.1。人の分は無し）

## 計画との差分
- なし

## ロールバック
- PR を revert する

## 自律判断の記録
- [plan] I828 に混ぜず、先に単独の PR にする — どの PR も同じ理由で止まっているため
- [plan] DB の控えは取らない — DB に触らない。I828 の控えが残っている
- [plan-review] High 1・Warning 4・Info 1 をすべて計画に反映し、再レビューはしない — 方式・範囲・受け入れ条件は変わらないため
- [design-security-review] Blocker 0 件 — 例外は 1 件だけで、当たる機能を使っておらず、起きてもプロセスが落ちるだけのため
- [implement] 組み込みの `/simplify` は流さず、差分を自分で見直した — アプリのコードが無く、設定 2 行とテスト 1 本だけのため。画面のビルドも対象の変更が無いので流さない
- [fix-loop] F1 は、注入を架空の例外を足す形にして直した — 今の例外の有無に頼らず、例外を足す・外すときに手直しが要らないため。F2（Low）は決まりどおり retro で扱う
- [retro] 台帳の残り: F2 と敵対的レビューの Low（A1）は `docs/reviews/backlog/I815.md` — どちらも Low。後続イシュー 0 件
- [retro] 計画の後に回した項目 0 件
- [retro] 改善案「監査の赤を作業の始めに知らせる」は見送り — 起票は初日に自動で行われ、今回も PR の CI で必ず捕まった。遅れは最初に出した PR の 1 回だけ
- [retro] 改善案「外し方を書いたら一度通す」は見送り — レビューがその場で見つけ、テストを例外の有無に頼らない形に直したので同じ穴は出ない
- [close] develop への追従は不要（最新のまま）。DB の控えは取っていないので消すものは無い

## 振り返り

### かんたんなまとめ
良かった点
- 全部の PR を止めていた原因を、1 件だけの例外で取り除けた（ほかの穴は今までどおり止まることを、実験でも確かめた）
- 先に別の小さな PR にしたので、待っている PR をまとめて動かせる

今回の問題への直接の対処
- 監査が、直した版の無い穴で落ち続けていた。使っていない機能の穴と確かめたうえで、番号で 1 件だけ見逃すようにした
- 手順書どおりに例外を外すと、足したテストが落ちた。足す側だけを試していたため。例外の有無に頼らないテストに直した

同じ問題を次回から防ぐ改善
- 修正版の無い穴が出たときの条件・書き方・外し方を手順書に書いた。次からは同じ手順で判断できる

### 詳細
| # | 種類 | 根本原因 | 対処 |
|---|---|---|---|
| C1 | 是正 | 監査は修正版の有無・使っているかを見ずに落とし、その場合の扱いが決まっていなかった | 1 件だけの例外と、条件・外し方の手順書（この PR） |
| C2 | 是正 | 元に戻す手順を、実装の段階で一度も通していなかった | 注入を今の値に頼らない形にし、外した写しで確かめた（TC-03） |

- 残余リスク: R2（例外の間に ImageMath を使い始める）は受け入れ。起きても 1 つのプロセスが落ちるだけ

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
