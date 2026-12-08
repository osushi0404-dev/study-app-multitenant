# 敵対的レビュー [I710]（別プロセス・2026-12-08 17:21）

- 見た範囲: 0787b8d72f4c51353a66f8085c68dd8c5bb70efa...2889f9e32375939594a65f14422d7a0436286a9e
- 所要時間: 175 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I710.md の「## 必ず確かめる項目」（7 項目）
- 引き継ぎ: 引き継ぐ項目なし（I710_adversarial_review_20261208_1701.md で実験により確認済みの項目が無い）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |
| V2 | 1 | 読んで可 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |
| V3 | 1 | 読んで可 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |
| V4 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V6 | 1 | 読んで可 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |
| V7 | 1 | 読んで可 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 173 秒 | 1 | 0 | $0.9746 | ― | ― | ― |
| 2 | 報告あり | 15 秒 | 0 | 0 | $0.1371 | ― | ― | ― |
| 3 | 報告あり | 15 秒 | 0 | 0 | $0.1644 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 実行した
~~~
bash -c 'ulimit -v 2097152; timeout 120 bash scripts/claude/tests/test_i710_guard_allowlist.sh 2>&1 | tail -n 40'
~~~
出力の先頭:
~~~
is_error=false
    止まらない: git log origin/develop>docs/x
    止まらない: git log HEAD>.claude/settings.json
PASS FG39 語の途中のリダイレクトの確かめを外すと TC-G18 が不合格
    止まらない: git rm --ignore-unmatch "0<" .claude/settings.json
    止まらない: git log '>x' HEAD
PASS FG40 引用符で包んだリダイレクトの印の確かめを外すと TC-G18 が不合格
    止まらない: git log --format=x {--output=docs/x,HEAD}
    止まらない: git archive {-odocs/x.tar,HEAD}
    止まらない: git log HEAD{--output=x,}
    止まらない: git log {1..3}
PASS FG41 ブレース展開の確かめを外すと TC-G18 が不合格
    止まらない: git fetch -- other main
    止まらない: git push -- other HEAD:refs/heads/x
    止まらない: git fetch origin -- main:refs/heads/x
PASS FG42 -- の後ろを外すと TC-G19 が不合格
    止まらない: git checkout HEAD -- .
    止まらない: git restore --source=HEAD -- .
    止まらない: git checkout .
    止まらない: git clean -n -- .
PASS FG43 最上位の確かめを rm だけにすると TC-G20 が不合格
    止まらない: export GIT_CONFIG_PARAMETERS=x; git status
    止まらない: GIT_DIR=x; git status
    止まらない: export DOCKER_HOST=tcp://x; docker ps
    止まらない: declare -x GIT_DIR=x && git status
    止まらない: source x.sh && git status
PASS FG44 前の区間の環境変数の確かめを外すと TC-G21 が不合格
    止まらない: case a in a) git config core.hooksPath x ;; esac
    止まらない: f(){ git status; }; f
    止まらない: function f { git status; }
PASS FG45 case・関数の確かめを外すと TC-G22 が不合格
    止まらない: 'g'it config core.hooksPath x
    止まらない: g\it status
    止まらない: 'docker' ps
PASS FG46 引用符で綴った名前の確かめを外すと TC-G22 が不合格
    止まらない: git log --output=.clau?e/x HEAD
    止まらない: git log HEAD > .clau*/settings.json
PASS FG47 行き先のワイルドカードの確かめを外すと TC-G23 が不合格
    止まらない: git -C /tmp/claude-1000/tmp.NxPnzHjDnr/r2 branch -- newb
PASS FG48 branch の -- の後ろを読み取りに数えると TC-G16 が不合格
pass=96 fail=0
~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I710] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | D1 | `git config --global --list` と `--system --list`、`--show-origin` は読み取りの形として通る。外で動く git がホストの `~/.gitconfig` を読んで出力する。秘密のパスとは扱われない。資格情報を gitconfig に埋めていれば見える。事故の経路としては弱い | `pretooluse_guard.py:1482-1485`、`_git_pos_config` | 静的読解 |
| Low | D2 | `git help <名前>` は位置引数の確かめが無く、外で man を起動する。固定のコマンドで、書き込みは無い | `pretooluse_guard.py:1506` | 静的読解 |

反証失敗（Critical/High の新規指摘なし）。

探索した仮説:
- **外のコマンドを動かすオプション**
  - `--upload-pack`、`--ext-diff`、`-O`、`--exec`、`-x`、`-c`、`--git-dir`、`--exec-path`、`-i` はどれも一覧に無い。長い形は完全一致で、略した書き方は止まる。
  - 短い形をまとめた形は 1 字ずつ照らし、一覧に無い字があれば止まる。
- **書き出す先**
  - `--output` と `archive -o` は、`=` の形・空白の形・くっつけた形のどれでも行き先を確かめる。
  - 振り向けは、位置引数・`--` の後ろ・compose のサービス名の後ろのどれも確かめる。
  - 語の途中のリダイレクト、引用符で包んだ印、ブレース展開は止まる（FG39〜FG41 が合格）。
- **`--` の後ろ**
  - `fetch`・`pull`・`push`・`ls-remote` と、パスを取る書き込み、`config` は `--` の後ろも確かめる（FG42・FG43 が合格）。
- **前の区間の環境変数・case・関数・引用符で綴った名前**
  - 止まる（FG44〜FG46 が合格）。
  - ワイルドカードの行き先も止まる（FG47 が合格）。
  - 別のワークツリーでの `branch -- name` も止まる（FG48 が合格）。
- **docker の秘密の表示**
  - `docker compose config`・`docker inspect`・`printenv` は一覧を通るが、後ろの確認（ask）が受け持つ（`pretooluse_guard.py:3312-3332`）。
- **`reset`・`add` の `.claude/` への書き込み**
  - 作業ツリーに書くのはレビュー済みの中身だけで、計画の R14 で受け入れ済み。

実験の結果:
- P1-E1 は `test_i710_guard_allowlist.sh` を流し、`pass=96 fail=0` だった（出力は末尾 40 行だけ）。
- TC-G18〜G23 に当たる FG39〜FG48 はすべて合格した。
- V1・V2・V3・V6・V7 のそれ以外の TC・FG は、実験の出力に出た範囲では失敗が無い。末尾 40 行より前の分は個別には見ていない。
- 起動役の `merge-base`・`archive`（V6）と、区間の読み違いの本体（`_i710_split_marks`・`_i710_raw_marks`）は、コードを直接は読んでいない。この 2 つは決定論の TC の合格で確かめた。

> ITEM: V1 RESULT=experiment EXP=P1-E1
> ITEM: V2 RESULT=experiment EXP=P1-E1
> ITEM: V3 RESULT=experiment EXP=P1-E1
> ITEM: V6 RESULT=experiment EXP=P1-E1
> ITEM: V7 RESULT=experiment EXP=P1-E1
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I710] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | false-green（許す側） | `passes()` は標準エラーに `I710`・`I600` が無いことだけを見る。文書の「通る」の定義は終了コード 0 で `"ask"` なし。許す側の TC は、普段の形が別の規則で止まっても合格のままになる。既知の `I710_adversarial_review_20261208_1701.md` の観点 2 と同じ指摘なので、件数には数えない | `i710_cases.py:79-81` | 静的読解 |
| Low | FG の検出が広い | FG4・FG5 などは、TC 群のどれか 1 つでも止まらなければ「不合格になる」と数える。規則ごとに専用の形を持たない。FG4 は A5 の `git fetch origin \& ls` が検出する | `i710_cases.py:478-481` | 静的読解 |

V4 の判定は読んで確認した。
- FG3・4・5・6・7・8・9・20・22・27・28・29 は、いずれも規則の行を `if False:` に置き換える形で壊している。
- `patch_text` は置き換え元が 1 つだけあることを assert する。空振りの FG は落ちる。
- 規則の 7 種類（サブコマンド・オプション・位置引数・`$`・前置き・包みの語・区切りの印）に、それぞれ対応する FG がある。

反証失敗（新規指摘なし）。探索した仮説:
- FG が構文エラーなどで偽の「検出」になる形。見つけていない。
- 置き換えが空振りして黙って合格になる形。assert で防がれている。
- 許す側の `passes()` が緩いこと。既知の指摘と同一。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I710] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:

1. **「現状の問題」の行が対応表に載っていない。**
   - イシューの全行を、計画書 9 の対応表（207〜220 行）と AC2（33 行）に 1 つずつ当てた。
   - F32・V8、F29・F30、F31・F34・F35、F12、F13・F7・F14、F21、F6 は、対応表に行がある。
   - ESLint のフックの compose（V1/V9）と TC-S2（V7）、F18〜F20、マージ後の実測（AC9）も、対応表か AC に載っている。
   - 表にあってイシューに無い F22・F27・F33・F36 は、余分に拾っているだけで、漏れではない。
2. **イシューの「含む」「実装対象」が計画に落ちていない。**
   - `i600_cases.py` の直し、`reviewed-hook.sh`、`lint-frontend.sh`、`test_settings_permissions.sh`、ドキュメント 3 点は、計画に入っている。
   - backlog の同梱の振り分けと、gh を別イシューに回すことも、計画に入っている。
3. **脅威の網羅漏れ。**
   - 設計レビューの D1〜D4 と、fix-loop で足した振り向け・ブレース展開・環境変数・`case`・引用符で綴った名前は、TC と FG が付いている。
   - 台帳に残る open の F10〜F18 は Medium 以下で、多くは意図的な回避（R8）に近い形（`builtin export`・`NAME+=`・ANSI-C 引用符）だ。脅威モデルの対象外で、Low 扱いにする。
   - F12（`f () {` の空白）と F16（リダイレクトを前に付けた呼び出し）は、普通の書き方による事故に近い。ただし台帳が既知で、報告済みなので再報告しない。

> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 2889f9e32375939594a65f14422d7a0436286a9e
ROUNDS: 1
VERDICT: OK
