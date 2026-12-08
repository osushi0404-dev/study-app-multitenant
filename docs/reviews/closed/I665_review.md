# I665 レビュー: 「公式」の組織と、ひとりの利用者に公式の科目・問題を見せる仕組み

## 変更概要
- （実装後に書く）

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: 計画書 3 のとおり（実装後に差分を書く）

## テスト結果
- CI: 全ジョブ合格（review-gate 3 回目・CI_WAIT: OK）。1 回目は E2E の auth.spec.ts（I539 の流れ）が落ち、fix-loop で書き換えた
- 手元: backend 全体 1049 passed・Vitest 70 passed・`npm run build` 成功・TC-16c の失敗注入を確かめた
- 手動テスト（すべて Claude・Playwright MCP）: No 1〜6 と 1b すべて OK（`docs/tests/open/I665_manual_test.md`）
- F1 の直しの後（2026-12-09）: CI 全ジョブ合格（CI_WAIT: OK）・手元で `pytest problems studylogs` 325 passed・TC-24 は直す前に失敗することを確かめた。手動テストはやり直さない（下の自律判断の記録）

## 計画との差分
- なし（実装後に更新）

## ロールバック
- 計画書 7 のとおり（PR の revert・`migrate accounts 0027`）

## 振り返り

### かんたんなまとめ

#### 良かった点
- 「どの組織の科目を読むか」を決める処理を 1 か所にまとめ、読み取りの入口すべてをそこに通しました（理由: 例外の書き場所が 1 つだけなので、穴を探しやすく、敵対的レビューも 1 周で合格しました）
- 手動テストを全部 Claude が画面で確かめ、公式の組織の管理者・ひとりの利用者・ふつうの組織の利用者の 3 人の見え方をそろえて確かめました（理由: 人に頼まずに済み、組織の分離が画面でも守られていることを見られた）

#### 今回の問題への直接の対処
- 以前の登録画面（/register）の E2E テストが CI で落ちました。今回わざと止めた「ひとりの利用者が自分で科目を作る」流れを確かめていたためです。→ テストを「公式の科目を選んで学ぶ」流れに書き換えました（アプリは決めたとおりに動いていたので、テストを合わせるのが正しい）
- E2E の種データと、本物の「公式」の組織が開発の DB の中でぶつかる点をレビューが見つけました。公式の組織は 1 つだけなのに、管理者がいない場合や、開発で入る手順を考えていなかったためです。→ 管理者がいなければ足すようにし、開発で入る手順を手順書に書きました
- 組織をまたいで問題を読むようになり、問題の「作った人」の情報が、ひとりの利用者にも見える点が残りました（レビューで止めない重さ）。→ 次の #721 で最優先に直します

#### 同じ問題を次回から防ぐ改善
- テストが開発と同じキャッシュの置き場所を使っていて、前の実行の値に当たることがありました。ほかのテストでも起きうるので、#721 でテストのキャッシュを分けるかを決めます
- 新しい仕組みの追加は見送りました。今回の手戻りは、どれも CI・手元のテスト・レビューがその場で捕まえ、1 回の直しで済んだためです（同じ穴を手順でもう一度塞ぐと、毎回の作業が重くなるだけ）

### 詳細版

#### 良かった点
- `learning_org_id` に読む組織の決定を集約し、tenant_scope・querysets・selectors・subject_service の読み取りをすべて通した。書き込みは `user.organization_id` と `IsOrgAdmin` の二重で止めた
- 手動テスト No 1〜6 を Playwright MCP で Claude が実施（Human 0 件）
- 失敗注入（TC-02-FG・TC-05-FG・TC-16c）で、テストが仕様を確かめていることを確かめた

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | セキュリティ | 応答の項目（作った人の ID・名前）は同じ組織の中で読む前提で決まっていて、読む組織が組織をまたぐ変更で見直す範囲に入っていなかった | #721（F1 を最優先） |
| C2 | 技術選択 | 全体で 1 つだけのもの（公式の組織）を作る処理の入力確認・既存の場合の扱いが一部だけ | #721（F5〜F7） |
| C3 | 予期しない問題 | クイズの画面のアイコンの読み込みの警告（I665 外） | #700 に同梱 |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | 予期しない問題 | テストのキャッシュの設定が開発と分かれておらず、キーが DB の番号だけのキャッシュは、テストの DB を作り直すと前の実行の値に当たる | テストの設定でキャッシュを開発と分ける（案は #721 の grill-me で決める） | テストの設定（未特定・#721） |

#### なぜを繰り返す原因分析（5 Whys）: E2E の書き換え漏れ（見送りの判断の根拠）
- Why 1: CI の E2E が落ちたのは、テストが I665 で止めた流れを確かめていたから
- Why 2: 計画の「書き換える既存のテスト」が backend のテストだけを挙げ、E2E を探していなかったから
- Why 3: 振る舞いを止める変更の消費箇所を、API の呼び出し元（backend のテスト）で探し、画面の流れの文言（E2E）で探す手順が計画の段階に無いから
- 判定: 予防の候補だが、CI の E2E が毎回その場で捕まえ、直しも 1 回で済む。手順を足すと同じ穴を二重に塞ぐだけなので見送り（retro 2.7 の 2・3）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 例外の条件を `learning_org_id` の 1 か所にし、読み取りの 6 か所を置き換える — 条件を散らすと境界が食い違う（規約 §5）
- [plan] ひとりの利用者は `role='user'`・書き込みは `IsOrgAdmin` で本人だけの組織を断る — 設計書 2・9.1、画面を変えずに管理の入口が出ない
- [plan] 公式の組織のカテゴリーは無効の `official`・種類は `corporate` — `category` は必須で、「個人利用」と呼ばない（#665 のコメントの訂正）・`/signup` の選択肢に出さない
- [plan] 操作の記録・自動削除などからの除外・以前の形の利用者のメニュー・2 人目の管理者は後に回す — 幹を先に（I708）
- [plan-review] 2 回目の計画レビュー（HIGHRISK）の Warning はテストの書き方だけを直し、再レビューしない — 方式・範囲・受け入れ条件を変えない（plan-review の決まり）
- [design-security-review] Blocker 0 件。科目の一覧のキャッシュのキーと絞り込みに同じ読む組織を使うことを必須の防御条件に加えた — キャッシュが当たったときは組織で絞り直さないため

- [implement] `IsOrgAdmin` は本人だけの組織の利用者だけを断り、組織の無い管理者は今までどおり通す（絞り込みで何も当たらない） — 計画 4-4 の範囲。最初の形は組織の無い管理者も 403 にして既存の I446 のテスト（200・[]）を落とした
- [implement] /simplify の指摘のうち、tenant_scope の使われない再エクスポート・公式のカテゴリーの定数の分け方・組織名の長さをモデルから読む、の 3 つを直した — 振る舞いを変えない整理
- [implement] /simplify の指摘のうち見送ったもの: 共有の「個人用」組織の管理コマンドの削除（片付けは #668 の範囲）／learning_org_id の結果を覚えておく（tenant_scope の「境界の判定にキャッシュを使わない」方針。増えるのはひとりの利用者だけの小さな 1 クエリ）／画面の印を「頼める管理者がいるか」に替える・IsOrgAdmin を User のプロパティにする（計画 4-4・4-6 の方式を変える）／公式の組織を探す処理の共通化（is_active を見るかどうかが用途で違う）／登録用リンクの出力の共通化（既存の 2 コマンドにまたがる）／subject_service の二重の確認（警告のログの出し方が変わる） — 計画の範囲・方式を保つ
- [review-gate] CI の E2E Tests (Playwright) が失敗（run 47997766839）。fix-loop に回す — review-gate の決まり（CI_WAIT: FAIL）
- [fix-loop] CI の E2E の失敗（auth.spec.ts の I539 の流れ）は、テストを I665 の決めごとに合わせて書き換える案 A で直した（診断レビュー PASS）。TC-30 の flaky は既知の不安定さで I665 と関係しないので直さない — アプリは決めたとおりに動いていて、テストが古い前提を確かめていた
- [fix-loop] コードレビュー F2 は案 A（`seed_e2e` が管理者のいない公式の組織に E2E の管理者を足す・開発で入る手順を手順書に書く・開発の公式の組織に E2E の科目が足されるのは受け入れ）で直した（診断レビュー PASS）。台帳の F1（問題の作者の ID が組織をまたいで見える・Medium・止めない）は直さず retro に回す — fix-loop が直すのは止める指摘だけ
- [review-gate] 基本レビュー OK（3 回目・止める指摘なし）、敵対的レビュー 1 周目 OK（`docs/reviews/I665_adversarial_review_20261208_1526.md`）。PR コメントの投稿は PR を取れず失敗したが、止めない決まりなので進む — review-gate §3-4
- [test-gate] 手動テスト 1b（公式の科目が 0 件）は、implement の画面確認（公式の組織が無い状態）の結果で OK とし、test-gate では作り直さなかった — 0 件の状態を作るには開発の DB の E2E の科目を消す必要があり（データの削除）、同じ表示は TC-11・TC-19・TC-20 で固定済み
- [retro] 台帳の残り: F1・F3・F4・F5・F6・F7 → #721（I665 のレビューの残り。F1 は SECURITY=yes・再現ありの Medium なので本文で最優先と書いた）。一覧（backlog）に回る行は 0 件
- [retro] 計画の後に回した項目: 操作の記録 → #675／公式の組織を削除・止める・退会の対象から外す → #673（#675 にも同梱）／E2E の種データが公式の組織に科目を足す → #721／以前の /register の利用者のメニュー（R4） → #668／2 人目の管理者 → #669／共有の「個人用」組織の片付け → #668／組織の種類の見直し → #714／ひとりの利用者の退会・問い合わせの権限 → #673
- [retro] テストのキャッシュが開発と同じ Redis を使う食い違い → #721 に同梱（項目 8）。実害: I665 のテストの 2 回目の実行で前の値に当たった。既存の作りで、同じ穴がほかのテストにもありうる
- [retro] クイズの画面のコンソールの警告（ImageModal.tsx:48 のアイコン）→ #700 に同梱（I693 のアイコンの直しと同じ範囲・I665 では変えていない部品）
- [retro] 見送り: 計画の「書き換える既存のテスト」に E2E（auth.spec.ts）が漏れた件 — CI がその場で捕まえ、fix-loop 1 回（テストだけ）で直った。計画の時点で E2E を文言・URL で探す手順を足しても、CI の E2E と同じ穴を二重に塞ぐだけ
- [retro] 見送り: IsOrgAdmin が組織の無い管理者まで断った件 — 実装中に手元の全体のテストが捕まえ、手戻りも小さかった
- [retro] 見送り: E2E の種データと公式の組織のぶつかり（F2）— review-gate が捕まえて fix-loop で直した。全体で 1 つだけのものを種データが作るときの注意は再発防止記録に残した
- [close] develop への追従は不要（mergeStateStatus=BLOCKED・承認待ち）。gate-check OK。記録を closed へ移し、PR #720 の説明を整えた（fix-loop の診断メモ `docs/reviews/I665_fix_diagnosis_*.md` は close の手順の回収の対象の形〔`_review_` を含む名前〕でないので、docs/reviews/ 直下に残る）
- [close] マージ依頼の後、ユーザーが BP・UI/UX の観点の確認を求め、台帳の F1（問題の作者の ID とユーザー名が組織をまたいで見える・SECURITY=yes・Medium）をこの PR で直すと決めた（ユーザーの選択 A・2026-12-09）。記録を open へ戻して fix-loop に回す（時刻つきのレビューの記録は closed に置いたまま。計画書のリンクは closed を指したまま有効）
- [fix-loop] F1 は案 A（`ProblemSerializer` から `created_by`・`created_by_username` を外す・使わない `select_related('created_by')` を外す）で直した（診断レビュー PASS・`docs/reviews/I665_fix_diagnosis_review_20261209_0230.md`）。TC-24 を足し、直す前に落ちることを確かめた。計画の方式・範囲・受け入れ条件は変えない（I665 のテナント分離の例外で生まれた露出を閉じるだけ）ので計画レビューは通り直さない — 画面は作者の欄を使っておらず、1 か所で入れ子のすべての入口を閉じられる
- [fix-loop] レビューの前に develop を取り込んだ（ユーザーの指摘「out-of-date」・衝突なし・入ったのは I710 のハーネスの変更で I665 の変えたファイルと重ならない） — 取り込んだ後の中身を review-gate で通すため、この順にした
- [review-gate] F1 の直しの後: 基本レビュー OK（`docs/reviews/I665_code_review_20261209_0234.md`・F1 は resolved）、敵対的レビュー 2 周目 OK（`docs/reviews/I665_adversarial_review_20261209_0249.md`・通算 2 周を使い切った）。PR コメントは前回と同じく PR を取れず失敗したが、止めない決まりなので進む — review-gate §3-4
- [test-gate] F1 の直しの後、手動テスト（画面）はやり直さなかった — 変えたのは API の応答から画面が使っていない欄を外しただけで、画面の表示・操作は変わらない。クイズ・復習の流れは CI の E2E が新しい HEAD で通っている
- [retro] F1 の直しの後の台帳の残り: F3・F4・F5・F6・F7 → #721（変わらず・F1 は resolved）。一覧（backlog）は 0 件。計画の後に回した項目は check-plan-followups exit 0。#721 に F1 を #720 で直したとコメントした
- [retro] F1 が止まらなかった件（この変更が生んだ SECURITY=yes・Medium・再現ありの露出が、変えた行の外のため SCOPE=outside で止める指摘にならず、マージ依頼の後にユーザーの BP の確認で見つかった）→ #640 に同梱（止める判定に「このブランチの変更が原因」の目印を足す案・対象 code-review.sh・code-reviewer.md・review-rules.md）。実害: マージの手前まで穴が残った（本番は無い）。決定論の判定を直せば足りるので新しい手順は足さない
- [close] F1 の直しの後の 2 回目の close: develop への追従は不要（BLOCKED・承認待ち。直しの前に取り込み済み）。gate-check OK。記録の移動は develop から入った `close-move-records.sh` を使った。PR #720 の説明に F1 の直しを足した

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
STAGE_DONE: close NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
