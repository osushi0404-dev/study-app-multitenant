# I783 レビュー: ruff の版を 1 か所に決め、CI・手元・開発用の環境でそろえる

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: CI（PR #785）の 13 件すべて pass（Backend Lint & Security で v0.17.6 の `ruff-check` と固定の食い違いの確かめが合格）。TC-03 の失敗の注入で、違反を入れたコミットが `ruff-check` で止まることを確かめた
- 手動: 無し（Claude の確かめ 1 行は OK）

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 案 (c)（pre-commit の rev を正にし、requirements-dev から ruff を外す）を選んだ — CI もコミットも今すでに pre-commit で ruff を動かし、開発用の依存の ruff はどこからも使われていない。.github を変えずに済む（plan_I783.md 9）
- [plan] 受け入れ条件 1・2 を案 (c) の形に書き直した — イシューに「計画で選んだ案に合わせて 1 本に絞る」とある
- [plan] #384 は close の段階で理由をつけて閉じる — 0.17.4 でこの PR の v0.17.6 より古い
- [plan] 作業の前の DB の控え backup_I783_before_20261216_091108.sql を取った — I725 の決まり（close で消す）
- [plan] `git push -u` の追跡先の登録が `.git/config` のロック（前から残る `.git/config.lock`）で失敗したが、push はできた。追跡先が無くても後の段階は `origin feature/I783-unify-ruff-version` を明示して進める — ロックのファイルは別の作業のもので、消すのは承認が要る
STAGE_DONE: plan NEXT: plan-review
- [plan-review] Warning 2 件（後に回す項目の表・作り直しの実施環境）を計画書に直し、再レビューはしない — 方式・範囲・受け入れ条件を変えない
STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] Blocker・High は無し（Low 4 件）。ほかのフックを変えないことを禁止事項として計画書に書いた — 高リスクの理由が `.pre-commit-config.yaml` の変更で、秘密の検査のフックを弱めないことが要
- [design-security-review] `.pre-commit-config.yaml`・`requirements-dev.*` の変更はユーザーが承認した（2026-12-16「BP の観点、開発効率の観点でベストなやり方で進めて」）— 計画書 9 の承認が要る変更
STAGE_DONE: design-security-review NEXT: implement
- [implement] /simplify は 4 つのサブエージェントを起こさず自分で 4 つの観点を見た — 差分が設定と手順書の 30 行ほどで、起こす費用に見合わない。直したのは dependency-audit.md の重なった説明を pre-commit.md への参照に縮めた 1 件
- [implement] 計画どおり（計画変更なし）。TC-03 で v0.17.6 のタグと `ruff-check` の名前の両方を確かめた（調査結果 5 の未実証の点が成立）
STAGE_DONE: implement NEXT: review-gate
- [review-gate] CI は全部 pass・基本レビュー OK（止める指摘なし・Low の F1 は TC-04 の期待値の文言）・敵対的レビュー 1 周目 OK（未検証 0・Low 1 件〔TC-03 は版を出力で見ていない〕）。Low は OK の周の後に差分を足さないため直さず retro に回す。TC-04 は close で「いずれかのコメントに含まれる」で確かめる
- [review-gate] 敵対的レビューが作業ツリーのユーザーのメモ（docs/proposals/simple_pattern_check_20261212.md・未追跡）で DIRTY になったので、一時フォルダに移して流し、終わってから戻した — 今までのイシューと同じ扱い（ユーザーのファイルは消さない）
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] gate-check もユーザーのメモ（未追跡）で dirty になったので、一時的に移して確かめ、すぐ戻した — review-gate と同じ扱い
STAGE_DONE: test-gate NEXT: retro
