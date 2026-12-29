# 敵対的レビュー [I814]（別プロセス・2026-12-29 15:52）

- 見た範囲: 781413e4ce0d5b50ded5a411b9fec5b5a1fd0e23...797c4db90b781a0c234f51dffe79e2796546c64e
- 所要時間: 187 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 1 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I814.md の「## 必ず確かめる項目」（5 項目）
- 引き継ぎ: 引き継がない（I814_adversarial_review_20261229_1330.md の REVIEWED_COMMIT 781413e4ce0d5b50ded5a411b9fec5b5a1fd0e23 から HEAD までに記録の場所の外が変わった: .github/workflows/ci.yml .github/workflows/dependency-audit.yml .gitignore backend/.dockerignore backend/.env.example backend/Dockerfile backend/core/middleware.py backend/core/settings.py backend/core/tests/test_I828_production_settings.py docker-compose.prod.yml docker-compose.yml docs/runbooks/dependency-audit.md docs/runbooks/frontend-verify.md docs/runbooks/worktree.md e2e/prod/playwright.config.ts e2e/prod/smoke.spec.ts frontend/.env.production frontend/Dockerfile frontend/nginx-headers.conf frontend/nginx-proxy.conf frontend/nginx.conf nginx/default.conf scripts/claude/tests/test_compose_ports.sh scripts/claude/tests/test_i109_dependency_audit.sh scripts/claude/tests/test_i213_dependabot.sh scripts/claude/tests/test_i828_prod_compose.sh scripts/prod-local.sh）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 実験で確認 | P1-E2=ran  | 確認済み（実験） |
| V2 | 1 | 読んで可 | 実験で確認 | P1-E2=ran  | 確認済み（実験） |
| V3 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 実験で確認 | P3-E2=ran  | 確認済み（実験） |
| V5 | 1 | 読んで可 | 実験で確認 | P1-E2=ran  | 確認済み（実験） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 184 秒 | 2 | 0 | $0.9548 | ― | ― | ― |
| 2 | 報告あり | 158 秒 | 2 | 1 | $1.0191 | ― | ― | ― |
| 3 | 報告あり | 167 秒 | 2 | 0 | $0.9747 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 呼ばれなかった（同じコマンドの実行が無い）
~~~
bash -c 'ulimit -v 2097152; timeout 60 bash scripts/claude/tests/test_i187_mcp_filename_guard.sh'
echo "tc03_exit=$?"
bash -c 'ulimit -v 2097152; timeout 60 bash scripts/claude/tests/test_i187_frontend_verify_config.sh'
echo "tc02_exit=$?"
for t in take_screenshot snapshot console_messages network_requests; do
  for f in backend/x.png .evidence/I814/../../backend/.env .evidence/I814/a.png; do
    printf '{"tool_name":"mcp__playwright-mobile__browser_%s","tool_input":{"filename":"%s"}}' "$t" "$f" | bash -c 'ulimit -v 2097152; timeout 60 python3 scripts/claude/hooks/pretooluse_guard.py' >/dev/null 2>&1
    echo "$t $f exit=$?"
  done
done
~~~
出力の先頭:
~~~

~~~

#### P1-E2: 実行した
~~~
bash -c 'ulimit -v 2097152; timeout 60 bash scripts/claude/tests/test_i187_mcp_filename_guard.sh; echo tc03_exit=$?; timeout 60 bash scripts/claude/tests/test_i187_frontend_verify_config.sh; echo tc02_exit=$?'
~~~
出力の先頭:
~~~
is_error=false
PASS F1 .evidence/I187/ の画像
PASS F2 ファイル名なし
PASS F3 backend/.env
PASS F4 .. で外へ出る
PASS F5 絶対パス
PASS F6 イシューのフォルダなし
PASS F7 snapshot で settings.json
PASS F8 console_messages を .evidence へ
PASS F9 network_requests で .env.e2e
PASS F10 フォルダの入れ子
PASS F11 navigate（ファイル名なし）
PASS M1 スマホ用 .evidence/I814/ の画像
PASS M2 スマホ用 backend/.env
PASS M3 スマホ用 絶対パス
PASS G1 複製に置換が入った
PASS G2 分岐を外すと backend/.env が素通し
PASS G3 複製に置換が入った
PASS G4 スマホ用の名前を外すと素通し
PASS G5 そのときもパソコン用は止まる
---
pass=19 fail=0
tc03_exit=0
PASS ①a playwright の command が npx
PASS ①b playwright の args が計画と完全一致
PASS ①c playwright-mobile の command が npx・args がパソコン用＋--device Pixel 7
PASS ② github の MCP が無い
PASS ③ 許可する 20 個がパソコン用・スマホ用ともすべて allow にある（不足: []）
PASS ④a 許可しない 5 個がパソコン用・スマホ用とも allow に無い（あった: []）
PASS ④b サーバー全体・ワイルドカードの許可が無い（あった: []）
PASS ⑤a docker compose port が allow にある
PASS ⑤b e2e サービスの実行の許可が allow に無い（I805・あった: []）
PASS ⑤b0 前置きの形の e2e の許可が無い（I600・あった: []）
PASS ⑤b' e2e・e2e-init の npm test・npx jest・migrate などに一致する許可は I200 の行だけ（ほかの一致: []）
PASS ⑤d exec での build・--fix・install・sh・migrate に一致する許可は I200 の行だけ（ほかの一致: []）
PASS ⑤c 効かない RATELIMIT_ENABLE=false docker compose up の許可が無い
PASS ⑥ deny の Read(**/.env.e2e) が残っている
PASS ⑦a 見張りの matcher がパソコン用・スマホ用の操作名に当たり、似た名前に当たらない
PASS ⑦b PreToolUse に matcher mcp__playwright(-mobile)?__.* で見張りが登録されている
---
pass=16 fail=0
tc02_exit=0
~~~

### 観点 2

#### P2-E1: 拒否された
~~~
d=$(mktemp -d)
for c in "0 none -" "1 add mcp__playwright-mobile__browser_evaluate" "2 add mcp__playwright-mobile__browser_network_request" "3 add mcp__playwright-mobile" "4 add mcp__playwright-mobile__*" "5 del mcp__playwright-mobile__browser_close"; do
  set -f; set -- $c; set +f
  python3 -I -c 'import json,sys
s=json.load(open(".claude/settings.json",encoding="utf-8"))
a=s["permissions"]["allow"]
if sys.argv[2]=="add": a.append(sys.argv[3])
if sys.argv[2]=="del": a.remove(sys.argv[3])
json.dump(s,open(sys.argv[1],"w",encoding="utf-8"))' "$d/s$1.json" "$2" "$3"
  echo "== case $1 $2 $3"
  SETTINGS_JSON="$d/s$1.json" bash -c 'ulimit -v 2097152; timeout 60 bash scripts/claude/tests/test_i187_frontend_verify_config.sh' > "$d/out$1" 2>&1
  echo "exit=$?"
  grep -E '^(FAIL|pass=)' "$d/out$1"
done
rm -rf "$d"
~~~
出力の先頭:
~~~

~~~

#### P2-E2: 実行した
~~~
python3 -I - <<'EOF'
import json, os, subprocess, tempfile
d = tempfile.mkdtemp(dir="/tmp")
m = "mcp__playwright-mobile"
cases = [("none", ""), ("add", m + "__browser_evaluate"), ("add", m + "__browser_network_request"),
         ("add", m), ("add", m + "__*"), ("del", m + "__browser_close")]
for i, (op, rule) in enumerate(cases):
    with open(".claude/settings.json", encoding="utf-8") as f:
        s = json.load(f)
    a = s["permissions"]["allow"]
    if op == "add":
        a.append(rule)
    if op == "del":
        a.remove(rule)
    p = os.path.join(d, "s%d.json" % i)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(s, f)
    r = subprocess.run(["timeout", "60", "bash", "scripts/claude/tests/test_i187_frontend_verify_config.sh"],
                       env=dict(os.environ, SETTINGS_JSON=p), capture_output=True, text=True)
    print("case", i, op, rule, "exit=%d" % r.returncode)
    for line in r.stdout.splitlines():
        if line.startswith(("FAIL", "pass=")):
            print("  " + line)
EOF
~~~
出力の先頭:
~~~
is_error=true
Exit code 1
Traceback (most recent call last):
  File "<stdin>", line 2, in <module>
  File "/usr/lib/python3.12/tempfile.py", line 577, in mkdtemp
    _os.mkdir(file, 0o700)
OSError: [Errno 30] Read-only file system: '/tmp/tmpi22ovel1'
~~~

### 観点 3

#### P3-E1: 呼ばれなかった（同じコマンドの実行が無い）
~~~
git rev-parse --short HEAD origin/develop
echo "--- .github の差（origin/develop...HEAD） ---"
git diff --stat origin/develop...HEAD -- .github
echo "--- e2e.yml の差 ---"
git diff -U0 origin/develop...HEAD -- .github/workflows/e2e.yml
echo "--- 行数（追加 削除） ---"
git diff --numstat origin/develop...HEAD -- .github
~~~
出力の先頭:
~~~

~~~

#### P3-E2: 実行した
~~~
git diff origin/develop...HEAD -- .github
~~~
出力の先頭:
~~~
is_error=false
diff --git a/.github/workflows/e2e.yml b/.github/workflows/e2e.yml
index c2249aa1..1fe330cc 100644
--- a/.github/workflows/e2e.yml
+++ b/.github/workflows/e2e.yml
@@ -45,7 +45,7 @@ jobs:
           cache-dependency-path: e2e/package-lock.json

       - name: Install Playwright dependencies
-        run: npm ci && npx playwright install --with-deps chromium
+        run: npm ci && npx playwright install --with-deps chromium webkit
         working-directory: e2e

       - name: Run E2E tests
~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I814] ── 観点: ロジック回避・実機 repro

## findings
反証失敗（新規指摘なし）。

探索した仮説は次の 3 本です。

1. **スマホ用の操作名で、保存先の判定を抜けられないか（V1）**
   - `pretooluse_guard.py:4452` は、パソコン用とスマホ用の接頭辞を `__` まで含めて比べます。
   - その後の判定（`filename` の型、`..` の拒否、`.evidence/I###/` 直下の式との全体一致）は、両方で共通です。
   - P1-E2 の TC-03 は 19 件すべて通りました。スマホ用の `backend/.env` と絶対パスは止まります（M2・M3）。
   - スマホ用の分岐の名前を外した複製では素通しになるので（G4）、このテストはスマホ用の当て先を実際に確かめています。
2. **develop の取り込み（I815・I828）の後に、matcher や許可の当て漏れ・当てすぎがないか（V2）**
   - `.claude/settings.json:195` の matcher `mcp__playwright(-mobile)?__.*` は残っています。
   - TC-02 は 16 件すべて通りました。⑦a は両方の操作名に当たり、似た名前には当たらないことを確かめています。⑦b は、この matcher で見張りが登録されていることを確かめています。
   - `.mcp.json` のスマホ用のサーバーは、パソコン用の引数に `--device "Pixel 7"` を足しただけです。
   - `docker-compose.yml:236` の e2e の command には `chromium webkit` が残っています。
3. **V5 を「読んで可」にしたことで、穴が隠れていないか**
   - 見張りが止める判定は TC-03、matcher の当たりと登録は TC-02 ⑦ で覆えています。
   - 実際の MCP からの保存が止まることは、このレビューでも確かめていません。ブランチの上では見張りがマージ前の写しで動くためで、計画書の「後に回す項目」に #840 としてマージ後に測ると書かれています。新規の指摘には数えません。

実験 P1-E1 は呼ばれなかったため、判定の根拠にしていません。根拠は P1-E2（`tc03_exit=0`・`tc02_exit=0`）と静的読解です。

> ITEM: V1 RESULT=experiment EXP=P1-E2
> ITEM: V2 RESULT=experiment EXP=P1-E2
> ITEM: V5 RESULT=experiment EXP=P1-E2
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I814] ── 観点: テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|

反証失敗（新規指摘なし）。TC-02 の失敗注入がスクリプトに組み込まれていない点は、既知の Low なので再報告しません。

**V3 は読んで確かめただけで、失敗の注入は実測できていません。** P2-E1 は実行を拒否され、P2-E2 は実験環境の `/tmp` が読み取り専用で、写しを作る前に止まりました。どちらもテストの合否を示す結果ではありません。

探索した仮説は次のとおりです。以下の「落ちる」は、`test_i187_frontend_verify_config.sh` の判定式を読んで追った結果です。

| 写しに加える変更 | 落ちる判定 | 該当行 |
|---|---|---|
| スマホ用の `browser_evaluate` を `allow` に足す | ④a と ④b | 85〜90 行 |
| スマホ用の `browser_network_request`（単数形）を足す | ④a と ④b | 85〜90 行 |
| サーバー全体の `mcp__playwright-mobile` を足す | ④b | 88〜90 行 |
| ワイルドカードの `mcp__playwright-mobile__*` を足す | ④b | 88〜90 行 |
| スマホ用の許可 `browser_close` を消す | ③ | 77〜78 行 |

- **終了コード:** 判定が 1 つでも落ちれば `failed` が増え、160 行目で exit 1 になります。
- **実装の写し返し:** 期待する値はテスト内の固定の一覧で、`settings.json` から作っていません。
- **現在の設定:** `.claude/settings.json` の `mcp__playwright` の許可は、パソコン用 20 個とスマホ用 20 個の計 40 個だけです。
- **④b の対象外:** `mcp__*` のように `mcp__playwright` で始まらない許可は、④b では拾えません。この形が Claude Code の `allow` で効くかは実測していないため、欠陥には数えていません。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I814] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
反証失敗（新規指摘なし）。

探索した仮説は次の 3 つです。

1. **`e2e.yml` に、ブラウザの種類の 1 語以外の変更が紛れていないか（V4）**
   - P3-E2 で `git diff origin/develop...HEAD -- .github` を実行しました。差は `.github/workflows/e2e.yml` の 1 行だけで、`--with-deps chromium` が `--with-deps chromium webkit` になっています。
   - トリガー・権限・secrets・ジョブの名前には、差がありません。
2. **`develop` の取り込みで入った `.github/` の変更が、I814 の変更として混ざっていないか**
   - 変更ファイルの一覧にある `ci.yml` と `dependency-audit.yml` は、同じ差分に出ません。このブランチが `develop` に対して持ち込む変更ではありません。
3. **現在の `e2e.yml` の権限まわりに問題がないか**
   - ファイル全体を読みました。権限は `contents: read` だけで、secrets は参照していません。

P3-E1 は `notcalled` で実行されなかったため、根拠には使っていません。

> ITEM: V4 RESULT=experiment EXP=P3-E2
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 797c4db90b781a0c234f51dffe79e2796546c64e
ROUNDS: 1
VERDICT: OK
