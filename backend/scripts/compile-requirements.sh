#!/bin/sh
# I698: backend の依存の固定（requirements*.txt）を入力（requirements*.in）から作り直す。
# 手順書（docs/runbooks/dependency-audit.md「backend の依存の固定（I499）」）と CI（.github/workflows/ci.yml の backend-lint）が流す正。
# 今の固定を出力先に置いたまま流すので、今の版を優先し、入力を変えた依存だけを解決し直す。
# 引数: 依存のファイルのあるフォルダ（省略すると backend。CI・失敗の注入で写しを渡すため）
set -eu
# I703: 空の文字列は既定のフォルダに切り替えずに拒む（写しのフォルダの変数が空のまま渡ると本物の固定を書き換えるため）
dir="${1-$(dirname "$0")/..}"
if [ -z "$dir" ]; then
    echo "compile-requirements: 空のフォルダは渡せません（省略すると backend）" >&2
    exit 2
fi
cd "$dir"
# 本番用を先に作る（開発用は -c requirements.txt で本番用の版にそろえる）
for name in requirements requirements-dev; do
    pip-compile --quiet --generate-hashes --allow-unsafe --strip-extras --output-file="$name.txt" "$name.in"
done
