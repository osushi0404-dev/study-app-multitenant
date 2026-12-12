# 診断レビュー [I725]

## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| HIGH | 根本原因 | 根本原因の位置が浅く、実際は `_django_sub` の誤読にあります。`python -c '<コード>' manage.py x` は、先頭の python では `-m django` に当たらず、ループが続いて後ろの `manage.py` を拾います。その結果 `dj` が真になります。すると `_python_code_raw` の `_PYTHON_RE.match(head) and not dj` が偽になり、`-c` のコードが読まれません。診断メモは `_dev_conn_override` の印の付け方しか見ていません。 | pretooluse_guard.py:3280-3290, 3306 |
| HIGH | 対応方針 / 影響調査 | 案 A は `_dev_conn_override` だけを直すので、`dj` を使う他の呼び出し箇所に同じ誤読が残ります。(1) `_code_findings` 系はコードを読まないので、Python コードの危険・外部送信の検出が抜けます。(2) `_safe_container`（4080）は `dj[0] in _SAFE_MANAGE` で真を返します。そのため `python -c '<危険なコード>' manage.py check` は、危ない語の確認ごと素通りになる疑いが強いです。診断メモの再現例は `flush` の理由があるので止まりますが、`check` などの読み取り系の命令では止まりません。 | 3267, 3295, 3686, 3776, 4080 |
| HIGH | 対応方針 | 案 B を「影響が広い」の一言で退けており、トレードオフの検討が不足しています。`_django_sub` を許す並びだけに絞る直しは、局所的な形で実現できます。python の `_getopt` が `-c` または `-m` 以外の値を持つ形を、`manage.py` を探すループの前に除外する方法です。誤読の元を直せば、全呼び出し箇所が同時に直ります。案 A の欠点（`python -W ignore manage.py` が止まる）も避けられるか、案 A と併用できます。 | 対応方針 |
| Info | 影響調査 | 同型の調査が、他の `_django_sub` 呼び出し箇所（3267・3295・3328・3686・3776・4080）に及んでいません。`python -c … manage.py check` や `python -c … manage.py shell` などの組み合わせも未確認です。テスト TC-40 は dev-DB の印の経路だけで、`_safe_container` 経由の素通りを網羅していません。 | 影響調査・TC-40 |

## 影響調査の網羅性評価
既存の承認なしの形（TC-01・TC-03・seed_e2e・loaddata）への影響は確認されています。一方、同型バグ（`_django_sub` の誤読が他の呼び出し箇所に及ぶこと）と、読み取り系の命令（`_SAFE_MANAGE`）の素通りは調査されていません。修正前に、全呼び出し箇所を見て根本（`_django_sub`）で直すか、案 A に加えて `_django_sub` の誤読も直す方針に改めてください。TC-40 には `python -c '<コード>' manage.py check` が止まる検証を足してください。

VERDICT: HIGH
