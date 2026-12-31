# I835 手動テスト: 開いている Dependabot の PR 12 本の中身を確かめ、マージするか引き継いで閉じる

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| TC-M1 | マージした PR ごとに `gh pr view <番号> --json state,mergedAt,statusCheckRollup` と、`pr-base-sync.sh dependabot <番号>` の最後の実行の結果を見る | `state` が `MERGED`。全部のチェックが `SUCCESS`（`SKIPPED` は可）。マージの直前の `dependabot` の実行が exit 0（最新の develop を取り込んだ CI が緑）。#817 と #821 は、両方 `MERGED` か、両方 `MERGED` でない | Claude |  | AC2・AC3 |
| TC-M2 | 閉じた PR ごとに `gh pr view <番号> --json state,comments` を、行き先のイシューごとに `gh issue view <番号> --json state,comments` を見る | PR は `CLOSED` で、行き先の `#<番号>` を書いたコメントがある。行き先のイシューは `OPEN` で、コメントに PR の番号がある（#790 に #818・#820・#846、#789 に #819、#791 に #825、#560 に #827、新しいイシューに #826） | Claude |  | AC4 |
| TC-M3 | `gh pr list --author app/dependabot --state open --json number,title` の結果と、`docs/reviews/open/I835_review.md`「## 仕分けの表」を突き合わせる | 一覧に #816〜#827 と、その置き換えの PR が 1 本も無い。表は 12 行で、中身・区分・CI・行き先の欄がどの行も、マージした行は「変更点の確かめ」の欄も埋まっている | Claude |  | AC1・AC5。この後に新しく届いた別の版上げの PR は数えない |
| TC-M4 | #817・#821 のマージの後、develop を取り込んだこのブランチで、`e2e/package.json` が 1.66.0・e2e のイメージが v1.66.1 であることを見てから `docker compose run --rm --no-deps -T e2e sh -c "npm install && npx playwright install chromium webkit && npx playwright --version && npx playwright screenshot about:blank /tmp/check.png && npx playwright screenshot -b webkit about:blank /tmp/check-webkit.png && ls -l /tmp/check.png /tmp/check-webkit.png"` を流す | exit 0。`Version 1.66.0` が出て、chromium と WebKit が実際に起動して撮った 2 つの画像が 1 バイト以上で表示される | Claude | OK（12-29）: exit 0・`Version 1.66.0`・chromium 4254 バイト・WebKit 5336 バイト。版は `e2e/package.json` 1.66.0・イメージ v1.66.1 | R3。CI の E2E はこのイメージを使わないので、コンテナの側をここで見る。両方マージしなかったときは「対象なし」と書く |

## 画面確認
理由: `frontend/src` を変えない。

結論:
