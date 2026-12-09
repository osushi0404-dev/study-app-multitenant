# I727 計画書: CI のハーネスのテストを複数のジョブに分けて同時に流し、待ち時間を短くする

## 基本情報
- **計画書ID**: plan_I727
- **関連イシュー**: #727
- **Draft PR**: #728
- **作成根拠資料**: docs/issues/open/I727.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I727_review.md
- **作成日**: 2026-12-09

## 1. 背景/目的
- CI 1 回の時間は Harness Tests（約 15 分）で決まり、1 イシューで CI は 4〜5 回走るため、CI の待ちだけで 1 時間前後かかっている。Harness Tests を 4 つのジョブに分けて同時に流し、CI 1 回を Backend Tests（約 5.5 分）程度まで縮める。料金は 0 のまま（ユーザーの条件）

### 調査結果
**原因の概要**: ハーネスのテスト 71 本を 1 つのジョブで 1 本ずつ順に流しているので、テストの合計時間がそのまま CI の時間になっている。

**詳細**:
1. `scripts/claude/tests/run-all.sh:43-53` が `test_*.sh` を順に流す。これを `.github/workflows/ci.yml` の `harness-tests` ジョブが 1 本で呼ぶ（I712 の PR の CI で「Run harness tests」が約 15 分 14 秒）
2. 1 本ずつの所要（2026-12-09・手元の WSL で実測。イシューのコメント #issuecomment-7543218770）: 71 本・合計約 29 分。うち `test_guard_corpus_diff.sh` の約 14 分は、作業記録が無い CI では SKIP する（`scripts/claude/tests/guard_corpus_diff.py:219`）。CI で流れる分は手元で約 14.5 分で、CI の約 15 分とほぼ同じ
3. 30 秒以上のテストは 8 本（`test_i197_adversarial_process.sh` 約 130 秒・`test_guard_bash_oracle.sh` 約 105 秒・`test_pretooluse_guard_matrix.sh` 約 90 秒・`test_pretooluse_container_guard.sh` 約 73 秒・`test_i202_ledger_cleanup.sh` 約 54 秒・`test_i600_git_docker_configs.sh` 約 51 秒・`test_i193_official_flow.sh` 約 43 秒・`test_sessionstart_context.sh` 約 42 秒）。ほかは中央値 2 秒
4. 分け方の試算（実測の時間で）:
   - ファイル名の順に i 番目を i mod 4 の組へ: 組ごと 225・182・134・334 秒（一番遅い組で 5.6 分。偏る）
   - 上の 8 本にだけ重みを付け、ほかを 2 秒として、重い順に一番軽い組へ入れる（LPT）: 4 組で 217〜222 秒（約 3.7 分）・3 組で 290〜295 秒（約 4.9 分）
   - ファイルの大きさを重みにする: 4 組で 135〜325 秒（相関が弱く使えない）
5. **Claude の CI 待ちがジョブ名を写して待つ**: `scripts/claude/code-review.sh:222-231` の `expected_ci_jobs()` は ci.yml の `jobs.<id>.name` をそのまま読み、`wait_ci()`（同 :243-）が同じ名前の check が出そろうまで待つ。matrix にすると check の名前は `Harness Tests (1)` などになり、式を書いた name は `${{ matrix.shard }}` のまま読まれるので、待ちが時間切れになる。さらに審査の入口は BASE の写しで動く（`docs/runbooks/review-rules.md:88`・I593）ので、`expected_ci_jobs()` を直してもこの PR の review-gate には効かない。→ matrix を使わず、名前を書いた 4 つのジョブにする
6. **YAML のアンカー**: GitHub Actions はワークフローの YAML のアンカー（`&`）とエイリアス（`*`）を使える（公式「Reusing workflow configurations」https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations ・"You can use YAML anchors and aliases to reduce repetition in your workflows."）。マージキー（`<<:`）は記述が無いので使わない。4 つのジョブの `steps` を 1 つのアンカーにし、組の番号はジョブごとの `env` で渡す
7. **同時に動くジョブの上限**: GitHub Free の標準の実行環境は 20（公式 https://docs.github.com/en/actions/reference/limits の表 "Standard GitHub-hosted runner | Free | 20"）。分けた後は 1 回の push で ci.yml 11（7＋4）＋e2e 1 の 12。まとめのジョブは 4 つが終わってから動く。2 つのワークツリーがほぼ同時に push すると 24 になり、超えた分は順番待ちになる（料金は増えない）
8. **料金**: リポジトリは公開（`gh repo view` で `PUBLIC`）。公開リポジトリの標準の実行環境は無料（GitHub「about billing for GitHub Actions」）。`runs-on: ubuntu-latest` のままにする
9. **ブランチ保護**: 必須の check に `Harness Tests` がある（`docs/runbooks/branch-protection-setup.md:88`）。名前は `jobs.<id>.name`。分けた 4 つの結果をまとめるジョブを `Harness Tests` の名前で置けば、ブランチ保護の設定は変えなくてよい
10. **ci.yml の形を読む既存のテスト**: `scripts/claude/tests/test_i204_tool_sync.sh:86-160`（C の節。`jobs.harness-tests` の steps を読み、最後の step が `bash scripts/claude/tests/run-all.sh` と完全一致かを見る）→ 直す。`test_i182_secret_gates.sh`（C1〜C4: detect-secrets・PR の宛先・権限）・`test_i213_dependabot.sh`（W1: uses の SHA 固定。エイリアスは同じ中身なので変わらない）・`test_i109_dependency_audit.sh`（画面のジョブの npm audit）は Harness のジョブを見ないので変わらない
11. **待ちの上限**: `scripts/claude/code-review.sh:234-236` の 1980 秒は「Harness Tests の `timeout-minutes: 30`＋3 分」。分けた各ジョブも `timeout-minutes: 30` のままにするので値は変えず、コメントの名前だけ直す
12. 道具: `bash scripts/claude/tests/check-tools.sh` は OK（python3・PyYAML・uv は今の道具のまま。新しい道具は無い）

## 2. 受け入れ条件
- [ ] AC1: PR の CI で、ハーネスのテストが 4 つのジョブ（`Harness Tests 1/4`〜`Harness Tests 4/4`）に分かれて同時に流れる
- [ ] AC2: どんなテストの一覧でも、4 つ（一般に N 個）の組を合わせると、全部の `test_*.sh` がちょうど 1 回ずつ流れる。テストを足しても消しても、重みの一覧に無いテストがあっても、取りこぼし・二重の実行が出ない
- [ ] AC3: `Harness Tests` という名前の check が残り、分けたジョブの 1 つでも失敗・取り消し・飛ばしになると失敗になる（全部成功のときだけ成功）。ブランチ保護の設定を変えずにマージを止められる
- [ ] AC4: 組の指定が壊れている（番号が 0・N より大きい・形が違う・ファイルの指定と一緒に渡す）と、テストを流さずに失敗する。ci.yml の 4 つのジョブの組の番号が 1/N〜N/N をちょうど 1 回ずつ持たないとき（ジョブを消した・番号を重ねた）と、まとめのジョブが分けたジョブを全部待たないとき・`if: always()` が無いときは、新しいテストが CI で落ちる
- [ ] AC5: Harness Tests の部分（分けた 4 つのうち一番遅いジョブ）が、マージ前のこの PR の CI の実測で 6 分以内
- [ ] AC6: 料金がかかる実行環境を使わない（全部のジョブの `runs-on` が `ubuntu-latest`）
- [ ] AC7: Claude の CI 待ち（`code-review.sh` の `wait_ci`）が、この PR でそのまま（直さずに）全部のジョブの終わりを待てる

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし
- Config/Infra: `.github/workflows/ci.yml`（Harness Tests のジョブの形）。ブランチ保護の設定は変えない。ハーネスのテストの流し方（`scripts/claude/tests/run-all.sh` にオプションを足す。引数なし・ファイル指定の今の使い方は変えない）

## 4. 変更点一覧（具体）

### 修正アプローチ
- テストを重みで 4 つの組に分ける処理を `run-all.sh` に足し、ci.yml で名前を書いた 4 つのジョブがそれぞれ 1 組を流す。4 つの結果は `Harness Tests` の名前のまとめのジョブで 1 つにする。matrix は使わない（調査結果 5）

- **4-1. 組分けの処理（新規 `scripts/claude/tests/shard.py`）**: 何を達成するか — 同じ入力なら必ず同じ分け方になり、全部のテストがちょうど 1 つの組に入る
  - 入力: `--weights <ファイル>`・`K`・`N`・テストのファイルの一覧。出力: K 番目の組のファイルを、入力の順のまま 1 行ずつ
  - 分け方: 重み（一覧に無いファイルは既定の 2 秒）の大きい順（同じ重みはファイル名の順）に、今の合計が一番小さい組（同じなら番号の小さい組）へ入れる（LPT）。乱数・時刻を使わない
  - 重みの一覧が無い・読めないときは、全部を既定の重みで分けて標準エラーに 1 行出す（分け方の正しさは変わらず、偏るだけ）。一覧にあって実在しないファイルは無視する
  - K・N の形が違う（整数でない・1 ≤ K ≤ N でない）ときは exit 2
- **4-2. 重みの一覧（新規 `scripts/claude/tests/shard-weights.txt`）**: 調査結果 3 の 8 本だけを `<秒> <ファイル名>` で書く。冒頭のコメントに「速さのためだけの目安。違っても正しさは変わらない・CI のログの『遅いテスト』で見直す」と書く
- **4-3. `scripts/claude/tests/run-all.sh` に `--shard K/N`**: 何を達成するか — CI の各ジョブが自分の組だけを流し、どの組を流したかがログで分かる
  - `--shard K/N` を最初の引数で受ける。形は `^[1-9][0-9]*/[1-9][0-9]*$`・K ≤ N。違えば `⛔` を出してテストを流さずに exit 1。ファイルの指定と一緒には使えない（exit 1）
  - `TEST_DIR` の `test_*.sh` の一覧を `shard.py`（重みは `scripts/claude/tests/shard-weights.txt`）に渡して、その組だけを流す。組が空（テストが N 本より少ない）なら、何も流さずに `run-all: shard K/N は 0 本` を出して exit 0（ほかの組が全部を流すため）
  - 先頭に `run-all: shard K/N（M 本）` を出す。最後に、流したテストのうち遅い順の 5 本を秒で出す（重みの見直し用。`--shard` の無いときも出す）
  - uv の流し直し（`exec uv run … "$@"`）は引数をそのまま渡すので変えない
- **4-4. `.github/workflows/ci.yml`**: 何を達成するか — 4 つが同時に流れ、必須の check の名前 `Harness Tests` は今のまま
  - `harness-tests-1`〜`harness-tests-4`: name は `Harness Tests 1/4`〜`Harness Tests 4/4`、`runs-on: ubuntu-latest`・`timeout-minutes: 30`・`env: HARNESS_SHARD: "k/4"`。steps は `harness-tests-1` に `&harness_steps` のアンカーで書き、ほかは `steps: *harness_steps`。steps の中身は今と同じ（checkout の `fetch-depth: 0`・setup-uv の `version-file`・git の名義）で、最後だけ `bash scripts/claude/tests/run-all.sh --shard "$HARNESS_SHARD"`
  - `harness-tests`（name `Harness Tests`）: `needs: [harness-tests-1, harness-tests-2, harness-tests-3, harness-tests-4]`・`if: always()`・`runs-on: ubuntu-latest`・`timeout-minutes: 5`。step は 1 つで、`env: RESULTS: ${{ join(needs.*.result, ' ') }}` を受け、空なら失敗・1 つでも `success` 以外（failure・cancelled・skipped）なら `::error::` を出して失敗。checkout しない（コードを読まない）
  - 権限は最上位の `contents: read` のまま。ジョブに `permissions`・secrets を足さない
- **4-5. `scripts/claude/tests/test_i204_tool_sync.sh` の C の節**: 何を達成するか — 分けた全部のジョブで「版の正だけを読む」を今までどおり確かめる
  - `jobs.harness-tests` の steps の代わりに、id が `harness-tests-<数字>` の全部のジョブを見る（1 つも無ければ不合格）。最後の step は `bash scripts/claude/tests/run-all.sh --shard "$HARNESS_SHARD"` と完全一致。写しを作る `ci_mut` は、PyYAML で読んだ後に `harness-tests-1` の steps を書き換えて書き出す（PyYAML はエイリアスを同じ物として読むので全部のジョブに効き、書き出すときもアンカーとエイリアスで出る）。実装で、書き出した写しで FG-C が全部不合格になることを確かめる
- **4-6. 新規 `scripts/claude/tests/test_i727_harness_shard.sh`**: 何を達成するか — AC2・AC3・AC4 を CI で毎回確かめる（4-7 の TC）
- **4-7. `scripts/claude/code-review.sh:234-236` のコメント**: 「Harness Tests」を「Harness Tests の分けた各ジョブ（`Harness Tests 1/4` など・それぞれ timeout-minutes: 30）」に直す。値（1980）と処理は変えない
- **4-8. `docs/runbooks/branch-protection-setup.md:93`**: `Harness Tests` は分けた 4 つのジョブ（`Harness Tests 1/4`〜`4/4`）の結果をまとめるジョブで、必須にするのはこの 1 つだけ（分けたジョブは必須にしない。組の数を変えても設定を変えずに済む）と書く
- **4-9. `docs/runbooks/onboarding.md:76` の近く**: `run-all.sh --shard K/N`（CI と同じ組だけを流す）の 1 行を足す

## 5. 実装手順（ステップ）
1. `shard.py`・`shard-weights.txt`・`run-all.sh` の `--shard`（4-1〜4-3）→ TC-01〜TC-04
2. `test_i727_harness_shard.sh`（4-6）。ステップ 1 の後 → TC-01〜TC-07
3. ci.yml（4-4）と `test_i204_tool_sync.sh`（4-5）。同じコミットにする（片方だけだと C の節が落ちる）。ステップ 1 の後 → TC-05〜TC-08
4. `code-review.sh` のコメント・手順書（4-7〜4-9）。ステップ 3 と並行してよい
5. push して、この PR の CI で AC1・AC5・AC7 を実測する（未知のリスク: アンカーの読み込み・同時に動く数・組の時間）。6 分を超えたら、重みを CI のログの「遅いテスト」で直して測り直す（N は変えない。変えるなら計画変更記録） → 手動テスト 1〜3

## 6. テスト計画
### 自動
- 新規 `scripts/claude/tests/test_i727_harness_shard.sh`（CI の Harness Tests で毎回流れる。決定論ゲートにも置く）。TC は `docs/tests/open/I727_auto_test.md`
- 既存 `test_i204_tool_sync.sh`（C の節を直す）・`test_i182_secret_gates.sh`・`test_i213_dependabot.sh` が通ること（CI）
- テストのレベル: シェルのテスト（ダミーのテストのフォルダ・ci.yml の写し）。本物の CI の動きは手動テスト（PR の CI の観測）
### 手動
- PR の CI のジョブ一覧・時間・`Harness Tests` の結果・Claude の CI 待ちの結果を `gh` で観測する（Claude）。`docs/tests/open/I727_manual_test.md`

## 7. ロールバック
- この PR のコミットを revert する（ci.yml・run-all.sh・テストが前の形に戻る）。ブランチ保護の設定は変えていないので戻す物は無い

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: まとめのジョブの条件を誤り、分けたジョブが落ちても `Harness Tests` が成功（または飛ばし）になってマージが通る | `if: always()` と `needs.*.result` の全部 `success` を求める。TC-06（まとめの step を結果の組み合わせで実際に流す）・TC-05（`if: always()`・needs の全部）を失敗の注入つきで CI に置く | 回避 |
| R2: ジョブを消した・組の番号を重ねたことに気づかず、一部のテストが流れなくなる | TC-05 が ci.yml の組の番号が 1/N〜N/N をちょうど 1 回ずつ持つことを確かめる。`run-all.sh` は K > N を止める（TC-03） | 回避 |
| R3: 組分けの不具合でテストが取りこぼされる・二重に流れる | TC-01（いろいろな一覧・N で全部の組を合わせると元の一覧にちょうど一致）・TC-02（run-all を通した実際の実行で、各ダミーのテストがちょうど 1 回動く）。分け方は決定的（乱数なし） | 回避 |
| R4: 順に流すことに頼るテスト（前のテストの残した物を使う）が、組を分けると落ちる | 各ジョブは別のマシンで、テストは今も 1 本ずつ別の bash で動く。この PR の CI で 4 組とも通ることを確かめる（手動テスト 1） | 回避 |
| R5: 同時に動くジョブの上限（20）を超え、2 つのワークツリーがほぼ同時に push すると一部が順番待ちになる | 料金は増えず、待つだけ。N=4 にとどめる（調査結果 7） | 受け入れ |
| R6: 重みの一覧が古くなり、組の時間が偏る | 一覧は速さの目安だけで正しさに関わらない。run-all が遅い 5 本を毎回出すので、CI のログで見直せる | 受け入れ |
| R7: Claude の CI 待ちが分けたジョブの名前を待てない | matrix にせず名前を書いたジョブにする（調査結果 5）。手動テスト 3 で、この PR の review-gate の `CI_WAIT: OK` を観測する | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 料金が 0 のまま（公開リポジトリの標準の実行環境・`ubuntu-latest`）。他社の実行環境・larger runners は使わない（イシューの「含まない」・ユーザーの条件）
- ブランチ保護の必須の check の名前 `Harness Tests` を保つ、まとめのジョブを置く（イシューの解決方針）
- 目標は Harness Tests の部分で 6 分以内（イシューの受け入れ条件）
- grill-me ではユーザーに聞くことは無かった（イシューのコメント・2026-12-09）
Claude が決めた（技術的な選択と理由。要件・基本設計・UI/UX の仮定は無い）:
- matrix でなく名前を書いた 4 つのジョブ＋YAML のアンカー — matrix は Claude の CI 待ちの名前の照合を壊し、直しても BASE の写しで動く審査には効かない（調査結果 5）。アンカーは公式に使える（調査結果 6）。マージキーは記述が無いので使わない
- N=4 — 試算で 4 組が約 3.7 分（6 分に余裕）。3 組は約 4.9 分で余裕が小さい。5 組以上は同時に動く数を増やす割に縮まない（調査結果 4・7）
- LPT と重みの一覧（8 本だけ） — mod の分け方は 5.6 分に偏り、大きさの重みは相関が弱い（調査結果 4）。全部のテストの時間を書くと保守が重いので、30 秒以上の 8 本だけにする
- 組分けを Python（`shard.py`）にする — bash で重みの並べ替えと貪欲の割り当てを書くより読みやすく、テストしやすい。run-all は uv の環境の python3 で動く
- 分けた各ジョブの `timeout-minutes: 30` を変えない — `code-review.sh` の待ちの上限 1980 秒の根拠（調査結果 11）を変えずに済む
- まとめのジョブの判定は ci.yml の中の短いシェル（`RESULTS`）— 別のスクリプトにすると checkout が要る。TC-06 は ci.yml からその step を取り出して実際に流す
- R5（順番待ち）を受け入れにした根拠は、イシュー本文の解決方針の「同時に動かせるジョブの数の上限…超えた分は待ちになる（料金は増えない）。分ける数はこれも考えて決める」。データを失わず、ほかのワークツリーの CI は待つだけ（料金・結果は変わらない）
- TC-07 は既存の `test_i204_tool_sync.sh` そのもので、新しいテストの中からは呼ばない（二重に流さない）。新しいテストは TC-02〜TC-04 で `run-all.sh` をダミーの `TEST_DIR` で何度か呼ぶので数十秒かかりうる。手順 5 の実測で 30 秒以上なら重みの一覧に足す
- 遅い 5 本の表示を run-all に足す — 重みの見直し（R6）のため。表示だけで判定は変えない
- 入力の検証: `--shard` の値は正規表現と大小で確かめ、外れたら流さない（4-3）。セキュリティ影響: ワークフローに secrets・`pull_request_target`・権限の拡大・`detect-secrets` の SKIP を足さない（`docs/runbooks/review-rules.md`「GitHub から復旧できない変更のレビュー観点」）。依存の追加なし。アプリのコードの変更なし
- P3/P5/P8 影響なし（DB・外部 API・新しいインフラなし。料金 0）。P6 影響なし（画面なし）。P9 影響なし（個人情報を扱わない）
- 一覧 docs/reviews/backlog/I211.md F1（run-all の相対パス）: 残す — ファイルの指定の扱いで、この変更（`--shard`）と別
- 一覧 docs/reviews/backlog/I211.md F2（run-all の VIRTUAL_ENV の判定）: 残す — uv の環境の判定で、この変更と別
- 一覧 docs/reviews/backlog/I610.md F3（run-all の UV_CACHE_DIR）: 残す — キャッシュの置き場で、この変更と別
- 一覧 docs/reviews/backlog/I211.md F5・I204.md F4（test_i204 の別の節）: 残す — C の節以外で、この変更と別
- 一覧 docs/reviews/backlog/I493.md F4（ci.yml の API Types の失敗の注入）: 残す — 別のジョブ
- 一覧 docs/reviews/backlog/I546.md F10（branch-protection-setup.md の E2E）: 残す — E2E の必須化の話で、この変更と別
- 一覧 code-review.sh の各行（I206 F4・I207 F6/F7・I208 F2/F5・I212 F2/F3/F4/F6・I227 F1/F2/F4/F5/R1・I512 F2/F3/F6/F14/F15・I547 F5・I593 F2/F4）: 残す — この PR はコメント 1 か所だけで、判定の処理を触らない
- 一覧 FILE=- の行（I223 B1〜B4・I224 F9）: 残す — bot の停止・別イシューの測定で、この変更と別
Danger Ops（有無。有りのときは 影響範囲・代替案・ロールバック・実行コマンド を書く。条件と手順は docs/runbooks/danger-ops.md）:
- 無（ワークフローの変更は PR の時点で動くが、secrets・権限を足さない。ブランチ保護の設定は変えない）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| なし | なし | 範囲はイシューのとおりで、後に回すものは無い（Backend Tests の高速化・実行環境の乗り換えはイシューの「含まない」で、要るかは分けた後の実測で retro が決める） |

## 12. コスト・保守見積もり
- 料金: 0（公開リポジトリの標準の実行環境。ジョブが増えても無料・調査結果 8）
- 保守: 重みの一覧（8 行）を、テストが大きく遅くなったときだけ CI のログを見て直す。直さなくても正しさは変わらない。組の数を変えるときは ci.yml のジョブと `needs` を足し引きし、TC-05 が食い違いを止める

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 2 | 読んで可 | 分けたジョブの 1 つが failure・cancelled・skipped のとき、まとめのジョブ `Harness Tests` が失敗する（TC-06 が ci.yml の本物の step を結果の組み合わせごとに流し、`if: always()` と needs の全部を TC-05 が見る。TC-06・TC-05 が本当にそれを確かめているか） |
| V2 | 1 | 読んで可 | どんな一覧・N・重みでも、全部の組を合わせると全部のテストがちょうど 1 回ずつになる（TC-01・TC-02。重みの一覧が無い・一覧に無いテスト・N がテストの数より多い場合を含むか） |
| V3 | 3 | 読んで可 | ci.yml の分けたジョブが 1/N〜N/N を欠けず重ならず持ち、まとめのジョブが全部を待つことを TC-05 が止める（ジョブを消す・番号を重ねる・needs を減らす写しで落ちるか） |
| V4 | 3 | 読んで可 | ワークフローの変更で secrets・`pull_request_target`・権限の拡大・`detect-secrets` の SKIP が足されていない（`test_i182_secret_gates.sh` の C1〜C4 と差分を読む） |
| V5 | 1 | 実験必須 | この PR の CI で、4 つの分けたジョブと `Harness Tests` が実際に動き、一番遅い分けたジョブが 6 分以内で、Claude の CI 待ちが `CI_WAIT: OK` を出す（本物の GitHub でしか観測できない）。実験: `gh run view 48254215915 --json jobs`（読み取りだけ）で 5 つのジョブの conclusion と startedAt・completedAt を取り、手動テスト 1〜4 の実結果（`docs/tests/open/I727_manual_test.md`・run 48254215915）と突き合わせる |

## 計画変更記録
- 2026-12-09 plan-review: 計画書の記載: 4-5 の `ci_mut` の書き方・R5 の根拠・TC-07 の流し方が無い → 採った方法: 4-5 に「読んで書き換えて書き出す・FG-C の全部の不合格を確かめる」、9 に R5 の根拠と TC-07 を新しいテストから呼ばないこと・新しいテストの重みを実測で決めることを追記 — 理由: 計画レビューの Warning 3 件への対応（追記だけ）。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は変えない）
- 2026-12-09 review-gate: 計画書の記載: V5「手動テスト 1〜3 の記録を読む」 → 採った方法: V5 に実験のコマンド（`gh run view 48254215915 --json jobs`）と突き合わせる記録（手動テスト 1〜4 の実結果）を書いた。確かめ方は実験必須のまま — 理由: 敵対的レビューの 1 周目で、手動テストの実結果が空で実験の当てが無く V5 が未実施になったため（記録の直しだけ）。計画レビューのやり直し: 不要

## レビュー結果
- [20261209_1627 判定: ✅ 完了](../../reviews/closed/I727_plan_review_20261209_1627.md)

## セキュリティレビュー結果

**実施日**: 2026-12-09

対象: バックエンド・フロントエンドのコード変更なし。変更は `.github/workflows/ci.yml`（PR で動くワークフロー）と `scripts/claude/tests/`（CI の中で動くテストの道具）。読んだもの: `.github/workflows/ci.yml`・`scripts/claude/tests/run-all.sh`・`docs/runbooks/review-rules.md`「GitHub から復旧できない変更のレビュー観点（I182）」

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | 認証・認可 | 新しいジョブ（分けた 4 つ・まとめの 1 つ）に権限を足すと、PR 側のコードが書き込みの権限で動く | 禁止: ジョブに `permissions` を足さない（最上位の `contents: read` のまま）。`pull_request_target` を足さない。既存の `test_i182_secret_gates.sh` C3・C4 が CI で止める |
| Low | 機密情報 | 新しいジョブに secrets を渡すと、PR のコード（テスト）が読める | 禁止: `secrets.*`・`env` への秘密の値を書かない。まとめのジョブは checkout せず、コードを動かさない |
| Low | OWASP Top 10（インジェクション） | `${{ … }}` の式を `run:` の中に直に書くと、値がシェルの文として解釈される（スクリプトの差し込み） | 必須: まとめのジョブの結果は `env: RESULTS: ${{ join(needs.*.result, ' ') }}` で渡し、`run:` では `"$RESULTS"` として読む。組の番号も `env: HARNESS_SHARD` の固定の文字列で渡し、`"$HARNESS_SHARD"` と引用して使う。`needs.*.result` は GitHub が決める値（success・failure・cancelled・skipped）だけで、利用者の入力を含まない |
| Low | 入力検証 | `--shard` の値が壊れていると、テストを流さずに成功したように見える | 必須: `run-all.sh` が形（`^[1-9][0-9]*/[1-9][0-9]*$`）と大小（K ≤ N）を確かめ、外れたら流さずに exit 1（4-3・TC-03） |
| Low | セキュリティ設定ミス | まとめのジョブが分けたジョブの失敗を見逃すと、壊れたハーネスがマージされる | 必須: `if: always()`＋全部 `success` の判定（R1・TC-05・TC-06） |

ファイル操作・外部通信・依存ライブラリ: なし（新しい依存を足さない。`shard.py` は標準ライブラリだけで、リポジトリの中の重みの一覧だけを読む）。マルチテナント: なし（アプリのデータに触れない）

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | PR のワークフロー（ci.yml の新しいジョブ） | PR を出せる人（公開リポジトリ・フォークからの PR を含む） | PR で ci.yml を書き換え、新しいジョブに書き込みの権限・secrets を付けて動かす | 最上位の `contents: read`・secrets を使わない・`pull_request` だけ（フォークの PR には GitHub が secrets を渡さない） | Yes: 既存の `test_i182_secret_gates.sh` C1〜C4 | No | 今までと同じ（このイシューで広げない） | Low |
| 2 | まとめのジョブ `Harness Tests` | PR を出せる人 | 分けたジョブの 1 つを落とした（または飛ばした）まま、`Harness Tests` を成功にしてマージを通す | 4 つ全部が success のときだけ成功・`if: always()` で必ず動く | Yes: TC-05・TC-06（失敗の注入つき） | Yes: 手動テスト 1（本物の CI で 5 つが動く） | PR で ci.yml ごと書き換えれば判定は変えられる（今の Harness Tests も同じ）。ワークフローの変更はレビュー（review-rules の I182 の観点）と CODEOWNERS で見る | Low |
| 3 | `run-all.sh --shard` | CI（PR のコード） | 組の指定を壊して、テストを 0 本しか流さずに成功させる | 形と大小を確かめて流さずに失敗。ci.yml の組が 1/N〜N/N を欠けず重ならず持つ | Yes: TC-03・TC-05 | No | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 0件 | 0件 |
| Low     | 5件 | 3件 |

### 残余リスク処遇
（retro 段階で決定する）
