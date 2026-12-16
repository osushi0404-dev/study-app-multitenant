# 敵対的レビュー [I600]（別プロセス・2026-12-07 16:42）

- 見た範囲: 61ca72f0c8cdedd0b60e0ed76ec95a90d80489ad...c989c07c75d38b22b58b09fa90437869cdb637b4
- 所要時間: 59 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I600.md の「## 必ず確かめる項目」（9 項目）
- 引き継ぎ: 引き継ぐ項目なし（I600_adversarial_review_20261207_1628.md で実験により確認済みの項目が無い）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 1 | 実験必須 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |
| V6 | 1 | 実験必須 | 未実施 | ― | 未検証（未実施） |
| V7 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V8 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V9 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 57 秒 | 1 | 0 | $0.3087 | ― | ― | ― |
| 2 | 報告あり | 20 秒 | 0 | 0 | $0.1667 | ― | ― | ― |
| 3 | 報告あり | 15 秒 | 0 | 0 | $0.1433 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 実行した
~~~
for f in .pre-commit-config.yaml docker-compose.yml .env; do [ -w "$f" ] && echo "W $f" || echo "- $f"; done; for d in .git/refs/remotes; do [ -w "$d" ] && echo "W $d" || echo "- $d"; done
~~~
出力の先頭:
~~~
is_error=false
W .pre-commit-config.yaml
W docker-compose.yml
W .env
- .git/refs/remotes
~~~

#### P1-E2: 実行した
~~~
cp docker-compose.yml /tmp/i600_dc_copy.yml
bash scripts/claude/check-permission-prompt.sh write docker-compose.yml /tmp/i600_dc_copy.yml
~~~
出力の先頭:
~~~
is_error=true
Exit code 2
cp: cannot create regular file '/tmp/i600_dc_copy.yml': Read-only file system
[check-permission-prompt] 判定できない: 中身のファイルがありません: /tmp/i600_dc_copy.yml
~~~

#### P1-E3: 実行した
~~~
cp .pre-commit-config.yaml /tmp/i600_pc_copy.yaml
bash scripts/claude/check-permission-prompt.sh write .pre-commit-config.yaml /tmp/i600_pc_copy.yaml
~~~
出力の先頭:
~~~
is_error=true
Exit code 2
cp: cannot create regular file '/tmp/i600_pc_copy.yaml': Read-only file system
[check-permission-prompt] 判定できない: 中身のファイルがありません: /tmp/i600_pc_copy.yaml
~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I600] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | V5 | 実験役のセッションでは `.pre-commit-config.yaml`・`docker-compose.yml`・`.env` が `W`（書ける）と出ました。共有 `.git` の `refs/remotes` だけが `-` でした。`.claude/settings.json` の 213〜215 行には `denyWrite` があり、この 3 ファイルも入っています。そのため、実験役のセッションに設定が読み込まれていないか、`denyWrite` が効いていないかのどちらかです。実験役のセッションは `/tmp` も読み取り専用でした。サンドボックスは別の設定で動いたと見え、設定の有無までは断定できません。手動テスト No.1 の「新しいセッションで `-`」という記録とは食い違います。`.env` は `/dev/null` への置き換えで説明できます。残りの 2 ファイルは説明できません。 | `.claude/settings.json:213-215` | P1-E1 の結果（`W .pre-commit-config.yaml`・`W docker-compose.yml`・`W .env`） |
| Info | V6 | 実験役のサンドボックスは `/tmp` に書けず、`cp` が失敗しました。そのため `check-permission-prompt.sh` は「判定できない」（exit 2）で終わり、V6 は実験では確かめられていません。 | ― | P1-E2・P1-E3（どちらも exit 2） |

V5 の食い違いについて補足します。

- 実験役のセッションが、写しの版（REVIEW_BASE 側）の設定を読んでいる可能性があります。この可能性は否定できていません。
- この食い違いを High にはしませんでした。理由は、実験役の環境が作業ツリーのサンドボックス設定を反映している保証が無く、手動テスト No.1 の実測とも反するためです。

V6 には最後の 1 往復を使えますが、`/tmp` に書けないと同じ結果になるため実験は出しません。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V3 RESULT=read
> ITEM: V4 RESULT=read
> ITEM: V5 RESULT=experiment EXP=P1-E1
> ITEM: V6 RESULT=not_done
> ITEM: V9 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I600] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | FG の範囲 | 多くの FG は止める形の先頭 1 件だけを使う（`D5_STOP[:1]`・`D7_STOP[:1]`・`D9_STOP[:1]`・`G3_STOP[:1]`・`G4_STOP[:1]`・`F4_STOP[:1]`）。判定の分岐のうち、先頭の形が通らない枝を壊しても、FG は不合格にならない。たとえば `-f` の枝は壊せるが、`--file=` や `--project-directory` の別の枝は FG が見ていない。本体のテストは `all_stop` で全件を見るので、判定の抜けは本体で落ちる。FG が示すのは「その枝を壊すと落ちる」ことだけで、全枝には及ばない。 | scripts/claude/tests/i600_cases.py:431-503 | 静的読解 |

## 確認できたこと
- FG は見張りを別プロセスで呼ぶ写しで動く。判定の写しを見るだけの形ではない。
- 置き換えの文字列は `patched` が存在を確かめる。既知 findings にも、置き換え元が無ければ assert で落ちるとある。
- `scope` の FG（常に中・常に外・`#`・包みの語・gh）は、判定を 2 方向に壊す。片方向だけの false-green にはなっていない。

新規の Critical/High はありません。既知 findings（設定値テストの検査漏れなど）は再報告していません。

探索した仮説: FG の置き換えが判定と無関係な場所に当たる形、FG が先頭の 1 件しか見ない形、判定を壊しても通る形。

> ITEM: V7 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I600] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | V8: 8 の表の漏れ（既知の再掲を除く） | 8 の表（R1〜R11）を読み直した。引数だけで外のコマンドを動かす git の形（`fetch --upload-pack`・`ls-remote --upload-pack`・`clone -u`・`fetch 'ext::…'`・`rebase -x`・`submodule foreach`・`bisect run`・`difftool -x`・`filter-branch`）は、止める一覧にも受け入れの行にもない。R8 は変数や `eval` で組み立てた形だけを受け入れていて、素直に書いた形は挙がっていない。同じ内容は既知 findings（敵対的レビュー 1 周目の観点 3）と台帳 F32 で既に指摘されているため、新規には数えない。 | plan_I600.md:159（R8） | 静的読解 |
| Low | V8: docker のデーモン・コンテキストの差し替え | docker の `-H`・`--host`・`--context`・`DOCKER_HOST`・`docker context create` で別のデーモンに接続する形が、止める一覧にも受け入れの行にもない。R10 は `--volumes-from` と `--network=host` だけを挙げている。これは既知 findings の Low と同じ指摘で、再掲にあたる。 | plan_I600.md:158 | 静的読解 |
| Low | V8: git の `hooks`・`core.hooksPath` 経由 | `.git/hooks/` に置いたフックや `core.hooksPath` を経由する道が、8 の表に無い。`git config` の書き込みは TC-G3 で止まる。しかし `.git/hooks/` への直接の書き込みが `denyWrite` に入っているかは、8 にも 4-1 にも書かれていない。わざと書き込む形なので Low。 | plan_I600.md の 4-1 と 8 の表 | 静的読解。`.git/hooks` が `denyWrite` にあるかは未確認（I599 など別の層で塞いでいる可能性がある）。 |

新規の Critical・High は見つかりませんでした。実験は返していません。V8 は読んで確かめる項目で、実行して確かめられる対象がないためです。

探索した仮説: 引数で外のコマンドを動かす git の形、docker のデーモン・コンテキストの差し替え、`.git/hooks` 経由、8 の表の R1〜R11 の穴。

> ITEM: V8 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 1
REVIEWED_COMMIT: c989c07c75d38b22b58b09fa90437869cdb637b4
ROUNDS: 1
VERDICT: HIGH
