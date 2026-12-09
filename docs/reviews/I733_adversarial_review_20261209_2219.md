# 敵対的レビュー [I733]（別プロセス・2026-12-09 22:19）

- 見た範囲: origin/develop...8324769a702e0b60f44ccbd950ac612f8369d2a4
- 所要時間: 22 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I733.md の「## 必ず確かめる項目」（3 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 16 秒 | 0 | 0 | $0.2162 | ― | ― | ― |
| 2 | 報告あり | 20 秒 | 0 | 0 | $0.2151 | ― | ― | ― |
| 3 | 報告あり | 19 秒 | 0 | 0 | $0.2198 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I733] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 1 | 新規の Critical/High は見つからなかった。`Run pytest` の手順に `continue-on-error` も `\|\| true` も無い。`ci.yml` で `pytest` が出るのは 96 行目の `run: pytest -n 4` だけ。手順の終了コードは `pytest -n 4` の終了コードになる。pytest-xdist は 1 件でも落ちると非ゼロで終わる。 | .github/workflows/ci.yml:95-96 | 静的読解（Grep で `continue-on-error`・`\|\| true` を検索して 0 件） |

反証失敗（新規指摘なし）。探索した仮説:
- 落ちたテストが成功扱いになる抜け道（`continue-on-error`・`|| true`・別の手順での上書き）。見つからなかった。
- `pytest.ini` の `addopts` で終了コードが変わる可能性。差分は `DJANGO_SETTINGS_MODULE` の行だけで、`addopts` は変わっていない。
- `-n 4` で xdist の worker が落ちたとき（クラッシュ）にジョブが成功する可能性。xdist は worker のクラッシュも失敗として扱い、非ゼロで終わる。

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I733] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | テスト妥当性 | `all(...)` は `CACHES` が空だと真になる。ただし `core.settings` に CACHES は実在し、空になるのは設定を壊したときだけ。 | backend/core/tests/test_I733_test_settings.py:20 | 静的読解 |

反証失敗（新規指摘なし）。

探索した仮説:
1. **TC-01 が並列でないときだけ通る。** これは成り立たない。
   - `pytest -n 4` では各ワーカーのプロセスに `PYTEST_XDIST_WORKER=gwN` が入る。TC-01 は `if worker:` の側に入る。
   - 期待値の `db = int(worker.removeprefix("gw")) + 1` は、実装の `worker_redis_location` を呼ばずに独立して計算している。
   - 比較は `endswith(f"/{db}")` で、実装の出力を写すだけの形にはなっていない。
   - 並列でない側は `REDIS_URL` との一致を見る。設定の付け替えが働かなければ、並列の側は `/0` で落ちる。失敗の注入も、記録では確認済み（`docs/tests/open/I733_auto_test.md`）。
2. **`settings_test` が読まれないのにテストが通る。** 並列の側は `/0` で落ちるので、false-green にはならない。並列でない側は `core.settings` でも通るが、その側は TC-02 と手元の確認が受け持つ。`DJANGO_SETTINGS_MODULE` の環境変数が `pytest.ini` に優先する点は、CI のジョブ設定が見えていないため未確認。ただしその場合は並列の側が落ちる。
3. **TC-02 の tautology。** 期待値はリテラルで、`gw15` の境界も確かめている。実装を写した形にはなっていない。

> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I733] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 3 | CI の `REDIS_URL` は設定せず、既定の `redis://localhost:6379/0` を使う（ci.yml:71）。path 形式なので DB 番号の付け替えは効く。`?db=` や `unix://` の URL では付け替えが効かない可能性がある。ただし CI では起きない。コードレビューの F1 と実質同一で、既知として扱う。 | backend/core/settings_test.py:27 | 静的読解（ci.yml の env に REDIS_URL の上書きが無いことを Grep で確認） |

`ci.yml` の変更は、差分上は `run: pytest` から `run: pytest -n 4` への 1 行だけだった。ジョブ名、`runs-on`、`permissions`、`services`、`env`、`working-directory`、ほかのジョブには差分が無い。`continue-on-error` や `|| true` も足されていない。`.github` 配下で変わったファイルも `ci.yml` だけだった。

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。
1. `ci.yml` に、`Run pytest` 以外の意図しない変更（権限、サービス、ほかのジョブ）が混ざっている。差分に無かった。
2. CI が `REDIS_URL` を上書きして、DB 番号の付け替えを破る。上書きは無かった。
3. `core.settings_test` が CI の別の手順やジョブ（lint、bandit など）に影響する。変更ファイルの一覧に、そのような参照は無い。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 8324769a702e0b60f44ccbd950ac612f8369d2a4
ROUNDS: 1
VERDICT: OK
