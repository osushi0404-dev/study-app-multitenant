# I551 自動テスト: 画面のビルドとテストの土台を Vite・Vitest に移す

実行コマンド（例）: `docker compose exec frontend npm test` / `docker compose exec frontend npm run lint`

画面のテスト（Vitest・33 ファイル）・型チェック・ESLint・監査・本番の組み立て・E2E は CI（`.github/workflows/ci.yml`・`e2e.yml`）が PR ごとに流す。下の TC は実装の段階で本物の `frontend/` を確かめるために流すもの（ステップの → TC-xx）。review-gate の決定論ゲートは作らない（計画書 6）。

| TC | 確かめること | コマンド（frontend コンテナか、`npm ci` 済みの `frontend/`） | 期待する結果 |
|---|---|---|---|
| TC-01 | 型チェックが TypeScript 4.9 のまま Vitest・Vite の型で通る | `npm run typecheck` | 終了コード 0・出力なし |
| TC-02 | 本番の組み立てが型チェック＋Vite で通り、出力が `build/` に出る | `npm run build` | 終了コード 0。`build/index.html` と `build/assets/index-*.js` がある。500KB を超える塊の警告は出てよい（計画書の後に回す項目） |
| TC-03 | 画面のテストがすべて Vitest で通り、数が減っていない | `npm test` | 終了コード 0。`Test Files  33 passed (33)`・`Tests  234 passed (234)`（数は 234 以上）。`Unhandled Errors` の節が出ない |
| TC-04 | ESLint 10 が今の規則で違反 0（使われていない無視の注記も 0） | `npm run lint` | 終了コード 0・出力なし |
| TC-05 | PR の監査（`ci.yml`）と定期の監査（`dependency-audit.yml`）が同じ新しい条件（`npm audit --audit-level=high`・`--audit-level=critical` と `--omit=dev` なし）で、ずれると落ちる | 下の「決定論ゲート」の `bash scripts/claude/tests/test_i109_dependency_audit.sh` | 終了コード 0・`NG:` の行が無い |

TC-05 の失敗の注入（実装の後に行い、結果をここに書く。本物のファイルは書き換えない）:
- (a) `dependency-audit.yml` を一時の写しにして監査の行を古い `npm audit --audit-level=critical --omit=dev` に戻し、`I109_TEST_WF=<写し>` で流す → `NG: frontend 監査コマンドの CI 同一性（ペア検証・high 以上）` が出て終了コードが 0 以外
- (b) `ci.yml` を一時の写しにして画面の監査の行だけを古い条件に戻し（API の型のジョブの `npm audit --audit-level=high` は残す）、`I109_TEST_CI_WF=<写し>` で流す → 古い条件の不在の確かめが `NG:` になり終了コードが 0 以外

結果:
- 2026-12-04 implement（frontend コンテナ・`--renew-anon-volumes` で作り直した後）:
  - TC-01: OK（`npm run build` の中の `tsc --noEmit` も含め終了コード 0）
  - TC-02: OK（`build/index.html`・`build/assets/index-*.js` が出た。500 kB を超える塊の警告だけ）
  - TC-03: OK（`Test Files  33 passed (33)`・`Tests  234 passed (234)`・`Unhandled Errors` の節なし）
  - TC-04: OK（終了コード 0・出力なし）
- 2026-12-04 implement（ホスト）:
  - TC-05: OK（17 項目すべて `OK:`・`RESULT: OK`・終了コード 0。確かめの名前は「frontend 監査コマンドの CI 同一性（ペア検証・high 以上）」と「frontend 監査に --audit-level=critical・--omit=dev が残っていない」）
  - 失敗の注入 (a): `NG:` が 2 行（ペア検証・古い条件の不在）・`RESULT: NG`・終了コード 1
  - 失敗の注入 (b): `NG:` が 2 行（同上）・`RESULT: NG`・終了コード 1（`api-types` の `npm audit --audit-level=high` は残したまま）

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i109_dependency_audit.sh
```

## 再発防止記録（fix-loop 2026-12-04・CI の Harness Tests）
- なぜ失敗したか: `.claude/skills/fix-loop/SKILL.md` の「Jest」を「Vitest」に直したが、その語を確かめる `scripts/claude/tests/test_fix_review.sh:157`（TC-23 の回帰の確かめ）を計画の消費箇所に挙げていなかった
- 何を変えたか: TC-23 の語の一覧の `Jest` を `Vitest` に（確かめの数と TC-24 の反証は変えない）
- セキュリティ上の考慮点: なし（テストの期待の語だけ）
- 次回どう防ぐか: 文書・スキルの語を書き換えるときは、その語を `scripts/claude/tests/` で grep して、読んでいるテストを消費箇所に入れる（振り返りで手順への反映を決める）
- 確かめた結果: `bash scripts/claude/tests/test_fix_review.sh` → `pass=67 fail=0`。失敗の注入（スキルを「Jest」に戻した写しで `regress_ok`）→ 終了コード 1。古い名前で `scripts/claude`・`.claude/agents`・`.pre-commit-config.yaml`・`e2e` を grep し、ほかに変えたファイルの中身を読む確かめが無いことを確かめた（診断メモ docs/reviews/I551_fix_diagnosis_20261204_1233.md）

## 実行記録（test-gate）
- 2026-12-04 12:49 `bash scripts/claude/tests/test_i109_dependency_audit.sh`（TC-05・決定論ゲート）→ 終了コード 0・`RESULT: OK`（コミット 5556db6c）
- Vitest・型チェック・ESLint・E2E は CI（run 47260253710・コミット 045c94d8）が流し、review-gate が成功を確かめた。手元では流し直していない
