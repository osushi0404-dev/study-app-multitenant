# I653 自動テスト: 勉強用の 25 問の選択肢の記号の二重を直す

コードを変えないので pytest・Jest・E2E は足さない（CI が既存の分を流す）。手順書の文言だけを下の決定論ゲートで確かめる（review-gate で 1 回流す。常設のテストにはしない・計画書 6）。

結果:
- backend: 対象外（コードの変更なし）
- frontend: 対象外（コードの変更なし）

| TC | 内容 | 合格の条件 | FG（失敗の注入） | 実装前の実行（2026-11-29） |
|---|---|---|---|---|
| TC-01 | `worktree.md` に「選択肢の本文の先頭に記号と全角のピリオド」が無い（4-1） | exit 0 | 今の（直す前の）`worktree.md` で exit 1 になることを確かめた | exit 1（実装前のため不合格・FG を兼ねる） |
| TC-02 | `worktree.md` に「画面が解説の改行を出すのは #645 の後」が無い（4-2） | exit 0 | 同上 | exit 1（同上） |
| TC-03 | `worktree.md` に「選択肢の本文に記号を書かない」がある（4-1） | exit 0 | 今の `worktree.md` で exit 1 | exit 1（実装前のため不合格） |
| TC-04 | `worktree.md` に「直すのは #652」がある（4-2） | exit 0 | 今の `worktree.md` で exit 1 | exit 1（実装前のため不合格） |

## 決定論ゲート（自動実走）
```bash
! grep -q "選択肢の本文の先頭に記号と全角のピリオド" docs/runbooks/worktree.md
! grep -q "画面が解説の改行を出すのは #645 の後" docs/runbooks/worktree.md
grep -q "選択肢の本文に記号を書かない" docs/runbooks/worktree.md
grep -q "直すのは #652" docs/runbooks/worktree.md
```
