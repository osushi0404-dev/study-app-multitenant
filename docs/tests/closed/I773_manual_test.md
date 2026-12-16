# I773 手動テスト: ハーネスの見直し: 今のモデルには要らない支えを点検し、測ってから減らす

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `git diff --name-only origin/develop...HEAD` を見る | 出力に `.claude/settings.json`・`.claude/settings.local.json`・`scripts/claude/hooks/`・`.claude/hooks/`・`.github/` で始まる行が 1 つも無い（AC2） | Claude | OK（2026-12-17 test-gate・HEAD 時点の差分 13 ファイルに守りのファイルは 0 件） |  |
| 2 | 変えたファイル（plan-issue・implement・retro の SKILL.md・review-rules.md・plan-writing-rules.md）の差分で足した行から、バッククォートで囲んだパス（`docs/`・`.claude/`・`scripts/` で始まるもの）を抜き出し、`test -e` で確かめる | すべて実在する（存在しないパスの一覧が空） | Claude | OK（足した行のパス 6 件〔plan-writing-rules.md・pre-commit.md・dependency-audit.md・.claude/skills/・.claude/agents/・scripts/claude/〕がすべて実在） |  |
| 3 | plan-issue・implement から消した確認の項目を 1 つずつ、`.claude/agents/plan-reviewer.md`・`.claude/agents/code-reviewer.md` の P1〜P9、`docs/runbooks/plan-writing-rules.md`・`docs/runbooks/pre-commit.md`・`docs/runbooks/dependency-audit.md`、`.github/workflows/ci.yml`・`.github/workflows/dependency-audit.yml`・`.pre-commit-config.yaml` から探す | 消した項目のすべてが、どれかの観点・節・CI の手順にある（無いものは、読む側が無いことを grep で確かめた決まりだけで、レビュー文書の照合の表に理由がある）（AC4） | Claude | OK（照合の表〔レビュー文書〕の全行に残っている場所がある。読む側の確かめの rg は 0 件・exit 1） | 読む側の確かめ: `rg -n -e "セキュリティ影響なし" -e "影響なし」と明記" .claude/agents scripts/claude docs/runbooks` が 0 件（exit 1） |
| 4 | `docs/plans/open/plan_I773.md` の 4-1 の表を読む | S1〜S25 のすべてに処遇があり、「残す」の行に無かったら困ることと使う場面がある。行き先が「後続 A」「#641」「#786」の行は、9 の「後に回す項目」の表に行がある（AC1・AC6） | Claude | OK（S1〜S25 の 25 行すべてに処遇、「残す」の行に理由。行き先が後続 A・#641・#786 の 10 行は 9 の表に行がある） |  |

## 画面確認
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| ― | ― | 理由: frontend/src を変えない | ― | ― | ― | ― |

結論: OK
