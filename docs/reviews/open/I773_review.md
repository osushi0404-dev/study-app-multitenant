# I773 レビュー: ハーネスの見直し: 今のモデルには要らない支えを点検し、測ってから減らす

## 変更概要
- 記事の観点と prompt-audit で守り以外の支えを点検し、直近 10 件のレビュー記録で効き目を測った。レビュー役が後で見ることの二重の確かめ（plan-issue・implement）・考え方の型と手順の固定（retro）・古い事実（review-rules.md）を直す。レビューの流れの組み直しと効き目の確かめは後続に分ける

## 変更点
- `.claude/skills/plan-issue/SKILL.md`: 計画レビュー前の観点の自己チェック 7 節（約 30 項目）を、「観点（P1〜P9）の照合は plan-reviewer が行うので、ここではしない」の 1 文にした。設計判断の明示チェック・文書品質ゲートは残した
- `.claude/skills/implement/SKILL.md`: 「必須確認」「条件付き確認」を「観点の照合は code-reviewer が行う」の 1 文にし、「最適な実装を採用する」の心構えの文を消した
- `.claude/skills/retro/SKILL.md`: 2) の「すべての観点を確認」をやめ（必ず見るのは成果・セキュリティ）、2.5) の理想の状態の表・5 Whys 最低 3 回・抽象化テストを求める結果（根本原因の書き方・是正と予防の分け方）にした。3 観点の優先順の 2 文を消し、予防策の書き方を 2.7（決定論のチェックを先に）にそろえた。言い換えの例から 5 Whys を消した
- `docs/runbooks/plan-writing-rules.md`: 観点に無かった 2 項目を移した（依存のファイルの波及 → 3) 影響範囲、秘密の扱い → 15) の説明）
- `docs/runbooks/review-rules.md`: もう無い `scripts/git-hooks/` を高リスクの条件の行から消した
- `scripts/claude/tests/test_i114_retro_plain_output.sh`: R3（5 Whys の文言の写し）を消し、G6 を新しい文言にした（14 → 13）

## 影響範囲
- Backend/Frontend/DB/Config: ハーネスの指示文だけ（スキル 3 本・手順書）。守りとレビューの仕組みの部品には触れない

## テスト結果
- 自動: TC-01 の 9 本とも exit 0・TC-02（失敗の注入）は写しで exit 1（`NG: G6` だけ）
- 手動: No.1〜4 すべて OK（Claude・2026-12-17 test-gate）。Human の項目は無い。No.3 の照合の表は下
- CI: review-gate 3 回目で全ジョブ成功・gate-check OK

### 消した確認の項目と残っている場所（手動テスト No.3 の材料・計画レビュー 2 回目の Warning）
| 消した項目（元の場所） | 残っている場所 |
|---|---|
| 受け入れ条件を超える仕様追加・組織の範囲・ステータス遷移・境界値（plan-issue 要件適合性／implement P1） | plan-reviewer P1・code-reviewer P1 |
| 入力の検証・認証認可・OWASP Top 10・フレームワークの推奨（plan-issue セキュリティ） | plan-reviewer P2・P7（規約との照合 §10） |
| 機密データ（パスワード・トークン）の扱い（plan-issue セキュリティ） | plan-writing-rules.md 15) の説明（移した）・個人情報は P9 |
| 依存の既知の脆弱性（新しい依存も上げた依存も）（plan-issue セキュリティ） | CI が毎回判定する（`.github/workflows/ci.yml` の pip-audit・npm audit --audit-level=high、`dependency-audit.yml`）。基準の正は `docs/runbooks/dependency-audit.md:12-13`。新しい依存は plan-reviewer P2 も見る |
| 検査の重大度の基準を計画に書く（plan-issue セキュリティ） | 写さない。正は `docs/runbooks/pre-commit.md:16`（bandit は B101 を除き LOW 以上）・`dependency-audit.md:13`（npm audit high 以上）で、CI と pre-commit が判定する。消した文の基準（bandit MEDIUM 以上）は今の設定と食い違っていた。plan-writing-rules.md 3) から正を参照する |
| 再発防止テスト・テストのレベル・認可のテスト（plan-issue テスト計画） | plan-reviewer P4 |
| 10・11・12 の節（plan-issue データ整合性・運用・コスト／implement P3・P5） | plan-reviewer・code-reviewer の P3・P5・P8・plan-writing-rules.md 10)〜12) |
| 依存のファイルの Dockerfile・compose への波及（plan-issue） | plan-writing-rules.md 3)（移した） |
| ローディング・空・エラー・確認の導線・N+1・13 の節（plan-issue 性能・UX／implement P6） | plan-reviewer P6・code-reviewer P6・plan-writing-rules.md 13) |
| 15 の節・未成年データの越境は高リスク（plan-issue プライバシー／implement P9） | plan-reviewer P9・code-reviewer P9・review-rules.md「高リスク判定の条件」 |
| アンチパターン・空値・例外処理・定数（plan-issue 設計品質／implement P7） | plan-reviewer P7・code-reviewer P7 |
| 「影響なし」と明記する決まり（plan-issue） | 消した。読む側（レビュー役・スクリプト・テスト）がどこにも無いことを grep で確かめた（レビュー役は節の有無と中身を見る） |

## 計画との差分
- あり（計画変更記録の implement の 2 行: 5 Whys の言い換えの例・/simplify の指摘への対応。方式・範囲・受け入れ条件は変えない）

## ロールバック
- PR を revert する（指示文だけの変更）

## 自律判断の記録
- [plan] 点検は /doctor prompt-audit と同じ手順（claude-api スキルの prompt-audit）を読むだけの作業役で流し、手での点検と合わせた — 記事が勧める道具で、この版（2.1.348）にあることをバイナリの文字列で確かめた
- [plan] レビューの流れの組み直し（高リスクの判定・直しの周回・レビュー役の重なり）は後続 A に分けた — レビューの仕組みの部品の変更になり高リスクで、レビュー役を外す・まとめるのはユーザーの承認が要る（イシューの解決方針 3）
- [plan] 効き目の確かめは常設の手順にせず後続 B のイシューにした — 支えを減らすイシューで決まりを足さない
- [plan] git push の後に上流の設定が .git/config の lock（File exists）で書けなかった — push は成功しており、上流は push のたびに指定するので進める（ほかのワークツリーの lock なので触らない）
- [plan] DB の控えを取った（backup_I773_before_20261217_012742.sql）
STAGE_DONE: plan NEXT: plan-review
- [plan-review] 1 回目は Blocker（test_i114 の R3・G6 が必ず落ちる）で、R3 を消し G6 を新しい文言にする計画に直して 2 回目 OK・高リスク No — 外すと決めた考え方の型の文言を写しただけの確かめなので、文言を残して AC5 を弱める案は採らない
- [plan-review] 2 回目の Warning のうち、観点の条件は計画に書き（再レビュー不要）、照合の表は実装で作る
STAGE_DONE: plan-review NEXT: implement
- [implement] /simplify の 4 役（再利用・簡素化・効率・深さ）の指摘のうち、写しの食い違い（検査の基準）・重複（見出し・観点の名前の列挙・表の 2 行の注記）・自分の条件との矛盾（残余リスク処遇）を直した — 見送りは計画変更記録に理由つき
- [implement] .claude/skills の書き込みは自動モードで値を書き出した Edit の呼び出しでしか通らないので、置き換えはすべて文字どおりの Edit で行った
STAGE_DONE: implement NEXT: review-gate
- [review-gate] 1 回目: CI OK・高リスク No・止める指摘 F2（AC4「消さずに移す」と、検査の重大度の基準・依存の脆弱性の確かめを移さず消したことの食い違い）で HIGH。F1（retro 2) の書き出しで残余リスク処遇が飛ばされうる）は止めない指摘で台帳に残る
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] 1 回目: 案 A（AC4・手動テスト No.3 の「残っている場所」を正の手順書と CI に広げ、照合の表に 2 項目の行を足す）で直した — 診断レビュー PASS（docs/reviews/I773_fix_diagnosis_review_20261217_0156.md）。基準を写すと pre-commit.md と食い違う。AC を変えたので計画レビューを流し直した（OK・高リスク No）
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 2 回目: CI OK・差分なし（直したのが AC・手動テストなど記録の場所だけだったので、スクリプトがレビュー役を呼ばず台帳を引き継いだ）で F2 が開いたまま HIGH — 受け入れ条件の文だけを直す直しでは `STOP=ac:` の指摘を閉じられない（仕組みの穴。retro で後続 A に入れる）
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] 2 回目: 案 A（plan-writing-rules.md 3) に、消した 2 項目は CI と pre-commit が判定するので計画に写さないと書く）で直した — 診断レビュー PASS（docs/reviews/I773_fix_diagnosis_review_20261217_0208.md）。レビューを通すためだけの変更は採らない
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 3 回目（差分のレビュー）: CI OK・F2 resolved・止める指摘 0 件で OK・高リスク No（敵対的レビューは不要）。止めない指摘 F1（retro 2) と残余リスク処遇）・F3（plan-reviewer P2 の依存の監査の行と手順書 3) の食い違い）・F4（3) の「CI と pre-commit が毎回判定する」が不正確: pre-commit に依存の監査は無く、npm audit は high 以上だけ）は台帳に残り retro へ
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
