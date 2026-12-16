# 敵対的レビュー [I543]（別プロセス・2026-12-10 02:42）

- 見た範囲: origin/develop...6fc5af3771cb596cd56b7e24de77255920dc5fcb
- 所要時間: 26 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I543.md の「## 必ず確かめる項目」（3 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 14 秒 | 0 | 0 | $0.2334 | ― | ― | ― |
| 2 | 報告あり | 23 秒 | 0 | 0 | $0.2564 | ― | ― | ― |
| 3 | 報告あり | 15 秒 | 0 | 0 | $0.2559 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I543] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| - | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の3つ。

1. **`None` の判定の抜け道**
   - `add_subject_to_org_members` は `subject.organization_id is None` で先に 0 を返す。
   - `organization_id=None` で利用者を引く経路は、この関数に残っていない。
   - 組織の無い管理者が作った科目では、組織の無い利用者全員に当たる経路が閉じている。
   - TC-05 が実際に落ちることも、自動テスト文書で確かめた記録がある。

2. **リクエストの値で入れる相手の組織を変えられるか**
   - 相手は `serializer.save(organization_id=org_id)` で保存した `subject.organization_id` だけで決まる。
   - 差分の範囲では、`SubjectSerializer` の `fields` に組織は無い。
   - 計画書にもその記載がある。
   - このため、本文に `organization` を足しても、ほかの組織の利用者には入らない。
   - フィルタは `filter(organization_id=<非None>)` なので、組織の無い利用者は含まれない。
   - ほかの組織の利用者も含まれない。

3. **作成と登録の分岐の漏れ**
   - 登録側（`add_org_subjects_to_user`）は `available_subjects(user)` を使う。
   - 組織の無い科目は含まれない。TC-09 で確かめている。
   - 組織で使う人の分岐では呼ばない。

同時実行で行が漏れる件は、既知のコードレビュー F1 と実質同一なので再報告しない。
`ignore_conflicts` の件数がずれる件は、同じく既知の F2 と実質同一なので再報告しない。

実験は行っていない。ITEM は静的読解で確かめた。

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I543] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 2 | TC-04 が確かめるのは「作成の時点で消す」側だけ。`transaction.on_commit` 側の 2 回目の消去だけを外しても TC-04 は通る。計画書の V2 は「消す呼び出しを外すと落ちる」なので、満たしている。確定後の再消去の効きは未検証。I494 の設計で、害は小さい。 | `backend/problems/signals.py` `invalidate_users_subjects_cache_now_and_on_commit` | 静的読解（`_names` と `_create` の間に読み取りが無く、今すぐ消す側だけで TC-04 の期待値が成立する） |

反証失敗（新規指摘なし）。探索した仮説:
- **キャッシュが本当に LocMem を通るか。** `CacheService.default_cache` は `@property` で、呼ぶたびに `caches['default']` を引く（`cache_service.py:30`）。`override_settings(CACHES=LOCMEM)` が効くので、import 時に Redis に固定される心配は無い。TC-04 は、作る前にキャッシュに値が入っていることを `get_subjects_cache(user_subjects_cache_key(...)) is not None` で確かめている。読む側の `get_user_selected_subjects` も同じキー関数と同じ `cache_service` を使う（`subject_service.py:158-169`）。このため、キャッシュを通っていないのに通る tautology にはならない。
- **0 件がキャッシュに入らない問題。** 読む側は空の一覧を保存しない（`subject_service.py:168`）。TC-04 は先に「数学」を持たせてこの偽の合格を避けている。
- **消す呼び出しを外すと落ちるか。** 消去を外すと、2 回目の読みは古いキャッシュの `{数学}` が返り、期待値 `{数学, 試し英単語}` と合わない。落ちる。
- **キーの食い違い。** 消す側は `user_subjects_cache_key(user_id)` を `_generate_key` 経由で作る。読む側も `cache_service.set_subjects_cache` で同じ変換を通る。`delete_many` に渡すキーも `_generate_key` を通している。食い違いは見当たらない。

実験案は出さない。上の判断は、コードを読んで確かめた。

> ITEM: V2 RESULT=read
> ITEM: V1 RESULT=not_done
> ITEM: V3 RESULT=not_done
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I543] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 同時実行 | 登録と科目作成が同時に走ると、登録した人が新しい科目を取りこぼしうる。コードレビューの F1 と同じ内容なので既知として扱う。新規には数えない | user_subject_service.py:59-66 | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- `available_subjects(user)` は `Subject.objects.filter(organization_id=user.organization_id)` を返す（`tenant_scope.py:19-24`）。
  - 組織が `None` の利用者には `Subject.objects.none()` を返す。
  - 組織の無い科目（`organization_id=None`）は、組織が `None` でない利用者のフィルターに当たらない。
  - `complete_signup` では、ひとりで使う人の `organization` は `_official_organization_or_error()` が返す公式の組織に固定される。リクエストの値で組織を変えることはできない。
  - 以上から、入るのは公式の組織の科目だけである。ほかの組織の科目と組織の無い科目は入らない。
- TC-09 は、ほかの組織の科目と組織の無い科目を置いたうえで、`UserSubjectAccess` と `/api/user/subjects/` の両方を確かめている。判定を外すと落ちる形になっている。
- 組織で使う人の分岐では `add_org_subjects_to_user` を呼んでいない（TC-08 の組織で使う人のテストで確認）。呼んでいたとしても、新しい組織に科目は無いので害は無い。
- `add_org_subjects_to_user` は `granted_by=None` で入れる。権限の昇格にはならない。
- 公式の組織に科目が 0 件でも、`subject_ids` が空なら 0 を返す。登録は止まらない。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 6fc5af3771cb596cd56b7e24de77255920dc5fcb
ROUNDS: 1
VERDICT: OK
