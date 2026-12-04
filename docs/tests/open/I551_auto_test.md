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
- (a) `dependency-audit.yml` を一時の写しにして監査の行を古い `npm audit --audit-level=critical --omit=dev` に戻し、`I109_TEST_WF=<写し>` で流す → `NG: frontend 監査コマンドの CI 同一性（ペア検証）` が出て終了コードが 0 以外
- (b) `ci.yml` を一時の写しにして画面の監査の行だけを古い条件に戻し（API の型のジョブの `npm audit --audit-level=high` は残す）、`I109_TEST_CI_WF=<写し>` で流す → 古い条件の不在の確かめが `NG:` になり終了コードが 0 以外

結果:
- frontend: 実装前のため未実行（写しでの試しの結果は計画書の調査結果 2）
- TC-05: 実装前のため未実行（テストを新しい条件に直すのは実装のステップ 6）

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i109_dependency_audit.sh
```
