# 診断レビュー [I766]

## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| Info | 根本原因 | 原因は成立している。`_ctr_code_unseen` の最終行 `return fed and bool(_PYTHON_RE.match(head) or head in _CTR_CODE_HEADS)` を実コードで確認した。`-e` や `-r` で渡すコードは `fed`（パイプか標準入力）にならない。`_python_code_raw` は Python 以外では str を返さない。そのため node・perl・ruby の `-e` は「見える」側に落ちる。診断メモの説明と一致する。 | pretooluse_guard.py:3849 |
| Info | 対応方針 | 現在の `_CTR_CODE_HEADS` に `php`・`awk`・`gawk`・`mawk` は無い。メモの案Aは語を足すと読めるが、実装計画に「追加する語」を明記するとよい。psql を除く点も同様に明記が要る。psql は SQL が見えるので、`_PSQL_SHELL_RE` の判定を維持する必要がある。 | `_CTR_CODE_HEADS` |
| Info | 影響調査 | 処理系の列挙は完全ではない。`deno`・`bun`・`lua`・`tclsh`・`env sh -c`・`xargs rm`・`find -exec`・`sed` の `e` コマンドなどは、案Aでも先頭の語の表に無ければ素通しになる。ただし、これらは変更前から同じ状態で、F1 の対象外でもある。retro か後続に回す扱いで足りる。 | 影響調査 |
| Info | 対応方針 | 案Aで確認が増える副作用は妥当だ。`node script.js` のような形は、引数に危ない語があるときだけ確認になる。語の判定は `_CTR_NAME_WORDS` と `skip` で絞られている。`_container_safe`（テスト・lint）は先に返るので、通常の `npm test` などには影響しない。 | 対応方針 |

## 影響調査の網羅性評価
- 同型の調査は足りている。`_CTR_CODE_HEADS` の使用箇所が `_ctr_code_unseen` だけであることは、Grep で確認した（3827 行の定義と 3849 行の使用のみ）。
- 呼び出し経路は `_container_risky` から `_ctr_code_unseen` までで、`_container_safe` が先に返る点も確認した。
- Python（`_python_code_raw`）と psql は別の仕組みで扱うので、対象外とした判断は妥当だ。
- テストは TC-02 に F1 の形（02r〜02u）を足し、TC-FG8 の失敗注入も足す計画になっている。
- 代替案は、案Bで列挙漏れ、案Cで一部しか直らない点を理由に退けている。トレードオフと推奨の理由も示されていて、妥当だ。
- 上の Info に挙げた、ほかの処理系の列挙漏れ（`deno`・`bun`・`env` 経由・`xargs`・`find -exec` など）は未調査だ。ただし、今回の指摘 F1 の範囲外で、変更前から同じ状態でもある。このまま修正に進んで差し支えない。

VERDICT: OK
