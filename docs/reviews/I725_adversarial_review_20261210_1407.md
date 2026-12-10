# 敵対的レビュー [I725]（別プロセス・2026-12-10 14:07）

- 見た範囲: 9b595041d64fd1315fecc08d5bfa2c4eb00e5a79...43a341cad9bb17827a77b271f588971db9ab6985
- 所要時間: 68 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I725.md の「## 必ず確かめる項目」（4 項目）
- 引き継ぎ: 引き継がない（I725_adversarial_review_20261210_0901.md の REVIEWED_COMMIT 9b595041d64fd1315fecc08d5bfa2c4eb00e5a79 から HEAD までに記録の場所の外が変わった: .claude/skills/close/SKILL.md .claude/skills/implement/SKILL.md .claude/skills/plan-issue/SKILL.md CLAUDE.md backend/accounts/signup.py backend/accounts/tests/test_I539_personal_org_signup.py backend/accounts/tests/test_I543_signup_official_subjects.py backend/core/cache_service.py backend/problems/services/user_subject_service.py backend/problems/signals.py backend/problems/tests/test_I543_new_subject_members.py backend/problems/views.py docs/plans/templates/plan_template.md docs/runbooks/danger-ops.md docs/runbooks/workflow.md docs/runbooks/worktree.md e2e/tests/signup.spec.ts scripts/claude/hooks/pretooluse_guard.py scripts/claude/tests/fixtures/i185/workflow_stop_conditions.txt scripts/claude/tests/guard_must_stop_cases.txt scripts/claude/tests/i710_cases.py scripts/claude/tests/i725_cases.py scripts/claude/tests/test_guard_must_stop_cases.sh scripts/claude/tests/test_i200_guard_narrowing.sh scripts/claude/tests/test_i444_guard_gaps.sh scripts/claude/tests/test_i454_guard_env_writes.sh scripts/claude/tests/test_i463_guard_optspec.sh scripts/claude/tests/test_i725_dev_db_ops.sh scripts/claude/tests/test_pretooluse_container_guard.sh scripts/claude/tests/test_pretooluse_guard_matrix.sh scripts/claude/tests/test_pretooluse_worktree_guard.sh）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 47 秒 | 0 | 0 | $0.4134 | ― | ― | ― |
| 2 | 報告あり | 65 秒 | 0 | 0 | $0.3753 | ― | ― | ― |
| 3 | 報告あり | 36 秒 | 0 | 0 | $0.3416 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I725] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解（実験は出していない） |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。

1. **DB の操作に混ぜた DB 以外の危険な操作が通る**
   - `pretooluse_guard.py:3449-3507` を読んだ。DB の理由は `dbops` に入り、`rm -rf`・`git reset --hard`・force push・`docker volume rm|prune`・`system prune --volumes`・`find -delete` は `r` に入る。
   - `shutil.rmtree`・`os.remove`・`unlink` は `_DB_CODE_KINDS` に無いので `r` に残る（`:3500-3506`）。
   - 理由が単純コマンドごとに別れて集まる。同じ呼び出しに DB の操作があっても、DB 以外の理由は消えない。
   - 安全網は `net["danger"]` を `_danger_gate` に通す（`:4334`）。
   - テストは別プロセスで見張りを呼んでいる（`i725_cases.py:73` の `subprocess.run`）。
   - TC-09 は `FLUSH && rm -rf`・`&& git reset --hard`・`down -v && volume prune` を、TC-10 は `docker volume rm|prune`・`system prune --volumes` を止める形で確かめている（`:132-137`）。
2. **ループ判定の「.delete()」の理由が、ファイル削除の理由を隠す**
   - `.delete()` や `.save()` などの `ループでの一括操作` は DB の理由として除かれる。
   - `rmtree`・`unlink`・`rmdir` は別の理由として独立に追加される（`:2403-2405`）ので、隠れない。
3. **付け替えの範囲**
   - `_rewritable_danger_ok` は先頭の語の basename が `docker`・`docker-compose`・`git`・`gh` のときだけ真（`:4057-4064`）。
   - `wt-remove.sh` は付け替えない。TC は `DANGER_OK=1 rm -rf` と `DANGER_OK=1 bash scripts/claude/wt-remove.sh` を比べている（`i725_cases.py:171-172`）。
   - `docker x && bash wt-remove.sh` のように混ぜた形では、全体から `DANGER_OK=1` が外れる。`wt-remove.sh` は `DANGER_OK` を読めず失敗するだけで、安全側に倒れる。
   - 外で実際に動くかは、計画の R2 でマージ後に実測する扱い。

> ITEM: V1 RESULT=read
> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I725] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | false-green | FG の判定は `not main_cases(gpath, only=tc)[tc]` で、不合格になった理由を区別しない。壊した写しが構文エラーや実行時エラーで終了コード 1 になると、`passes`・`asks` 型の確かめ（TC-01・TC-18・TC-25 など）は偽になる。その場合も FG は「不合格になった」と数えて合格する。今ある 10 個の置き換えは、どれも構文として有効で、意図した条件だけを外す。だから今は偽の合格になっていない。ただし将来、置き換え元の文が変わって構文が壊れる置き換えを足すと、気づけない。 | `scripts/claude/tests/i725_cases.py:216`、`:84-86` | 静的読解。置き換えの内容を全部確認した。実行はしていない。 |
| Low | 網羅 | 次の確かめには FG が付いていない。TC-12（`loaddata --output=` で確認になる）、TC-15（DB の操作と外への送信が混ざったとき確認になる）、TC-16（ホストで直接動く `psql`・`redis-cli`・`dropdb` が通る）、`_PSQL_SHELL_RE` 以外の `_django_sub` の読み方（`migrate` の `vals` の読み飛ばし）、TC-09 の混在で止まること。ただし、これらは基準の確かめ自体が本物の見張りを別のプロセスで呼んで合否を見ている。条件を外すと基準が落ちる形なので、FG が無くても致命的ではない。 | `i725_cases.py:143,150,152,132-135` | 静的読解 |

## 探索した仮説
- **FG1**（`dbops.append` を `r.append` に替える）: 見張りが `r` の理由を止めにするので、TC-01 は rc=2 になって落ちる。DB の理由の振り分けは本当に確かめている。
- **FG2**: ボリュームの削除を `dbops` 側へ移すと、TC-10 の `docker volume rm` が通ってしまい落ちる。
- **FG3 と FG4**: 危ない語を除ける条件を外すと、TC-13 で確認にならなくなる。または TC-01 が確認になって落ちる。`skip` が全語を飲み込む逆方向の過剰な除外は、TC-13 の `password` の確認で押さえている。
- **FG6**: `_DB_CODE_KINDS` の振り分けを `if True` に替えると、TC-11 の `shutil.rmtree` が止まらず落ちる。
- **FG7 と FG9**: `_django_sub` の読み方を壊すと、TC-14 の `-c` 付き `rmtree` や TC-17 の `uv run … python` の形が止まらなくなり落ちる。
- **FG5**: 付け替えを無効にすると、`updatedInput` が出ないので TC-25 が落ちる。
- **FG8**: 先頭の語の一覧に `rm` を足すと、`DANGER_OK=1 rm -rf` が付け替えられ、TC-27 が落ちる。`bash` を足した場合の `wt-remove.sh` は、直接の FG が無い。それでも TC-27 の rc2 側で基準は確かめている。
- **FG10**: `\!` の例外を外すと、TC-18 の確認が出なくなり落ちる。
- 正常系だけで合格する形にはなっていない。条件ごとに、止まる側・確認側・通る側の対照があるからだ（TC-14 は 3 通り、TC-18 は 2 通り）。

> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

V3 の確認中です。コンテナ内の確認（`_container_risky`）の呼び出し部分を読み終えたので、結論を出します。

# 敵対的レビュー [I725] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | V3 | 反証失敗（新規指摘なし） | pretooluse_guard.py:3955, 3716-3737, 3383-3391 | 静的読解 |

反証失敗（新規指摘なし）。探索した攻め筋は次の 3 本です。

1. **`/tmp/` 以外への書き込み**
   - `_container_risky` は、`c["write_to"]`・`_write_targets`・`--opt=/絶対パス` を、危ない語の除外（`skip`）より前に必ず見ます。
   - 除外されるのは `_DB_RISKY_WORDS`（truncate・drop・delete・flush・.update(・bulk_update）だけです。
   - そのため、DB の操作と同じ呼び出しでも、書き込みの確認は今までどおり出ます。

2. **DB の操作の語でない危ない語**
   - 除外は DB の 6 語に限られます。`rm`・`curl`・`wget`・`subprocess` などは除外されないので、確認に残ります。
   - ファイルの削除のコード（`rmtree`・`os.remove`・`unlink`）は、`_DB_CODE_KINDS` に入っていません。そのため `r`（危険な操作）側に回り、止まります。
   - psql・dbshell でシェルを動かす書き方（`\!` や `COPY ... PROGRAM`）は `_PSQL_SHELL_RE` が拾います。当たったときは除外が外れ、DB の語も確認に残ります。

3. **外への送信**
   - `_cmd_external` は `_cmd_danger` とは別に動きます。
   - 外への送信は `e` に入ります。DB の操作が同じ呼び出しにあっても、`e` は消えません。

## 判定の根拠

V3 は読んで確認しました。

> ITEM: V1 RESULT=not_done
> ITEM: V2 RESULT=not_done
> ITEM: V3 RESULT=read
> ITEM: V4 RESULT=not_done
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 43a341cad9bb17827a77b271f588971db9ab6985
ROUNDS: 1
VERDICT: OK
