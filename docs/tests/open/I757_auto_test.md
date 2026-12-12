# I757 自動テスト: 組織の管理者が会員を組織から外す

実行コマンド（例）: `docker compose exec -T backend python -m pytest accounts/tests/test_I757_remove_member.py accounts/tests/test_I620_registration_links.py core/tests/test_I446_cross_api_tenant_isolation.py core/tests/test_I493_openapi_contract.py` / `docker compose exec -T frontend npx vitest run src/pages/__tests__/MemberManagement.test.tsx`

結果:
- backend: 実装前のため未実行
- frontend: 実装前のため未実行

下準備（`backend/accounts/tests/test_I757_remove_member.py`・新しい）: `test_I620_registration_links.py` と同じ形で、組織 A（ふつうの組織）・組織 B・公式の組織を作り、`admin_a`・`admin_a2`（組織 A の管理者）・`alice`（組織 A の一般の会員）・`ghost`（組織 A の無効の会員）・`admin_b`・`bob`（組織 B）・`solo`・`op_admin`（公式の組織の会員と管理者）・`staff`（組織 A の運営・`is_staff=True`）を作る。本人確認の印は `passkeys.issue_reauth_token(user=…)` をヘッダー `HTTP_X_REAUTH_TOKEN` で渡す。応答の文は `response.json()["error"]["sub_message"]`。

## 外す（`test_I757_remove_member.py`）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | `admin_a` が `DELETE /api/members/<alice.id>/`（本人確認つき）。前に `alice` に、パスキー 1 つ・開いた登録用リンク 1 つ・クイズの回 1 つ（回答 1 つ）・間隔反復のカード 1 つ（復習の記録 1 つ）・学ぶ科目の割り当て 1 つを作っておく | 204・本文が空。`User.objects.filter(pk=alice.pk).exists()` が偽。`Passkey`・`RegistrationLink`・`QuizSession`・`QuizAnswer`・`SpacedRepetitionCard`・`SpacedRepetitionReview`・`UserSubjectAccess` の `user=alice`（回答はその回）の件数がどれも 0。`admin_a`・`admin_a2`・`ghost` は残る。科目・問題の数は前と同じ |
| TC-01b | `admin_a` が `admin_a2`（ほかの管理者）を外す・`ghost`（無効の会員）を外す | どちらも 204 で、その人が消える。`admin_a` は残る |
| TC-02 | TC-01 の前に `alice` の refresh（`RefreshToken.for_user(alice)`）と access（`str(refresh.access_token)`）を作り、`alice` にソフトの認証器でパスキーを登録しておく（`test_I620` の `issued_token` → `complete`）。外した後に (a) access をヘッダー `HTTP_AUTHORIZATION="Bearer …"` で `GET /api/auth/me/` (b) `POST /api/auth/refresh/` に refresh (c) その認証器で `passkey_login` | (a) 401 (b) 401 (c) ログインの応答にトークンが無い（状態コードは実装の時に実測して 1 つに絞り、ここに書く）。失敗の注入: `account_deletion.revoke_sessions` を何もしない関数に差し替える（`mock.patch`）と (b) が 401 にならない（失効が効いていることの確かめ・V3）。simplejwt が利用者の有無も確かめて、注入しても 401 のままのときは、(b) の確かめを「外した後に `BlacklistedToken` が refresh の `jti` の分だけ増えている」に替える（見かけだけのテストにしない） |
| TC-03 | `admin_a` が `bob`（組織 B）・`solo`（公式の組織）・`staff`（運営）・無い UUID を外す | どれも 404。利用者の総数が前と同じで、`bob`・`solo`・`staff` が残る |
| TC-04 | `admin_a` が自分（`admin_a`）を外す | 400・`sub_message` が `自分あてには操作できません。ほかの管理者か運営に依頼してください`。`admin_a` が残る |
| TC-05 | `admin_a` が問題を 1 つ（選択肢 2 つ・`created_by=admin_a2`）作っておき、`admin_a2` を外す（再発防止） | 204。問題と選択肢が残り、問題の `created_by_id` が None・`subject`・`organization` は前のまま。失敗の注入: 今のコード（`on_delete=CASCADE`）では問題が消えて落ちる（実装前に落ちることを確かめる・V4） |
| TC-06 | 外せない人と形: (a) 未ログイン (b) `alice`（一般の会員・本人確認つき）が `admin_a` を外す (c) `op_admin`（公式の組織の管理者・本人確認つき）が `solo` を外す (d) `admin_a` が本人確認なしで `alice` を外す (e) `admin_a` が古い印（`passkeys.issue_reauth_token` の後に時刻を 6 分進める）で外す | (a) 401 (b) 403・`メンバーを管理する権限がありません` (c) 403・同じ文 (d) 403・`続けるには、本人であることを確かめてください` (e) 403・同じ文。どれも利用者の総数が前と同じ |
| TC-07 | 同じ人を 2 回外す | 1 回目 204・2 回目 404（何も消さない） |
| TC-08 | 同時に外し合ったときの確かめ直し: `admin_a2` が `admin_a` を API で外した後に、古い `admin_a` の物（外す前に取っておいた Python の物）で `account_deletion.remove_member(actor=admin_a, target=admin_a2)` を呼ぶ。もう 1 つ、`admin_a` の `role` を `'user'` に書き換えた後に、古い物（`role='admin'`）で `remove_member(actor=admin_a, target=alice)` を呼ぶ。3 つ目に、`admin_a` を `is_active=False` にした後に、古い物（`is_active=True`）で同じく呼ぶ | 3 つとも `Http404`。`admin_a2`・`alice` が残る（組織 A の管理者が 0 人にならない）。失敗の注入: 確かめ直し（`actor_now is None` などの条件）を外した写しで流すと `admin_a2` が消えて落ちる（実装の時に一時的に外して確かめ、結果を記録する・V2） |
| TC-09 | ログに個人の情報が出ない: `caplog` で TC-01 を流す | `member removed user_id=<alice.pk> removed_by=<admin_a.pk>` の行が 1 つ。ログの文に `alice`（ユーザー ID）・メールアドレスが入らない |

## 変わる既存のテスト・表
| TC | 内容 | 期待値 |
|---|---|---|
| TC-10 | （`backend/accounts/tests/test_I620_registration_links.py` の `test_tc02_create_member_forbidden_and_no_detail_route` を直し、名前を `test_tc02_create_member_forbidden_and_detail_route_is_delete_only` に変える）`admin_a` が `/api/members/<alice.id>/` に GET・PATCH・PUT・本人確認なしの DELETE | GET・PATCH・PUT は 405。DELETE は 403。`alice` は残る。一般の会員の作成が 403 のまま |
| TC-11 | （`backend/core/tests/test_I446_cross_api_tenant_isolation.py`）`OUT_OF_SCOPE` に `DELETE api/members/<pk>/` を足し、`test_route_table_matches_urlconf` を流す | 通る（足さないと「表に無い経路」で落ちる）。`backend/core/tests/test_I493_openapi_contract.py` も通る（`openapi.yaml` を作り直したもの） |

## 画面（`frontend/src/pages/__tests__/MemberManagement.test.tsx` に足す）
差し替え: `memberService` の差し替えに `remove: vi.fn()` を足す。一覧は今の `[SELF, HANAKO（管理者）, TARO（一般の会員）]`。
| TC | 内容 | 期待値 |
|---|---|---|
| TC-12 | 一覧を描く | `taro` の行と `hanako` の行に名前「外す」のボタンが 1 つずつある。自分の行（`admin_self`）には「外す」が無く、「（自分は操作できません）」が出る |
| TC-13 | `taro` の行の［外す］を押す → ダイアログ → ［外す］→ 本人確認（パスワード） | ダイアログの名前（見出し）が `taro さんを組織から外しますか？`・本文に `この人のアカウントと学習の記録が消えます。元に戻せません。作った科目と問題は組織に残ります。`・ボタン「やめる」「外す」がある。［外す］の後に `memberService.remove` が `('reauth-1', 'm-1')` で 1 回呼ばれ、`toast.success` が `taro さんを組織から外しました` で呼ばれ、一覧（`memberService.list`）がもう一度呼ばれる |
| TC-14 | `taro` の行の［外す］→ ダイアログの［やめる］ | ダイアログが閉じ、`memberService.remove` も本人確認のダイアログも呼ばれない |
| TC-15 | `memberService.remove` が 400（`{"error": {"sub_message": "自分あてには操作できません。ほかの管理者か運営に依頼してください"}}`）で失敗する／本人確認を取り消す | 400 では `toast.error` がサーバーの文で呼ばれ、`toast.success` は呼ばれない。本人確認を取り消すと `memberService.remove` も `toast.error` も呼ばれない |

## 決定論ゲート（自動実走）
<!-- この計画の確かめは pytest・Vitest（CI が PR ごとに流す）だけで、1 回流すゲートは置かない -->
