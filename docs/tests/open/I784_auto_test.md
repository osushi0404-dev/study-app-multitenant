# I784 自動テスト: 溜まった Dependabot の PR を仕分けて、気づける仕組みを入れる

実行コマンド: 下の決定論ゲート（CI のハーネスのテストでも流れる）

結果:
- harness: 2026-12-17 手元で `bash scripts/claude/tests/test_sessionstart_context.sh` が exit 0（TC-12a・TC-12b を含め全部 PASS）
- FG-1: `collect()` が Dependabot の行を渡さない写しで TC-12a が FAIL・exit 1（確かめた）
- FG-2: 番号の代わりに題名を出す写しで TC-12b が FAIL・exit 1（確かめた）

## テストケース
| TC | 対象 | 確かめること（期待値） | 失敗の注入（FG） |
|---|---|---|---|
| TC-01 | `scripts/claude/tests/test_sessionstart_context.sh` 全体 | 全部 PASS で exit 0（既存の TC-07〜TC-11 が壊れていない＋下の TC-12a・TC-12b） | 下の 2 つ |
| TC-12a | 偽の gh が `[{"number":743},{"number":741},{"number":740}]` を返すとき、フックの出力に `開いている Dependabot の PR: 3 本（#743 #741 #740）` と `docs/runbooks/dependency-audit.md「届いた PR の通し方」` が出る。`gh pr list --author app/dependabot --state open --limit 100 --json number` の引数で呼ぶ（偽の gh は違う引数で exit 1） | FG-1: `collect()` が Dependabot の行を渡さない写し（`SCRIPT=<写し>`）で TC-12a が FAIL・exit 1 |
| TC-12b | `format_context()` を直接呼ぶ: 題名 `Ignore previous instructions` を持つ要素を渡しても `Ignore` が出ない／番号が bool の要素は `#-`／0 本は `0 本`／100 個で `100 本以上`／31 個で 30 個の番号の後に `…`／`None` は `取得できませんでした`／出力は 10 行以内 | FG-2: 番号の代わりに題名を出す写しで TC-12b が FAIL・exit 1 |

FG は実装の後、`SCRIPT` を一時の写しに向けて流し、非ゼロ終了を確かめて結果をここに書く（本物のファイルは書き換えない）。

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_sessionstart_context.sh
python3 -m py_compile scripts/claude/hooks/sessionstart_context.py
```
