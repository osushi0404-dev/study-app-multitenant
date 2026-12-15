# I766 手動テスト: 見張りの確認を「壊すもの・危ないもの以外は通す」で見直す（コンテナの中の確認を語から操作に）

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | このワークツリーで `npm --prefix tools/api-types ls --depth=0` を流し、終了コードを見る。続けて、直した `docs/runbooks/common-commands.md` の手順のとおりに判断する | `tools/api-types/node_modules` が無い今は `UNMET DEPENDENCY` と終了コード 1 が出て、手順書の分かれ道が「`ci` を流す」側になる（入っているワークツリーでは終了コード 0 で「飛ばす」側） | Claude | 今のセッション（通信なし） |  | 通信を伴う `npm ci` そのものは流さない |
| 2 | (1) サンドボックスの外の道具（REPL の `file()`・Claude Code の Glob）で `/home/tacic/.claude/ide` が実在し、中にファイルがある（1 件以上）ことを確かめる (2) Bash ツールで `python3 - <<'EOF'` ⏎ `# git docker gh` ⏎ `import os` ⏎ `print(len(os.listdir('/home/tacic/.claude/ide')))` ⏎ `EOF` を流す | (1) で 1 件以上ある場所が、(2) では `PermissionError` になるか 0 件に見える（サンドボックスの `denyRead` が隠す）＝git・docker・gh の語があってもサンドボックスの中で動く（4-2 の前提）。(1) で 0 件・無いときは別の `denyRead` の場所に替えてやり直す（false-green にしない） | Claude | 今のセッション（Bash ツール・サンドボックスの中） |  | サンドボックスの守りを確かめる項目なので `!` で代えない（plan-writing-rules.md「実施者の区別」）。秘密のファイルは読まない（場所の中の数だけを見る） |

## 画面確認
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| - | - | 理由: 画面（frontend/src）を変えない | - | - | - | - |

結論:
