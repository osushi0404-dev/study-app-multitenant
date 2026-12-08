# I710 レビュー: 外で動く git・docker の見張りを許す形の一覧に切り替える

## 変更概要
- 見張りの I600 の節を、git・docker のコマンドをすべて「許す形の一覧」（サブコマンドごとのオプションと位置引数の形）に照らす判定に置き換える
- 起動役の置き換え・grafts（F6）・ESLint のフックの compose（V1/V9）・設定のテスト（V7）・corpus のキャッシュを直す
- 方式の選び方の決まりを plan-writing-rules と plan-reviewer に足す。I600 のマージの後の実測を行う

## 変更点
- （実装の後に書く）

## 影響範囲
- Backend/Frontend/DB: なし
- Config: 見張り・起動役・pre-commit の入口・テスト・手順書・レビュー役・close スキル

## テスト結果
- 自動: CI の Harness Tests 合格（REVIEWED_COMMIT 7d3a043c）。手元で見張りに関係するテスト 19 本（`test_i710_guard_allowlist.sh` 96/0 ほか）と corpus（新しく止まるのは攻撃の試しの 2 件・上限 238 件）が合格。gate-check OK（2026-12-08）
- 手動: No.1〜3（実施者 Claude）すべて OK（2026-12-08）。Human の項目は無い

## 計画との差分
- なし

## ロールバック
- PR を revert する（写しで動くので、revert のマージの後の BASE から元に戻る）

## 自律判断の記録
- [plan] 外で動くかの読み分けをやめ、git・docker のコマンドはすべて一覧に照らす — 読み分けの読み違いが I600 の残りの指摘の半分の原因で、道ごと消せる。corpus の試作で新しく止まるのは 0.86%（上限 1% の内側）
- [plan] `--` より前の変数（`$`・バッククォート）は止め、値を取るオプションの値は通す — 変数の中身がオプションになる道を断ち、`git commit -m "$(…)"` は通すため
- [plan] F6 は `--no-replace-objects` と `GIT_GRAFT_FILE=/dev/null` の両方 — スパイクで `--no-replace-objects` が grafts を無効にしないと分かった
- [plan] close スキルの `git mv "$f"` を `git mv -- "$f"` に直す — 新しい判定で止まるため。`git mv --` が使えることは TC-W3 で確かめた
- [plan] I710 自身のマージの後の実測は #712 の着手のときに行う（後に回す項目）— 写しで動くのでマージの後でないと効かない
- [plan-review] 計画レビューの Warning 4 件・Info 2 件はすべて直し、再レビューはしない — 守る対象の明記・AC4 の数え方・TC-R1 の呼び方・「通る」の定義を締めただけで、方式・範囲・受け入れ条件は変えていない（計画変更記録）
- [design-security-review] 外で動く git・docker が読み取り禁止・書き込み禁止・ほかのワークツリーの守りを越える 4 つの道（High 2・Medium 2）を必須防御条件 D1〜D4 として計画に入れ、計画レビューはやり直さない — 一覧の規則の中の追加で、方式・範囲・受け入れ条件は変えないため。Blocker は 0 件
- [implement] close スキルの記録の移し方をスクリプト（中で動く）に移す計画に直し、計画レビューを通し直す — `--` を足すだけでは守っているパスの確かめで止まるため（計画変更記録）
- [implement] 計画レビュー 2 回目の Blocker（`--` の後ろの変数のパスの扱いが TC と食い違う）は D2 のとおり止める側に TC を直し、Warning 3 件（表の確定の記録・FG の不足・gh の行き先）も直して計画レビューをやり直す — 守りを弱めない側に合わせるため
- [implement] 計画レビュー 3 回目（Blocker なし・高リスク Yes）の Warning を直し、セキュリティ設計レビューはやり直さず結果の表に 1 行足す — 2 回目以降の変更は close のスクリプト（中で動く）・TC の直し・振り向けの確かめの追加で、守りを広げる側だけのため
- [implement] I710 のマージの後の実測は #712 のままにし、close で #712 に手順をコメントする — 実測だけの別イシューは、見張りの写しが #712 の着手のときに必ず I710 の版になるので要らない
- [implement] corpus で新しい停止が 2.40%（上限 1%）だったので、`add`・`reset` は守っているパスでなく秘密のパスだけを止め、区切りの印は引用符の外の `\;` と引用符で囲んだ区切りの語だけに絞った（0.64% に下がった） — どちらもインデックスだけを書く・区間を分けない形の止めすぎで、守りは弱めないため（計画変更記録）
- [implement] I710 の停止で後ろの判定のテスト（matrix・oracle・i599 の I615）が隠れないよう、それらは I710 を外した写しで今までどおりの期待を確かめる形にした — /simplify の直す深さの指摘。テストの期待を緩めるだけの直しより、退行を見つけられる網を保てるため
- [implement] /simplify の指摘のうち、共通の字句読み（`_segments_ops` が引用符を返す・`&>` を区切らない）・包みの語のはがし方・振り向けの読み方の 1 つ化・テストの共有の部品化・`_i600_outside` の置き換えは見送り、retro で後続に回すか決める — I174 の判定まで変わり、この計画の範囲（I600 の節の置き換え）を外れるため

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
- [review-gate] 1 回目は CI の Harness Tests が失敗（CI_WAIT: FAIL）。fix-loop で原因を直す
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] CI の Harness Tests の不合格（既存のテスト 8 本）は案 A で直した: 見張りの既存のテスト 6 本は I710 を外した写し（`guard_no_i710.sh`）で後ろの判定を確かめ、I600 の時代に止めると決めた形だけ本物の見張りで確かめる。close の 2 本は見る先を `close-move-records.sh` にした。手元で全部流して見つけた corpus のキャッシュの SKIP 漏れも直した。診断レビューは claude -p が設定を読めず未実施（FIX_GATE: SKIP）— 見張りの止める側を変えず、テストの網を保てる案のため
STAGE_DONE: fix-loop NEXT: review-gate
- [fix-loop] コードレビューの止める指摘 F1〜F6 は、元の字を読む部品（`_i710_raw_marks`）・`--` の後ろの確かめ・最上位のパスの全部の書き込みへの適用・前の区間の環境変数の確かめで直した。診断レビューは 1 回差し戻され（(a)/(b) の分類・同型の調べ・残りの穴を覆う裏付けが無い）、引用符の外の字ごとに扱いを決める表で閉じる形に選び直し、台帳の止めない指摘 F7〜F9 と同型の調べで見つけた行き先のワイルドカードも直した（診断メモ docs/reviews/I710_fix_diagnosis_20261208_1555.md・FIX_GATE: PASS）— F7〜F9 も同じ系統で同じ被害（`.git/hooks` の上書き）に至りうるため。止める側を足すだけで守りを緩めない
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 2 回目の差分のレビューは止める指摘 0 件（F1〜F9 は resolved・新しい F12〜F18 は止めない Medium・Low で台帳に残る）。BLOCKER はテスト文書のゲートの行 `python3 -c "import ast…"` がゲートの許す形に無く実走されなかったため（fail-closed）。fix-loop で行を直す
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] ゲートの行 `python3 -c …` を消し、`unreviewed.py` の構文は i599 のテストが確かめると書いた（診断メモ 20261208_1645・FIX_GATE: PASS）— ゲートの許す形を緩めないため
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 敵対的レビュー 1 周目は新しい指摘 0 件・未検証 5（実験が承認なしで拒否・差分が 100KB で切れて見張りの表を読めない）。各項目を覆う決定論の TC・FG・読む表の場所を計画書の項目に書き足し、基本レビューを通して 2 周目へ進む — 3-3 の未検証の項目の扱いのとおり
- [review-gate] 敵対的レビュー 2 周目は OK（未検証 0・新しい Critical/High 0）。最終判定 OK で test-gate へ
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 手動テスト No.1 は、test-session.sh がサンドボックスの中で通信を拒否されたので、通信先（api.anthropic.com）を指定して流し直した — 確かめる中身（auto モードでの承認の要否）は変わらないため
STAGE_DONE: test-gate NEXT: retro
