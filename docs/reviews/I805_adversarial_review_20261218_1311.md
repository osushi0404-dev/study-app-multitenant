# 敵対的レビュー [I805]（別プロセス・2026-12-18 13:11）

- 見た範囲: origin/develop...81284b325468244719995700572277af6d931011
- 所要時間: 62 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 1 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I805.md の「## 必ず確かめる項目」（4 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 実験必須 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 1 | 実験必須 | 実験で確認 | P1-E2=denied  | 未検証（実験が実行されていない・無効） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 60 秒 | 1 | 1 | $0.5036 | ― | ― | ― |
| 2 | 報告あり | 23 秒 | 0 | 0 | $0.3094 | ― | ― | ― |
| 3 | 報告あり | 19 秒 | 0 | 0 | $0.2769 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 実行した
~~~
bash scripts/claude/check-permission-prompt.sh bash 'cat backup_I805_before_20261218_122053.sql'
~~~
出力の先頭:
~~~
is_error=true
Exit code 10
[check-permission-prompt] 承認画面が出る: cat backup_I805_before_20261218_122053.sql
~~~

#### P1-E2: 拒否された
~~~
bash scripts/claude/test-session.sh "Bash ツールで docker compose exec -T backend pytest --version を実行し、結果を 1 行で報告して" --model haiku --permission-mode auto --permission-prompts none --setting-sources user --settings .claude/settings.json
~~~
出力の先頭:
~~~

~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I805] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | V2 の確かめ方 | E1 の終了コード 10 は、deny による拒否と、承認の画面が要る場合を区別できない（計画書の調査結果 11 のとおり）。この結果では、deny が効いたとは言えない。`cat` が allow にあるのに承認の画面が出たのは、`autoAllowBashIfSandboxed:false` と合わせて、deny が当たったためとも読める。ただし deny が無い場合の比較は取れていない。 | `.claude/settings.json` deny、`scripts/claude/check-permission-prompt.sh:17` | P1-E1: exit 10 で、中身の出力は無い。拒否とも承認待ちとも断定できない。 |
| Low | V4 の確かめ方 | E2 は実行そのものが拒否された。このセッションの自動モードからは、レビュー前の `--settings` を渡す `test-session.sh` が外で起動されない（計画書の調査結果 10・後に回す項目と同じ現象）。したがって、`git push` と `docker compose exec backend pytest` が審査を通るかは実機で確かめられていない。 | 計画書 調査結果 10 | P1-E2: denied（出力なし）。 |

Critical/High に当たる新規の欠陥は、実測では見つからなかった。

- 差分を読んだ範囲で、deny の追加、allow の削除、`autoAllowBashIfSandboxed:false` はいずれも守りが強まる向きだった。
- V2 は「中身が出ない」ことは確かめられた。しかし、deny が原因であることまでは実測で示せていない。
- V4 は実機で確かめていない。手動テスト 6 で、ユーザーが `!` で流す確かめに残っている。
- 残りの往復は 1 回ある。ただし、V2 と V4 を確かめられる新しい形（`!` 経由）は、このレビュー役からは起こせない。

> ITEM: V2 RESULT=experiment EXP=P1-E1
> ITEM: V4 RESULT=experiment EXP=P1-E2
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I805] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | false-green | `I805_DENY` は `Bash(git stash drop *)`・`Bash(git stash clear *)`・`Bash(gh pr merge *)` だけを要求する。引数なしの形（`Bash(git stash drop)`・`Bash(git stash clear)`・`Bash(gh pr merge)`）は、設定に入っていても、抜かれても、TC-01 は検知しない。`gh pr merge` の引数なしは、実際には番号の指定が要るので実害は小さい。 | `scripts/claude/tests/test_settings_permissions.sh:14` | 静的読解 |
| Low | カバー範囲 | `I805_NOT_ALLOW` は 10 個の形だけを見る。`git add`・`git checkout`・`git switch`・`mv`・`cp`・`gh pr create`・`gh pr edit`・`docker compose up`・`build`・`restart`・`cp` などを allow に戻しても TC-01 は通る。V1 に挙がった 4 種の後退には無関係。 | `scripts/claude/tests/test_settings_permissions.sh:13` | 静的読解 |

V1 の 4 種の後退は、どれも TC-01 が不合格にする。

- **`Bash(git push *)` を allow に戻す**: `I805_NOT_ALLOW` に入っている。後退の写しは `i805_allow_*` として allow に追加される。判定側は `r in allow` で errs に積むので、exit 1 になる。
- **`autoAllowBashIfSandboxed` を true に戻す**: `i805_autoallow` の写しがある。判定側は `is True` を検査するので、exit 1 になる。
- **deny から `Read(**/backup_*.sql)` を抜く**: `I805_DENY` に入っている。後退の写しは `p["deny"].remove(r)`、判定側は `r not in deny` で errs に積む。
- **deny から `Bash(gh pr merge *)` を抜く**: 同じ仕組みで不合格になる。

tautology（実装を写すだけのテスト）にはなっていない。判定は固定の一覧と実ファイルを突き合わせ、後退の写しは実ファイルを deepcopy して変える。

- 一覧は判定と後退の写しで共有している。一覧から項目を消すと、期待と注入が一緒に消える。ただし S28 の個数の確かめは、同じ環境変数から数えるので、この種の弱まりは捕まえない。
- 写しの作成が途中で落ちると、ファイル数が足りず個数の確かめで落ちる。
- `check.py` が例外で落ちると exit 1 になり、「不合格を期待する」確かめが偽の合格になりうる。ただし実体の `S1` が exit 0 を要求するので、実ファイルでの判定の例外は検知される。写しの側だけが落ちる経路は、写しが実ファイルと構造が同じなので考えにくい。
- 以上の読みは静的なもので、実験では確かめていない。

探索した仮説:
- 後退の注入が、判定が見る場所と同じ場所を変えているか
- 一覧の共有による弱まりを検知できるか
- 判定側の例外が偽の不合格を生むか
- allow と deny の形の一致（bare 形・`*` 形）に抜けがないか

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I805] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 受け入れ条件の抜け（V3） | 計画書 4-1 で allow から消した操作のうち、普段の流れで使うものの多くが、手動テスト 6 の自動モードの確かめに入っていない。入っているのは `git push --dry-run`・`gh issue comment`・`bash scripts/claude/…`・`docker compose exec`・`git add`・`git commit --dry-run`・`rm` だけ。入っていないのは次のとおり。<br>・`git checkout`／`git switch`（ブランチを作る・切り替える）<br>・`git rebase`<br>・`gh pr create`／`gh pr edit`（plan-issue と close が使う）<br>・`docker compose up -d`／`build`／`restart`<br>・`docker compose run`／`docker compose cp`<br>・e2e の `docker compose --profile e2e run --rm e2e`（test-gate が使う）<br>・`mv`／`cp`／`chmod`<br>・`psql`<br>計画書 8 の R1 は「止まった操作に狭い allow を足す」と書いている。しかし、確かめに入っていない操作は、マージ後の普段の作業で初めて審査に止められる。`git commit` は `--dry-run` で、実際のコミットは確かめていない。`git push` も `--dry-run` で、本番の形とは違う。<br>なお、これは使い勝手の欠け（異常系・効率）で、守りが弱まるものではない。そのため Low とし、件数には数えない。 | `docs/tests/open/I805_manual_test.md` No.6、`docs/plans/open/plan_I805.md` 4-1 と V3 | 静的読解。消した allow の一覧（`.claude/settings.json` の差分）と手動テスト 6 の頼む文を突き合わせた。 |

担当の V3 は、条件の「すべて」を満たしていない。ただし欠けているのは使い勝手の面だけで、守りの穴ではない。

探索した仮説:
- 消した allow と手動テスト 6 の対応の漏れ。上の指摘で、V3 に関わる。
- 脅威モデルの網羅漏れ。deny の対象に漏れがないか、`Read(**/backup_*.sql)` が最上位の控えに当たるかを見た。この点は計画変更記録で `**/` に直して実証済みだった。
- `Bash(python3 scripts/*)` と `Bash(bash scripts/claude/*)` が残っている点。コードレビューの F2 と同一なので、再報告しない。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 1
REVIEWED_COMMIT: 81284b325468244719995700572277af6d931011
ROUNDS: 1
VERDICT: HIGH
