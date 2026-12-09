# 敵対的レビュー [I678]（別プロセス・2026-12-09 17:41）

- 見た範囲: origin/develop...844c4df26ab81cf89f6e924272701f304d044dfd
- 所要時間: 23 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（19 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I678.md の「## 必ず確かめる項目」（4 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 19 秒 | 0 | 0 | $0.2357 | ― | ― | ― |
| 2 | 報告あり | 19 秒 | 0 | 0 | $0.2513 | ― | ― | ― |
| 3 | 報告あり | 18 秒 | 0 | 0 | $0.2358 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I678] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 新規指摘なし | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- **権限の抜け道**: `IsOrgSettingsManager` は `can_manage_members` を継承している。`can_manage_members` は `role=='admin'` かつ `Organization.objects.invitable()` の条件で判定する。`invitable()` は `is_active`・`is_individual`・`is_official` と共有の個人用組織を除く。このため、対象外の 5 種類はどれも 403 になる。両ビューとも `permission_classes` を明示している。`get_permissions` の上書きは無い。
- **書き換えの抜け道**: 入力用のシリアライザーは `name`・`type`・`category_id` の 3 欄だけを持つ。`Serializer` なので、余計なキーは `validated_data` に入らない。サービスは `update_fields` で 3 欄だけ保存する。`request.user.organization` だけを使うので、`id` や `organization_id` を送っても他の組織は変わらない。
- **`update_fields` の `category`**: `organization.category_id = ...` を代入して `update_fields` に `'category'` を指定している。これは Django で正しく保存される。
- **出力の判定**: `get_type` の `obj.type in ORGANIZATION_TYPE_CHOICES` は、要素が `school`・`corporate` の文字列のリストなので正しく動く。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I678] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | テスト | 「フォーカスに入らない」ことは TC-11 で確かめていない。ただし対象は `span` なので、`tabindex` を付けない限り元からフォーカスに入らない。実害の見込みは低い。 | `GettingStartedCard.test.tsx:53-56` | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- **`aria-disabled` を外した場合**: 実装は `Typography` の `span` に `role="link"` と `aria-disabled="true"` を付けている（`GettingStartedCard.tsx:95-99`）。外せば TC-11a の `toHaveAttribute('aria-disabled', 'true')` が落ちる。
- **`href` を付けた場合**: 同じ要素に `href` を付ければ `not.toHaveAttribute('href')` が落ちる。
- **「準備中」の Chip を消した場合**: `getByText('準備中')` が落ちる。
- **名前の取り違え**: 問い合わせは `getByRole('link', { name: '問題を取り込む' })` で、役割と名前の両方を使っている。名前は完全一致なので、ほかのリンクと取り違える余地は小さい。
- **「問題管理」リンクの照合**: `name: '問題管理'` は完全一致で、「問題を取り込む」とは区別される。
- **実装の再確認になっていないか**: 検証値は `/subject-management`・`/members`・`/quiz-management` の固定文字列で、定数を参照していない。文字列の再現にはならない。
- **取得の失敗と再読み込み**: TC-11d で、失敗の表示と、再読み込みを押したあとの再取得（呼び出し回数 +1）を確かめている。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I678] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 要件網羅 | `has_other_member` は無効化済み（`is_active=False`）の利用者も数える。メンバー管理の一覧と同じ条件にそろえたもので、計画書の意図どおり。案内が「済み」のまま残るだけで、データの漏れや破損は無い。コードレビューの F5 と実質同一。 | backend/dashboard/selectors.py:330-340 | 静的読解 |

V3 の確認結果は次のとおり。
- 3 つの判定はすべて `user.organization_id` で絞っている。ほかの組織の科目・問題・利用者は数えない。
- 問題は `subject__organization_id` で数える。`Problem.organization` が null の行も取りこぼさない。
- 問題の `is_deleted=False` で削除済みを除く。TC-07 の手順 (3)→(4) が確かめている。
- `Subject` には `is_deleted` の列が無い（`problems/models.py` の `is_deleted` は Problem の列）。科目の削除済みの扱いで漏れる所は無い。
- 運営の利用者（`is_staff`・`is_superuser`）は `has_other_member` から除外される。TC-07 の手順 (1) が確かめている。
- ほかの組織は TC-08 が確かめている。組織 A の管理者からは、組織 B の科目・問題・メンバーがあっても全部 false に見える。

探索した仮説:
- 科目・問題の組織をまたぐ数え方
- 削除済みの問題
- 運営の利用者の混入
- 自分自身のメンバー数え

どれも新規の欠陥は見つからなかった。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 844c4df26ab81cf89f6e924272701f304d044dfd
ROUNDS: 1
VERDICT: OK
