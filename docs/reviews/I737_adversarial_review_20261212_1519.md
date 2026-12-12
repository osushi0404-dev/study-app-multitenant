# 敵対的レビュー [I737]（別プロセス・2026-12-12 15:19）

- 見た範囲: origin/develop...87e46f979e83dc61d52b2d1e40144f28786cdb0a
- 所要時間: 24 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（49 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I737.md の「## 必ず確かめる項目」（3 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 16 秒 | 0 | 0 | $0.2447 | ― | ― | ― |
| 2 | 報告あり | 21 秒 | 0 | 0 | $0.2644 | ― | ― | ― |
| 3 | 報告あり | 15 秒 | 0 | 0 | $0.2565 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I737] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| - | - | 新規指摘なし | - | 静的読解 |

反証失敗（新規指摘なし）。実験は実行していません。

探索した仮説:
- **`save()` を止める入口の抜け**
  - `save()` は `validate_constraints` を呼びません。そのため、止めるのは DB 側の CHECK 制約です。
  - TC-01 は `IntegrityError` と制約名 `official_organization_always_active` を確かめています。
  - 失敗した保存では `post_save` が発火しません。パスキーは残り、TC-01 は件数 1 で確かめています。
- **`update()` を止める入口の抜け**
  - `update()` も DB の制約で断られます。TC-01 はこれを `transaction.atomic()` のセーブポイントで確かめています。
  - 断られた後の `refresh_from_db()` で `is_active` が True のままであることも確かめています。
- **無効のまま作る・無効の組織を公式に変える入口**
  - TC-01c は、公式の組織が 0 件であることを先頭で assert しています。そのため、一意の制約 `unique_official_organization` が先に当たって見かけだけ通ることはありません。
  - TC-01c は、無効のまま作る場合と、`update(is_official=True)` で公式に変える場合の両方で、制約名を確かめています。
- **`full_clean()` の経路**
  - 制約の `violation_error_message` により、`ValidationError` に「公式の組織は無効にできません」が出ます。
- **マイグレーションとモデルのずれ**
  - 0032 の `AddConstraint` は、モデルの `condition`・名前・メッセージと一致しています。
- **I734 の既存テスト**
  - `{"is_active": False}` の引数だけを消しました。公式の組織が無い場合の `is_official=False` の引数は残っています。

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I737] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | false-green | 失敗の注入は `AssertionError` が出たことしか見ない。差し替えた関数が別の理由で 500 になっても通る。これは既知の台帳 F3 と同じ指摘なので、新規には数えない。 | test_I446_cross_api_tenant_isolation.py `test_checks_fail_when_scope_is_org_only` | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- **キャッシュによる見かけの一致**: `_run_unchanged_check` は、呼ぶ → `_clear_all_caches()` → 他人の記録を削除 → `_clear_all_caches()` → 呼ぶ、の順になっている。前後の応答がキャッシュで同じになる経路はない。
- **ダッシュボードの注入が効くか**: `dashboard/selectors.py:32-34` の `_answers` は `user_answers(user)` をモジュールの名前で呼ぶ。そのため `mock.patch("dashboard.selectors.user_answers", ...)` は効く。`world` に同じ組織の別の利用者（a2）の回答（正解）を足してあるので、組織だけの絞り込みに差し替えると集計の数字が変わる。
- **クイズの回の注入が効くか**: 組織だけの絞り込みでは、同じ組織の別の利用者の回が 200 で返る。`IdCheck` の同じ組織の別の利用者に対する 404 の確認に当たり、`AssertionError` になる。
- **「何も消えていない」ことによる空振り**: `assert removed > 0` で、削除件数が 0 の空振りを防いでいる。
- **時刻のずれ**: `timezone.now` を固定している。前後で消すのは他人の記録だけなので、本人の応答は変わらない。

実験は不要。V2 は読んで確かめた。

> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I737] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| - | - | 反証失敗（新規指摘なし）。 | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次のとおり。
- 差分に `signals.py` と `passkeys.py` の変更は無い。`signals.py` では、組織の `post_save` で `delete_passkeys_of_inactive_organization` を呼ぶ形がそのまま残っている。
- ふつうの組織（`is_official=False`）は新しい CHECK 制約 `NOT is_official OR is_active` に当たらない。`is_active=False` の保存は通り、シグナルがパスキーを消す。
- I619 の `test_tc09_deactivation_deletes_passkeys`（`test_I619_passkeys.py:603`）は、この差分で変更されていない。ただし、このテストが組織の無効化を直接確かめているかは、先頭の 12 行だけでは確認できていない。今回読んだ範囲は利用者の無効化（`toggle_active` と PATCH）までで、組織側の確認は残る。
- 変更したテスト `test_tc06_individual_signup_without_official` が外したのは、公式の組織を無効にする形だけだ。この形は新しい制約で作れなくなった。ふつうの組織の無効化とは関係しない。
- 公式から非公式へ変えた後に無効にする、という手順は制約で止まらない。ただし、公式でなくなった組織を止めるのは「ふつうの組織」を止める操作と同じなので、意図どおりの動きだ。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 87e46f979e83dc61d52b2d1e40144f28786cdb0a
ROUNDS: 1
VERDICT: OK
