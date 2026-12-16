# I758 自動テスト: 組織の管理者がメンバーを管理者にする・メンバーに戻す

実行コマンド（例）: `docker compose exec -T backend python -m pytest accounts/tests/test_I758_change_member_role.py accounts/tests/test_I757_remove_member.py accounts/tests/test_I620_registration_links.py core/tests/test_I446_cross_api_tenant_isolation.py core/tests/test_I493_openapi_contract.py` / `docker compose exec -T frontend npx vitest run src/pages/__tests__/MemberManagement.test.tsx`

結果:
- backend（2026-12-13 implement・手元）: `test_I758_change_member_role.py` 13 件・`test_I757_remove_member.py`・`test_I620_registration_links.py` の計 96 件が通過。`test_I446_cross_api_tenant_isolation.py`・`test_I493_openapi_contract.py` の 143 件が通過（スキーマ・型は手順どおり作り直した）
  - 実装前に落ちることを確かめた: `member_management` が無く import で落ちた（TC-01〜TC-09）。TC-11 は `OUT_OF_SCOPE` に足す前に「表に無い経路: ['PATCH api/members/<pk>/role/']」で落ちた
  - TC-08 の失敗の注入: `lock_manageable_target` の確かめ直しを `target_now is None` だけにすると、I758 の TC-08 の 3 件と I757 の TC-08 の 3 件がどれも `DID NOT RAISE Http404` で落ちた（TC-08b は通る＝注入の形を常設で確かめている）。戻した
  - TC-02 は変える前に作った access トークンの使い回しで (a) 403×3 (b) 200・200・201 (c) 403×3
- frontend（同）: `MemberManagement.test.tsx` 32 件（新しい 6 件は実装前に「管理者にする」のボタンが無くて落ちた）・`src/components/members` の 6 件が通過。ESLint（変えたファイル）は 0 件・`npm run build`（`tsc --noEmit`＋`vite build`）が通過

下準備（`backend/accounts/tests/test_I758_change_member_role.py`・新しい）: `test_I757_remove_member.py` と同じ形で、組織 A（ふつうの組織）・組織 B・公式の組織を作り、`admin_a`・`admin_a2`（組織 A の管理者）・`alice`（組織 A の一般のメンバー）・`ghost`（組織 A の無効のメンバー）・`admin_b`・`bob`（組織 B）・`solo`・`op_admin`（公式の組織のメンバーと管理者）・`staff`（組織 A の運営・`is_staff=True`）を作る。本人確認の印は `passkeys.issue_reauth_token(user=…)` をヘッダー `HTTP_X_REAUTH_TOKEN` で渡す。呼び出しは `client.patch(f"/api/members/{id}/role/", {"role": …}, format="json", **reauth)`。応答の文は `response.json()["error"]["sub_message"]`。役割の確かめは毎回 `User.objects.get(pk=…).role`（DB から読み直す）。

## 役割を変える（`test_I758_change_member_role.py`）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | `admin_a` が `alice` に `{"role": "admin"}`（本人確認つき）→ 続けて `{"role": "user"}` | 1 回目 200・本文の `role` が `"admin"`・`id` が `alice.id`・`user_id` が `"alice"`・`is_self` が偽・`passkey_count` と `registration_link_expires_at` の欄がある。DB の `alice.role` が `"admin"`。2 回目 200・本文と DB の `role` が `"user"`。`alice` のアカウントは残り、組織は前のまま |
| TC-01b | `admin_a` が `admin_a2`（ほかの管理者）を `user` にする・`ghost`（無効のメンバー）を `admin` にする・`alice` を `user` にする（同じ役割） | どれも 200。DB の `admin_a2.role` が `"user"`・`ghost.role` が `"admin"`・`alice.role` が `"user"`（同じ役割では `updated_at` が前と同じ＝書き換えない） |
| TC-02 | 管理の API が実際に使える・使えなくなる（本物の JWT で確かめる）: 変える前に `alice` の access トークン（`str(RefreshToken.for_user(alice).access_token)`）を 1 つ作り、以後はこのトークンをヘッダー `HTTP_AUTHORIZATION="Bearer …"` で使い回す（`force_authenticate` を使わない）。(a) 変える前に `GET /api/problems/`・`GET /api/members/`・`POST /api/subjects/`（`{"name": "I758科目", "description": ""}`） (b) `admin_a` が `alice` を管理者にした後に、同じトークンで同じ 3 つ（2 回目の科目の名前は `I758科目2`） (c) `admin_a` が `alice` をメンバーに戻した後に、同じトークンで同じ 3 つ | (a) 3 つとも 403 (b) 200・200・201 (c) 3 つとも 403（V3。トークンを作り直さずに切り替わる＝JWT の認証が毎回 DB から役割を読み直す・調査結果 2） |
| TC-03 | `admin_a` が `bob`（組織 B）・`solo`（公式の組織）・`staff`（運営）・無い UUID を `admin` にする | どれも 404。`bob`・`solo` の `role` は `"user"`、`staff` は `"admin"` のまま（DB から読み直す） |
| TC-04 | `admin_a` が自分（`admin_a`）を `user` にする | 400・`sub_message` が `自分あてには操作できません。ほかの管理者か運営に依頼してください`。DB の `admin_a.role` が `"admin"` のまま |
| TC-05 | 入力の誤り: `admin_a` が `alice` に (a) 本文なし（`{}`） (b) `{"role": null}` (c) `{"role": "owner"}` (d) `{"role": "admin", "is_staff": true, "organization": "<組織 B の id>"}`。もう 1 つ (e) `admin_a` が `bob`（組織 B）に `{"role": "owner"}` | (a)(b) 400・`details.role` に `役割を指定してください` (c) 400・`details.role` に `役割は admin か user で指定してください`。(a)〜(c) は DB の `alice.role` が `"user"` のまま (d) 200・`alice.role` が `"admin"` で、`alice.is_staff` は偽・組織は組織 A のまま（ほかの欄を読まない） (e) 404（入力の誤りより先に範囲の外を返す） |
| TC-06 | 変えられない人と形: (a) 未ログイン (b) `alice`（一般のメンバー・本人確認つき）が自分以外の `ghost` を `admin` にする (c) `op_admin`（公式の組織の管理者・本人確認つき）が `solo` を `admin` にする (d) `admin_a` が本人確認なしで `alice` を `admin` にする (e) `admin_a` が古い印（`passkeys.issue_reauth_token` の後に時刻を 6 分進める）で同じ | (a) 401 (b)〜(e) どれも 403・`この操作を実行する権限がありません`（403 の文は `core/exceptions.py` が 1 つにそろえる。(b)(c) は有効な印つき・(d)(e) は管理できる人なので、どの守りで断られたかは組み合わせで見分ける）。どれも相手の `role` が前のまま |
| TC-07 | 経路のほかのメソッド: `admin_a` が `/api/members/<alice.id>/role/` に GET・POST・PUT・DELETE（本人確認つき） | どれも 405。`alice.role` が `"user"` のまま |
| TC-08 | 同時に戻し合ったときの確かめ直し: (1) `admin_a2` が API で `admin_a` を `user` にした後に、古い `admin_a` の物（変える前に取っておいた Python の物・`role='admin'`）で `member_management.change_role(actor=admin_a, target=admin_a2, role='user')` を呼ぶ (2) `admin_a` を `is_active=False` にした後に、古い物（`is_active=True`）で `change_role(actor=admin_a, target=alice, role='admin')` を呼ぶ (3) `admin_a2` が API で `admin_a` を外した後に、古い `admin_a` の物で `change_role(actor=admin_a, target=alice, role='admin')` を呼ぶ | 3 つとも `Http404`。(1) の後に `admin_a2.role` が `"admin"` のまま（組織 A の管理者が 0 人にならない）。(2)(3) の後に `alice.role` が `"user"` のまま。失敗の注入: `lock_manageable_target` の確かめ直しを `target_now is None` だけにした写しで流すと (1) で `admin_a2` が `"user"` になって落ちる（実装の時に一時的に外して確かめ、結果を記録する・V2） |
| TC-08b | TC-08 (1) の失敗の注入を常設にする: `mock.patch.object(member_management, "lock_manageable_target", weak)`（`weak` は 2 人の行をロックして `target_now is None` のときだけ `Http404` を出し、actor を確かめ直さない写し）を当てて TC-08 (1) と同じ呼び出しをする | `Http404` が出ず、`admin_a2.role` が `"user"` になる（＝組織 A の管理者が 0 人。確かめ直しを外すと TC-08 (1) の期待が崩れることを毎回確かめ、TC-08 が見かけだけでないことを CI で守る・V2） |
| TC-09 | ログに個人の情報が出ない: `caplog` で TC-01 の 1 回目を流す | `member role changed user_id=<alice.pk> role=admin changed_by=<admin_a.pk>` の行が 1 つ。ログの文に `alice`（ユーザー ID）・メールアドレスが入らない |

## 変わる既存のテスト・表
| TC | 内容 | 期待値 |
|---|---|---|
| TC-10 | 確かめ直しを `member_management.lock_manageable_target` に移した後に、`backend/accounts/tests/test_I757_remove_member.py` を変えずに流す（TC-08 の `account_deletion.remove_member` の 3 つの場合を含む） | 全部通る（V4）。`test_I620_registration_links.py` の `test_tc02_create_member_forbidden_and_detail_route_is_delete_only`（詳細の経路の GET・PATCH・PUT が 405）も変えずに通る |
| TC-11 | （`backend/core/tests/test_I446_cross_api_tenant_isolation.py`）`OUT_OF_SCOPE` に `PATCH api/members/<pk>/role/` を足し、`test_route_table_matches_urlconf` を流す | 通る（足さないと「表に無い経路」で落ちる）。`backend/core/tests/test_I493_openapi_contract.py` も通る（`openapi.yaml` を作り直したもの） |

## 画面（`frontend/src/pages/__tests__/MemberManagement.test.tsx` に足す）
差し替え: `memberService` の差し替えに `changeRole: vi.fn()` を足す。一覧は今の `[SELF, HANAKO（管理者）, TARO（一般のメンバー）]`。
| TC | 内容 | 期待値 |
|---|---|---|
| TC-12 | 一覧を描く（2026-12-13 計画変更で書き直し） | `taro`・`hanako` の行に名前「taro さんのその他の操作」「hanako さんのその他の操作」のボタンが 1 つずつあり、行に「管理者にする」「メンバーに戻す」「外す」のボタンが無い。`taro` のメニューを開くと項目「管理者にする」と「組織から外す」があり「メンバーに戻す」が無い。`hanako` のメニューは「メンバーに戻す」と「組織から外す」。「組織から外す」はメニューの最後。自分の行（`admin_self`）には［その他の操作］が無く、「（自分は操作できません）」が出る |
| TC-13 | `taro` の行の［その他の操作］→［管理者にする］→ ダイアログ →［管理者にする］→ 本人確認（パスワード）。`changeRole` は `{ ...TARO, role: 'admin' }` を返す | ダイアログの名前（見出し）が `taro さんを管理者にしますか？`・本文に `管理者は、問題・科目・メンバーを管理できます。ほかの人を組織から外すこともできます。`・ボタン「やめる」「管理者にする」がある。確定の後に `memberService.changeRole` が `('reauth-1', 'm-1', 'admin')` で 1 回呼ばれ、`toast.success` が `taro さんを管理者にしました` で呼ばれ、一覧（`memberService.list`）がもう一度呼ばれる |
| TC-13b | `hanako` の行の［その他の操作］→［メンバーに戻す］→ ダイアログ →［メンバーに戻す］→ 本人確認 | 見出しが `hanako さんをメンバーに戻しますか？`・本文に `問題・科目・メンバーの管理ができなくなります。アカウントと学習の記録はそのまま残ります。`。`memberService.changeRole` が `('reauth-1', 'm-2', 'user')` で呼ばれ、`toast.success` が `hanako さんをメンバーに戻しました` で呼ばれる |
| TC-14 | `taro` の行の［その他の操作］→［管理者にする］→ ダイアログの［やめる］ | ダイアログが閉じ、`memberService.changeRole` も本人確認のダイアログも呼ばれない。ダイアログが閉じた後、フォーカスが `taro さんのその他の操作` のボタンにある |
| TC-15 | `memberService.changeRole` が 400（`{"error": {"sub_message": "自分あてには操作できません。ほかの管理者か運営に依頼してください"}}`）で失敗する／本人確認を取り消す | 400 では `toast.error` がサーバーの文で呼ばれ、`toast.success` は呼ばれない。本人確認を取り消すと `memberService.changeRole` も `toast.error` も呼ばれない |
| TC-16 | 知らせを応答の役割で決める（レビュー F3・2026-12-13）: `taro`（一覧では `user`）の［管理者にする］を確定し、`changeRole` が `{ ...TARO, role: 'user' }`（手元の一覧と違う役割）を返す | `toast.success` が `taro さんをメンバーに戻しました`（応答の役割の文）で呼ばれ、`taro さんを管理者にしました` では呼ばれない。FG: 知らせを手元の一覧の役割で決める形に戻すと落ちる |
| TC-17 | 処理の間の押せる状態とフォーカス（2026-12-13）: `changeRole` を終わらない Promise にして、`taro` の［管理者にする］を確定する | 呼び出しが 1 回あった後、フォーカスが `taro さんのその他の操作` のボタンにあり、ボタンは押せる。メニューを開くと項目「管理者にする」が `aria-disabled="true"`。Promise を終えると `toast.success` が `taro さんを管理者にしました`。FG: 処理の間ボタンを `disabled` にすると落ちる |

## 決定論ゲート（自動実走）
<!-- この計画の確かめは pytest・Vitest（CI が PR ごとに流す）だけで、1 回流すゲートは置かない -->

## 実行記録（test-gate）
- 2026-12-13 03:50（計画変更の後）`bash scripts/claude/gate-check.sh I758` → exit 0（コードレビュー 0340・反証のレビュー 0348 がどちらも VERDICT OK）。pytest・Vitest は CI（CI_WAIT: OK）が正
- 2026-12-13 02:48 `bash scripts/claude/gate-check.sh I758` → exit 0（GATE_CHECK: OK・コードレビューと反証のレビューの記録がどちらも VERDICT OK）
- pytest・Vitest は CI（review-gate の `code-review.sh` で CI_WAIT: OK）が正。手元では流し直さない。この計画には test-gate で流す決定論ゲートが無い
