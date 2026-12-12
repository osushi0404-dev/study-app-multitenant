# I748 レビュー: I725 のレビューの残り（止めた理由の確かめ・マージ後の実測・計画レビュー役の項目）

## 変更概要
- I725 のテストの「止まる」「確認」の確かめを、止めた理由の文まで見る形にした（ほかの層で止まって合格する穴を塞いだ）。承認を外す判定の計画の決まりとレビュー役の項目を足した。手順書・一覧を今の方式に合わせた

## 変更点
- `scripts/claude/tests/i725_cases.py`: `stops()`・`asks()` に理由の文（`why`）を必須にした。危ない語は `risky()` で並びを読む。TC-FG13・FG14 を足した
- `docs/runbooks/plan-writing-rules.md`・`.claude/agents/plan-reviewer.md`: 承認を外す判定の 4 つの確かめ
- `docs/runbooks/danger-ops.md`: ストレージの `.delete()` の扱い（I725 の R6）
- 一覧: `I725.md` に F35・F36、`I597.md` の F2 を消した

## 影響範囲
- Backend/Frontend/DB/Config: ハーネスのテスト・計画の決まり・計画レビュー役・危険操作の手順書・軽い指摘の一覧。見張りと設定は変えない

## テスト結果
- 自動: `test_i725_dev_db_ops.sh` 37/37 PASS・FG の自己確認 OK・関係する文書のテスト 6 本が合格（2026-12-12 implement）
- 手動: No.1・No.2・No.4 の前半は Claude が実測して OK（2026-12-12 test-gate）。No.3（承認の後に外で動くか）もユーザーの承認で OK（`no such volume` が返った）

## 計画との差分
- なし

## ロールバック
- このブランチのコミットを revert する（見張り・設定は変えない）

## 自律判断の記録
- [plan-issue] 範囲を「止めた理由の確かめ・今の方式でのマージ後の実測・計画レビュー役の項目」に絞った（F3・F5・F7・観点 2 の (1)(2) は扱わない） — イシューは I725 の方式の変更の前の指摘から作られていて、どれも I725 のユーザーの判断（全部承認なし・R6・R7）で受け入れ済みか対象の条件が消えている。ユーザーに範囲を聞き「BPの観点でベストなやり方で進めて。」の委任で (a) を選んだ
- [plan-issue] F35・F36 は軽い指摘の一覧に Low で回す — `danger-ops.md`「見張りに判定を足すときの決まり」の 3（事故では書かない形）
- [plan-issue] DB のコンテナが止まっていたので `docker compose up -d --wait db` で起こしてから控えを取った — 実測 (3)（控えが取られること）をこのイシューで観測するため
- [plan-issue] ブランチの上流の設定（`git branch --set-upstream-to`）は見張りの許す形の一覧に無く止まったので、設定しない — push は `git push origin feature/I748-dev-db-guard-allowlist` と宛先を書いて流す

- [plan-review] 計画レビュー 1431 は OK。Warning 5 件（FG13 の対象・理由の文の未確定・No.1 の見分け方）は観測した文で直した — 方式・範囲・受け入れ条件は変えないので再レビューしない- [implement] /simplify の指摘のうち、理由の確かめの共通化（`asked`）・使わない辞書の削除・ボリュームの理由の文の組み立ての統一・危ない語の並びの読み取り（`risky`）を入れた。効率の 2 件（組み直し・`all([...])` の起動）と使い回しの 1 件（偽の見張りの置き場所の組み立て）は直さない — どれも重なりが小さく、前からある書き方に合わせた
- [implement] FG13・FG14 の対象は止める側・確認の側だけで決まる TC にした（TC-18・TC-20 は通る側を含むので入れない） — 別の理由で全部止める・確認にする見張りでは、理由の確かめによらず不合格になり見分けられない
- [fix-loop] F1 は案 A（`tc27` を `asked()` に替える）で直し、TC-FG14 の対象に TC-27 を足した — 診断レビュー 1450 は OK。診断メモの「FG を足さない」の理由づけは誤りで（別の理由で確認にする見張りでも TC-27 の (a) は見分けられる）、失敗の注入を付けるほうを採った
- [fix-loop] omission-lint の HIGH は、私が前の fix-loop で自動テスト文書の見出しを消したことが原因。案 A（見出しを書き戻す）で直した — 診断レビュー 1459 は OK

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: human-test
STAGE_DONE: human-test NEXT: retro
