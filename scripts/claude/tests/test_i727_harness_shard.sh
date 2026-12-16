#!/usr/bin/env bash
# I727（plan_I727.md 4-6・auto_test TC-01〜TC-06）: ハーネスのテストを組に分けて CI で同時に流す仕組みを確かめる。
#   TC-01 shard.py の組を全部合わせると、どの一覧・N・重みでも全部のテストがちょうど 1 回ずつ
#   TC-02 run-all.sh --shard を通した実際の実行で、各テストがちょうど 1 回動く（--shard 無しの回帰も）
#   TC-03 壊れた組の指定はテストを流さずに失敗
#   TC-04 テストが組の数より少ないときの空の組
#   TC-05 ci.yml の組のジョブ（1/N〜N/N）とまとめのジョブ Harness Tests の形・runs-on
#   TC-06 まとめのジョブの判定（ci.yml の本物の step を結果の組み合わせごとに流す）
#   FG: 写し（shard.py・ci.yml・記録）を壊すと、対応する判定が不合格になること。本物のファイルは書き換えない
# 実行: bash scripts/claude/tests/run-all.sh scripts/claude/tests/test_i727_harness_shard.sh
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)" || exit 1
cd "$REPO_ROOT" || exit 1
SHARD_PY="scripts/claude/tests/shard.py"
WEIGHTS="scripts/claude/tests/shard-weights.txt"
RUN_ALL="scripts/claude/tests/run-all.sh"
CI=".github/workflows/ci.yml"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

pass=0; fail=0
ck() { if [ "$2" = "$3" ]; then printf 'PASS %s\n' "$1"; pass=$((pass+1));
       else printf 'FAIL %s expected=[%s] got=[%s]\n' "$1" "$2" "$3"; fail=$((fail+1)); fi; }
yn() { if "$@"; then echo yes; else echo no; fi; }

# ---------- TC-01: 組分けがちょうど 1 回ずつ ----------
# $1=shard.py のパス。食い違いを出して 1、無ければ 0
partition_check() {
  python3 -I - "$1" "$WEIGHTS" "$TMP" <<'PY'
import contextlib, glob, importlib.util, io, os, sys
path, weights_real, tmp = sys.argv[1:4]
spec = importlib.util.spec_from_file_location("shard_under_test", path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
ghost = os.path.join(tmp, "ghost-weights.txt")
with open(ghost, "w", encoding="utf-8") as f:
    f.write("# 一覧に無い名前だけ\n500 test_nothing_here.sh\n")
weight_files = [weights_real, os.path.join(tmp, "missing-weights.txt"), ghost]
real = sorted(glob.glob("scripts/claude/tests/test_*.sh"))
lists = [[], ["a/test_one.sh"], ["a/test_b.sh", "a/test_a.sh", "a/test_c.sh"], real]
errs = []


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = mod.main(argv)
    return rc, [l for l in out.getvalue().splitlines() if l]


for files in lists:
    for n in range(1, 7):
        for w in weight_files:
            got = []
            for k in range(1, n + 1):
                rc, lines = run(["--weights", w, str(k), str(n)] + files)
                if rc != 0:
                    errs.append(f"exit {rc}: n={n} k={k} 本数={len(files)}")
                got.extend(lines)
            if sorted(got) != sorted(files):
                errs.append(f"組を合わせると一覧と違う: n={n} 本数={len(files)} 重み={os.path.basename(w)}")
for bad in (["0", "4"], ["5", "4"], ["1", "0"], ["a", "4"], ["-1", "4"]):
    rc, _ = run(["--weights", weights_real] + bad + ["x/test_a.sh"])
    if rc != 2:
        errs.append(f"壊れた組の指定 {bad} で exit 2 にならない（{rc}）")
for e in errs[:10]:
    print(e)
sys.exit(1 if errs else 0)
PY
}
OUT="$(partition_check "$SHARD_PY" 2>&1)"; rc=$?
ck "TC-01 組を全部合わせると、どの一覧・N・重みでもちょうど 1 回ずつ" "0 []" "$rc [$OUT]"
# FG: 写しの shard.py を壊す（a: 名前の順で最後の 1 本をどの組にも出さない b: 1 番目の組のファイルをどの組にも出す）
sed 's/if group\[p\] == k - 1:/if group[p] == k - 1 and p != max(files):/' "$SHARD_PY" > "$TMP/shard_drop.py"
sed 's/if group\[p\] == k - 1:/if group[p] in (k - 1, 0):/' "$SHARD_PY" > "$TMP/shard_dup.py"
partition_check "$TMP/shard_drop.py" >/dev/null 2>&1; rc=$?
ck "FG-01a 写しの shard.py が 1 本を出さないと不合格（写しは書き換わっている）" "no 1" "$(yn cmp -s "$SHARD_PY" "$TMP/shard_drop.py") $rc"
partition_check "$TMP/shard_dup.py" >/dev/null 2>&1; rc=$?
ck "FG-01b 写しの shard.py が 1 本を 2 つの組に出すと不合格（写しは書き換わっている）" "no 1" "$(yn cmp -s "$SHARD_PY" "$TMP/shard_dup.py") $rc"

# ---------- TC-02〜TC-04: run-all.sh --shard を通した実際の実行 ----------
# ダミーのテスト（自分の名前を記録に 1 行足す）を $1 本作ったフォルダ $TMP/$2 を出す
mkdummy() {
  local d="$TMP/$2" i
  mkdir -p "$d"
  for i in $(seq 1 "$1"); do
    printf '#!/usr/bin/env bash\necho test_d%s >> "%s/log"\n' "$i" "$d" > "$d/test_d$i.sh"
  done
  echo "$d"
}
# 記録 $1 にフォルダ $2 の全部のテストの名前がちょうど 1 回ずつあれば 0
log_exact() {
  local want got f
  want="$(for f in "$2"/test_*.sh; do basename "$f" .sh; done | sort)"
  got="$(sort "$1" 2>/dev/null)"
  [ -n "$want" ] && [ "$want" = "$got" ]
}
D="$(mkdummy 9 d9)"
rcs=""
for k in 1 2 3 4; do
  TEST_DIR="$D" bash "$RUN_ALL" --shard "$k/4" > "$TMP/out_$k" 2>&1; rcs="$rcs $?"
  if [ "$k" -eq 3 ]; then cp "$D/log" "$TMP/log_first3"; fi
done
ck "TC-02 4 つの組を流すと全部 exit 0" " 0 0 0 0" "$rcs"
ck "TC-02 4 つの組で 9 本がちょうど 1 回ずつ動く" yes "$(yn log_exact "$D/log" "$D")"
ck "TC-02 組の先頭に shard K/N（M 本）を出す" yes "$(yn grep -q 'run-all: shard 1/4（' "$TMP/out_1")"
ck "FG-02 3 つの組だけの記録は不合格（欠けを見つける）" no "$(yn log_exact "$TMP/log_first3" "$D")"
rm -f "$D/log"
TEST_DIR="$D" bash "$RUN_ALL" > /dev/null 2>&1; rc=$?
ck "TC-02 --shard 無しは今までどおり 9 本を 1 回ずつ流す" "0 yes" "$rc $(yn log_exact "$D/log" "$D")"
rm -f "$D/log"

for spec in 0/4 5/4 1/0 a/4 1/4/2 ""; do
  TEST_DIR="$D" bash "$RUN_ALL" --shard "$spec" > /dev/null 2>&1; rc=$?
  ck "TC-03 壊れた組の指定（${spec:-空}）は流さずに失敗" "yes no" "$(yn [ "$rc" -ne 0 ]) $(yn [ -e "$D/log" ])"
  rm -f "$D/log"
done
TEST_DIR="$D" bash "$RUN_ALL" --shard > /dev/null 2>&1; rc=$?
ck "TC-03 --shard の後ろに値が無いと流さずに失敗" "yes no" "$(yn [ "$rc" -ne 0 ]) $(yn [ -e "$D/log" ])"
TEST_DIR="$D" bash "$RUN_ALL" --shard 1/4 "$D/test_d1.sh" > /dev/null 2>&1; rc=$?
ck "TC-03 --shard とファイルの指定を一緒に渡すと流さずに失敗" "yes no" "$(yn [ "$rc" -ne 0 ]) $(yn [ -e "$D/log" ])"
TEST_DIR="$D" bash "$RUN_ALL" --shard 1/1 > /dev/null 2>&1; rc=$?
ck "FG-03 正しい指定（1/1）なら流れる（判定が「流れた」を見分ける）" "0 yes" "$rc $(yn [ -e "$D/log" ])"

D2="$(mkdummy 2 d2)"
for k in 3 4; do
  TEST_DIR="$D2" bash "$RUN_ALL" --shard "$k/4" > "$TMP/out2_$k" 2>&1; rc=$?
  ck "TC-04 テスト 2 本の ${k}/4 は空の組で exit 0・何も流さない" "0 yes no" \
    "$rc $(yn grep -q '0 本' "$TMP/out2_$k") $(yn [ -e "$D2/log" ])"
done
for k in 1 2; do TEST_DIR="$D2" bash "$RUN_ALL" --shard "$k/4" > /dev/null 2>&1; done
ck "TC-04 テスト 2 本は 1/4・2/4 で 1 回ずつ動く" yes "$(yn log_exact "$D2/log" "$D2")"

# ---------- TC-05: ci.yml の組とまとめのジョブの形 ----------
# $1=ci.yml。食い違いを出して 1、無ければ 0
ci_shape() {
  python3 -I - "$1" <<'PY'
import re, sys, yaml
errs = []
jobs = (yaml.safe_load(open(sys.argv[1], encoding="utf-8")) or {}).get("jobs") or {}
shards = {jid: (j or {}) for jid, j in jobs.items() if re.fullmatch(r"harness-tests-[0-9]+", jid)}
n = len(shards)
if not n:
    errs.append("組のジョブ（harness-tests-<数字>）がありません")
specs = {jid: str((j.get("env") or {}).get("HARNESS_SHARD", "")) for jid, j in shards.items()}
want = {f"{k}/{n}" for k in range(1, n + 1)}
if sorted(specs.values()) != sorted(want):
    errs.append(f"HARNESS_SHARD が 1/{n}〜{n}/{n} をちょうど 1 回ずつ持たない（今 {sorted(specs.values())}）")
for jid, j in shards.items():
    spec = specs[jid]
    if j.get("name") != f"Harness Tests {spec}":
        errs.append(f"{jid} の name が Harness Tests {spec} ではない（{j.get('name')}）")
agg = jobs.get("harness-tests") or {}
if agg.get("name") != "Harness Tests":
    errs.append(f"harness-tests の name が Harness Tests ではない（{agg.get('name')}）")
if str(agg.get("if", "")).replace(" ", "") not in ("always()", "${{always()}}"):
    errs.append(f"harness-tests の if が always() ではない（{agg.get('if')}）")
needs = agg.get("needs") or []
needs = [needs] if isinstance(needs, str) else list(needs)
if sorted(needs) != sorted(shards):
    errs.append(f"harness-tests の needs が組のジョブの全部と違う（{sorted(needs)}）")
for jid, j in jobs.items():
    if (j or {}).get("runs-on") != "ubuntu-latest":
        errs.append(f"{jid} の runs-on が ubuntu-latest ではない（{(j or {}).get('runs-on')}）")
for e in errs:
    print(e)
sys.exit(1 if errs else 0)
PY
}
# 写しの ci.yml を作る（$1=種類 $2=出力）
ci_mut() {
  python3 -I - "$CI" "$2" "$1" <<'PY'
import sys, yaml
src, dst, kind = sys.argv[1:4]
d = yaml.safe_load(open(src, encoding="utf-8"))
j = d["jobs"]
if kind == "drop_job3":
    del j["harness-tests-3"]
elif kind == "dup_shard":
    j["harness-tests-2"]["env"]["HARNESS_SHARD"] = "1/4"
    j["harness-tests-2"]["name"] = "Harness Tests 1/4"
elif kind == "needs_short":
    j["harness-tests"]["needs"] = [x for x in j["harness-tests"]["needs"] if x != "harness-tests-4"]
elif kind == "no_if":
    del j["harness-tests"]["if"]
elif kind == "agg_name":
    j["harness-tests"]["name"] = "Harness Tests (all)"
elif kind == "paid_runner":
    j["harness-tests-2"]["runs-on"] = "ubuntu-latest-8-cores"
yaml.safe_dump(d, open(dst, "w", encoding="utf-8"), allow_unicode=True, sort_keys=False)
PY
}
OUT="$(ci_shape "$CI")"; rc=$?
ck "TC-05 ci.yml の組とまとめのジョブの形" "0 []" "$rc [$OUT]"
for kind in drop_job3 dup_shard needs_short no_if agg_name paid_runner; do
  ci_mut "$kind" "$TMP/ci_$kind.yml"
  ci_shape "$TMP/ci_$kind.yml" >/dev/null; rc=$?
  ck "FG-05 写しの ci.yml（${kind}）は不合格" 1 "$rc"
done

# ---------- TC-06: まとめのジョブの判定 ----------
# $1=ci.yml。まとめのジョブの RESULTS を受ける step の run を、結果の組み合わせごとに bash で流す。期待どおりなら 0
results_check() {
  python3 -I - "$1" <<'PY'
import subprocess, sys, yaml
jobs = (yaml.safe_load(open(sys.argv[1], encoding="utf-8")) or {}).get("jobs") or {}
steps = [s for s in ((jobs.get("harness-tests") or {}).get("steps") or []) if "RESULTS" in (s.get("env") or {})]
if len(steps) != 1:
    print(f"RESULTS を受ける step がちょうど 1 つではない（{len(steps)}）")
    sys.exit(1)
script = steps[0].get("run") or ""
cases = [("success success success success", 0), ("success failure success success", 1),
         ("success cancelled success success", 1), ("skipped success success success", 1), ("", 1)]
errs = []
for results, want in cases:
    rc = subprocess.run(["bash", "-c", script], env={"RESULTS": results, "PATH": "/usr/bin:/bin"},
                        capture_output=True).returncode
    if (rc == 0) != (want == 0):
        errs.append(f"RESULTS=[{results}] で exit {rc}（期待 {'0' if want == 0 else '0 以外'}）")
for e in errs:
    print(e)
sys.exit(1 if errs else 0)
PY
}
OUT="$(results_check "$CI")"; rc=$?
ck "TC-06 まとめのジョブは全部 success のときだけ成功" "0 []" "$rc [$OUT]"
python3 -I - "$CI" "$TMP/ci_true.yml" <<'PY'
import sys, yaml
d = yaml.safe_load(open(sys.argv[1], encoding="utf-8"))
for s in d["jobs"]["harness-tests"]["steps"]:
    if "RESULTS" in (s.get("env") or {}):
        s["run"] = "true"
yaml.safe_dump(d, open(sys.argv[2], "w", encoding="utf-8"), allow_unicode=True, sort_keys=False)
PY
results_check "$TMP/ci_true.yml" >/dev/null; rc=$?
ck "FG-06 判定を true にした写しは不合格" 1 "$rc"

echo "pass=${pass} fail=${fail}"
[ "$fail" -eq 0 ]
