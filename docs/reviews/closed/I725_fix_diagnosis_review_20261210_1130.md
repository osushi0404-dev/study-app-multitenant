# 診断レビュー [I725]

## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| Info | 根本原因 | 原因は成立している。`_django_sub`（3280–3290 行）は、python の語で `-m django` に当たらないとループを続ける。そのため後ろの `manage.py` を拾い、`python -c '…' manage.py x` が管理コマンドと誤読される。`_python_code_raw` の `not dj`（3306 行）が偽になり、`-c` のコードが読まれなくなる点もコードと一致する。前の診断より根本に近い位置を直している。 | `_django_sub`、`_python_code_raw` |
| Info | 対応方針 | 案 B は妥当。`_getopt("python")` は `-c`・`-m` で読み終える（`_OPTSPEC_STOP`）。このため「`-c` か `-m`（django 以外）がある、または最初の位置引数が `manage.py` でないなら None」という判定が素直に書ける。読み違いは「止める側」に倒れる。実装時は、位置引数の判定を `os.path.basename` で行ってほしい（`./manage.py` や `/app/manage.py` を落とさないため）。 | 対応方針 案 B |
| Info | 影響調査 | 次の境界を TC-40 に足すとよい。(1) `python -m django` に加えて `-c` も付く並び。(2) `python3.12` や `./venv/bin/python` など、python が先頭でない形。(3) `python manage.py` の前に `-u` や `-X dev` を置く形。(4) `python` の語が別コマンドの引数にあるだけの形（`echo python manage.py flush`）。4 番目は、python の語で None を返すと、後ろの `manage.py` を拾っていた挙動が変わる。意図した変化かを一度確かめてほしい。 | 足すテスト TC-40 |

## 影響調査の網羅性評価
- `_django_sub` の呼び出し 6 箇所（3295・3328・3427・3686・3776・4080 行）を挙げ、どれも None になれば止める側に回ると確認している。`dj` を使う他の判定（`_python_code_raw`・`_container_safe`・`_dev_conn_override`・`_cmd_danger`）への波及も書かれている。
- 同型の誤読（`python x.py manage.py`）も対象に入れている。
- develop 由来の既存の誤読であることを認め、既存の見張りのテスト 9 本と TC-01・TC-03 の維持を確認対象にしている。
- 失敗の注入 TC-FG22 も用意している。
- 「`django-admin` が python の後ろにある形」は、python の語で先に None を返すので同様に直る。メモに明記されていないが、致命的ではない。
- 同型バグ・呼び出し箇所・関連機能への波及は、十分に調査されている。

VERDICT: OK
