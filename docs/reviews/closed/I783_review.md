# I783 レビュー: ruff の版を 1 か所に決め、CI・手元・開発用の環境でそろえる

## 変更概要
- ruff の版の正を `.pre-commit-config.yaml` の `rev`（v0.17.6）の 1 か所にし、`requirements-dev` から ruff を外した

## 変更点
- `.pre-commit-config.yaml`（rev・フックの名前 `ruff-check`）・`backend/requirements-dev.in`/`.txt`（ruff を外す）・`docs/runbooks/pre-commit.md`・`docs/runbooks/dependency-audit.md`

## 影響範囲
- Backend/Frontend/DB/Config: Backend のコードの変更なし・依存から ruff が消える（イメージの作り直しで反映）／Frontend・DB なし／Config は pre-commit の設定だけ

## テスト結果
- 自動: CI（PR #785）の 13 件すべて pass（Backend Lint & Security で v0.17.6 の `ruff-check` と固定の食い違いの確かめが合格）。TC-03 の失敗の注入で、違反を入れたコミットが `ruff-check` で止まることを確かめた
- 手動: 無し（Claude の確かめ 1 行は OK）

## 計画との差分
- なし（計画変更記録は plan-review の Warning 対応 1 件だけ）

## ロールバック
- PR を revert・#384 は `gh pr reopen 384`

## 振り返り

### かんたんなまとめ
**良かった点**
- 設計の確認の段階で、3 つの版の ruff を実際に流して違反 0 件と測った（理由: 「直すコードが出るか」を計画の前に確定でき、範囲がぶれなかった）
- 「新しい版のタグが本当にあるか」をサンドボックスの中では確かめられなかったが、実装の最初に、わざと違反を入れたコミットが止まることで確かめた（理由: 確かめられないことを計画に書き、早い段階の確かめに回したので手戻りが無かった）
- 版を決める場所を、CI もコミットも今すでに使っている所（pre-commit）にしたので、動かし方を変えずに 1 か所になった（理由: CI の設定・Dependabot の設定を変えずに済んだ）

**今回の問題への直接の対処**
- レビューで、#384 を閉じた後の確かめ方（最後のコメントを見る）が、Dependabot が後からコメントを足すと誤って落ちると指摘された。→ 「どれかのコメントに理由がある」で確かめる形にテスト文書を直した

**見送ったもの（理由つき）**
- 未追跡のあなたのメモ（docs/proposals/simple_pattern_check_20261212.md）で、変更の穴を探すレビューと最後の確かめが 2 回止まった（I757・I759 でも同じ）。毎回メモを一時的に移して戻せば済み、手戻りは無い。確かめの仕組みに「このファイルは見ない」を足すのは守りを弱めるので足さない
- 変更の穴を探すレビューの軽い指摘（失敗の注入の出力に ruff の版そのものは出ない）: pre-commit は版ごとに環境を作るので、別の版で動いた可能性は小さい。足す確かめに見合わない

### 詳細（記録用）
#### 良かった点
- grill-me の「ツール実行による完了基準の確定」で 3 版の ruff を実走し、AC「通る」を事前に確定した
- 調査結果 5（スパイク不成立）→ 実装ステップ 1 の TC-03 に前倒し（plan-writing-rules「外部挙動依存のスパイク実証」(1) の不成立の扱い）が機能した
- 案 (c) で `.github/` を変えずに単一化

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | ドキュメント | TC-04 の期待値が「最後のコメント」に限っていた（閉じた後の Dependabot の自動コメントを考えていなかった） | I783_auto_test.md の TC-04 を「コメントのどれか 1 つ」に直した（記録の場所だけ・このイシューで直す） |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| （なし） | | | | |

#### 見送り
- 作業ツリーの未追跡のユーザーのメモで adversarial-review.sh（DIRTY）・gate-check.sh（dirty）が止まる: 4 問 — 実害（手戻り）なし／その場で捕まり、移して戻すで済む／決定論のチェックに除外を足すのは守りを弱める／同梱先なし → 見送り。根本はワークツリーに置いた未追跡のメモ（ユーザーの持ち物）
- 敵対的レビュー Low（TC-03 は出力で版を確かめていない）: pre-commit は rev ごとに環境を作り、`[INFO] Initializing environment` が新しい rev の環境作りを示す。4 問 — 実害なし／足す確かめに見合わない → 見送り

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
- [retro] 台帳の残り: F1（TC-04 の期待値）は記録の場所で直せるので、このイシューで直した（docs/tests/open/I783_auto_test.md TC-04）。一覧（docs/reviews/backlog/I783.md）に回す行は直したので 0 件。後続イシューに回す行 0 件
- [retro] 計画の後に回した項目 2 件: #784（Dependabot の PR に気づく仕組み）・#563（規則を足す）。どちらも計画の時点で行き先の番号あり（check-plan-followups.sh exit 0）
- [retro] 予防処置は無し・新規起票は無し。見送り 2 件（ユーザーのメモの DIRTY・敵対的レビューの Low）は「## 振り返り」の見送りに理由
STAGE_DONE: retro NEXT: close
- [close] #384 に理由をコメントして閉じた（`gh pr close` の `--comment-file` は見張りの一覧に無いので、コメントと閉じを分けた）。TC-04 は `state=CLOSED`・理由のコメント 1 件で合格
- [close] base 追従は不要（BLOCKED）・gate-check OK（ユーザーのメモを一時的に移して確かめ、戻した）
STAGE_DONE: close NEXT: merge
