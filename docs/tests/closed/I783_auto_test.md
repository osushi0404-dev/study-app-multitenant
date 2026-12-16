# I783 自動テスト: ruff の版を 1 か所に決め、CI・手元・開発用の環境でそろえる

実行コマンド（例）: CI の Backend Lint & Security（`.github/workflows/ci.yml` の `backend-lint`）が正。手元では流し直さない

結果:
- backend（implement・2026-12-16）: TC-03 合格（下の実行記録）。TC-02 の差分は合格（`requirements-dev.txt` から消えたのは `ruff==0.17.6` の行・ハッシュ 18 行・`# via -r requirements-dev.in` の 20 行だけ。`requirements.txt` は変わらない）。CI の半分（TC-01・TC-02 の段）は review-gate で見る
- frontend: 変更なし

## テストケース
| TC | 内容 | 期待値 | いつ |
|---|---|---|---|
| TC-01 | CI の Backend Lint & Security（pre-commit の `ruff-check` v0.17.6 を全ファイルに・`SKIP: eslint`） | 合格（ruff の違反 0 件。grill-me で 0.17.6 の違反 0 件を実測済み） | review-gate（CI） |
| TC-02 | 固定の作り直しの後の `git diff -- backend/requirements-dev.txt` と、CI の Backend Lint & Security の「Lock files match inputs」の段 | 差分は `ruff==0.17.6` の行とそのハッシュの行・`# via -r requirements-dev.in` の行の削除だけで、ほかの部品の行は変わらない。CI の段が合格 | implement（差分）・review-gate（CI） |
| TC-03 | 失敗の注入（ステップ 1 で 1 回）: `backend/core/__init__.py` の末尾に、ruff が自動で直せない違反 `_i783_fg = undefined_name_i783`（F821）を一時的に足して `git add` し、`git commit -m "fg"` を流す。終わったら足した行を消し、`git restore --staged backend/core/__init__.py` で戻す | `git commit` が非 0 で終わり、pre-commit の出力の `ruff check` の行が `Failed` で、`F821` と `undefined_name_i783` が出る（ほかのフックの失敗・環境作りのエラーではない）。初回は `[INFO] Initializing environment for https://github.com/astral-sh/ruff-pre-commit.` が出る（v0.17.6 のタグで環境を作れた）。コミットは作られない（`git log -1` が注入の前のまま） | implement |
| TC-04 | close の段階で #384 を閉じた後に `gh pr view 384 --json state,comments` | `state` が `CLOSED`、コメントのどれか 1 つに I783・PR #785・v0.17.6 がある（閉じた後に Dependabot が自動のコメントを足すことがあるので、最後のコメントに限らない・コードレビュー F1） | close |

## 決定論ゲート（自動実走）
<!-- このイシューは設定と依存の変更だけで、確かめは CI（TC-01・TC-02）と 1 回の失敗の注入（TC-03・git commit がサンドボックスの外で動くので実装の段階で流す）。review-gate で 1 回流すゲートは無い（plan-writing-rules「決定論テストの対象の選び方」: 版の文字列や ruff の行の有無を写して照らすテストは作らない） -->

## 実行記録
- 2026-12-16 plan: TC-01〜TC-04 は実装前のため未実行
- 2026-12-16 implement TC-03: `backend/core/__init__.py` に `_i783_fg = undefined_name_i783` を足して `.pre-commit-config.yaml`（v0.17.6・`ruff-check`）と一緒に `git commit -m "fg"` → exit 1。出力に `[INFO] Initializing environment for https://github.com/astral-sh/ruff-pre-commit.`（v0.17.6 のタグで環境を作れた）・`ruff check....Failed`・`- hook id: ruff-check`・`F821 Undefined name \`undefined_name_i783\``。ほかのフック（detect-secrets・bandit など）は Passed。コミットは作られず（`git log -1` は b8906b1c のまま）、足した行を消して `git restore --staged` で戻した
- 2026-12-16 test-gate: 決定論ゲートは無し（test-gate に回されたものも無し）。TC-01・TC-02 は CI（PR #785・コミット 8e64d240）の Backend Lint & Security が pass（pre-commit の `ruff-check` v0.17.6 と「Lock files match inputs」を含む・`gh pr checks 785` で 13 件すべて pass・exit 0）。手元では流し直さない。TC-04 は close の段階で行う
- 2026-12-16 close TC-04: `gh pr view 384 --json state,comments` → `state` は `CLOSED`・I783・#785・v0.17.6 を含むコメントが 1 件。合格
