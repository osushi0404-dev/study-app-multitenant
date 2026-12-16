# 敵対的レビュー [I758]（別プロセス・2026-12-13 03:48）

- 見た範囲: 9d4bad20dc53c6d82ce4b593d50e9d7dd886868e...014a316449124180521f41a51ce6e2b5af7b2b64
- 所要時間: 18 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I758.md の「## 必ず確かめる項目」（4 項目）
- 引き継ぎ: 引き継がない（I758_adversarial_review_20261213_0245.md の REVIEWED_COMMIT 9d4bad20dc53c6d82ce4b593d50e9d7dd886868e から HEAD までに記録の場所の外が変わった: frontend/src/components/members/ChangeRoleAction.tsx frontend/src/components/members/ConfirmActionButton.tsx frontend/src/components/members/ConfirmActionDialog.tsx frontend/src/components/members/MemberMoreActions.tsx frontend/src/components/members/RemoveMemberAction.tsx frontend/src/components/members/memberActions.tsx frontend/src/pages/MemberManagement.tsx frontend/src/pages/__tests__/MemberManagement.test.tsx）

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
| 1 | 報告あり | 14 秒 | 0 | 0 | $0.2457 | ― | ― | ― |
| 2 | 報告あり | 14 秒 | 0 | 0 | $0.2695 | ― | ― | ― |
| 3 | 報告あり | 14 秒 | 0 | 0 | $0.2663 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I758] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| - | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つです。

1. **この範囲の変更が、役割変更 API の守りを壊していないか。**
   - 一覧にある変更は、`docs/` とフロントエンド（⋮メニューへの再構成）だけです。
   - `backend/` の差分は一覧にありません。`MemberViewSet`・`member_management.py`・`account_deletion.py` は前回の反証レビュー時点と同じです。
   - したがって、前回確認した V1 の守りは変わっていません。
   - V1 の守りとは、404（組織の絞り込み）、自分あての 400、`ChoiceField` による入力の確認、`update_fields` が `role` だけであること、本人確認と権限による 403・401 を指します。
   - TC-03〜TC-06 の「状態コードの後に DB から `role` を読み直す」確かめも、そのまま残っています。

2. **フロントの再構成で、画面側の確認が API の守りに頼れなくなっていないか。**
   - 画面は［その他の操作］を自分の行に出しません（TC-12）。
   - ただし、API は自分あてを 400 で断ります。画面の出し分けは守りではなく、見た目の整理です。
   - フロントの変更で API の確認が弱まる経路はありません。

3. **V2 の同時の戻し合いの確かめ。**
   - バックエンドの差分がないので、前回確認した次の 2 点がそのまま成り立ちます。
     - TC-08b は `mock.patch.object(member_management, "lock_manageable_target", weak)` で差し替えます。
     - `change_role` はモジュールのグローバルから名前を引くので、差し替えは効きます。確かめ直しを外すと TC-08 の `Http404` が落ち、管理者が 0 人になることまで確かめます。

実験は要らなかったので、実験案は出していません。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I758] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| - | - | 反証失敗（新規指摘なし） | - | 静的読解 |

探索した仮説は次の 3 つです。

1. **TC-02 が役割の値を見るだけの確認になっていないか。**
   - `RefreshToken.for_user(alice).access_token` は、役割を変える前に 1 回だけ作っています。
   - `force_authenticate` ではなく、`Bearer` ヘッダーに載せて同じ `client` で使い回しています。
   - 比べているのは、問題一覧・メンバー一覧・科目作成の 3 つの API の状態コードだけです。役割の値は直接比べていません。
2. **403 が認証の失敗など別の理由で出ていないか。**
   - 最初の組が `(403, 403, 403)` です。トークンが無効なら 401 になるはずなので、認証は通っていて権限で断られています。
   - 管理者にした後は `(200, 200, 201)`、戻した後は `(403, 403, 403)` で、対になっています。「戻しても 200 のまま」「管理者にしても 403 のまま」のどちらの実装でも落ちます。
   - 科目名は呼び出しごとに変えているので、重複による偽の失敗は起きません。
3. **変更の操作が近道になっていないか。**
   - 役割の変更は `change()` を通ります。`change()` は本物の `PATCH /role/` を呼びます。モデルを直接書き換える近道はありません。
   - `change()` の呼び出し側は `force_authenticate` を使います。使う目的は変更を行う管理者の認証です。TC-02 で確かめたい alice 側の認証は、本物のトークンです。

実際に流しての確認はしていません。読んで確かめた範囲です。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I758] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| - | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 2 つです。

- **V4: 共通化で外す処理の振る舞いが変わらないか。**
  - `lock_manageable_target` は、2 人の行を主キー順にロックします。
  - 確かめ直しの条件は、`actor` が存在する・有効・`can_manage_members`・同じ組織、の 4 つです。どれかが外れると `Http404` を送出します。
  - `remove_member` は `delete_account(user=lock_manageable_target(...))` を呼ぶだけです。ロックの順序・条件・例外の種類は、前の周で確かめた内容と同じです。
  - TC-08 の 3 つの場合（互いに外し合う・受け付け後に `actor` が無効化された・受け付け後に `actor` が外された）は、同じ `Http404` で止まります。
  - `account_deletion` から `member_management` への import だけで、循環は起きません。ログは `remove_member` に残ったままです。
- **今回の差分（フロントの再構成）が、バックエンドの外す・役割変更の守りに触れていないか。**
  - 今回の周の変更にバックエンドのファイルはありません。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 014a316449124180521f41a51ce6e2b5af7b2b64
ROUNDS: 1
VERDICT: OK
