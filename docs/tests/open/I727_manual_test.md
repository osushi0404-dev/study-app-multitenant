# I727 手動テスト: CI のハーネスのテストを複数のジョブに分けて同時に流し、待ち時間を短くする

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | この PR（#728）の最新のコミットの CI を `gh run view <CI の run の番号> --json jobs` で見る | `Harness Tests 1/4`〜`Harness Tests 4/4` の 4 つと `Harness Tests` が出て、5 つとも conclusion が `success`。4 つの分けたジョブの startedAt の差が 1 分以内（同時に流れている）。各ジョブのログの先頭に `run-all: shard K/4（M 本）` があり、4 つの M の合計が `scripts/claude/tests/test_*.sh` の本数と同じ | Claude |  | AC1・R4 |
| 2 | 1 と同じ run の、4 つの分けたジョブの startedAt と completedAt の差を見る | 一番長いジョブが 6 分（360 秒）以内。4 つの時間と CI 全体（一番遅いジョブ）の時間を記録する | Claude |  | AC5。超えたら計画の手順 5（重みを直して測り直す） |
| 3 | review-gate の CI 待ちの結果を、review-gate の記録（`docs/reviews/open/I727_code_review_*.md`）で見る | `CI_WAIT: OK` があり、時間切れ（`CI_WAIT: TIMEOUT`）・ジョブ名を読めない（`CI_WAIT: NO_JOBS`）が無い | Claude |  | AC7・R7 |
| 4 | 1 の run の 5 つのジョブの `runs-on` のラベルを `gh api repos/{owner}/{repo}/actions/runs/<番号>/jobs` の `labels` で見る | 5 つとも `ubuntu-latest` | Claude |  | AC6 |

## 画面確認
<!-- frontend/src を変えないイシューのため対象外 -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| - | - | 対象外（frontend/src を変えない） | - | - | - | 理由: 画面の変更なし |

結論: OK / NG
