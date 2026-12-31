# I854 自動テスト: tools/api-types の js-yaml の版上げ

確かめ方（TC-01・TC-02）: 次の 4 ファイルを、同じ並びで `e2e/tmp-i854/` に写す: `tools/api-types/package.json`・`tools/api-types/package-lock.json`・`backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts`。続けて、使い捨てのコンテナの `/tmp` に写して流す（`--no-deps` で frontend・e2e-init を起こさない）:
```bash
docker compose run --rm --no-deps -T e2e sh -c "cp -r /e2e/tmp-i854 /tmp/w && cd /tmp/w/tools/api-types && npm ci --ignore-scripts && npm audit --audit-level=high && npm run check"
```

| TC | 内容 | 期待値 | 結果 |
|---|---|---|---|
| TC-01 | `npm ci --ignore-scripts && npm audit --audit-level=high`（AC1） | exit 0・`found 0 vulnerabilities`。直す前のロックファイルでは exit 1 | 実装前: exit 1（js-yaml・@redocly/openapi-core の high 2 件・2027-01-01）。実装後: 合格（exit 0・0 件・2027-01-01） |
| TC-02 | `npm run check`（AC2） | exit 0 | 実装後: 合格（exit 0・2027-01-01） |
| TC-03 | `git diff origin/develop -- tools/api-types` の中身を読む（AC3） | 変わるのは `package-lock.json` だけで、2 つの部品の `version`・`resolved`・`integrity`（6 行）と、`@redocly/openapi-core` の `js-yaml` の指定（1 行）の 7 行だけ | 実装後: 合格（7 行だけ・2027-01-01） |
| TC-04 | 後片付けの後に `test ! -e e2e/tmp-i854` | exit 0 | 合格（2027-01-01） |

結果:
- backend: 対象なし
- frontend: 対象なし（全体は CI が流す）

決定論テストを足さない理由: 同じ監査と、型のずれの確かめ（古い型で落ちることの注入つき）を、CI のジョブ `API Types Up To Date` が PR ごとに流している。

## 再発防止記録
- なし（fix-loop を通っていない）

## 実行記録
- 2027-01-01: TC-01〜TC-04 を上の表のとおり実行し、すべて合格。gate-check は OK（コードレビュー 0128・REVIEWED_COMMIT 180f5357）。test-gate に回した重いテストは無い（pytest・Vitest・E2E は CI で合格）
