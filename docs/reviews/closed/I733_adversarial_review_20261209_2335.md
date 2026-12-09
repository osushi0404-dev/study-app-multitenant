# 敵対的レビュー [I733]（別プロセス・2026-12-09 23:35）

- 見た範囲: 8324769a702e0b60f44ccbd950ac612f8369d2a4...b5eb419a4800b5cbba445ebae500d832ba3f2db0
- 所要時間: 26 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（17 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I733.md の「## 必ず確かめる項目」（4 項目）
- 引き継ぎ: 引き継がない（I733_adversarial_review_20261209_2219.md の REVIEWED_COMMIT 8324769a702e0b60f44ccbd950ac612f8369d2a4 から HEAD までに記録の場所の外が変わった: docs/runbooks/danger-ops.md scripts/claude/tests/guard_bash_oracle.py scripts/claude/tests/shard-weights.txt scripts/claude/tests/test_guard_bash_oracle.sh scripts/claude/tests/test_guard_bash_oracle_2.sh scripts/claude/tests/test_i733_oracle_parts.sh）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 14 秒 | 0 | 0 | $0.2177 | ― | ― | ― |
| 2 | 報告あり | 24 秒 | 0 | 0 | $0.2311 | ― | ― | ― |
| 3 | 報告あり | 15 秒 | 0 | 0 | $0.2200 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I733] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 1 | 新規の Critical/High は無い。`Run pytest` は `run: pytest -n 4` の 1 行だけで、`continue-on-error` も `\|\| true` も無い。手順の終了コードは `pytest -n 4` の終了コードで、xdist はテストが 1 件でも落ちるか worker が異常終了すると非ゼロで終わる。 | .github/workflows/ci.yml:95-96 | 静的読解（Grep で `continue-on-error`・`\|\| true` を検索。該当は 0 件で、コメント行 170 の「pytest」の語だけが出た）。手元の確認は手動テスト 6 に記録がある（exit 1・`1 failed, 1060 passed`） |

反証失敗（新規指摘なし）。探索した仮説:
- 落ちたテストが成功扱いになる抜け道（`continue-on-error`・`|| true`・パイプによる終了コードの上書き）。`ci.yml` に無かった。
- `pytest.ini` の差分が終了コードや `addopts` を変えている可能性。差分は `DJANGO_SETTINGS_MODULE` の行だけで、終了コードには関係しない。
- 今回の差分（`--part` の追加・`guard_bash_oracle.py` の分割）が Backend Tests の終了コードに影響する可能性。変更は `scripts/claude/tests/` と文書だけで、Backend Tests の手順には触れていない。

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I733] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | テスト妥当性 | TC-03 は `--list` の和しか確かめない。2 本のラッパーが実際に `1/2` と `2/2` を呼ぶかは確かめていない。`_2.sh` が `1/2` のままなら後半が CI で流れず、TC-03 は通る。コードレビューの F4 と同じ指摘なので既知として扱う。 | test_i733_oracle_parts.sh:40 | 静的読解 |
| Low | テスト妥当性 | `test_worker_redis_db` の `all(...)` は `CACHES` が空だと真になる。実害は設定を壊したときだけ。 | test_I733_test_settings.py:22 | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
1. **TC-01 が並列でないときだけ通る。** 成り立たない。
   - `pytest -n 4` では `PYTEST_XDIST_WORKER=gwN` が入り、`if worker:` の側に入る。
   - 期待値の `db` は `worker_redis_location` を呼ばずに計算している。実装をなぞる形ではない。
   - 付け替えが効かなければ `/0` になり、並列の側は落ちる。
2. **選び方を壊した写しでも TC-03 が通る。**
   - `i % n == 0` にした写しは、和が全体と一致せず落ちる。この失敗の注入は TC-03 の中に FG として入っている。
   - 範囲の確かめを外した写しも、`--part 0/2` が終了コード 2 にならず落ちる。
3. **`--list` の出力が実行ごとに並びを変え、和の比較が不安定になる。** `guard_bash_oracle.py` に `set(`・`frozenset`・`random` は無かった（Grep）。`dict.fromkeys` は順序を保つので、`--list` は別プロセスでも同じ並びになる。
4. **対照の 2 件が一部の part で飛ばされる。** `--list` は対照の確認より前に返る。実行側では、対照の確認が `i % n` の選別より後ろにあり、どの part でも通る。

V4 の、2 本のラッパーが別々の part を呼ぶ点は、差分を読んで確認した。`test_guard_bash_oracle.sh` は `--part 1/2`、`test_guard_bash_oracle_2.sh` は `--part 2/2` を呼ぶ。

> ITEM: V2 RESULT=read
> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I733] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 3 | 新規の指摘は無い。今回の範囲（8324769a...HEAD）の変更ファイルの一覧に `.github/workflows/ci.yml` は入っていない。`ci.yml` で `pytest` が出るのは 96 行目の `run: pytest -n 4` だけで、`continue-on-error` と `\|\| true` は無い。前の周の敵対的レビューは、`ci.yml` の変更が `Run pytest` の 1 行だけで、ほかには無いことを確認している。今回の範囲はそれより後で、ハーネスのテストと文書だけを変えている。 | .github/workflows/ci.yml:95-96 | 静的読解（Grep で確認・変更ファイルの一覧に ci.yml なし） |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。
1. fix-loop の差分が `ci.yml` のジョブ名・権限・サービスなどを変えている。一覧に `ci.yml` が無く、否定された。
2. 新しい `test_guard_bash_oracle_2.sh` の追加のために、`ci.yml` 側の変更が要る。`run-all.sh` が `test_*.sh` を自動で拾うので要らない。
3. `--part` の分割で見張りの退行の見逃しが出る（脅威モデルの網羅漏れ）。
   - 選び方は `i % n == k-1` で、TC-03 が和と重なりを見る。
   - 対照の 2 件はどの part でも確かめる。
   - 既知のコードレビューの F2〜F4（Low）と実質同じ範囲なので、新規には数えない。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: b5eb419a4800b5cbba445ebae500d832ba3f2db0
ROUNDS: 1
VERDICT: OK
