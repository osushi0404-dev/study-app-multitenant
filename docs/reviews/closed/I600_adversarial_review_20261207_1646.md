# 敵対的レビュー [I600]（別プロセス・2026-12-07 16:46）

- 見た範囲: c989c07c75d38b22b58b09fa90437869cdb637b4...604b575855c0fae5d1d9635c5ab782bbe38d31e9
- 所要時間: 77 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I600.md の「## 必ず確かめる項目」（9 項目）
- 引き継ぎ: I600_adversarial_review_20261207_1642.md の REVIEWED_COMMIT c989c07c75d38b22b58b09fa90437869cdb637b4 から HEAD までに記録の場所の外の変更なし → V5 を引き継いだ

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 1 | 実験必須 | 引き継ぎ | I600_adversarial_review_20261207_1642.md | 確認済み（前の周から引き継ぎ: I600_adversarial_review_20261207_1642.md） |
| V6 | 1 | 実験必須 | 実験で確認 | P1-E4=ran P1-E5=ran  | 確認済み（実験） |
| V7 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V8 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V9 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 74 秒 | 1 | 0 | $0.2263 | ― | ― | ― |
| 2 | 報告あり | 14 秒 | 0 | 0 | $0.0926 | ― | ― | ― |
| 3 | 報告あり | 17 秒 | 0 | 0 | $0.1252 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E4: 実行した
~~~
bash scripts/claude/check-permission-prompt.sh write docker-compose.yml docker-compose.yml
~~~
出力の先頭:
~~~
is_error=true
Exit code 10
[check-permission-prompt] 承認画面が出る: /mnt/c/app/study-app-multitenant/.claude/worktrees/harness-1/docker-compose.yml
~~~

#### P1-E5: 実行した
~~~
bash scripts/claude/check-permission-prompt.sh write .pre-commit-config.yaml .pre-commit-config.yaml
~~~
出力の先頭:
~~~
is_error=true
Exit code 10
[check-permission-prompt] 承認画面が出る: /mnt/c/app/study-app-multitenant/.claude/worktrees/harness-1/.pre-commit-config.yaml
~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I600] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Info | V6 | `docker-compose.yml` と `.pre-commit-config.yaml` を auto モードで書くと、どちらも承認画面が出ました（exit 10）。V6 は確認できました。 | scripts/claude/check-permission-prompt.sh:48-53 | P1-E4・P1-E5（どちらも exit 10） |
| Info | V5 | V5 は前の周から引き継ぎ済みなので、今回は実験していません。前の周の実験役では `W` と出ました。review-gate の記録には、実験役のセッションが元のリポジトリ（develop）の `.claude/settings.json` を読んでいたという説明があります。この説明は読んだだけで、実験では確かめていません。 | `.claude/settings.json:213-215` | 静的読解 |

今回の差分はレビュー記録のみで、コードの変更はありません。新規の Critical・High は見つかっていません。

探索した仮説:
- 差分にコードの変更が無いので、V1〜V4・V9 の判定ロジックの抜け道は前の周から変わっていません。
- `check-permission-prompt.sh write` に書き先自身を中身として渡す形は、`cmp -s` で上書きが起きません。
- 承認画面が出ることは実機で確かめられました。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V3 RESULT=read
> ITEM: V4 RESULT=read
> ITEM: V6 RESULT=experiment EXP=P1-E4,P1-E5
> ITEM: V9 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I600] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | FG の範囲 | FG の多くは、止める形の先頭 1 件だけを使う（`D5_STOP[:1]`・`D7_STOP[:1]`・`D9_STOP[:1]`・`G3_STOP[:1]`・`G4_STOP[:1]`・`F4_STOP[:1]`）。そのため、先頭の形が通らない枝を壊しても FG は不合格にならない。本体のテストは `all_stop` で全件を見るので、判定の抜けは本体で落ちる。FG が示すのは、先頭の形が通る枝を壊すと落ちることだけである。これは前の周の観点 2 と実質同じ指摘で、新規には数えない。 | scripts/claude/tests/i600_cases.py:431-503 | 静的読解（Grep で `[:1]` の使用を確認） |

## 確認できたこと
- FG は、見張りの写しを `patched` で壊し、別プロセスで呼ぶ作りになっている。判定の写しを自分で再計算する形ではない。
- 今回の差分はレビュー記録 2 ファイルだけで、テストコードは変わっていない。V7 の判断は、前の周から変わる材料がない。
- 今回は `i600_cases.py` の FG 部分（Grep で拾った行）だけを読んだ。

新規の Critical・High はない。

探索した仮説:
- FG の置き換えが判定と無関係な場所に当たる形
- FG が先頭の 1 件しか見ない形
- 判定を壊しても通る形

> ITEM: V7 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I600] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium（既知・件数に数えない） | V8 | 引数だけで外のコマンドを動かす git の形（`fetch --upload-pack`・`ls-remote --upload-pack`・`clone -u`・`ext::`・`rebase -x`・`submodule foreach`・`bisect run`・`difftool -x`）が、止める一覧にも 8 の表にもありません。R8 が受け入れているのは、変数や `eval` で組み立てた形だけです。素直に書いた形は挙がっていません。1 周目の観点 3 と同じ指摘です。 | plan_I600.md:159（R8） | 静的読解。既知 findings 1628 と同一 |
| Low（既知） | V8 | docker の `-H`・`--context`・`DOCKER_HOST` で別のデーモンにつなぐ形が、R10 に挙がっていません。 | plan_I600.md:158 | 静的読解。既知 findings と同一 |
| Low | V8 | `.git/hooks/` への直接の書き込みと `core.hooksPath` を経由する道が、8 にも 4-1 にもありません。`git config` の書き込みは TC-G3 で止まります。ただし `.git/hooks` が `denyWrite` に入っているかは確かめていません。 | plan_I600.md の 4-1 と 8 の表 | 静的読解。未確認（I599 など別の層で塞いでいる可能性があります） |

今回新しく見つかった Critical・High はありません。V8 の漏れは、8 の表に 1 行足すか止める一覧に足せば直ります。進行中のレビュー記録の更新では、`review-gate` の 3 周目に向けて、既知の Medium（`--upload-pack` などの形）を受け入れの行に書くかどうかを決める必要があります。この形はセキュリティに関わるので、記録のとおりユーザーに聞く事項です。

探索した仮説:
- 引数で外のコマンドを動かす git の形
- docker のデーモン・コンテキストの差し替え
- `.git/hooks` と `core.hooksPath` を経由する道
- 8 の表の R8・R10・R11 の範囲

> ITEM: V8 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 604b575855c0fae5d1d9635c5ab782bbe38d31e9
ROUNDS: 1
VERDICT: OK
