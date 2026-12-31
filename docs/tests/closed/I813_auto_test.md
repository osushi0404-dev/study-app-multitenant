# I813 自動テスト: 試しのセッションの見張りの判定から承認をなくし、ブランチの設定で外で起こせるようにする

実行コマンド: 下の決定論ゲート（ハーネスの決定論テスト。CI のハーネスのテストでも流れる）

結果:
- harness: `test_i599_unreviewed_scripts.sh` 合格（pass=83 fail=0・2027-01-01）。ほかは下の実行記録

## テストケース
対象はすべて `scripts/claude/tests/i599_cases.py`（入口 `test_i599_unreviewed_scripts.sh`）。判定は引数だけで決まるので、組み合わせは判定の関数（`route()`）で確かめ、代表の形だけを、一時のリポジトリで本物の見張りを通して確かめる。
- 「止まる」= 見張りの終了コード 2 で、標準エラーに `! bash scripts/claude/test-session.sh` があり、標準出力が空（`permissionDecision` を返さない）
- 「通る」= 終了コード 0 で `permissionDecision` が無く、スクリプトの形は起動役の形に付け替わり、起動役の形はそのまま

| TC | 対象 | 確かめること（合格＝exit 0） | 失敗の注入（FG：不合格になることを確かめる） |
|---|---|---|---|
| TC-05 | 引数の表（スクリプトの形・起動役の形の両方） | 通る: `--model haiku --permission-mode default`・`--permission-mode` の `auto`／`plan`／`acceptEdits`／`manual`・`--tools Read`・`--tools=Read`・`--tools ""`・`--disallowedTools Bash`・`--disallowed-tools Bash`・`--max-budget-usd 1`・`--no-session-persistence`・`--setting-sources user,project`・`--setting-sources=project`・日本語の空白の無い指示の文。`.claude/settings.json` を BASE から変えたリポジトリでも `--setting-sources user,project` は通る。止まる: `--settings .claude/settings.json`・`--settings=/tmp/s.json`・`--setting-sources user`・`--setting-sources user,local`・`--setting-sources ""`・`--mcp-config m.json`・`--allowedTools Bash`・`--append-system-prompt x`・`--dangerously-skip-permissions`・`--permission-mode bypassPermissions`・`--permission-mode dontAsk`・`--verbose=x`・2 回目だけが危ない形（`--permission-mode auto --permission-mode bypassPermissions`・`--setting-sources project --setting-sources user`） | `_test_session_block` がいつも None を返す写し・理由を `ask_reason` で返す写し・`project` の確かめを外した写し・`--permission-mode` の確かめを外した写しで、それぞれ不合格 |
| TC-05b | 単体でない形 | 止まる: `[-]-dangerously-skip-permissions`・指示の文に `$(true)`・`?`・`*`・`(`・`;` を含むスクリプトの形・`--settings '{"a":1}'`・引用符が閉じていない形。ほかの入口の単体でない形は今のまま何もしない（TC-02） | 単体でない形の停止を外した写しで不合格。今の「FG TC-05b・TC-02」は、注入の写しで付け替わることを見る形に直す |
| TC-I813-01 | 値の抜けと位置引数 | 止まる: `--model --mcp-config m.json`・末尾の `--model`（値なし）・位置引数 2 個（空白を含む文を 2 つ・`mcp list`）・英字 1 語（`doctor`） | 値が `-` で始まる確かめ・値なしの確かめ・位置引数の数（文 2 つの入力で見る）・英字 1 語の確かめを 1 つずつ外した写しで、それぞれ不合格 |
| TC-I813-02 | 語の案内 | `_launch_words` が `["Run it", ".claude/settings.json", "x.py"]` で `run`・`claude`・`py` を返し、`["running", "webhooks", "python"]` と `["--setting-sources", "user,project"]` で空を返す。`SANDBOX_RUNTIME=1` で起動役に `--dry-run` を渡すと終了コード 4 で、案内に `run` と `--setting-sources user,project` が出る。語が無い引数では、当たった語の文を出さない | なし（正の振る舞いの確かめ） |
| TC-18 | スキル・サブエージェントの定義の呼び出し | 今の確かめ（付け替わる・外に出る型に当たる）に加え、`calls_with_launch_words` で、どの呼び出しの引数にも外に出す型の語が無い | 呼び出しの一覧に、語だけが当たる 1 行（`… --permission-mode manual --settings .claude/settings.json`）を足して `calls_with_launch_words` に渡すと、その行だけが不合格になる |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i599_unreviewed_scripts.sh
bash scripts/claude/tests/test_guard_must_stop_cases.sh
```

## 実行記録
- 実装の後に流す: `test_guard_bash_oracle.sh`・`test_guard_bash_oracle_2.sh`・`test_pretooluse_guard_matrix.sh`・`test_guard_corpus_diff.sh`（`docs/runbooks/danger-ops.md:206`。結果をここに書く）
- 2027-01-01 test-gate: CI（PR #856・f08b1b44）の全ジョブが成功（Harness Tests を含む）。test-gate に委譲された重いテストは無い
- 2027-01-01 implement: 見張りのテスト 5 つが合格（must_stop pass=3・oracle 2 本 見逃し 0・matrix pass=391・corpus_diff 新しい確認や停止 0 件）。流している途中に判定の文と引数の読み方を整理したので、must_stop は直した後の版でも流して合格。残りは CI で確かめる
- 2027-01-01 implement: テストを先に書き、直す前の判定で TC-05・TC-05b・TC-I813-01 が不合格になることを見てから実装した
- 2027-01-01 plan: 今の時点で実行できる TC は無い（どれも実装の後でないと動かない）。実装前のため未実行
