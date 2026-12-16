# 敵対的レビュー [I759]（別プロセス・2026-12-14 00:49）

- 見た範囲: origin/develop...aa6d48f6a548f83db621d2e6356f5ec1db9ad160
- 所要時間: 27 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I759.md の「## 必ず確かめる項目」（4 項目）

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
| 1 | 報告あり | 23 秒 | 0 | 0 | $0.2574 | ― | ― | ― |
| 2 | 報告あり | 20 秒 | 0 | 0 | $0.2724 | ― | ― | ― |
| 3 | 報告あり | 19 秒 | 0 | 0 | $0.2728 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I759] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解のみ。実験は未実施 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。

1. **同時退会で管理者が 0 人になる（V1）**
   - 管理者 A と B が同時に退会する場合を考えた。
   - `_lock_withdrawal_rows` は、本人の行とほかの有効な管理者の行を、主キー順の 1 回の `select_for_update` で取る。
   - A が先にロックして削除し、コミットする。B はロックを待った後、WHERE を当て直されて「ほかの管理者がいない」と数える。B は `ValidationError`（400）になる。
   - 古い `user` で呼ぶ TC-08(1) は、本物の `withdraw` を通る。ロック後の読み直しで 400 になるので、見かけだけのテストではない。
   - TC-08b は `_lock_withdrawal_rows` を古い行を返す形に差し替え、管理者が 0 人になることを示している。これは数え直しを外した形の失敗の注入として成り立つ。
   - 受け付けの後に昇格または降格した場合の分岐も確認した。
     - 昇格したとき（`me.is_org_admin and not user.is_org_admin`）は、再ロックして数え直す。
     - 降格したときは、管理者でない人として本人だけを消す。管理者の数は減らない。
   - 3 人目の管理者 C がいる場合は、A と B が両方退会できる。それでも C が残るので 0 人にはならない。
2. **権限の抜け道（V2）**
   - `get_permissions` は DELETE にだけ `IsAuthenticated`・`IsWithdrawableAccount`・`HasRecentReauth` を付ける。GET・PUT・PATCH は今のままで、DELETE の権限が緩むことはない。
   - 運営は `is_operator`（`is_staff` または `is_superuser`）で 403 になる。ロック後も `me.is_operator` で `PermissionDenied` になる。
   - 組織を持たない管理者は `is_org_admin` が False になる。`other_org_admins_q` には使われないので、`organization_id=None` が全員に当たる問題は起きない。
   - TC-04〜TC-06 は、拒否のあとに `exists`・`role` を DB から読み直している。
3. **`delete_account` の atomic と `lock_manageable_target` の運営の条件（V4 を補強）**
   - 呼ぶ側の atomic の中でも savepoint として動く。
   - TC-11 は `User.delete` を例外にして、`BlacklistedToken` の数が変わらないことを確かめている。
   - 変更前のコードでは、`revoke_sessions` が記録を残したまま `delete` が失敗する。この TC はそこで落ちるはず。
   - TC-12 は `target_now.is_operator` の条件を外すと落ちる。

軽微な点が 1 つある。`withdraw` の `is_operator` の確認は、本人の行が既にロックされているので競合しない。ただし `me` が昇格していた場合に、再ロックの後にも本人の行を確認する流れになっている。ここは問題なし。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I759] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。実験は出していないので、「直す前のコードで落ちる」は実行ではなく読んだ結果です。探索した仮説:

- **TC-11（`delete_account` の atomic）**
  - TC-11 は `RefreshToken.for_user(alice)` で OutstandingToken を作ります。その後、`User.delete` を RuntimeError にして `delete_account` を直接呼びます。
  - 直す前は、`delete_account` が atomic に包まれていません。`revoke_sessions`（`registration_links.py:68`）の `bulk_create` が、そのままテストのトランザクションに残ります。
  - pytest-django の `django_db` は 1 つのトランザクションで動くので、ロールバックは起きません。そのため `BlacklistedToken.count() == before` が崩れて落ちます。
  - 直した後は、atomic の savepoint で失効の追加が戻り、件数は変わりません。TC-11 は見かけだけの確認になっていません。
- **TC-12（確かめ直しの運営の条件）**
  - stale な `alice`（`is_staff=False` の古い物）を `update` で運営にし、`remove_member` と `change_role` を呼びます。
  - 直す前は `lock_manageable_target` に運営の条件が無く、Http404 が出ません。`remove_member` は alice を消し、`change_role` は役割を変えます。そのため `pytest.raises(Http404)` が落ちます。
  - 直した後は `target_now.is_operator` で 404 になります。`lock_manageable_target` が読み直した行で判定するので、古い物に頼る tautology ではありません。
- **TC-12 の最終確認**
  - 最後の `exists` と `role == "user"` の確認は、実際に消えていないことの裏取りです。
  - 実装を写しただけのテストではなく、実装を直す前の状態で落ちる形です。

> ITEM: V1 RESULT=not_done
> ITEM: V2 RESULT=not_done
> ITEM: V3 RESULT=not_done
> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I759] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | V3 | 新規指摘なし | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- **削除の FK の連鎖**: User を参照する FK を Grep した。`PROTECT`・`RESTRICT` は 2 件だけだった。
  - `accounts/models.py:87` は組織側の参照で、User ではない。
  - `problems/models.py:422` は画像の参照で、User ではない。
  - このため `delete()` が `ProtectedError` で 500 になる経路は見つからなかった。
- **組織の物が連鎖で消える可能性**: 科目・問題の作成者を指す FK は `Problem.created_by` の `SET_NULL` だけだった。ほかは学習の記録・パスキー・設定・アクセス権の個人データで、`CASCADE` で消えて構わない。
  - 組織の科目・問題は残る。
  - TC-01 と TC-03 が `created_by_id` の `None` や残存を確かめている。
- **経路と他人の物の消去**:
  - API は番号を受け取らず、`request.user` だけを渡す。ほかの人・ほかの組織の物には届かない。
  - TC-01 は他組織の Bob の物を数えて、消えていないことを確かめている。
  - ログイン不可の経路は、refresh（失効の表）・access（利用者がいないので 401）・パスワードログインの 3 つを確かめている。
  - パスキー経由のログインは、パスキー自体が `CASCADE` で消えるので成立しない。
- **未確認（Low）**: `RegistrationLink.issued_by` は `SET_NULL` で、`user` は `CASCADE`。管理者が退会すると、その人が発行した招待リンクの扱いが I757 と同じになる。計画の範囲内の細部で、Critical/High には当たらない。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: aa6d48f6a548f83db621d2e6356f5ec1db9ad160
ROUNDS: 1
VERDICT: OK
