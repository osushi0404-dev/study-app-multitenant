# I683 自動テスト: 画面の Node.js を 26 に上げ、React Router を 7 に上げて本番の high の脆弱性を消す

<!--
  実行コマンド欄の書き方（I117）: heavy な実行例はインラインコード表記で書く。
-->
実行コマンド（例）: CI（Frontend Type Check・Frontend Lint & Security・Frontend Tests・API Types Up To Date・E2E）が正。手元では流し直さない（`docs/runbooks/common-commands.md`「テスト実行」）

結果:
- backend: 変更なし（対象外）
- frontend: 手元（Node.js 26 の Docker）で TC-01 OK。CI の結果は review-gate の CI 待ちで記録する

## 新しく足すテスト
- なし。画面のコードと振る舞いを変えない版上げで、壊れたときは既存の Jest（33 ファイル・234 件）・E2E・型チェック・ESLint が CI で落とす（計画書 6）

## 実装の中で確かめること（重い・Node.js 26 の Docker の中で流す）
| TC | 内容 | コマンド（実装の中で流す） | 期待値 | 結果 |
|---|---|---|---|---|
| TC-01 | `react-router-dom` 7.18.7 にした lock で、Node.js 26 の中で `npm ci`・型チェック・Jest・ESLint・組み立てが通る | `docker run --rm -v <作業ツリー>/frontend:/src:ro node:26-alpine@sha256:0b8e30cad39525bc7475b098af04fae90f37a981945a51bc129288087ec9129f sh -c 'set -e; mkdir /app; cd /src; tar --exclude=node_modules --exclude=build -cf - . \| tar -xf - -C /app; cd /app; npm ci; npm run typecheck; CI=true npm test; npm run lint; npm run build; echo ALL_OK'`（`set -e` で 1 つでも落ちれば非ゼロで止まる。合格＝終了コード 0 と `ALL_OK`） | どれも終了コード 0。Jest は `Tests: 234 passed, 234 total`（数が減らない）。組み立ては `Compiled successfully.` | 2026-12-03 implement: OK。Node.js v26.14.0・`Test Suites: 33 passed, 33 total`・`Tests: 234 passed, 234 total`・`Compiled successfully.`・ESLint も通り `ALL_OK`。`react-router@7.18.7` |
| TC-02 | Jest のつなぎを外すと落ちる（つなぎが効いていることの確かめ） | TC-01 と同じ中で、`package.json` の `jest.moduleNameMapper` の `^react-router/dom$` の行を消した写しで `CI=true npm test` | 終了コード 0 以外・`Cannot find module 'react-router/dom'` が出る | 2026-12-03 implement: OK（期待どおり落ちる）。Node.js 26 の中で `moduleNameMapper` を消した写しで終了コード 1・`Cannot find module 'react-router/dom'` が 32 行 |
| TC-03 | Node.js 18 の指定が残っていない | `! grep -rn -e "node-version: '18'" -e "node:18" .github/workflows frontend/Dockerfile frontend/Dockerfile.dev` | 終了コード 0（残っていれば 1）。失敗側: 今の develop（18 が残っている）で流して終了コード 1 になることを確かめる | 計画の時点: 失敗側は変更前の作業ツリー（18 が 7 か所）で終了コード 1。2026-12-03 implement: 合格側 OK（終了コード 0） |

- TC-02 は「作るか」の基準（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）で常設にしない（壊れれば CI の Jest が全部落ちて気づける）。実装の中で 1 回だけ、つなぎが要る理由の確かめとして流す
- TC-03 は 1 回だけの確かめ。常設にしない（意図的な変更でしか戻らない）

## 決定論ゲート（自動実走）
<!-- 決定論ゲートは無い（計画書 6）。 -->

## 再発防止記録（fix-loop・2026-12-03）
- なぜ失敗したか: CI の Harness Tests で `scripts/claude/tests/test_i202_ledger_cleanup.sh` の 2 項目（L6 通し・W4）が落ちた。I683 の変更はハーネスのスクリプトに触れず、手元では同じコミットで合格する。テストが偽の CI を 5 秒の上限で待つなど実時間に頼っており、CI の機械が遅いと揺れる（`docs/reviews/backlog/I210.md` F2・F3 と同じ種類）
- 何を変えたか: コードは変えない。新しいコミットで CI を流し直す（review-gate の push）
- セキュリティ上の考慮点: なし
- 次回どう防ぐか: 揺れが続くなら、テストの実時間への依存を無くす後続のイシューを retro で決める
- 確かめた結果: 手元で `bash scripts/claude/tests/run-all.sh scripts/claude/tests/test_i202_ledger_cleanup.sh` → `run-all: pass=1 fail=0`。CI の結果は review-gate で記録する
