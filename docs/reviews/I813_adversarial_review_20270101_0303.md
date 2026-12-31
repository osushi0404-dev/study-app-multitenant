# 敵対的レビュー [I813]（別プロセス・2027-01-01 03:03）

- 見た範囲: origin/develop...61ec2f73d1e2c601e466f63f711f1e05336c8dc0
- 所要時間: 103 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I813.md の「## 必ず確かめる項目」（3 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 2 | 読んで可 | 実験で確認 | P2-E1=ran  | 確認済み（実験） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 73 秒 | 0 | 0 | $0.4073 | ― | ― | ― |
| 2 | 報告あり | 99 秒 | 1 | 0 | $0.9872 | ― | ― | ― |
| 3 | 報告あり | 73 秒 | 0 | 0 | $0.4480 | ― | ― | ― |

## 実験

### 観点 2

#### P2-E1: 実行した
~~~
bash -c 'ulimit -v 2097152; timeout 60 python3 -B - <<"EOF"
import ast, sys, types
src = open(".claude/hooks/unreviewed.py", encoding="utf-8").read()
tsrc = open("scripts/claude/tests/i599_cases.py", encoding="utf-8").read()
ns = {"LAUNCH": "python3 .claude/hooks/unreviewed.py run"}
for n in ast.parse(tsrc).body:
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("TS", "TS_L", "TS_PASS", "TS_STOP", "TS_SHAPE", "TS_NOT_SIMPLE"):
        exec(compile(ast.Module([n], []), "t", "exec"), ns)
TS, TS_L = ns["TS"], ns["TS_L"]
r = "/tmp"
def load(name, old=None, new=None):
    s = src
    if old is not None:
        assert old in s, name
        s = s.replace(old, new, 1)
    m = types.ModuleType("m_" + name); sys.modules[m.__name__] = m
    exec(compile(s, name, "exec"), m.__dict__)
    return m
def stopped(j, x, forms=(TS, TS_L)):
    got = [j.route(f"{f} {x}", r, r) for f in forms]
    return all(g.ask_reason is None and f"! {TS}" in (g.block_reason or "") for g in got)
def passed(j, x):
    a, b = (j.route(f"{f} {x}", r, r) for f in (TS, TS_L))
    return a == j.Route(new_command=f"{TS_L} {x}") and b == j.Route(analyze_as=f"{TS} {x}")
def failed(j):
    out = []
    out += ["PASS:" + x for x in ns["TS_PASS"] if not passed(j, x)]
    out += ["STOP:" + x for x in ns["TS_STOP"] if not stopped(j, x)]
    out += ["SHAPE:" + x for x in [*ns["TS_SHAPE"].values(), "mcp list", chr(39)+"a b"+chr(39)+" --model --mcp-config m.json"] if not stopped(j, x)]
    out += ["NS:" + x for x in ns["TS_NOT_SIMPLE"] if not stopped(j, x, (TS,))]
    return out
q = chr(39) + "a b" + chr(39)
probe = [q + " --permission-mode=bypassPermissions", q + " --permission-mode=dontAsk", q + " --setting-sources=user", q + " --setting-sources userproject"]
muts = {
 "orig": (None, None),
 "eq_value_unchecked": ("        v = val if eq else next(rest, None)\n", "        if eq:\n            continue\n        v = next(rest, None)\n"),
 "project_substring": ("\"project\" not in v.split(\",\")", "\"project\" not in v"),
 "no_table": ("if name not in TS_WITH_VALUE:", "if False:"),
 "no_noteq": ("name in TS_NO_VALUE and not eq", "name in TS_NO_VALUE"),
 "no_launcher_ts": ("stop = _test_session_block(args[1:]) if args and args[0] == TEST_SESSION else None", "stop = None"),
 "no_settings_branch": ("if name == \"--settings\":", "if False:"),
}
for k, (o, n) in muts.items():
    j = load(k, o, n)
    f = failed(j)
    print(k, "detected=%s" % bool(f), "n=%d" % len(f), f[:3], "probe_passed=", [p for p in probe if passed(j, p)])
EOF
'
~~~
出力の先頭:
~~~
is_error=false
orig detected=False n=0 [] probe_passed= []
eq_value_unchecked detected=False n=0 [] probe_passed= ["'a b' --permission-mode=bypassPermissions", "'a b' --permission-mode=dontAsk", "'a b' --setting-sources=user"]
project_substring detected=False n=0 [] probe_passed= ["'a b' --setting-sources userproject"]
no_table detected=True n=4 ["STOP:'a b' --mcp-config m.json", "STOP:'a b' --allowedTools Bash", "STOP:'a b' --append-system-prompt x"] probe_passed= []
no_noteq detected=True n=1 ["STOP:'a b' --verbose=x"] probe_passed= []
no_launcher_ts detected=True n=20 ["STOP:'a b' --settings .claude/settings.json", "STOP:'a b' --settings=/tmp/s.json", "STOP:'a b' --setting-sources user"] probe_passed= []
no_settings_branch detected=False n=0 [] probe_passed= []
~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I813] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 1 | 指示の文が `-` で始まると（箇条書きの「- …を確かめて」など）、引数の名前として扱われます。止まること自体は安全側です。ただし `name` は `=` より前の引数全体なので、指示の文が「許可の表に無い引数（…）」の理由にそのまま出ます。計画の必須条件「理由の文に指示の文を入れない」に反します。理由を読むのは書いた本人のセッションなので、実害は小さいです。 | `.claude/hooks/unreviewed.py:157`・`:163` | 静的読解。`a.startswith("-")` なら `partition("=")` の前半がそのまま理由の文に入る。実験はしていない |

Critical/High は**反証失敗（新規指摘なし）**です。実験はしておらず、すべてコードを読んで確かめました。探索した仮説は次の 3 本です。

1. **判定と bash の引数の読み方の差**
   - `#` 以降は、bash では捨てられ、`shlex`（`comments=False`）では引数として残ります。この差を使っても、判定が通して bash には危ない形が渡る組み合わせは作れませんでした。先頭の位置引数は両者で同じで、`#…` が増える分は「2 個以上」か「1 語」で止まる側に倒れます。
   - 展開・つなぎ・改行・`\`・`{}` は `NOT_SIMPLE_RE` で止まります。`~` は展開されますが、許可の確かめを越える使い方はありません。
2. **判定と `claude` の引数の読み方の差**
   - 値を複数取る `--tools`・`--disallowedTools` が後ろの語を飲み込んでも、判定は位置引数として数えるので、止まる側に倒れます。
   - 値の抜け、`-` で始まる値、`=` の形、同じ引数の 2 回目は、どれも出るたびに確かめられます。
   - `--`、短い引数（`-c` など）、値の要らない引数に `=` を付けた形は、表の外として止まります。
   - `claude` が引数名の省略形を受けないことは前提にしています（確かめていません）。
3. **判定を通らない道**
   - 起動役の形は、同じ `_test_session_block` を通ります。
   - `git …&&` でつないで起動役を呼ぶ形は、`LAUNCH_AT_BOUNDARY_RE` で止まります。
   - 前置きつきの形や、最上位でない cwd の形は、サンドボックスの中に残ります。承認も外での起動も起きません（計画どおり）。
   - 見張りは `block_reason` をほかの判定より先に処理します（`pretooluse_guard.py:4469`）。

`test-session.sh` は `-p --strict-mcp-config "$@"` で引数を渡すだけなので、入口側で引数の意味が変わることはありません。

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I813] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | 2 | **`=` の形の危ない値を「止まる」側で試していない。** `=` で渡した値の確かめを丸ごと飛ばす形に判定を壊しても、今の確かめ（TS_PASS・TS_STOP・TS_SHAPE・TS_NOT_SIMPLE）は 1 件も不合格にならない。その写しでは `--permission-mode=bypassPermissions`・`--permission-mode=dontAsk`・`--setting-sources=user` が承認なしで外に出る。今の判定はこの 3 つを通さないので、欠けているのは回帰を捕まえるテストだけ。直し方は、TS_STOP に `=` の形を足すこと。 | `scripts/claude/tests/i599_cases.py:158`〜`163`、`.claude/hooks/unreviewed.py:164` | P2-E1 `eq_value_unchecked`: `detected=False`。`probe_passed` に上の 3 つ |
| Low | 2 | `project` の判定を、カンマで分けた値の一致から部分一致（`"project" not in v`）に崩しても、不合格にならない。その写しでは `--setting-sources userproject` が通る。この値を claude 本体がどう扱うかは確かめていない。 | `i599_cases.py:158`〜`163`、`unreviewed.py:170` | P2-E1 `project_substring`: `detected=False` |
| Low | 2 | `--settings` の専用の分岐を外しても不合格にならない。表の外として止まるので守りは保たれる。失われるのは「`--setting-sources user,project` を使う」という案内（計画 4-1）で、これを見る確かめが無い。 | `unreviewed.py:160`〜`161`、`i599_cases.py:208`〜`211` | P2-E1 `no_settings_branch`: `detected=False` |
| Low | 2 | 「止める理由の文に、値と指示の文を出さない」の確かめは 3 つの入力だけで、`-` で始まる指示の文を試していない。`'- 秘密 の文'` のような指示の文は引数の名前とみなされ、全文が理由の文に入る読みになる。 | `i599_cases.py:208`〜`211`、`unreviewed.py:154`〜`163` | 静的読解（`=` が無ければ `partition("=")[0]` が語の全体になる。実測していない） |

V2 で挙げられた失敗の注入（TC-05・TC-05b・TC-I813-01）は、置き換え元が無ければ `assert` で落ちる作りです（`i599_cases.py:78`）。読んだ範囲では、それぞれ対応する守りを外しています。

失敗の注入を個別に持たない守りのうち、次の 3 つは外すと通常の確かめが不合格になります（P2-E1）。
- 表の外の引数の拒否
- `--verbose=x` を止める `not eq`
- 起動役の形での test-session の確かめ

> ITEM: V2 RESULT=experiment EXP=P2-E1
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I813] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | エッジケース（可変長の引数） | `--tools` と `--disallowedTools` は後ろの語をすべて値に取る（計画の調査結果 5）。判定は値を 1 語だけ取るので、`--tools Read "二語の 指示"` は「指示の文 1 個」として通る。しかし子の `claude` は指示の文を道具名として読み、指示の無いまま外で起きて失敗する見込み。守りは弱まらない。指示の文を先頭に書く案内は、2 個以上で止めたときにしか出ない。実験役の例は指示の文が先頭なので当たらない | `.claude/hooks/unreviewed.py:164-177` | 静的読解（`claude` の実際の動きは未実測） |
| Low | エッジケース（普段の書き方） | 指示の文の後ろに `# 説明` の注釈を付けると、`shlex` が `comments=False` なので注釈の語も位置引数に数える。結果は「指示の文を 2 つ以上渡しています」で止まる。止める側に倒れるが、理由の文からは原因が注釈だと分からない | `.claude/hooks/unreviewed.py:173-175`・`:198-200` | 静的読解 |

Critical・High は、反証失敗（新規指摘なし）です。探索した仮説は次の 3 本です。

1. **引数の読み方の差で、表の外の引数が通る**
   - 調べた形は、`=` 付き・値の抜け・`-` で始まる値・同じ引数の 2 回書き・`--`・短い形の引数・`#`・全角の空白・記号・改行です。
   - どれも停止するか、`bash` と同じ語の分け方になりました。
   - 見張りは `block_reason` を、ほかの判定より先に処理します（`pretooluse_guard.py:4468-4470`）。
2. **承認をなくしたことで、守りの無い子が外で起きる**
   - `--settings` と、`project` を含まない `--setting-sources` は止まります。
   - `bypassPermissions` と `dontAsk` も止まります。
   - 壊れた `.claude/settings.json` が無視されうる点は、過去のコードレビュー記録の F1（受け入れ R1）と同じなので、数えていません。
3. **受け入れ条件と案内の抜け**
   - 実験役の例と手順書の書き方を読みました。
   - 前置きを付けた形が中で動く点は、計画 4-1 で範囲外と決めてあります。

**V3 の確かめ（読んで確かめた）**
- **実験役の例**（`adversarial-reviewer.md:62`）: 引数はすべて表の中にあります。指示の文は 1 個、`manual` は許可のモードで、`--setting-sources` は `project` を含みます。引数に外に出す型の 6 語はありません。
- **手順書の書き方**: `danger-ops.md:60`・`:95`、`plan-writing-rules.md:174`、`github-app-setup.md:72` を読みました。勧めている `--setting-sources user,project` は判定を通り、外に出す型の語にも当たりません。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 61ec2f73d1e2c601e466f63f711f1e05336c8dc0
ROUNDS: 1
VERDICT: OK
