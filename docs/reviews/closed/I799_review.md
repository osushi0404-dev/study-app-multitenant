# I799 レビュー: 受け入れ条件の文だけを直した直しでも、差分のレビューで止める指摘を見直す

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: ハーネスだけ（`scripts/claude/code-review.sh`・`.claude/agents/plan-reviewer.md`・`docs/runbooks/review-rules.md`・`docs/runbooks/plan-writing-rules.md`・テスト 1 本）

## テスト結果
- 自動: CI の Harness Tests（TC-01 の test_i799_ac_recheck.sh・TC-02 の test_i202_ledger_cleanup.sh を含む）が合格。手元でも TC-01（14 件）と関係するテスト 10 本が pass
- 手動: なし（計画 6）

## 計画との差分
- なし

## ロールバック
- PR の revert

## 振り返り

### かんたんなまとめ
**良かった点**
- 受け入れ条件の文だけを直したときに見直されない穴を、テストを先に書いて直す前のコードで落ちることを確かめてから直した（理由: 直したことを機械で確かめられ、後で壊れても CI が止める）
- 見直しの回でレビュー役がほかの指摘を書き換えても、スクリプトが番号で絞るので台帳は変わらない形にした（理由: 安全をレビュー役の指示の守りに頼らないため）
- 計画レビュー・コードレビューとも 1 回で通り、直しの周回は 0 回だった

**今回の問題への直接の対処**
- なし（受け入れ条件はすべて満たした）

**同じ問題を次回から防ぐ改善**
- なし。気になった点（自己完結度レビューを変数の形で呼んで失敗した・`git push -u` の上流の設定が鍵のファイルで失敗した・守られたファイルの編集は値を書いた単独の呼び出しが要る）は、どれもその場で気づいて手戻りが無く、手順書にもう書いてあるか、ユーザーの返事待ちの件なので見送る

### 詳細
#### 良かった点
- TDD（Red を確かめてから Green）・失敗の注入（FG）6 件・既存の近道のテスト（test_i202 の W4・FG-W4）の回帰を確かめた
- 計画レビュー OK（1 回）・review-gate OK（1 回・止める指摘 0）・fix-loop 0 回

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| - | なし | - | - |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| - | なし | - | - | - |

#### 見送り（理由）
- issue-review.sh を変数の形で渡して失敗（exit 4）: 手順書（issue-bootstrap の手順 3）に「値をそのまま書く」と書いてあり、その場で直して手戻りが無い（2.7 の問 2）
- `git push -u` の上流の設定が `.git/config` の鍵で失敗: push 自体は成功し、以後はブランチ名を明示して支障なし。鍵のファイルの扱いはユーザーの返事待ち（記憶の I734 の件）で、Claude が消さない
- 守られたファイル（`.claude/agents/`）の編集が自動モードで値を書いた単独の呼び出しを要した: 自動モードの決まりどおりで、その場で直った
- /simplify の指摘のうちテストの土台（スタブ・setup・round）の共通化: 4 本のテストに及び、I773 の測定に混ざらない最小の範囲を超える。#641・#798 の範囲の見直しで扱える

## 自律判断の記録
- [plan] I798 の grill-me でユーザーが「BP・開発効率でベストに」と委任 → 原因の分かっている小さな直しを #799 に分けて先に行う — I773 の効き目の測定に混ざらないため
- [plan] `git push -u` の上流の設定が `.git/config` の鍵（config.lock が残っている）で失敗した。push 自体は成功。鍵のファイルはほかのワークツリーの作業のものかもしれないので触らず、以後の push はブランチ名を明示する — 消すのはユーザーの判断
- [plan] DB の控え: backup_I799_before_20261217_031332.sql を取った（close で消す）

- [plan-review] 計画レビュー OK（高リスク No）。Warning 2 件は行番号の目安の追記と、100KB 超のテストを足さない判断で閉じた — 安全側に倒れているため

- [implement] /simplify の指摘のうち、選び方の一本化・差分の作り方の一本化・不要な台帳の読み込みの省略・番号の一覧の使い回しを直した。テストの土台（gh・claude のスタブ・setup・round）の共通化は見送り — 既存の 4 本のテストに及び、範囲（I773 の測定に混ざらない最小の変更）を超えるため。名前付きの引数・プロンプトの文の共通化も見送り — 今の位置引数の作りにそろえ、変える範囲を小さくするため
- [implement] `.claude/agents/plan-reviewer.md` の編集は自動モードの決まりで値を書いた形の単独の呼び出しにした — 守られたファイルのため

- [retro] 台帳の残り: F1（Low・再現なし）→ docs/reviews/backlog/I799.md。後続イシューにする行は 0 件
- [retro] 計画の後に回した項目 0 件（check-plan-followups exit 0）
- [retro] 改善案: 是正 0・予防 0。見送り 4 件（理由は「## 振り返り」の見送り）
- [retro] #798 に I773 の効き目の測定の 1 件目の値をコメントした（計画 1・review-gate 1・fix-loop 0・約 25 分）— #798 は I773 の後の 3 件の値で着手を決めるため

- [close] develop への追従のスクリプト（pr-base-sync.sh）はブランチで部品（code-review.sh）を変えたため exit 75（ユーザーの `!` が要る）。代わりに `git merge-base --is-ancestor origin/develop HEAD` で遅れていないことを確かめて進めた（mergeStateStatus=BLOCKED・承認待ち）。最後の確認（final）はユーザーに `!` で流してもらう — 入口を変えた PR の決まり（I615）
- [close] DB の控え backup_I799_before_* を消した

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
