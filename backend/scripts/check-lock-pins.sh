#!/bin/sh
# I703: 今の固定（requirements*.txt）と、入力から作り直した固定を、ハッシュの行と注釈を除いて比べる。
# 比べるのは部品の行（`名前==版` と環境の条件）と、行の頭から書くオプションの行（`--index-url`・`--extra-index-url`・`-e` など）。
# ハッシュの行（字下げした `--hash=…`）と注釈（`#` で始まる行）・空の行は比べない。PyPI で同じ版に配布ファイルが
# 後から足されてハッシュの行が増えても、依存を触っていない PR を落とさないため。
# CI（.github/workflows/ci.yml の backend-lint の `Lock files match inputs`）が、写しのフォルダで
# compile-requirements.sh を流した後に呼ぶ。手順書: docs/runbooks/dependency-audit.md「backend の依存の固定（I499）」
# 引数: <今の固定のフォルダ> <作り直した固定のフォルダ>
# 終了コード: 0=比べる行が同じ・1=違う（違う行を出す）・2=使い方の誤り／ファイルが無い／部品の行が 0 行
set -u

current="${1-}"
rebuilt="${2-}"
if [ ! -d "$current" ] || [ ! -d "$rebuilt" ]; then  # 空の文字列もここで拒む
    echo "check-lock-pins: 使い方: $0 <今の固定のフォルダ> <作り直した固定のフォルダ>（空・フォルダでないものは渡せない）" >&2
    exit 2
fi

work="$(mktemp -d)" || exit 2
trap 'rm -rf "$work"' EXIT

# 比べる行を出す: 字下げした行（ハッシュ）・注釈・空の行を除いた全部（除くものを決めて残りを比べるので、
# 新しい種類の行も比べる側に倒れる）。行末の ` \` は外す
pins() {
    grep -vE '^[[:space:]]|^#|^$' "$1" | sed 's/[[:space:]]*\\$//'
}

status=0
for name in requirements.txt requirements-dev.txt; do
    for file in "$current/$name" "$rebuilt/$name"; do
        if [ ! -f "$file" ]; then
            echo "check-lock-pins: $file がありません" >&2
            exit 2
        fi
    done
    pins "$current/$name" > "$work/current"
    pins "$rebuilt/$name" > "$work/rebuilt"
    # 形が変わって部品の行（英数字で始まる）を取り出せないと、何も比べずに合格してしまう
    if ! grep -qE '^[A-Za-z0-9]' "$work/current" || ! grep -qE '^[A-Za-z0-9]' "$work/rebuilt"; then
        echo "check-lock-pins: $name から部品の行（名前==版）を 1 行も取り出せません" >&2
        exit 2
    fi
    diff -u --label "今の $name" --label "作り直した $name" "$work/current" "$work/rebuilt"
    case $? in
        0) ;;
        1) status=1 ;;
        *) exit 2 ;;
    esac
done

if [ "$status" -ne 0 ]; then
    echo "check-lock-pins: 入力（requirements*.in）と固定（requirements*.txt）の部品の版・オプションの行がずれています。docs/runbooks/dependency-audit.md「backend の依存の固定（I499）」の手順で作り直してコミットしてください" >&2
fi
exit "$status"
