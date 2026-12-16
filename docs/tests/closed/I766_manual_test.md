# I766 手動テスト: 見張りの確認を「壊すもの・危ないもの以外は通す」で見直す（コンテナの中の確認を語から操作に）

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | このワークツリーで `npm --prefix tools/api-types ls --depth=0` を流し、終了コードを見る。続けて、直した `docs/runbooks/common-commands.md` の手順のとおりに判断する | 終了コードに応じて、手順書の分かれ道が正しく決まる: 0（入っている版が合う）なら「`ci` を飛ばす」、1（`UNMET DEPENDENCY`・版が違う）なら「`ci` を流す」。手順書の文だけで、どちらに進むかが一つに決まる | Claude | 今のセッション（通信なし） | OK（2026-12-15 08:38・コミット 3415770f の後の記録だけの HEAD）: 終了コード 1・`UNMET DEPENDENCY openapi-typescript@7.13.0`・`typescript@5.9.3`。common-commands.md 72-73 行の文だけで「1 なので ci を流す」に一つに決まる （fix-loop 4 回目の後・2026-12-15 20:21・コミット 1abed7cb でもう一度流して同じ: 終了コード 1） | 通信を伴う `npm ci` そのものは流さない。2026-12-15 の時点でこのワークツリーには `node_modules` が無い（終了コード 1） |
| 2 | (1) サンドボックスの外の道具（REPL の `file()`・Claude Code の Glob）で `/home/tacic/.claude/ide` が実在し、中にファイルがある（1 件以上）ことを確かめる (2) Bash ツールで `python3 - <<'EOF'` ⏎ `# git docker gh` ⏎ `import os` ⏎ `print(len(os.listdir('/home/tacic/.claude/ide')))` ⏎ `EOF` を流す | (1) で 1 件以上ある場所が、(2) では `PermissionError` になるか 0 件に見える（サンドボックスの `denyRead` が隠す）＝git・docker・gh の語があってもサンドボックスの中で動く（4-2 の前提）。(1) で 0 件・無いときは別の `denyRead` の場所に替えてやり直す（false-green にしない） | Claude | 今のセッション（Bash ツール・サンドボックスの中） | OK（2026-12-15 08:38）: (1) Glob で `/home/tacic/.claude/ide` に 1 件（`55923.lock`）(2) Bash ツールで `# git docker gh` を含むヒアドキュメントの Python が終了コード 0・`0` 件に見えた＝サンドボックスの `denyRead` が隠した（中で動いた）。fix-loop 4 回目の後（20:21・1abed7cb）にもう一度流して同じ（Glob 1 件・Python 0 件） | サンドボックスの守りを確かめる項目なので `!` で代えない（plan-writing-rules.md「実施者の区別」）。秘密のファイルは読まない（場所の中の数だけを見る） |

## 画面確認
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| - | - | 理由: 画面（frontend/src）を変えない | - | - | - | - |

結論: Claude の 2 件とも OK。Human の項目なし
