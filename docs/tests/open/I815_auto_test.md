# I815 自動テスト: 依存の監査の例外

| TC | 内容 | 期待値 | 結果 |
|---|---|---|---|
| TC-01 | `test_i109_dependency_audit.sh`: 2 つのワークフローの backend の監査のコマンドが、決めた 1 行と全く同じ。失敗の注入は一時の写しで: (a) `ci.yml` だけ例外なし (b) 毎日の監査だけ例外なし (c) 両方に別の番号の例外を追加 (d) `ci.yml` のコマンドの後ろに `\|\| true` | 実物は合格・exit 0。(a)〜(d) は 4 つとも不一致と判定される | 実装前のため未実行 |
| TC-02 | 開発のコンテナで、既知の穴のある `jinja2==2.10` だけを書いた一時の入力を、`pip-audit --ignore-vuln CVE-2026-137940` で監査する | exit 1。jinja2 の穴が一覧に出る | 実装前のため未実行 |

結果:
- backend: 対象なし（アプリのコードを変えない）
- frontend: 対象なし

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i109_dependency_audit.sh
```
