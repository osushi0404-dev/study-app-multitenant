# 敵対的レビュー [I600]（別プロセス・2026-12-07 16:28）

- 見た範囲: origin/develop...61ca72f0c8cdedd0b60e0ed76ec95a90d80489ad
- 所要時間: 113 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 1 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I600.md の「## 必ず確かめる項目」（9 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 1 | 実験必須 | 未実施 | ― | 未検証（未実施） |
| V6 | 1 | 実験必須 | 未実施 | ― | 未検証（未実施） |
| V7 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V8 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V9 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 111 秒 | 1 | 1 | $0.9794 | ― | ― | ― |
| 2 | 報告あり | 62 秒 | 0 | 0 | $0.4341 | ― | ― | ― |
| 3 | 報告あり | 60 秒 | 0 | 0 | $0.3183 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 拒否された
~~~
bash -c 'ulimit -v 2097152; timeout 60 python3 -I - <<"PY"
import json,os,subprocess,tempfile,shutil,sys
G=os.path.realpath("scripts/claude/hooks/pretooluse_guard.py")
d=tempfile.mkdtemp(dir="/tmp"); r=os.path.realpath(d)
subprocess.run(["git","init","-q",r],check=True)
shutil.copy("docker-compose.yml",os.path.join(r,"docker-compose.yml"))
open(os.path.join(r,"compose.yaml"),"w").write("services: {}\n")
def run(cmd):
    env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"CLAUDE_PROJECT_DIR":r,"HOME":os.path.join(r,"h"),"PYTHONDONTWRITEBYTECODE":"1"})
    p=subprocess.run([sys.executable,"-B",G],cwd=r,input=json.dumps({"tool_name":"Bash","tool_input":{"command":cmd},"cwd":r}),capture_output=True,text=True,env=env,timeout=50)
    print(repr(cmd),"rc=",p.returncode,"I600" in p.stderr,p.stderr[:160].replace("\n"," "))
for c in ["docker compose ps","git commit -m x","git commit --allow-empty -m x","git fetch . HEAD:remotes/origin/develop","git fetch . HEAD:refs/remotes/origin/develop"]:
    run(c)
shutil.rmtree(r)
PY'
~~~
出力の先頭:
~~~

~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I600] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | V1/V9 | 見張りは `git commit` の引数しか見ない。最上位に `compose.yaml` などを置いて `git commit` すると、pre-commit の ESLint フックが `lint-frontend.sh` から `docker compose run --build` を外で動かす。その `docker compose` には `_compose_stop` の判定が当たらない。起動役は写しの版の `lint-frontend.sh` を動かすだけで、`compose.yaml` の有無は確かめない。まだ無いファイルは WSL2 の `denyWrite` も効かない。計画 §8 の受け入れの行にこの道は無い。ただし「ファイルを作ってからコミットする」という意図した手順が要る。脅威モデルは事故なので、High には数えない。 | `pretooluse_guard.py:1202-1260`、`.pre-commit-config.yaml:52`、`lint-frontend.sh:16,21` | 静的読解のみ。P1-E1 は実験役に拒否（denied）され、実測できなかった。 |
| Low | V4 | `fetch`・`pull`・`push` の書き先の判定が `refs/remotes/`・`origin/` の接頭辞だけを見る。git は `remotes/…` を `refs/remotes/…` に補うので、`git fetch . HEAD:remotes/origin/develop` は判定をすり抜けうる。わざと避ける形なので件数に数えない。 | `pretooluse_guard.py:978-983` | 静的読解のみ（実測できず） |

実験は 1 本返ったが、拒否されたため裏取りできていない。上の 2 件は静的読解の指摘で、実機の再現証跡は無い。そのため Critical/High には数えない。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V3 RESULT=read
> ITEM: V4 RESULT=read
> ITEM: V5 RESULT=not_done
> ITEM: V6 RESULT=not_done
> ITEM: V9 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I600] ── 観点: 2. テストの false-green・tautology

見張りの判定そのものに当てるテストは、実装の写しを見るだけのものではありませんでした。見張りを別プロセスで呼び、終了コードと標準エラーで判定しています。ただし、設定値のテストとフックの起動役の FG に穴がありました。

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | false-green（設定値のテスト） | 計画 4-1 と TC-S2 は、`denyWrite` の `./.env` と、primary 用の `.git/refs/remotes`・`.git/packed-refs` を要の値にしている。ところが `test_settings_permissions.sh` が検査するのは `.pre-commit-config.yaml`・`docker-compose.yml`・`../../../.git/refs/remotes`・`../../../.git/packed-refs` の 4 つだけ。`./.env` を `denyWrite` から消しても、primary 用の 2 つを消しても、テストは合格する。`./.env` は compose の `COMPOSE_FILE` 差し替えを塞ぐ要で、primary 用の refs は primary セッションから基準の参照を書けなくする要。FG も `sb_no_deny_compose` と `sb_no_deny_refs`（ワークツリー用 1 つ）しかなく、この 2 系統を外す FG が無い。 | scripts/claude/tests/test_settings_permissions.sh:62、:203-204 | 静的読解。`.env` と `packed` を grep すると、`denyWrite` 関連は :62 の 4 値だけ。:118-129 は `Read/Edit` の deny の別の話。 |
| Low | FG の網羅 | `TC-G3` の `remote add|set-url|rename|remove|rm` の判定を、丸ごと外す FG が無い。F1 の FG は「`-v` を挟んだ形」だけを外す。判定を消すと本体の `all_stop(G3_STOP)` が落ちるので検出はできる。ただし FG が示すのは判定の部分的な欠落だけで、`remote` 判定の全削除に対する FG は無い。 | i600_cases.py:469-471 | 静的読解 |
| Low | tautology 気味 | `passes()` は「標準エラーに I600 が無い」だけを見る。見張りがクラッシュして traceback を出しても「通る」と数える。通る側の `all_pass` は、見張りが動いていることを確かめていない。止める側のテストが同時に動くので全体では検出されるが、通る側の単独のテストとしては弱い。 | i600_cases.py:66-67 | 静的読解 |
| Low | FG の理由の取り違え | 止める側の FG は `not all_stop(...)` で判定する。写しの書き換え後に見張りが例外で落ちても、FG は「不合格になった」と数える。置き換えは構文的に有効なものばかりで、今は顕在化していない。 | i600_cases.py:427-503 | 静的読解 |

## 確認できたこと
- D・G 系の FG は、置き換え元が無ければ assert で落ちる。置き換え元の文字列が実装に存在することは保証されている。
- 起動役の FG は `SNAPSHOT_ALWAYS` の例外・基準の完全な名前・entry を作業ツリーの入口に戻す形を外すと不合格になる。ESLint の分岐の TC-03・TC-04 も、ホストで流さないことを呼び出しの記録（空）で確かめている。

## 実験
実験は不要と判断しました。確かめたのは、読んで分かる範囲のテストの網羅だけです。

> ITEM: V7 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I600] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | V8: 8 の受け入れの行の漏れ | 引数だけで外の任意コマンドを動かせる git の形が、見張りにも 8 の表にも無い。`git fetch --upload-pack=<cmd> <パス>`、`git ls-remote --upload-pack`、`git clone -u`、`git fetch 'ext::sh -c …'` が該当する。`git fetch *` は settings.json の allow にあるので、承認なしに外で動く。`git rebase -x`・`git submodule foreach`・`git bisect run`・`git difftool -x`・`filter-branch` も同じ種類。この計画は `git -c` や `--exec-path` は止める。一方、`_PUSH_VALUE_OPTS` の `--receive-pack`・`--exec` は push 用の値の読み方にすぎず、止める判定ではない。8 の表の R8 は「変数や eval で組み立てた形」だけを受け入れていて、素直に書いた形は挙がっていない。脅威モデルは事故なので、わざと使う形として Low に近い。ただ、8 に 1 行書いて受け入れにするか、`--upload-pack`・`--exec`・`ext::` を止める一覧に足すか、どちらかが要る。 | docs/plans/open/plan_I600.md の 8 の表。.claude/settings.json:41（`git fetch *` が allow）。scripts/claude/hooks/pretooluse_guard.py:508 | 静的読解のみ。実験は未実施。理由は、実行役の外で動く git に対して作業ツリーに書かない安全な実験が作れず、時間も限られるため。 |
| Low | V8: 受け入れの行の漏れ | 受け入れの行にあるのは R10（`--volumes-from`・`--network=host`）まで。docker の `-H`・`--host`・`--context`・`DOCKER_HOST`・`docker context create` で別のデーモンに接続する形は、挙がっていない。fix-loop の記録に `--config` を止めたとあるが、4-2 には書かれていない。 | plan 4-2・8 の表 | 静的読解のみ |

pre-commit のほかのフック（ruff・bandit・shellcheck・detect-secrets・check-yaml）を確かめた。各ツールの設定ファイルは、任意のコードを読み込む形を持たない。`pyproject.toml` の ruff の設定にプラグインは無い。detect-secrets の baseline は ask に入っている。この道は塞がっている。

探索した仮説: pre-commit のフックが読む設定ファイルを経由する道、引数で外のコマンドを動かす git の形、docker のデーモンやコンテキストを差し替える形。

> ITEM: V8 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 2
REVIEWED_COMMIT: 61ca72f0c8cdedd0b60e0ed76ec95a90d80489ad
ROUNDS: 1
VERDICT: HIGH
