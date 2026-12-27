# I815 自動テスト: 依存の監査の例外

| TC | 内容 | 期待値 | 結果 |
|---|---|---|---|
| TC-01 | `test_i109_dependency_audit.sh`: 2 つのワークフローの backend の監査の行が、それぞれちょうど 1 行で、決めた形と全く同じ。毎日の監査に `set -o pipefail` がある。失敗の注入は一時の写しで: (a) `ci.yml` だけ例外なし (b) 毎日の監査だけ例外なし (c) 両方に別の番号の例外を追加 (d) `ci.yml` の行の後ろに `\|\| true` (e) 毎日の監査の行の後ろに `\|\| true` (f) `ci.yml` の監査の行を削除 (g) 毎日の監査の `set -o pipefail` を削除 | 実物は合格・exit 0。(a)〜(g) は 7 つとも不一致と判定される | 実装前は不合格 → 実装後 合格（12-27・RESULT: OK・注入 7 つとも不一致） |
| TC-02 | 開発のコンテナで次を流す: `docker compose exec -T backend sh -c "echo jinja2==2.10 > /tmp/i815.txt; pip-audit -r /tmp/i815.txt --ignore-vuln CVE-2026-137940 > /tmp/i815.out 2>&1; rc=\$?; cat /tmp/i815.out; test \$rc -ne 0 && grep -qi '^jinja2' /tmp/i815.out"` | exit 0（監査が非ゼロで終わり、かつ jinja2 の穴が一覧に出る） | 合格（12-27・監査は rc=1・jinja2 の穴 12 行） |

結果:
- backend: 対象なし（アプリのコードを変えない）
- frontend: 対象なし

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i109_dependency_audit.sh
```
