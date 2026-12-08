# 敵対的レビュー [I710]（別プロセス・2026-12-08 17:01）

- 見た範囲: origin/develop...0787b8d72f4c51353a66f8085c68dd8c5bb70efa
- 所要時間: 74 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 1 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I710.md の「## 必ず確かめる項目」（7 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 未実施 | ― | 未検証（未実施） |
| V2 | 1 | 読んで可 | 未実施 | ― | 未検証（未実施） |
| V3 | 1 | 読んで可 | 未実施 | ― | 未検証（未実施） |
| V4 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V6 | 1 | 読んで可 | 未実施 | ― | 未検証（未実施） |
| V7 | 1 | 読んで可 | 未実施 | ― | 未検証（未実施） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 55 秒 | 1 | 1 | $0.5584 | ― | ― | ― |
| 2 | 報告あり | 72 秒 | 0 | 0 | $0.5002 | ― | ― | ― |
| 3 | 報告あり | 30 秒 | 0 | 0 | $0.2644 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 拒否された
~~~
bash -c 'ulimit -v 2097152; d=$(mktemp -d); for c in "git fetch origin <<X --upload-pack=/tmp/x
X" "git log HEAD --output=/tmp/x" "git log -- .claude/settings.json >> .claude/settings.json" "git diff HEAD~1 -O/tmp/x" "git show --ext-diff HEAD" "git log --open-files-in-pager=x" "git checkout HEAD -- \$(echo .claude/settings.json)" "git status; git config core.hooksPath /tmp/x" "git -C ../ status" "git --exec-path=/tmp status" "git branch -m a b" "git stash apply" "git reset -q HEAD -- docker-compose.yml" "git archive -o /tmp/a.tar HEAD" "git grep -O x foo" "git log --ext-diff"; do printf "%s\n" "$c" > $d/c; python3 - "$c" <<PY
import json,subprocess,sys,os
env=dict(os.environ,CLAUDE_PROJECT_DIR=os.getcwd())
r=subprocess.run(["timeout","60","python3","scripts/claude/hooks/pretooluse_guard.py"],input=json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]},"cwd":os.getcwd()}),capture_output=True,text=True,env=env)
print(r.returncode,repr(sys.argv[1]),r.stderr[:100].replace("\n"," "))
PY
done'
~~~
出力の先頭:
~~~

~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I710] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 新規の指摘なし。実験 P1-E1 は拒否された（denied・出力なし）ので、実機では裏取りできていない | - | P1-E1: denied |

反証失敗（新規指摘なし）。ただし、実機で確かめていないので、その分は未検証として扱う。

探索した仮説:
- ヒアドキュメントの印の後ろの同じ行に引数を置く形（`git fetch origin <<X --upload-pack=…`）
- 書き出す先を取るオプション（`--output`・`archive -o`）と、振り向け（`>>`）で守っているパスへ書く形
- `--ext-diff`・`-O`・`--open-files-in-pager` など、外のコマンドを動かすオプション
- `;` でつないだ `git config core.hooksPath`
- `-C ../`（ほかのワークツリー）
- `$(…)` を使ったパス

次の 2 点は、入力の差分の範囲では読み切れていない。
- 差分が 100KB で切られているため、`pretooluse_guard.py` の `_GIT_ALLOW` の表と `_allow_reasons` の本体は読んでいない。
- 既存の台帳 F1〜F6 は、fix-loop で直したと計画変更記録にある。直した後の版は再確認していない。

> ITEM: V1 RESULT=not_done
> ITEM: V2 RESULT=not_done
> ITEM: V3 RESULT=not_done
> ITEM: V6 RESULT=not_done
> ITEM: V7 RESULT=not_done
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I710] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | false-green（許す側） | 文書の「通る」の定義は、終了コード 0 で `"ask"` が無く、標準エラーに `I710`・`I600` が無いこと（ほかの判定で止まる形も「通る」にしない）。実装の `passes()` は、標準エラーに `I710`・`I600` が無いことだけを見る。TC-G1・G8〜G11・G13・G15・G17〜G23・K3〜K5 の「通る」側は、`all_pass` と `both` を経由してこの緩い判定になっている。普段の形が危険操作や確認など別の規則で終了コード 2 になっても、許す側の TC は合格のまま。許す側の退行と、FG が `both` の許す側から取る検出力が文書より弱い | `i710_cases.py:79-81`（`passes`）。`I710_auto_test.md:3`（定義） | 静的読解。`passes` は `rc` と `"ask"` を見ない。`all_pass`（84-95 行）と `both`（98-100 行）が使う |
| Low | FG の検出が広い | 多くの FG は `not all_stop(TC の全コマンド)` で検出する。1 つでも止まらなければ「不合格になる」と数えるので、FG が壊した規則そのものではなく、同じ行にあるほかのコマンドで検出される余地がある。例: FG4 の A6 は、区切りの印の規則を外しても `--upload-pack` が一覧に無いので止まる。FG4 は A5 の `git fetch origin \& ls` が検出する。検出できる形が 1 つ以上あることは確かめたが、規則ごとに専用の形を持たない | `i710_cases.py:478-479` ほか | 静的読解。FG ごとの専用の形ではなく、TC 全体で判定している |

## 確認した点（V4）
- 規則ごとの FG は 7 種類すべてにある。
  - サブコマンド: FG2・FG24・FG37。
  - オプション: FG1・FG31・FG32・FG35。
  - 位置引数: FG7・FG8・FG42・FG43。
  - `$`: FG3・FG20。
  - 前置き: FG6・FG27。
  - 包みの語: FG5・FG28・FG22。
  - 区切りの印: FG4。
- `patch_text` は、置き換え元がちょうど 1 つあることを `assert` で確かめる。空振りの FG は assert で落ちる。
- 置き換えは `if False:` の形が中心で、構文を壊さない。FG43 の `sub` はスコープ内にある（`pretooluse_guard.py:1625`）。クラッシュ（終了コード 1）を「止まらない」と数える偽の検出は見つからなかった。
- 検出した形は、前置きの代入の規則（A4）、ヒアドキュメント（A11 の許す側）、リダイレクト・ブレース（G18）、環境変数（G21）で、各 FG と対応している。
- FG14・FG26 は `test_i468_lint_frontend.sh` が受け持つ。実行記録にその旨がある。
- 実験は要らなかった。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I710] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。

1. **「現状の問題」の各行が対応表で抜けていないか。** イシューの各行を、計画書 9 の対応表と受け入れ条件（AC）に 1 つずつ当てた。
   - git の引数で外のコマンドを動かす形（F32・V8 の 8 形）: 表の 1 行目で、一覧に無いものとして消える。
   - 前置きの代入（F29・F30）: 4-1 の前置き・包みの語の規則で止まる。
   - F31・F34・F35: 表の 3 行目で、オプションの完全一致、単調な判定、区切りの印によって消える。
   - 書き先の F12（`remotes/origin/develop`・`--refmap`）: 位置引数の確かめと、一覧に無いオプションで消える。fix-loop で `--` の後ろも確かめるようになった。
   - docker の F13・F7・F14: docker の起動オプションを入れず、`build` を止めるので消える。
   - F21（bare の `HEAD`＋`commondir`）: 個別に直す。4-2 の `_i600_root`。
   - F6（起動役）: 4-5 と AC5。
   - F18〜F20: 4-1 で外で動くかの読み分けをやめるので再現しない。TC-A9 で確かめる。
   - 敵対的レビューの Medium（ESLint の compose）: 4-6 と AC6。
   - 敵対的レビューの Medium（TC-S2 の `denyWrite`）: 4-7 と AC7。`denyRead` も確かめるので、I430 F4 より広い。
   - マージ後の実測: AC9 と manual_test No.1〜3。
   - 表に載っていて、イシューの「現状の問題」には無いもの: F22・F27・F33・F36（Low）。余分に拾っているだけで、漏れではない。
2. **イシューの「含む」「実装対象」の行が計画に落ちているか。** 次の項目がすべて計画に入っている。
   - `i600_cases.py` の直し。
   - corpus のキャッシュ（4-8）。
   - `reviewed-hook.sh`・`lint-frontend.sh`・`test_settings_permissions.sh`・ドキュメント 3 点。
   - 一覧 F27 の「外で動く形」の定義を 1 か所にまとめること（4-1 の末尾）。
   - backlog の同梱を決める台帳の一覧。
   - gh を別イシュー（#712）に回すこと。
3. **脅威の網羅漏れ。** 設計レビューの D1〜D4 と、fix-loop で足した振り向け・ブレース展開・別の区間の環境変数・`case`・綴りの隠し方まで、TC と FG が付いている。残っているのは、意図的な回避（R8）、版が変わったときの一覧の意味（R9）、履歴の版に戻す形（R14）だけ。どれも脅威モデルの対象外か受け入れ済みで、Low 扱い。

AC9 の実測は、イシューでは I600 のマージ後の項目で、計画の「後に回す」表では I710 自身の実測として #712 に回している。2 つは別の項目として分けて書いてあり、食い違いではない。

> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 5
REVIEWED_COMMIT: 0787b8d72f4c51353a66f8085c68dd8c5bb70efa
ROUNDS: 1
VERDICT: HIGH
