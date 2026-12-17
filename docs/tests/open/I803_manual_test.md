# I803 手動テスト: Dependabot の PR を続けてマージするときの進め方

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| M1 | マージの後、開いている Dependabot の PR の 1 本に `bash scripts/claude/pr-base-sync.sh dependabot <番号>` を背景で流す（マージ前は入口を変えているので外で動かず 75 になる・I615） | BEHIND なら `update-branch` の後に CI 待ちの行が出て、緑なら `✅ #<番号> はマージしてよい` で exit 0。赤・DIRTY なら理由の行と exit 1 | Claude |  | マージ後の実測（close の報告で、マージ後に溜まった Dependabot の PR を進めるときに 1 本目で確かめると書く）。test-gate では「マージ前のため未実施」と記録する |

結論: OK / NG
