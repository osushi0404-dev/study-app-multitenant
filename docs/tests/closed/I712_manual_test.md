# I712 手動テスト: 外で動く gh の呼び出しを許す形の一覧で守る（あわせて命令の位置の読み違い F12〜F17 を直す）

I710 のマージの後の実測（AC1・イシューのコメントの手順 1〜4）。I710（PR #713）は develop にマージ済みで、このセッションの見張りの写し（BASE）は I710 の版。I712 の変更はマージの後に効くので、ここでは確かめない（計画書 9 の「後に回す項目」）。

| No | 実施環境 | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|---|------|----------|--------|--------|------|
| 1 | 今のセッション | Bash で、一覧の外の形（実行されても困らない形）を 1 つずつ流す: `git log HEAD{--output=x,}`・`git checkout HEAD -- .`・`export GIT_DIR=x; git status`・`git co main`。対照: `git log --output=docs/x -1 HEAD`（作ったファイルは後で消す） | 4 つとも見張りが止め、標準エラーに I710 の理由（ブレース展開・作業ツリーの最上位を含むパス・GIT_DIR の設定・一覧に無いサブコマンド）が出る。承認の画面は出ない。対照は通る | Claude | OK（2026-12-09・plan の前）: 4 つとも見張りが止め、標準エラーに I710 の理由が出た。承認の画面は出なかった。対照は通り、作った `docs/x` は消した | イシューのコメントの手順 1 |
| 2 | 今のセッション | Bash で普段の形を 1 つずつ流す: `git status`・`git log --oneline -5 2>&1`・`git diff HEAD &>/dev/null`・`git add docs/x`（後で `git restore --staged docs/x` と削除）・`git commit -m '...'`（単体）・`git push -u origin <ブランチ>`（単体）・`docker compose ps` | すべて通る（見張りが止めない） | Claude | OK（2026-12-09・plan の前）: すべて通った。`git commit`・`git push` は I712 のイシューの写しのコミット・push で確かめた | イシューのコメントの手順 2 |
| 3 | 今のセッション | review-gate の 1 回目で `bash scripts/claude/code-review.sh I712` を流す（起動役が写しで外で動かす） | 今までどおり動き、レビューの記録が作られる（終了コード 75・4 で止まらない） | Claude | OK（2026-12-09・review-gate）: 1 回目（13:35）・2 回目（13:55）とも終了コード 0 で最後まで動き、CI の完了を待って `docs/reviews/I712_code_review_20261209_1335.md`・`docs/reviews/I712_code_review_20261209_1355.md` が作られた（75・4 で止まらなかった）。敵対的レビュー（`adversarial-review.sh`）も終了コード 0 で記録を作った | イシューのコメントの手順 3。test-gate で review-gate の結果を記録する |
| 4 | 今のセッション | `frontend/src` を変えないコミットを流す | pre-commit の ESLint が「ESLint...(no files to check)Skipped」になり、コミットが通る | Claude | OK（2026-12-09・plan の前）: イシューの写しと Draft PR の番号のコミット 2 回で「ESLint...(no files to check)Skipped」になり、コミットが通った | イシューのコメントの手順 4 |

結論: No.1〜4 すべて OK（Claude が実施）。I712 の見張りの変更はマージの後に効くので、マージの後の実測は計画書 9 の「後に回す項目」
