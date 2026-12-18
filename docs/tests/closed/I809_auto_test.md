# I809 自動テスト: 守りの設定の確かめを Claude と実験役が自分で流せるようにする

実行コマンド: 下の決定論ゲート（ハーネスの決定論テスト。CI のハーネスのテストでも流れる）

結果:
- harness（2026-12-18・implement）: TC-04 `test_check_permission_prompt.sh` pass=40 fail=0（R14 を足した後）。FG: --auto のエラーを 0 にした写しで R14 が落ちた。FG: 11 を 10 に混ぜた写し・13 を 0 にした写し・read で中身を出す写しで、それぞれ R1・R2・R7／R6・R8／R12 が落ちた（exit 1）。TC-05 `test_settings_permissions.sh` pass=87 fail=0（S28 が後退の写しを 30＋10＋2 個つくり、どれも不合格になることを確かめる）

## テストケース
（TC-01〜TC-03・TC-06〜TC-10 は I813 に分けた・2026-12-18）
| TC | 対象 | 確かめること（合格＝exit 0） | 失敗の注入（FG：非ゼロになることを確かめる） |
|---|---|---|---|
| TC-04 | `check-permission-prompt.sh`（`test_check_permission_prompt.sh`） | 調査結果 4 の本物の出力を縮めた作り置きで: 承認待ち（`asyncAgent`）→10・Bash の deny→11・Read の deny（`read` の種類）→11・見張りが止めた→12・自動モードで実行→0（`--auto`）・自動モードで形の分からない拒否→13・通常モードで形の分からない拒否→2・`--auto` なのに `init` が `default`→2・`--auto` なしで `init` が `auto`→2・`read` で別のパスを読んだ→2。`read` で読みが通ったとき、出力に中身（作り置きの tool_result の文）が出ない。`--auto` で拒否の記録が無いエラーの結果→2（R14）。`CLAUDE_BIN` の偽物に、`--auto` で `--permission-mode auto`、なしで `manual` が渡る。今のケース（Q1〜Q18）も通る（Q2・Q6・Q10 は承認待ちの形に作り直す） | 写しで 11 の条件を 10 に混ぜると落ちる。13 を 0 にすると落ちる |
| TC-05 | `test_settings_permissions.sh` | 今の設定で合格。`I805_NOT_ALLOW` が `plan_I805.md` 4-1 の全部・`I805_DENY` に引数なしの 3 行・`denyRead` に `~/.cache/github-app` | テストの中の後退の写し（allow に足す・deny から消す・`denyRead` から消す）がそれぞれ不合格になることを、テスト自身が確かめる（今の S28 と同じ形）。注入の数の確かめ（S28）が新しい数になる |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_check_permission_prompt.sh
bash scripts/claude/tests/test_settings_permissions.sh
```

## 実行記録
- 2026-12-18 review-gate: 決定論ゲート 2 行（`test_check_permission_prompt.sh`・`test_settings_permissions.sh`）を code-review.sh が実走して OK。CI（Harness Tests ほか）も OK。test-gate に回された重いテストは無い
- 2026-12-18 test-gate: `bash scripts/claude/gate-check.sh I809` → exit 0（GATE_CHECK: OK）
