# 敵対的レビュー [I760]（別プロセス・2026-12-15 13:20）

- 見た範囲: origin/develop...53f0bec9000a9d418f70199a35b361c32306f9aa
- 所要時間: 27 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I760.md の「## 必ず確かめる項目」（4 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 17 秒 | 0 | 0 | $0.2593 | ― | ― | ― |
| 2 | 報告あり | 23 秒 | 0 | 0 | $0.2813 | ― | ― | ― |
| 3 | 報告あり | 20 秒 | 0 | 0 | $0.2593 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I760] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解のみ（実験は未実施） |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。いずれも静的読解で確かめた。実験は流していない。

1. **権限・本人確認の抜け道（V2）**
   - `get_permissions` は DELETE にだけ `IsAuthenticated`・`IsOrgSettingsManager`・`HasRecentReauth` の 3 つをすべて付けている。GET と PUT の権限は変えていない。
   - 組織が無い人は `IsOrgSettingsManager` で 403 になる。
   - 運営のいる組織は、全員の行をロックした後に `is_operator` を確かめて 400 にする。ロックの前の判定に頼っていない。
   - 公式の組織・共有の personal 組織は `invitable()` から外れるので 403。
   - 組織は `request.user` から決め、番号を受け取らないので、ほかの組織を指せない。
2. **ロック後の確かめ直し（V3）**
   - `actor_now` はロック済みの `members` から取り直している。受け付けの後に管理者でなくなった人・無効になった人・消えた人は 404 になる。
   - `can_manage_members` は組織の行のロックを取った後に判定する。組織の状態が途中で変わらない。
   - 同時の 2 回目の解約は、ロックを待った後に組織が無いので 404 になる。
3. **ロックの順番と原子性**
   - 解約は「組織の行 → 利用者の行（主キーの順）→ CASCADE でリンクなど」の順に取る。
   - 登録の完了は利用者の行をリンクの行より先に取る形に直してある（F1 は解決済み）。
   - 退会は組織の行を取らず、利用者の行を主キーの順に 1 回だけ取る。順番がそろっている。
   - refresh の失効と組織の削除は 1 つの `transaction.atomic` の中にある。

> ITEM: V2 RESULT=read
> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I760] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つです。
- **TC-07 が atomic を外すと落ちない仮説**: `revoke_sessions_of` は `organization.delete()` より前に呼ばれ、`Organization.delete` を `RuntimeError` に差し替えるのは失効の後です。alice の `RefreshToken.for_user` で期限内の OutstandingToken が作られるので、失効の行が実際に増えます。`transaction.atomic` を外すと、pytest の `django_db` が全体を 1 つのトランザクションで包みます。この場合 `BlacklistedToken.objects.count()` が増えたまま残るので、テストは落ちます。見かけだけのテストではありません。
- **TC-09 が実装の文を写しただけの仮説**: 期待する文はテスト側に別の定数として書いてあります。直す前のコードは旧文言を返し、`op_admin` と `shared_admin` にも案内つきの文を返すので、テストは落ちます。`LAST_ADMIN_NO_DELETION` は `LAST_ADMIN` の接頭辞です。ただし `sub_message` は `==` で比べているので、前方一致ですり抜けることはありません。
- **TC-17 の完全一致の穴の仮説**: `getByText` と `queryByText` は既定で完全一致です。`can_manage_members: false` のとき案内つきの文は出ず、短い文だけが出ます。この 2 つが逆になる実装では、`toHaveAccessibleDescription` も `not.toBeInTheDocument` も落ちます。直す前の `WithdrawalCard` は旧文 1 種だけなので、TC-17 は落ちます。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I760] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- **他組織の行が巻き込まれる経路**: `backend` の `on_delete` を Grep し、PROTECT・RESTRICT・SET_NULL を確かめました。
  - `ProblemMediaAsset.asset` の RESTRICT は、同じ組織の紐づけも画像も一緒に消えるので止まりません。他組織の問題が自組織の画像を指す場合は 500 で全部戻ります。これは計画のセキュリティ設計レビューで Low として受け入れ済みで、データは消えすぎない側に倒れます。
  - `issued_by` と `created_by` は SET_NULL なので、他組織の行は残ります。
  - `Organization.category` の PROTECT は組織の側から指すだけなので、削除を止めません。
- **権限と認証の抜け**: 未ログイン、一般のメンバー、公式の組織・共有の personal 組織の管理者、本人確認なし・古い印・他人の印、運営のいる組織を、TC-02〜TC-05 が網羅しています。
- **TC-01 の確かめ範囲（V1）**:
  - AC2 の一覧にある表は、`counts()` が組織・User・Passkey・RegistrationLink・Subject・Problem・Choice・MediaAsset・MediaAssetContent・ProblemMediaAsset・QuizSession・QuizAnswer・SpacedRepetitionCard・UserSubjectAccess を数えます。解約前に全部が 1 以上であることも確かめています。
  - 他組織 B と公式の組織は、解約前後で `counts` が一致することを確かめています。
  - 3 つの経路（refresh 401・access 401・ログイン 400）も確かめています。
  - 分野（Subject の子）と間隔反復の分析は `counts` の表に入っていません。ただ、いずれも Subject・User からの CASCADE で、組織の行の削除で消えます。計画の調査結果 3 のとおり、開発の DB で止まるものは 0 件でした。受け入れ条件 AC2 の一覧の外なので、網羅漏れとは言えません。

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 53f0bec9000a9d418f70199a35b361c32306f9aa
ROUNDS: 1
VERDICT: OK
