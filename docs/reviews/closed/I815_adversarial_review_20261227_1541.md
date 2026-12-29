# 敵対的レビュー [I815]（別プロセス・2026-12-27 15:41）

- 見た範囲: origin/develop...4891002361c7510cab6d39f00e5c77efa799387c
- 所要時間: 152 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 2 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I815.md の「## 必ず確かめる項目」（3 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 実験で確認 | P1-E3=ran  | 確認済み（実験） |
| V2 | 2 | 読んで可 | 実験で確認 | P2-E1=ran  | 確認済み（実験） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 149 秒 | 2 | 1 | $0.8928 | ― | ― | ― |
| 2 | 報告あり | 102 秒 | 1 | 1 | $0.5374 | ― | ― | ― |
| 3 | 報告あり | 68 秒 | 1 | 0 | $0.5544 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 拒否された
~~~
timeout 120 docker compose exec -T backend python - <<'PY'
import sys, io, contextlib
import pip_audit._cli as cli
from pip_audit._service.interface import VulnerabilityResult

IGN = "CVE-2026-137940"

def v(i, aliases=()):
    return VulnerabilityResult(id=i, description="x", fix_versions=[], aliases=set(aliases), published=None)

def run(name, table, extra=("--ignore-vuln", IGN)):
    def query(self, spec):
        return spec, list(table.get(spec.canonical_name, []))
    cli.PyPIService.query = query
    sys.argv = ["pip-audit", "--progress-spinner", "off", *extra]
    out, err = io.StringIO(), io.StringIO()
    rc = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            cli.audit()
        except SystemExit as e:
            rc = e.code
    print("=== %s: exit=%s" % (name, rc))
    print((out.getvalue() + err.getvalue()).strip()[:600])

run("A0 target only, no ignore", {"pillow": [v(IGN)]}, extra=())
run("A1 target only (as id)", {"pillow": [v(IGN)]})
run("A2 target only (as alias of GHSA)", {"pillow": [v("GHSA-rr9w-vmjp-9cg9", [IGN])]})
run("B target + other on pillow", {"pillow": [v(IGN), v("CVE-0000-1111")]})
run("C target on pillow + other package", {"pillow": [v(IGN)], "django": [v("CVE-0000-2222")]})
run("D similar number", {"pillow": [v("CVE-2026-13794"), v("CVE-2026-1379400")]})
PY
~~~
出力の先頭:
~~~

~~~

#### P1-E2: 実行した
~~~
bash -c 'ulimit -v 2097152; timeout 60 bash scripts/claude/tests/test_i109_dependency_audit.sh'; echo "exit=$?"
~~~
出力の先頭:
~~~
is_error=false
OK: workflow YAML 構文
OK: cron 値（UTC22:00=JST7:00 毎日）
OK: checkout ref: develop（監査対象の固定）
OK: permissions: issues: write
OK: permissions: contents: read（最小権限）
OK: 手動トリガー（workflow_dispatch）
OK: テスト用 simulate 分岐の存在
OK: backend 監査コマンドの CI 同一性（ペア検証・例外も一致）
OK: 失敗の注入: (a) ci.yml だけに例外を追加
OK: 失敗の注入: (b) 毎日の監査だけに例外を追加
OK: 失敗の注入: (c) 両方に決めていない例外を追加
OK: 失敗の注入: (d) ci.yml の失敗の握りつぶし
OK: 失敗の注入: (e) 毎日の監査の失敗の握りつぶし
OK: 失敗の注入: (f) ci.yml の監査の行を削除
OK: 失敗の注入: (g) 毎日の監査の pipefail を削除
OK: frontend 監査コマンドの CI 同一性（ペア検証・high 以上）
OK: frontend 監査に --audit-level=critical・--omit=dev が残っていない
OK: 起票スクリプト bash 構文
OK: runbook 実在
OK: CLAUDE.md 参照行
OK: 起票 body の runbook 参照（実在パス）
OK: 重複防止A: 既存なし → create 1回・comment 0回
OK: 重複防止B: 既存あり → comment 1回・create 0回
OK: KIND 許可リスト: badkind → exit 2

RESULT: OK
exit=0
~~~

#### P1-E3: 実行した
~~~
docker compose exec -T backend python -c '
import sys, io, contextlib
import pip_audit._cli as cli
from pip_audit._service.interface import VulnerabilityResult

IGN = "CVE-2026-137940"

def v(i, aliases=()):
    return VulnerabilityResult(id=i, description="x", fix_versions=[], aliases=set(aliases), published=None)

def run(name, table, extra=("--ignore-vuln", IGN)):
    def query(self, spec):
        return spec, list(table.get(spec.canonical_name, []))
    cli.PyPIService.query = query
    sys.argv = ["pip-audit", "--progress-spinner", "off", *extra]
    out, err = io.StringIO(), io.StringIO()
    rc = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            cli.audit()
        except SystemExit as e:
            rc = e.code
    print("=== %s: exit=%s" % (name, rc))
    print((out.getvalue() + err.getvalue()).strip()[:600])

run("A0 target only, no ignore", {"pillow": [v(IGN)]}, extra=())
run("A1 target only (as id)", {"pillow": [v(IGN)]})
run("A2 target only (as alias of GHSA)", {"pillow": [v("GHSA-rr9w-vmjp-9cg9", [IGN])]})
run("B target + other on pillow", {"pillow": [v(IGN), v("CVE-0000-1111")]})
run("C target on pillow + other package", {"pillow": [v(IGN)], "django": [v("CVE-0000-2222")]})
run("D similar number", {"pillow": [v("CVE-2026-13794"), v("CVE-2026-1379400")]})
'
~~~
出力の先頭:
~~~
is_error=false
=== A0 target only, no ignore: exit=1
Name   Version ID              Fix Versions
------ ------- --------------- ------------
pillow 13.0.0  CVE-2026-137940
Found 1 known vulnerability in 1 package
=== A1 target only (as id): exit=0
No known vulnerabilities found, 1 ignored
=== A2 target only (as alias of GHSA): exit=0
No known vulnerabilities found, 1 ignored
=== B target + other on pillow: exit=1
Name   Version ID            Fix Versions
------ ------- ------------- ------------
pillow 13.0.0  CVE-0000-1111
Found 1 known vulnerability, ignored 1 in 1 package
=== C target on pillow + other package: exit=1
Name   Version ID            Fix Versions
------ ------- ------------- ------------
django 5.2.20  CVE-0000-2222
Found 1 known vulnerability, ignored 1 in 1 package
=== D similar number: exit=1
Name   Version ID               Fix Versions
------ ------- ---------------- ------------
pillow 13.0.0  CVE-2026-13794
pillow 13.0.0  CVE-2026-1379400
Found 2 known vulnerabilities in 1 package
~~~

### 観点 2

#### P2-E1: 実行した
~~~
bash -c 'ulimit -v 2097152; timeout 60 bash scripts/claude/tests/test_i109_dependency_audit.sh; echo "exit=$?"'
~~~
出力の先頭:
~~~
is_error=false
OK: workflow YAML 構文
OK: cron 値（UTC22:00=JST7:00 毎日）
OK: checkout ref: develop（監査対象の固定）
OK: permissions: issues: write
OK: permissions: contents: read（最小権限）
OK: 手動トリガー（workflow_dispatch）
OK: テスト用 simulate 分岐の存在
OK: backend 監査コマンドの CI 同一性（ペア検証・例外も一致）
OK: 失敗の注入: (a) ci.yml だけに例外を追加
OK: 失敗の注入: (b) 毎日の監査だけに例外を追加
OK: 失敗の注入: (c) 両方に決めていない例外を追加
OK: 失敗の注入: (d) ci.yml の失敗の握りつぶし
OK: 失敗の注入: (e) 毎日の監査の失敗の握りつぶし
OK: 失敗の注入: (f) ci.yml の監査の行を削除
OK: 失敗の注入: (g) 毎日の監査の pipefail を削除
OK: frontend 監査コマンドの CI 同一性（ペア検証・high 以上）
OK: frontend 監査に --audit-level=critical・--omit=dev が残っていない
OK: 起票スクリプト bash 構文
OK: runbook 実在
OK: CLAUDE.md 参照行
OK: 起票 body の runbook 参照（実在パス）
OK: 重複防止A: 既存なし → create 1回・comment 0回
OK: 重複防止B: 既存あり → comment 1回・create 0回
OK: KIND 許可リスト: badkind → exit 2

RESULT: OK
exit=0
~~~

#### P2-E2: 拒否された
~~~
d="$(mktemp -d /tmp/i815p2.XXXXXX)"
W=.github/workflows/dependency-audit.yml
C=.github/workflows/ci.yml
run() {
  sed -E "$2" "$W" > "$d/wf.yml"
  sed -E "$3" "$C" > "$d/ci.yml"
  ch=changed
  if cmp -s "$W" "$d/wf.yml" && cmp -s "$C" "$d/ci.yml"; then ch=UNCHANGED; fi
  out="$(I109_TEST_WF="$d/wf.yml" I109_TEST_CI_WF="$d/ci.yml" bash -c 'ulimit -v 2097152; timeout 60 bash scripts/claude/tests/test_i109_dependency_audit.sh' 2>&1)"
  rc=$?
  echo "$1: $ch rc=$rc $(printf '%s\n' "$out" | grep -E '^(OK|NG): backend')"
}
run m1-daily-delete-cmd '/^ +pip-audit -r /d' ''
run m2-ci-drop-exception '' 's/ --ignore-vuln CVE-2026-137940$//'
run m3-daily-drop-exception 's/ --ignore-vuln CVE-2026-137940//' ''
run m4-ci-comment-out '' 's/run: pip-audit -r .*$/run: "# &"/;s/run: "# run: /run: "# /'
run m5-ci-append-semicolon-true '' 's/(run: pip-audit -r .*)$/\1; true/'
run m6-daily-set-plus-o 's/^( +)set -o pipefail$/&\n\1set +o pipefail/' ''
run m7-daily-pipefail-after-cmd '/^ +set -o pipefail$/d;s/^( +)(pip-audit -r .*)$/\1\2\n\1set -o pipefail/' ''
rm -rf "$d"
~~~
出力の先頭:
~~~

~~~

### 観点 3

#### P3-E1: 実行した
~~~
docker compose exec -T backend sh -c 'd=$(python -c "import PIL,os;print(os.path.dirname(os.path.dirname(PIL.__file__)))"); echo "site=$d"; python -c "import PIL;print(PIL.__version__)"; echo "--- outside PIL"; grep -rIl --include="*.py" ImageMath "$d" | grep -v "/PIL/"; echo "--- inside PIL"; grep -rIn --include="*.py" -E "import .*ImageMath|ImageMath\." "$d/PIL"; echo "--- done"'
~~~
出力の先頭:
~~~
is_error=true
Exit code 1
open /mnt/c/app/study-app-multitenant/.claude/worktrees/app-1/.env: permission denied
~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I815] ── 観点: 1. ロジック回避・実機 repro

## findings

反証失敗（新規指摘なし）。探索した仮説は次のとおりです。

| 仮説 | 結果 | 再現証跡 |
|---|---|---|
| 例外の指定で、ほかの脆弱性も見逃される | 成立しません。同じ部品(pillow)の別の番号でも、別の部品(django)の脆弱性でも exit 1 でした | P1-E3 の B・C |
| 番号が似た脆弱性(前の部分が同じ・後ろに桁が足されたもの)まで見逃される | 成立しません。2 件とも報告され、exit 1 でした | P1-E3 の D |
| 対象の脆弱性が GHSA の番号で届くと、例外が効かず CI が落ちる | 成立しません。別名に CVE の番号があれば見逃され、exit 0 でした | P1-E3 の A2 |
| 指定しなくても監査が通る(例外そのものが要らない、または確かめ方が空振りしている) | 成立しません。指定なしは exit 1、指定ありは exit 0 でした | P1-E3 の A0・A1 |
| ペア検証が、例外の追加・握りつぶし・コマンドの行の削除・`pipefail` の削除を見逃す | 変更後のテストは exit 0 で、失敗の注入 (a)〜(g) はすべて不一致と判定されました | P1-E2 |
| 行を `\` でつないで 2 つ目の例外を足すと通る | 成立しません。監査の行の末尾が変わり、全体の一致で不合格になります | 静的読解(`test_i109_dependency_audit.sh` 62〜70 行)。実験はしていません |

**確かめた範囲の限界**:
- P1-E3 は、脆弱性の情報源を差し替えて、開発コンテナに入っている部品を監査したものです。CI の `-r` で固定ファイルを読む経路と、実際の情報源への問い合わせは流していません。
- P1-E1 は拒否されたので、同じ内容を `python -c` の形にした P1-E3 で確かめました。

> ITEM: V1 RESULT=experiment EXP=P1-E3
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I815] ── 観点: 2. テストの false-green・tautology

## findings

反証は失敗しました（新規の Critical/High はありません）。V2 に挙げられた崩し方は、どれも不合格になります。

| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | テストの false-green | `pipefail` の確認は、backend のジョブのどこかに `set -o pipefail` の行があるかだけを見ています。そのため、後ろに `set +o pipefail` を足す、この行を `pip-audit` の後ろへ移す、同じジョブの別の step に移す、のどれでも合格します。この場合、`tee` が監査の失敗を隠します。今のワークフローに、この形はありません。普通の書き方の事故としては起きにくく、計画も行の一致より細かい読み取りは足さないと決めているため、Low とします。 | `scripts/claude/tests/test_i109_dependency_audit.sh:64,67` | 静的読解です。`job_block` は全 step の `run` をつなげて出し、`grep -qxF` は行の位置も後からの取り消しも見ません。崩した写しで流す実験（P2-E2）は拒否されたため、実測していません。 |

探索した仮説:
- **片方だけの例外・決めていない例外**: 2 つのワークフローの監査の行を、それぞれ行全体の一致で比べています。足す場合も削る場合も不一致になります。足す場合は注入 (a)〜(c) で実測しました（P2-E1）。削る場合は読んで確かめました。
- **コマンドの行の後ろの握りつぶし・行の削除**: 注入 (d)〜(f) が不一致になりました（P2-E1）。毎日の監査の側の行を消した場合は、比べる値が空になるので不一致です（読んで確かめた）。
- **`pipefail` の削除**: 注入 (g) が不一致になりました（P2-E1）。
- **注入そのものの空振り**: sed がどこにも当たらず写しが元のままなら NG になります。`job_block` が壊れて注入がすべて「不一致」に見える場合も、実物のペア検証が NG になるので、全体は合格しません。
- **例外を外した後**: 注入は架空の番号を足す形なので、今の例外の番号に頼っていません。

P2-E1 では、実物に対してテスト全体が `RESULT: OK`・exit 0 でした。

> ITEM: V2 RESULT=experiment EXP=P2-E1
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I815] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings

反証失敗（新規指摘なし）。探索した仮説は次のとおりです。

1. **アプリのコードが `ImageMath` を使っていて、例外の理由が崩れる**
   - 読んで確かめた範囲では崩れません。`docs/` を除くリポジトリ全体の grep で、`ImageMath` は 0 件でした。
   - PIL を読み込んでいるのはすべて `from PIL import Image` です。テスト以外では `backend/problems/utils.py` と `seed_e2e.py` だけです。
   - `utils.py:76-86` は、アップロードされた画像に `Image.open` と `image.size` を使うだけです。
2. **アプリ以外の部品（site-packages）が `ImageMath` を使っている**
   - これは今回も確かめられませんでした。実験 P3-E1 は、`docker compose` が `.env` を読めず（`permission denied`）exit 1 になり、中のコマンドは動いていません。
   - 根拠は、計画書に記録された grep の結果だけです。欠陥の証拠は無いので、指摘には数えません。
   - 担当の V3 は `backend/` の grep が対象なので、この判定には影響しません。
3. **develop にマージしても毎日の監査に例外が効かない**
   - 当たりません。`docs/runbooks/dependency-audit.md:57` に、既定のブランチは develop とあります。schedule はそこの定義で動きます。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 4891002361c7510cab6d39f00e5c77efa799387c
ROUNDS: 1
VERDICT: OK
