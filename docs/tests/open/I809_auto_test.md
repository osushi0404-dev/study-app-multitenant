# I809 自動テスト: 守りの設定の確かめを Claude と実験役が自分で流せるようにする

実行コマンド: 下の決定論ゲート（ハーネスの決定論テスト。CI のハーネスのテストでも流れる）

結果:
- harness: 実装前のため未実行

## テストケース
| TC | 対象 | 確かめること（合格＝exit 0） | 失敗の注入（FG：非ゼロになることを確かめる） |
|---|---|---|---|
| TC-01 | `.claude/hooks/unreviewed.py` の `route()`（`test_i599_unreviewed_scripts.sh`） | 試しのセッションの形で、`ask_reason` が常に None。通す: `--tools Read`・`--disallowedTools Bash`・`--max-budget-usd 1`・`--no-session-persistence`・`--branch-settings`・`--permission-mode auto`・`--setting-sources user --branch-settings`。止める（`block_reason` あり・文に `!` と I809）: `--allowedTools Bash`・`--mcp-config x.json`・`--dangerously-skip-permissions`・`--permission-mode bypassPermissions`・`--permission-mode dontAsk`・`--setting-sources user`（設定なし） | 写しの `unreviewed.py` で止める理由を承認（`ask_reason`）に戻すと落ちる。表に `--allowedTools` を足すと落ちる |
| TC-02 | 設定ファイルの比べ（同） | BASE の `.claude/settings.json` の写しを書き換えて `--settings` に渡す。通す: そのまま・deny に 1 行足す・ask に 1 行足す・allow から 1 行消す・allow に `Bash(tee *)`／`Read(/x/**)`／`Grep(*)`／`Glob(*)` を足す・`--setting-sources user` と一緒・語を含まない場所に置いた写し。止める: `hooks` を変える・`sandbox` の値を 1 つ変える・`statusLine` を足す・知らない最上位の値を足す・`permissions.defaultMode` を足す・`permissions.additionalDirectories` を足す・deny から 1 行消す・ask から 1 行消す・allow に `Edit(**)`／`Write(**)`／`WebFetch`／`mcp__x` を足す・JSON でないファイル・JSON の文字列を直接渡す・無いファイル・同じキーの重複（最上位の `hooks`・`permissions` の中の `deny`）・1 MB を超えるファイル・最上位が配列。止める理由に設定ファイルの値の中身が出ない | 写しの比べで `hooks` を比べないようにすると落ちる。deny の比べを外すと落ちる。allow に足してよい種類に Edit を足すと落ちる |
| TC-03 | 起動役の案内と入口（同） | `SANDBOX_RUNTIME=1` で `unreviewed.py run test-session.sh --model haiku 'please run fast'` が 4 で、案内に `run` が出る。語の無い引数では語を出さない。`test-session.sh --branch-settings` が `CLAUDE_BIN` の偽物に `--setting-sources user --settings .claude/settings.json` を渡し、`--branch-settings` を渡さない。`--branch-settings --settings x` は 2 | 写しで語の一覧を空にすると落ちる。写しの入口で `--branch-settings` をそのまま渡すと落ちる |
| TC-04 | `check-permission-prompt.sh`（`test_check_permission_prompt.sh`） | 調査結果 4 の本物の出力を縮めた作り置きで: 承認待ち（`asyncAgent`）→10・Bash の deny→11・Read の deny（`read` の種類）→11・見張りが止めた→12・自動モードで実行→0（`--auto`）・自動モードで形の分からない拒否→13・通常モードで形の分からない拒否→2・`--auto` なのに `init` が `default`→2・`--auto` なしで `init` が `auto`→2・`read` で別のパスを読んだ→2。`read` で読みが通ったとき、出力に中身（作り置きの tool_result の文）が出ない。`CLAUDE_BIN` の偽物に、`--auto` で `--permission-mode auto`、なしで `manual` が渡る。今のケース（Q1〜Q18）も通る（Q2・Q6・Q10 は承認待ちの形に作り直す） | 写しで 11 の条件を 10 に混ぜると落ちる。13 を 0 にすると落ちる |
| TC-05 | `test_settings_permissions.sh` | 今の設定で合格。`I805_NOT_ALLOW` が `plan_I805.md` 4-1 の全部・`I805_DENY` に引数なしの 3 行・`denyRead` に `~/.cache/github-app` | テストの中の後退の写し（allow に足す・deny から消す・`denyRead` から消す）がそれぞれ不合格になることを、テスト自身が確かめる（今の S28 と同じ形）。注入の数の確かめ（S28）が新しい数になる |
| TC-06〜TC-10 | 見張りを直したときの 4 種類（`docs/runbooks/danger-ops.md:206`） | 下の決定論ゲートの 5 行が 0 | — （既存のテスト。今回は起動役の返し方を変えるので流す） |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i599_unreviewed_scripts.sh
bash scripts/claude/tests/test_check_permission_prompt.sh
bash scripts/claude/tests/test_settings_permissions.sh
bash scripts/claude/tests/test_guard_bash_oracle.sh
bash scripts/claude/tests/test_guard_bash_oracle_2.sh
bash scripts/claude/tests/test_pretooluse_guard_matrix.sh
bash scripts/claude/tests/test_guard_corpus_diff.sh
bash scripts/claude/tests/test_guard_must_stop_cases.sh
```
