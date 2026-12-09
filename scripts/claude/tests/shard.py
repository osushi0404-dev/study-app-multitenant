#!/usr/bin/env python3
"""shard.py: ハーネスのテストを重みで N 個の組に分け、K 番目の組のファイルを出す（I727）。

呼び出し元: scripts/claude/tests/run-all.sh の --shard K/N（CI の Harness Tests 1/4〜4/4）
使い方: python3 shard.py --weights <重みの一覧> K N <テストのファイル ...>
出力: K 番目の組のファイルを、入力の順のまま 1 行ずつ。終了コード: 0=出した（0 本でも）/ 2=K・N の形が違う

分け方（同じ入力なら必ず同じ結果・全部のファイルがちょうど 1 つの組に入る）:
  重み（一覧に無いファイルは DEFAULT_WEIGHT 秒）の大きい順（同じ重みはファイル名の順）に、
  今の合計が一番小さい組（同じなら番号の小さい組）へ入れる（LPT）。
重みの一覧は速さの目安だけで、無い・古いときは偏るだけで正しさは変わらない。
"""
import argparse
import os
import sys

DEFAULT_WEIGHT = 2.0


def read_weights(path):
    """`<秒> <ファイル名>` の行を読む（# から後と空行は無視）。読めなければ空にして標準エラーに 1 行出す。"""
    weights = {}
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
    except OSError as e:
        print(f"shard.py: 重みの一覧を読めません（{e}）。全部を既定の重みで分けます", file=sys.stderr)
        return weights
    for raw in lines:
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            print(f"shard.py: 重みの一覧の形が違う行を無視します: {raw.rstrip()}", file=sys.stderr)
            continue
        try:
            weights[parts[1]] = float(parts[0])
        except ValueError:
            print(f"shard.py: 重みの一覧の秒が数でない行を無視します: {raw.rstrip()}", file=sys.stderr)
    return weights


def assign(files, n, weights):
    """各ファイル（重複なし）の組の番号（0 始まり）を返す。"""
    weight = {p: weights.get(os.path.basename(p), DEFAULT_WEIGHT) for p in files}
    load = [0.0] * n
    group = {}
    for p in sorted(files, key=lambda p: (-weight[p], p)):
        i = load.index(min(load))
        group[p] = i
        load[i] += weight[p]
    return group


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("k")
    ap.add_argument("n")
    ap.add_argument("files", nargs="*")
    a = ap.parse_args(argv)
    if not (a.k.isdigit() and a.n.isdigit()) or not 1 <= int(a.k) <= int(a.n):
        print(f"shard.py: 組の指定が違います（K={a.k} N={a.n}。1 ≤ K ≤ N の整数）", file=sys.stderr)
        return 2
    k, n = int(a.k), int(a.n)
    files = list(dict.fromkeys(a.files))  # 同じファイルを 2 回渡されても 1 回だけ数える（順は保つ）
    group = assign(files, n, read_weights(a.weights))
    for p in files:
        if group[p] == k - 1:
            print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
