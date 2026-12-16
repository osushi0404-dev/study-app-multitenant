# I727 自動テスト: CI のハーネスのテストを複数のジョブに分けて同時に流し、待ち時間を短くする

実行コマンド（例）: `bash scripts/claude/tests/test_i727_harness_shard.sh`（CI の Harness Tests の分けたジョブのどれかが毎回流す）

結果:
- harness: 実装前のため未実行（2026-12-09・計画の時点。TC はすべて実装の後でないと動かない）

## 実行記録
- 2026-12-09 implement（手元・レビュー前）: `bash scripts/claude/tests/run-all.sh scripts/claude/tests/test_i727_harness_shard.sh` → exit 0（29 項目 PASS・FG を含む・約 38 秒）／`bash scripts/claude/tests/run-all.sh scripts/claude/tests/test_i204_tool_sync.sh` → exit 0
- 2026-12-09 review-gate（決定論ゲート・code-review.sh）: `python3 -m py_compile scripts/claude/tests/shard.py` → exit 0／`bash -n scripts/claude/tests/run-all.sh` → exit 0／2 つのシェルテストはレビュー前の中身のため手元では流さず CI が流す（I599）
- 2026-12-09 CI: run 48254215915（コミット 5d463ca1）・run 48255863279（コミット 58234a68）とも success。Harness Tests 1/4〜4/4 で 72 本全部 PASS（test_i727_harness_shard.sh・test_i204_tool_sync.sh を含む）
- 2026-12-09 test-gate: 手元で流し直す重いテストは無い（決定論ゲートに test-gate への委譲なし）。gate-check.sh → GATE_CHECK: OK

## テストケース
新規 `scripts/claude/tests/test_i727_harness_shard.sh` の中の項目。どれも合否は終了コード（合格=exit 0）で、失敗の注入（FG）は写し・ダミーで行い、本物のファイルを書き換えない。

| TC | 確かめること（AC） | 方法 | 期待値 | 失敗の注入（FG） |
|---|---|---|---|---|
| TC-01 | 組分けがちょうど 1 回ずつ（AC2） | `shard.py` を、ダミーのファイル名の一覧（0 本・1 本・3 本・71 本）× N=1〜6 × 重み（本物の一覧・無いファイル・一覧に無い名前だけ）で呼び、K=1〜N の出力を合わせる | 合わせた一覧を並べ替えると入力と完全に一致（重複なし・欠けなし）。壊れた K・N（0/4・5/4・1/0・a/4・-1/4）は exit 2 | `shard.py` の写しで「最後の組の最後の 1 本を出さない」「1 本を 2 つの組に出す」に書き換えると、TC-01 の判定が不合格 |
| TC-02 | run-all を通した実際の実行で、各テストがちょうど 1 回動く（AC2） | `TEST_DIR` にダミーの `test_*.sh` を 9 本（各自が記録のファイルに自分の名前を 1 行足して exit 0）置き、`run-all.sh --shard k/4` を k=1〜4 で流す | 4 回とも exit 0。記録の行は 9 行で、9 本の名前がちょうど 1 回ずつ。`--shard` 無しの `run-all.sh` でも 9 本が 1 回ずつ（今の使い方の回帰） | 組を 3 つだけ流した記録に同じ判定をかけると不合格（判定が欠けを見つける） |
| TC-03 | 壊れた組の指定はテストを流さずに失敗（AC4） | 同じダミーで `--shard` に `0/4`・`5/4`・`1/0`・`a/4`・`1/4/2`・値なし、と `--shard 1/4 <ファイル>` を渡す | どれも exit が 0 以外で、記録のファイルが作られない（1 本も流れない） | `--shard 1/1` を渡すと exit 0 で 9 本が流れる（判定が「流れた」を見分ける） |
| TC-04 | テストが組の数より少ないときの空の組（AC2） | ダミーを 2 本にして `--shard 3/4`・`4/4` | exit 0・出力に `0 本`・記録のファイルなし。1/4・2/4 で 2 本が 1 回ずつ | — （TC-01 の 1 本・3 本の場合と同じ判定で FG 済み） |
| TC-05 | ci.yml の組とまとめのジョブの形（AC1・AC3・AC4・AC6） | 本物の `.github/workflows/ci.yml` を読む: id が `harness-tests-<数字>` のジョブが 1 つ以上・それぞれの `env.HARNESS_SHARD` が 1/N〜N/N をちょうど 1 回ずつ（N はジョブの数）・name が `Harness Tests K/N`・`harness-tests` の name が `Harness Tests`・`if` が `always()`・`needs` が分けたジョブの全部と一致・全部のジョブの `runs-on` が `ubuntu-latest` | exit 0 | ci.yml の写しで、(a) `harness-tests-3` を消す (b) 2 つのジョブの `HARNESS_SHARD` を同じにする (c) `needs` から 1 つ消す (d) `if` を消す (e) `harness-tests` の name を変える (f) 1 つのジョブの `runs-on` を `ubuntu-latest-8-cores` にする、のどれも不合格 |
| TC-06 | まとめのジョブの判定（AC3） | 本物の ci.yml の `harness-tests` の step の `run` を取り出し、`RESULTS` に `success success success success`・`success failure success success`・`success cancelled success success`・`skipped success success success`・空、を入れて bash で流す | 全部 success だけ exit 0、ほかは exit 0 以外 | step の `run` を `true` に置き換えた写しで流すと、failure の組み合わせで exit 0 になり TC-06 が不合格 |
| TC-07 | 分けた全部のジョブが版の正だけを読む（AC1。既存の C の節を直したもの） | `bash scripts/claude/tests/test_i204_tool_sync.sh` | exit 0（C1 と FG-C の全部が合格） | 既存の FG-C（python のバージョン・setup-python・install の追加）が、分けたジョブの形でも不合格を出す |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i727_harness_shard.sh
bash scripts/claude/tests/test_i204_tool_sync.sh
python3 -m py_compile scripts/claude/tests/shard.py
bash -n scripts/claude/tests/run-all.sh
```
