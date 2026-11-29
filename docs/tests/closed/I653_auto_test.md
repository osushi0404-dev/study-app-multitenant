# I653 自動テスト: 勉強用の 25 問の選択肢の記号の二重を直す

コードを変えないので pytest・Jest・E2E は足さない（CI が既存の分を流す）。手順書の文言だけを下の決定論ゲートで確かめる（review-gate で 1 回流す。常設のテストにはしない・計画書 6）。

結果:
- backend: 対象外（コードの変更なし）
- frontend: 対象外（コードの変更なし）
- 決定論ゲート: TC-01〜TC-04 とも exit 0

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

## 実行記録
| 日時 | コマンド | 終了コード | 場所 |
|---|---|---|---|
| 2026-11-29 19:10 | 決定論ゲートの 4 行（TC-01〜TC-04） | 4 行とも 0 | review-gate（`docs/reviews/I653_code_review_20261129_1910.md`・REVIEWED_COMMIT 99993009） |
| 2026-11-29 19:10 | CI（pytest・Jest・E2E ほか） | 成功（`CI_WAIT: OK`） | review-gate |

## 再発防止記録（fix-loop・2026-11-29）
- なぜ失敗したか: retro で作った `docs/reviews/backlog/I653.md` の見出しの説明の行が `- F3（…` と `- F` で始まり、`scripts/claude/tests/test_i202_ledger_cleanup.sh` の D3（一覧の `^- F` の行はすべて指摘の行の形）に外れた（CI の Harness Tests・run 46253686313）
- 何を変えたか: 説明の行の書き出しを `- 番号 F3（…` にした（指摘の行の形は変えない）
- セキュリティ上の考慮点: なし（記録の書き方だけ）
- 次回どう防ぐか: D3 が CI で毎回確かめるので、検査の追加は要らない。一覧の見出しに説明の行を足すときは `- F` で始めない
- 確かめた結果: `bash scripts/claude/tests/test_i202_ledger_cleanup.sh` → pass=161 fail=0（手元・2026-11-29）
