# I854 自動テスト: tools/api-types の js-yaml の版上げ

確かめ方: 直したファイルを `e2e/tmp-i854/` に写し（`tools/api-types/`・`backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` と同じ並び）、使い捨ての e2e のコンテナの `/tmp` で流す。

| TC | 内容 | 期待値 | 結果 |
|---|---|---|---|
| TC-01 | `npm ci --ignore-scripts && npm audit --audit-level=high`（AC1） | exit 0・`found 0 vulnerabilities`。直す前のロックファイルでは exit 1 | 実装前: exit 1（js-yaml・@redocly/openapi-core の high 2 件・2027-01-01）。実装後: 未実行 |
| TC-02 | `npm run check`（AC2） | exit 0 | 実装後: 未実行 |
| TC-03 | `git diff --numstat origin/develop -- tools/api-types`（AC3） | `package-lock.json` だけで、`@redocly/openapi-core` と `js-yaml` の行だけの差分（7 行足す・7 行消す） | 実装後: 未実行 |

結果:
- backend: 対象なし
- frontend: 対象なし（全体は CI が流す）

決定論テストを足さない理由: 同じ監査と、型のずれの確かめ（古い型で落ちることの注入つき）を、CI のジョブ `API Types Up To Date` が PR ごとに流している。

## 再発防止記録
