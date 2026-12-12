# 敵対的レビュー [I744]（別プロセス・2026-12-10 09:45）

- 見た範囲: origin/develop...a32cee8d5e73a88fafba52bf2a85ada4b225fa8e
- 所要時間: 27 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I744.md の「## 必ず確かめる項目」（4 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 18 秒 | 0 | 0 | $0.2429 | ― | ― | ― |
| 2 | 報告あり | 23 秒 | 0 | 0 | $0.2316 | ― | ― | ― |
| 3 | 報告あり | 20 秒 | 0 | 0 | $0.2283 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I744] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:

- **options での他組織・組織なしの科目の漏れ**
  - `link_subjects` は `_usable_link` が返したリンクの対象の利用者から決めている。リクエストの値は使っていない。
  - `available_subjects` は `Subject.objects.filter(organization_id=org_id)` で絞る。
  - 組織なしの科目は `organization_id=org_id` に一致しないので含まれない。組織の無い利用者は `none()` になる。
  - 使えないリンクは `_usable_link` が先に 400 を返すので、科目を読まない。
- **complete での他組織・組織なし・無い番号の混入**
  - `_checked_subject_ids` は、重複を除いた後に `available_subjects(user).filter(id__in=ids).count() != len(ids)` で確かめ、`INVALID_SUBJECTS` の 400 を返す。
  - この確かめは `consume_challenge` より前にあるので、400 のときにパスキーもリンクも学ぶ科目も変わらない。
  - 書き込み側の `replace_user_subjects` も自組織で絞る。二重の守りになっている。
- **作り直しのリンクで `subject_ids` を送る回避**
  - `first` が偽なら `chosen=[]` になり、置き換えは呼ばれない。options は `None` を返す。
  - 判定は同じ関数 `is_first_registration` で、options と complete に差は無い。
- 既知 findings は無い。コードレビューの F3〜F5 は Low 相当と読んだので、再報告はしない。

実験案は出していない。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I744] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | テストの感度 | TC-10 はパスキー作成（`verify_and_create_passkey`）が失敗する経路だけを確かめる。この失敗は `replace_user_subjects` より前に起きる。そのため、置き換えを atomic ブロックの後ろに出しても TC-10 は通る。この移動ではパスキー失敗時の挙動は変わらず、実害は出ない。ただ、置き換えの後ろでリンク保存が失敗する経路（置き換えが残る場合）は TC-10 では検出できない。 | `test_I744_link_subjects.py` の `test_tc10_failed_passkey_keeps_subjects` / `registration_links.py:186-191` | 静的読解。実装時の記録によると、置き換えをパスキー作成の前（トランザクションの外）に動かすと TC-10 は `{61} == {62}` で落ちる。 |

V3 の確認結果は次のとおり。

- TC-10 は `assert sub_message(response) == DUPLICATE` で、400 の理由が重複によるパスキー作成の失敗であることを固定している。400 であればよい、という形にはなっていない。
- 失敗前に alice の学ぶ科目を `english` で作り、`math` を選んで送る。`assert_nothing_changed` が科目の集合・パスキー 0 件・`used_at` が空であることを確かめる。この比較は実装の再確認にはなっていない。
- 実装時の記録に失敗の注入の確認がある。置き換えを前に出すと落ち、戻すと通る。これは、置き換えが先に走って残る欠陥を検出できる証拠になる。
- テストは `SoftAuthenticator` を使い、WebAuthn の検証を差し替えていない。実物の失敗で確かめているため、tautology にはなっていない。

TC-10 が V3 の主張（パスキーの検証失敗で学ぶ科目が変わらない）を確かめていることは、読んで確認できた。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I744] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 3 | 初めての登録かどうかを `last_login is None` だけで決めている。`complete_login` が失敗して `last_login` が入らないままになると、次の作り直しのリンクが初めての登録として扱われる。その場合、本人が選んだ科目で学ぶ科目が置き換わる。コードレビューの F5 と実質同じで、計画の R5 で受け入れ済み。データは壊れず、置き換えるのは本人が選んだ科目だけ。 | `backend/accounts/registration_links.py` の `is_first_registration` | 静的読解 |

反証失敗（新規の Critical/High なし）。

探索した仮説:
1. options と complete で初めての登録かどうかの判定がずれる。
   - 判定は `is_first_registration` 1 か所で、`link_subjects`（options）と `complete_link_registration` の両方が使う。
   - 初めての判定が真から偽に変わることはあっても、偽から真に戻ることはない。`last_login` は一度入ると `None` に戻らないため。
   - options で `null`（作り直し）と返したリンクが、complete で初めての登録として扱われる経路は見つからなかった。
   - 逆に、options で一覧を返した後、complete までの間に `last_login` が入る場合は、`subject_ids` が無視されるだけで、害は出ない。
2. 作り直しのリンク（`last_login` あり）で、`subject_ids` に他組織の科目を送って書き換える。
   - `first` が偽なら `chosen=[]` になり、`replace_user_subjects` は呼ばれない。
   - 検証も走らず 400 にもならないので、番号の有無を探ることもできない。
   - TC-09 が、`dave` に「B-国語」の番号を送っても 200 になり、学ぶ科目が変わらないことを確かめている。
3. 作り直しのリンクで、一覧が漏れる。
   - `link_subjects` は偽なら `None` を返す。TC-02 が `subjects` が `null` になることを確かめている。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: a32cee8d5e73a88fafba52bf2a85ada4b225fa8e
ROUNDS: 1
VERDICT: OK
