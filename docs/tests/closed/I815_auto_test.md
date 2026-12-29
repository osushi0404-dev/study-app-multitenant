# I815 自動テスト: 依存の監査の例外

| TC | 内容 | 期待値 | 結果 |
|---|---|---|---|
| TC-01 | `test_i109_dependency_audit.sh`: 2 つのワークフローの backend の監査の行が、それぞれちょうど 1 行で、決めた形と全く同じ。毎日の監査に `set -o pipefail` がある。失敗の注入は一時の写しで: (a) `ci.yml` だけに架空の例外を追加 (b) 毎日の監査だけに追加 (c) 両方に追加 (d) `ci.yml` の行の後ろに `\|\| true` (e) 毎日の監査の行の後ろに `\|\| true` (f) `ci.yml` の監査の行を削除 (g) 毎日の監査の `set -o pipefail` を削除 | 実物は合格・exit 0。(a)〜(g) は 7 つとも不一致と判定される | 実装前は不合格 → 実装後 合格（12-27・RESULT: OK・注入 7 つとも不一致） |
| TC-02 | 開発のコンテナで次を流す: `docker compose exec -T backend sh -c "echo jinja2==2.10 > /tmp/i815.txt; pip-audit -r /tmp/i815.txt --ignore-vuln CVE-2026-137940 > /tmp/i815.out 2>&1; rc=\$?; cat /tmp/i815.out; test \$rc -ne 0 && grep -qi '^jinja2' /tmp/i815.out"` | exit 0（監査が非ゼロで終わり、かつ jinja2 の穴が一覧に出る） | 合格（12-27・監査は rc=1・jinja2 の穴 12 行） |
| TC-03 | 例外を外した状態: リポジトリの必要なファイルの一時の写しで、`ci.yml`・`dependency-audit.yml`・`BACKEND_AUDIT` から例外を消して TC-01 のテストを流す。続けて `ci.yml` だけを元に戻して流す | 1 回目は `RESULT: OK`、2 回目は `RESULT: NG` | 合格（12-27・fix-loop） |

結果:
- backend: 対象なし（アプリのコードを変えない）
- frontend: 対象なし

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i109_dependency_audit.sh
```

## 再発防止記録
- 2026-12-27 コードレビュー 1 周目の F1
  - なぜ失敗したか: 失敗の注入 (a)〜(c) が今の例外の番号を直書きしていて、手順書どおりに例外を外すとテストが落ちた。例外を足す側だけを試し、外す側を通していなかった
  - 何を変えたか: 注入を、架空の例外を足す形にした（今の例外の有無・番号に頼らない）
  - 次回どう防ぐか: 手順書に「外し方」を書いたら、その手順を写しで一度通す
  - 確かめた結果: TC-01・TC-03 とも合格

## 実行記録
- 2026-12-27: `bash scripts/claude/tests/test_i109_dependency_audit.sh` exit 0（TC-01）。TC-02・TC-03 は上の表のとおり合格。test-gate に回した重いテストは無い（pytest・Vitest・E2E は CI で合格）
