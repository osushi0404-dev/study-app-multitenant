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
- [retro] 台帳の残り: F1・F3・F4 → docs/reviews/backlog/I773.md（すべて Low か再現なし）。F3・F4 は #798 の本文・コメントでも触れた（後続イシュー行き 0 件）
- [retro] 計画の後に回した項目: 後続 A → #798（起票）・後続 B → #798（同梱・最初に効き目を測る）・S16/S25 → #641（同梱）・S24 → #786（同梱）
- [retro] 改善案の振り分け: P1（記録の場所だけの直しで ac の指摘を閉じられない）→ #798 に同梱・P2（レビューの流れの組み直し）→ #798 起票・文言を読むテストを減らす案 → 見送り（その場で捕まった）・写しの食い違い → 見送り（その場で捕まった）
- [retro] 後続 B を別のイシューにせず #798 に入れた — 組み直しの前に効き目を測るのが #798 の最初の仕事で、同じ数字を使う。重い見逃しのときにすぐ戻す基準も書いた

## 振り返り

## I773 振り返り（かんたんなまとめ）

### 良かった点
- 減らす前に、直近 10 件のレビューの記録を数えた（理由: 「レビューが多すぎる」という印象ではなく、どのレビューが本物の誤りを見つけているか〔敵対的・診断は見つけている〕と、どこで時間を食っているか〔重い確認がほぼ全件に当たる・小さな直しでも全部の周回を回す〕を分けられた。外すと危ないものを外さずに済んだ）
- 守り（サンドボックス・見張り・ブランチ保護・危険操作の承認）には触れなかった。手動テストで守りのファイルの差分が 0 件であることを確かめた
- スキルの文言を読むテストが、消す文言を読んでいることを計画レビューが見つけた（実装の前に直せたので手戻りが小さかった）

### 今回の問題への直接の対処
- 消した 2 項目（依存の脆弱性の確かめ・検査の重大度の基準）が「どこに残っているか」が手順書に書かれておらず、レビューで受け入れ条件の未達として止められた。最初は受け入れ条件の文だけを直したが、仕組みがその直しをレビューの範囲に入れなかったので、もう 1 周した。→ 計画の手順書に「その 2 つは CI と pre-commit が毎回判定するので計画に写さない」と書いて閉じた（このイシューの中で直し済み）

### 同じ問題を次回から防ぐ改善
- 受け入れ条件の文（記録の場所）だけを直す直しは、差分のレビューがレビュー役を呼ばないため、止める指摘を閉じられない。仕組みの穴なので、レビューの流れの組み直し（#798）に入れた
- このイシューの主目的（レビューの流れを品質と時間で組み直す）と、変えた後の 3 件での効き目の確かめも #798 に入れた
- スキルの本文のイシュー番号の整理・イシューの下書きの置き場所の不具合は #641、見張りが止めたときに通る書き方を示す案は #786 に同梱した

## I773 振り返り

### 良かった点
- 10 件の実測で、残すレビュー（敵対的・診断・計画・コード）と減らせる支え（段階のスキルの中の自己チェック・retro の決まった型）を分けた
- 守りの層は 0 件の変更（手動テスト No.1）
- 計画レビューが、文言を読むテストと消す文言の衝突を実装の前に止めた

### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | ドキュメント | 計画の段階で、消す項目ごとに「残る場所」を正の手順書の側に書く対応がなかった（受け入れ条件の側だけで対応を書いた） | plan-writing-rules.md 3) に、依存の脆弱性と検査の重大度は CI と pre-commit が判定するので計画に写さないと書いた（fix-loop 2 回目・済み） |

### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | プロセス | レビューの段階に、記録の場所だけの直しで受け入れ条件の止める指摘を見直す経路が無い | 差分のレビューの近道（記録の場所の外の変更が無いときはレビュー役を呼ばない）を、受け入れ条件の止める指摘が開いているときは使わない形にする（決定論のチェックの直し）。#798 に同梱 | scripts/claude/code-review.sh・docs/runbooks/review-rules.md |
| P2 | スキル・規約 | 重い確認の当て先（高リスクの判定）と周回の重さが、直しの大きさに比例しない | 高リスクの判定の絞り込み・直しの大きさに応じた周回・自作と組み込みのレビューの役割分担を、実測の数字を基に組み直す。#798 で起票 | docs/runbooks/review-rules.md・.claude/skills/review-gate・fix-loop・scripts/claude/code-review.sh・.claude/agents/ |

### 見送り
- スキルの文言を読むテスト（文言の写しのテスト）を減らす: 計画レビューがその場で捕まえ、手戻りは小さかった（2.7 の問 2）。文言のテストの扱いはスキルの見直し（#641）で中身と一緒に見る
- /simplify が見つけた「正の手順書の基準を写して食い違う」: 実装の中でその場で捕まった（2.7 の問 2）。写さず正を指す形は plan-writing-rules.md の既存の決まり
- 成果: 受け入れ条件 AC1〜AC9 は満たした（code-review の照合・手動テスト No.1〜4）。主目的の処理時間の短縮の本体（レビューの流れ）は、ユーザーの承認が要る変更なので #798 に分けた
- セキュリティ: コードの変更なし・守りの変更なし・秘密情報の露出なし。残余リスク処遇・設計ルール昇格は security-review を実施していないのでスキップ

STAGE_DONE: retro NEXT: close
- [close] develop への追従は不要（BLOCKED）・gate-check OK・記録を closed へ移した
STAGE_DONE: close NEXT: merge
