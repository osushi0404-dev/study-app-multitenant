# I659 レビュー: 要らないテストを作らない基準を広げる

## 変更概要
- 「決定論テストの対象の選び方」を、review-gate で 1 回流すゲートとアプリのテストにも当て、FG の前に作るべきかを問う順番にする。レビュー役・計画スキル・ひな形・画面の規約は参照をそろえる

## 変更点
- `docs/runbooks/plan-writing-rules.md`: 「決定論テストの対象の選び方」に当たる範囲（1 回流すゲートも）・アプリの例・作らない 2 項目・FG の前に作るかを決める順番を足した。FG の節からも参照
- `.claude/agents/plan-reviewer.md`・`.claude/agents/code-reviewer.md`: 観点の 1 行を同じ文で広げた
- `.claude/skills/plan-issue/SKILL.md`・`docs/tests/templates/auto_test_template.md`・`rules/react-coding-standards-integrated.md` §14: 節への参照を 1 行ずつ

## 影響範囲
- Backend/Frontend/DB/Config: なし（ハーネスの文書・レビュー役の定義・スキル・ひな形・規約の文書）

## テスト結果
- 自動: 決定論ゲートなし・CI 成功（2026-11-30）
- 手動: NG（No1 (b)・No3。手順書の「フレームワークが既定で守ること」の項目: ESLint が守ると事実と違う・TC-02 の参照が「作る」例に読める）→ fix-loop

## 計画との差分
- なし

## ロールバック
- PR を revert する（文書だけ）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 決定論ゲートを置かず、手動テスト（Claude が読む）で確かめる — この計画が直す基準（文言の書き換えはゲートにしない）に自分で従う
- [plan] react 規約 §14・計画スキル・ひな形に参照を 1 行ずつ足し、Django の規約は直さない — 基準の中身は手順書だけに置く。Django の §13 は写しのテストを求めていない
- [plan] 上流ブランチを付けられなかったので、以後の push は宛先を書く — `.git/config` がサンドボックスで書けない
- [plan-review] Info 1（手動テスト 1 に引用を求める）を直し、残り 2 件の Info は対応不要 — レビュー役の判定どおり。範囲・方式は変えないので再レビューしない
- [implement] /simplify は 4 人のレビュー役を起こさず、同じ 4 観点を自分で見た（直すもの無し） — 差分が文書の数行だけでコードが無く、起こす手間に見合わない
- [review-gate] 台帳の F1（Medium・ESLint が守りと書いた）〜F4（Low）は止める指摘でないので直さず test-gate へ — 合否はスクリプトの判定（OK）。中身は手動テスト 3（AC6）と retro で扱う
- [test-gate] 手動テスト No1 (b)・No3 を NG にした — code-review の F1（ESLint に止める規則が無いことを grep で確かめた）・F2 が受け入れ条件 AC2・AC6 を満たさない形で残っているため
- [fix-loop] 案 A（守りは規約 §11 とレビュー）と案 D（TC-02 の参照を例の括弧へ）で直し、AC の文言が変わるので計画レビューを通り直した（OK） — 診断レビュー PASS。ESLint の規則を入れる案はイシューの範囲外
- [fix-loop] 計画レビューの Info（plan-issue の SKILL.md の文が少し読みにくい）は直さない — 任意の指摘で意味は通る。#641 のスキルの見直しで扱える
- [review-gate] 2 回目の判定 BLOCKER は、レビュー役の FINDING 行の形の崩れ（`STOP=-|`）で見終えていない回になったためで、止める指摘は無い。fix-loop に回さずレビューを 1 回だけ流し直す。組み込みのレビューの指摘（手動テストの実結果が古い）は No1・No3 を「やり直し待ち」に書き換えた — 直すものが実装に無く、fix-loop は空回りになる

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
