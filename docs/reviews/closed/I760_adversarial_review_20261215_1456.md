# 敵対的レビュー [I760]（別プロセス・2026-12-15 14:56）

- 見た範囲: 9be85f64a9996404c579a576c8612e53b405f0ff...e550abd26bd834eda87e2e3153f5fd58ac134c64
- 所要時間: 18 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I760.md の「## 必ず確かめる項目」（4 項目）
- 引き継ぎ: 引き継がない（I760_adversarial_review_20261215_1425.md の REVIEWED_COMMIT 9be85f64a9996404c579a576c8612e53b405f0ff から HEAD までに記録の場所の外が変わった: frontend/src/components/settings/OrganizationDeletionCard.tsx frontend/src/components/settings/WithdrawalCard.tsx frontend/src/components/settings/dangerCard.ts）
- 報告の無い観点が 1 件ある（この周は ROUNDS: 0。review-gate が 1 回だけやり直す）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | ― | ― | 未検証（観点 1 の報告なし） |
| V3 | 1 | 読んで可 | ― | ― | 未検証（観点 1 の報告なし） |
| V4 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告なし（NEW_CRITICAL・NEW_HIGH の行が無い） | 14 秒 | 0 | 0 | $0.1255 | Grep {"pattern": "actor_now／is_operator", "path": "/mnt/c/app/study-app-multitenant/.claude/worktrees/app-1/backend", "output  | backend/accounts/account_deletion.py:62:        if me.is_operator: backend/accounts/account_deletion.py:84:        actor  | 1 秒 |
| 2 | 報告あり | 14 秒 | 0 | 0 | $0.1381 | ― | ― | ― |
| 3 | 報告あり | 12 秒 | 0 | 0 | $0.1242 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I760] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- **今回の差分がガードや判定を変える仮説**: 範囲内の差分はフロントエンドの枠の書き方（`dangerCardProps`）と記録だけです。バックエンドと権限の判定には触れていません。
- **V3 確かめ直しが呼ぶ前の古い `actor` を見る仮説**: `backend/accounts/account_deletion.py:84-85` は、ロック済みの `members` から主キーで `actor_now` を取り直しています。`is_active` と `can_manage_members` もその行で見ています。呼ぶ前の物は見ていません。
- **V2 運営のいる組織の判定の仮説**: 同じ関数の 87 行で、ロック済みの `members` に対して `any(u.is_operator ...)` を見ています。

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

反証失敗（新規指摘なし）。探索した仮説:
- **TC-07 が見かけだけの仮説**: このテストは `Organization.delete` を例外にして、失効の行数と組織の物の数が元のままかを確かめます（`test_I760_delete_organization.py` 280〜290 行）。失効と削除が `atomic` でなければ、失効の行が残って数が増え、落ちます。`django_db` のテスト全体が 1 つのトランザクションに入っていても、中の `atomic` は savepoint になります。中の `atomic` を外せば、例外が出ても `BlacklistedToken` の行は元に戻りません。この点でも見かけだけにはなっていません。
- **TC-09 が実装の文の写しの仮説**: 期待する文はテスト側に別の定数（`LAST_ADMIN`・`LAST_ADMIN_NO_DELETION`、40〜41 行）として書いてあります。出し分けの 3 通り（`admin_b`・`op_admin`・`shared_admin`）を、400 の状態と DB の role の残りまで確かめています。直す前の単一の文とは一致しません。
- **TC-17（フロント）の仮説**: 今回の差分は、枠の書き方を `dangerCardProps` にまとめることと、`WithdrawalCard` の `Card` に適用することだけです。理由の文の出し分けは変わりません。既知 findings と同じ結論です。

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
- **差分が解約の動きを変える仮説**: 差分はフロントエンドの枠の見た目（`dangerCardProps`）とドキュメントだけです。バックエンドは変わっていません。権限の判定と API の防御は元のままです。
- **V1 の TC-01 の確かめ範囲の仮説**: 前の周の記録（20261215_1425）の読みを引き継ぎました。今回は、`test_I760_delete_organization.py` に `counts()`（116 行）と TC-01（145 行）があることだけを確かめました。範囲外で変更のないテストなので、前の周の結論を変える材料はありません。
- **退会の欄を赤い枠にしたことで要件が抜ける仮説**: 見た目だけの変更です。退会の理由の文・ボタンの無効化・44px の高さは変わっていません。

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 2
REVIEWED_COMMIT: e550abd26bd834eda87e2e3153f5fd58ac134c64
ROUNDS: 0
VERDICT: HIGH
