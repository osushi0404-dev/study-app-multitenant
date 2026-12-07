#!/bin/sh
# I698: backend の依存の固定（requirements*.txt）を入力（requirements*.in）から作り直す。
# 手順書（docs/runbooks/dependency-audit.md「backend の依存の固定（I499）」）と CI（.github/workflows/ci.yml の backend-lint）が流す正。
# 今の固定を出力先に置いたまま流すので、今の版を優先し、入力を変えた依存だけを解決し直す。
# 引数: 依存のファイルのあるフォルダ（省略すると backend。失敗の注入で写しを渡すため）
set -eu
cd "${1:-$(dirname "$0")/..}"
# 本番用を先に作る（開発用は -c requirements.txt で本番用の版にそろえる）
for name in requirements requirements-dev; do
    pip-compile --quiet --generate-hashes --allow-unsafe --strip-extras --output-file="$name.txt" "$name.in"
done
