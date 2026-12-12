# 敵対的レビュー [I757]（別プロセス・2026-12-12 19:57）

- 見た範囲: origin/develop...fa5fb6da3ecd16985c802048a4b6df44cb4d03f9
- 所要時間: 29 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I757.md の「## 必ず確かめる項目」（4 項目）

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
| 1 | 報告あり | 26 秒 | 0 | 0 | $0.2575 | ― | ― | ― |
| 2 | 報告あり | 20 秒 | 0 | 0 | $0.2476 | ― | ― | ― |
| 3 | 報告あり | 16 秒 | 0 | 0 | $0.2544 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I757] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。

1. **V1 の抜け道（他組織・運営・自分・本人確認なし・管理できない人）**
   - 他組織・運営のアカウント・存在しない UUID は、`get_queryset` の絞り込み（`organization_id`・`is_staff=False`・`is_superuser=False`）で 404 になる。
   - TC-03 は、404 に加えて `User.objects.count()` が変わらないことと、bob・solo・staff の各行が残ることを確かめている。
   - 自分あては `_credential_target()` の `ensure_target` で 400 になる。TC-04 は `sub_message` と行が残ることを確かめている。TC-04 は件数までは見ていない。ただ、行が残ることを見ているので V1 には足りる。
   - 本人確認なし・古い印・一般会員・公式組織の管理者は 403、未ログインは 401 になる。TC-06 は最後に `User.objects.count() == before` を確かめている。
   - 権限・本人確認は `get_permissions` の結果（`credential_write_actions` に `'destroy'` を足した分）で、`destroy` の本体より先に止まる。
   - 経路の残りを探したが、削除の抜け道は見つからなかった。
     - `get_queryset` の destroy 分岐でも、組織・非運営の絞り込みは外れていない。
     - GET・PUT・PATCH は詳細の経路が増えても 405 で、何も消えない（I620 の TC-02 が確かめている）。

2. **V2 の見かけだけのテストか（確かめ直しを外しても通るか）**
   - TC-08 は、先に admin_a2 が admin_a を外す。その後、受け付け済みの古い `stale_admin_a` で `remove_member(actor=stale, target=admin_a2)` を呼ぶ。
   - 確かめ直しの `locked` には admin_a2 の行しか残らないので、`actor_now is None` になって `Http404` が上がる。
   - 確かめ直しを外す変異を 3 つ考えたが、どれでもこのテストは落ちる。
     - ロック後の確かめ直しを丸ごと外して、渡された `target` を直接消す。admin_a2 が消えて `pytest.raises` が失敗し、`exists()` の確認も落ちる。
     - 確かめ直しに古い `actor` を使う。古い actor はまだ管理者の見かけなので通ってしまい、同じく落ちる。
     - `actor_now is None` の判定だけを外す。`None.is_active` で `AttributeError` になり、`Http404` を期待する `pytest.raises` が落ちる。
   - 追加の 2 件も見かけだけではない。`role=user` と `is_active=False` に更新した古い actor で呼ぶと、DB の最新値で 404 になり、alice が残る。
   - 本物の並行実行ではなく、逐次に再現する形のテストである。ただし主キー順にロックするので、後の側はロック待ちの後に行が消えているのを見て 404 になる。PostgreSQL の READ COMMITTED でこれは成り立つ。管理者が 0 人になることはない。

3. **ロック・確かめ直しの穴**
   - ロック後に target が運営へ昇格しても、確かめ直しは見ない。ただし既知の F2 と同じで、Low であり、件数に数えない。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I757] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | false-green | TC-02 のパスキー経路は、外した後に `passkey_login` が 400 になることだけを確かめている。外す前に同じ認証器で同じ呼び出しが成功する対照がない。400 の原因が、チャレンジ・署名・カウンタなど外した以外の理由でも通りうる。access と refresh の経路も、外す前に通る対照はない（access は `complete` の成功と `RefreshToken.for_user` から作ったトークンなので、実質は有効とみなせる）。 | test_I757_remove_member.py `test_tc02_removed_member_cannot_sign_in` | 静的読解。幹を先に（I708）の範囲では細かいテストの強さの話なので Low |
| Low | tautology 回避の確認 | refresh を失効させる処理を外す失敗の注入は、テストの中に常設されていない。ただし `test_tc02_refresh_is_blacklisted` が `BlacklistedToken` の存在を確かめている。`revoke_sessions` を外せばこのテストは落ちる。外すと refresh は 401 ではなく 500 になると実装記録にある。これは計画の「注入しても 401 のままなら表の確かめに替える」に沿っている。 | 同 `test_tc02_refresh_is_blacklisted` | 静的読解。`OutstandingToken` の user は SET_NULL で記録が残るので、確かめは有効 |

反証失敗（新規の Critical/High なし）。探索した仮説:
- refresh の 401 確認が失効の効きと無関係に通るか。→ 失効を外すと 500 か 200 になり落ちる。さらに、表の件数の確かめが別にある。
- `BlacklistedToken` の確認が常に真になるか。→ jti で絞っているので、失効を外せば偽になる。
- パスキー経路の 400 の原因が別にあるか。→ 外す前の対照が無い（上の Low）。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I757] ── 観点: 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 網羅漏れ | TC-05 は問題の行と選択肢 2 件が残ることだけを確かめている。画像のつながりは確かめていない。ただし画像のモデルは利用者を参照しておらず、`Problem` と一緒に残る。そのため実害はない。 | test_I757_remove_member.py TC-05 | 静的読解。利用者を参照する外部キーを grep したところ、`Problem.created_by` 以外に組織の物を消す CASCADE は無い |

V4 の判断:
- `_problem` は `created_by=admin_a2` で問題を作る。TC-05 は admin_a2 を外した後に `Problem.objects.get(pk=...)` を呼ぶ。
- 元の CASCADE のままなら、問題ごと消えるので `DoesNotExist` で落ちる。
- さらに `created_by_id is None` の確認があり、SET_NULL でないと通らない。
- 見かけだけのテストではない。
- 実際に CASCADE へ戻して落ちることを実験で確かめてはいない。静的読解で確かめた。

試した攻め筋:
- 利用者を参照する外部キーを全部洗い出し、組織の物（科目・問題・画像）が巻き込まれて消える経路が無いかを確かめた。
- TC-05 が CASCADE で落ちるかを確かめた。
- 画像と選択肢の参照の向きを確かめた。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: fa5fb6da3ecd16985c802048a4b6df44cb4d03f9
ROUNDS: 1
VERDICT: OK
