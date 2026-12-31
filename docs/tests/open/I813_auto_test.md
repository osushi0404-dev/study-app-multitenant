# I813 自動テスト: 試しのセッションの見張りの判定から承認をなくし、ブランチの設定で外で起こせるようにする

実行コマンド: 下の決定論ゲート（ハーネスの決定論テスト。CI のハーネスのテストでも流れる）

結果:
- harness: 実装前のため未実行

## テストケース
対象はすべて `scripts/claude/tests/i599_cases.py`（入口 `test_i599_unreviewed_scripts.sh`）。一時のリポジトリを作り、本物の見張りと、このブランチの判定の写しを流す。「止まる」= 見張りの終了コード 2 で、標準エラーに `! bash scripts/claude/test-session.sh` があり、標準出力に `permissionDecision` が無い。「通る」= 終了コード 0 で、スクリプトの形は起動役の形に付け替わり、`permissionDecision` が無い

| TC | 対象 | 確かめること（合格＝exit 0） | 失敗の注入（FG：不合格になることを確かめる） |
|---|---|---|---|
| TC-05 | 引数の表 | 通る: `--model haiku --permission-mode default`・`--tools Read`・`--tools=Read`・`--disallowedTools Bash`・`--disallowed-tools Bash`・`--max-budget-usd 1`・`--no-session-persistence`・`--branch-settings`・`--tools ""`・`--setting-sources user --settings <BASE と同じ中身>`・日本語の空白の無い指示の文。止まる（スクリプトの形・起動役の形の両方）: `--mcp-config m.json`・`--allowedTools Bash`・`--append-system-prompt x`・`--dangerously-skip-permissions`・`--permission-mode bypassPermissions`・`--permission-mode dontAsk`・`--setting-sources user`・`--branch-settings=x`・`--branch-settings --setting-sources user`・`--branch-settings --settings <BASE と同じ中身>` | `_test_session_block` がいつも None を返す写しで不合格 |
| TC-I813-01 | 値の抜けと位置引数 | 止まる: `--model --mcp-config m.json`・末尾の `--model`（値なし）・位置引数 2 個（`mcp list` の形）・英字 1 語（`doctor`）・単体でない形（指示の文に `$(true)`・`?`・`*`・`(`。スクリプトの形）・`[-]-dangerously-skip-permissions`（TC-05b） | 値が `-` で始まる確かめ・位置引数の数・英字 1 語・単体でない形の停止を、1 つずつ外した写しで、それぞれ不合格 |
| TC-I813-02 | `--settings` の比べ | 通る: BASE と同じ中身・deny／ask に行を足す・allow から消す・allow に `Bash(x *)`／`Read(x)`／`Grep(x)`／`Glob(x)` を足す。止まる: `hooks`・`sandbox`・`statusLine` の違い・最上位に新しい値を足す・`permissions.defaultMode` を足す・deny から 1 行消す・ask から 1 行消す・allow に `Edit(x)`／`Write(x)`／`WebFetch`／`Bash`（かっこなし）を足す・同じキーの重複（最上位と入れ子）・`true` を `1` に変える・JSON でない・最上位が配列・1 MB を超える・無いファイル・フォルダ・BASE を求められない。判定の関数に `{"a":1}` を直接渡しても止まる。理由の文に、ファイルにだけある名前と値（目印の文字列）が出ない | 比べをせずに None を返す写し・型まで比べない写し・deny の確かめ・allow の行の形・同じキーの重複・1 MB の上限を 1 つずつ外した写しで、それぞれ不合格 |
| TC-I813-03 | `--branch-settings` | 本物の `test-session.sh` を `CLAUDE_BIN` の偽物で流すと、`-p --strict-mcp-config` と `--setting-sources user --settings .claude/settings.json` と指示の文が渡り、`--branch-settings` は渡らず、`GH_APP_READONLY=1` が渡る。`--settings x`・`--settings=x`・`--setting-sources user`・`--setting-sources=user` と一緒だと終了コード 2 で偽物は呼ばれない。付けないときの引数は今と同じ。見張りが付け替えた後のコマンドの引数に `_launch_words` が当たらない。`.claude/settings.json` を BASE から変えた（hooks を消した）リポジトリでも通る | 入口の写しから `--settings .claude/settings.json` を消すと不合格。併用を断る所を消すと不合格 |
| TC-I813-04 | 語の案内 | `_launch_words` が `["Run it", ".claude/settings.json", "x.py"]` で `run`・`claude`・`py` を返し、`["running", "webhooks", "python"]` で空を返す。`SANDBOX_RUNTIME=1` で起動役に `--dry-run` を渡すと終了コード 4 で、案内に `run` と `--branch-settings` が出る。語が無い引数では、当たった語の文を出さない | なし（正の振る舞いの確かめ） |
| TC-I813-05 | 承認が出ない | TC-05・TC-I813-01・TC-I813-02 の全部の形で、見張りの出力に `permissionDecision` が無い | 判定の理由を `ask_reason` で返す写しで不合格 |
| TC-18 | スキル・サブエージェントの定義の呼び出し | 今の確かめに加え、引数に外に出す型の語が無い | 権限モードは有効（`manual`）のまま、`--branch-settings` を `--setting-sources user --settings .claude/settings.json` に替えた写しで、付け替えは通るのに語の確かめだけで不合格（不合格になった呼び出しが、替えた行だけであることも見る） |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i599_unreviewed_scripts.sh
bash scripts/claude/tests/test_guard_must_stop_cases.sh
```

## 実行記録
- 実装の後に流す: `test_guard_bash_oracle.sh`・`test_guard_bash_oracle_2.sh`・`test_pretooluse_guard_matrix.sh`・`test_guard_corpus_diff.sh`（`docs/runbooks/danger-ops.md:206`。結果をここに書く）
- 2027-01-01 plan: 今の時点で実行できる TC は無い（どれも実装の後でないと動かない）。実装前のため未実行
