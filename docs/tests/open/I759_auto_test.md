# I759 自動テスト: 会員とひとりの利用者が自分で退会する（根幹）

実行コマンド（例）: `docker compose exec -T backend python -m pytest accounts/tests/test_I759_withdraw.py accounts/tests/test_I757_remove_member.py accounts/tests/test_I758_change_member_role.py core/tests/test_I446_cross_api_tenant_isolation.py core/tests/test_I493_openapi_contract.py` / `docker compose exec -T frontend npx vitest run src/components/settings src/pages/__tests__/Settings.test.tsx src/contexts`

結果（implement・2026-12-14・/simplify の後に流し直した値）:
- Backend: `test_I759_withdraw.py`・`test_I757_remove_member.py`・`test_I758_change_member_role.py`・`test_I620_registration_links.py`・`test_I446_cross_api_tenant_isolation.py`・`test_I493_openapi_contract.py` で 258 passed（失敗 0）。Red の時点では I759 の 19 件のうち 18 件が落ちた（TC-10 は前からの振る舞いを確かめる TC なので通る）。`spectacular --fail-on-warn` は警告 0
- Frontend: `src/components/settings`・`src/contexts`・`src/services`・`src/components/__tests__`・`Settings.test.tsx`・`MemberManagement.test.tsx` で 27 files・172 passed（失敗 0）。`npm run build`（tsc＋vite build）成功・変えたファイルの eslint はエラー 0
- 注入: TC-17 は `disabled` から最後の管理者の条件を外すと落ち、`aria-describedby` を外しても落ちる（どちらも戻して通ることを確かめた）

下準備（`backend/accounts/tests/test_I759_withdraw.py`・新しい）: `test_I757_remove_member.py` と同じ形で、組織 A・組織 B・公式の組織を作り、`admin_a`・`admin_a2`（組織 A の管理者）・`alice`（組織 A の一般のメンバー）・`ghost_admin`（組織 A の無効の管理者・`is_active=False`）・`admin_b`（組織 B のただ 1 人の管理者）・`bob`（組織 B）・`solo`（公式の組織のメンバー）・`op_admin`（公式の組織のただ 1 人の管理者）・`staff`（組織 A・`is_staff=True`・`role="admin"`）・`root`（組織 A・`is_superuser=True`・`role="user"`）を作る。本人確認の印は `passkeys.issue_reauth_token(user=…)` をヘッダー `HTTP_X_REAUTH_TOKEN` で渡す。呼び出しは `client.delete("/api/auth/me/", **reauth)`。応答の文は `response.json()["error"]["sub_message"]`。有無の確かめは毎回 DB から読み直す（`User.objects.filter(pk=…).exists()`）。

## 退会する（`test_I759_withdraw.py`）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | `alice` に、パスキー 1 つ・クイズの回 1 つ（回答 1 つ）・間隔反復のカード 1 つ・復習 1 つ・学ぶ科目の割り当て 1 つを作り、`bob` にも同じものを作る。`admin_a` が作った問題 1 つ。`alice` の refresh（`RefreshToken.for_user(alice)`）と access を先に取っておく。`alice` が本人確認つきで `DELETE /api/auth/me/` | 204・本文なし。`alice` の User・Passkey・QuizSession・QuizAnswer・SpacedRepetitionCard・SpacedRepetitionReview・UserSubjectAccess がどれも 0 件。`bob` の同じものはどれも 1 件のまま。`admin_a` の問題は残り、`created_by` は `admin_a` のまま。User の数は 10 → 9。取っておいた refresh で `POST /api/auth/refresh/` は 401、access（ヘッダー `HTTP_AUTHORIZATION="Bearer …"`）で `GET /api/auth/me/` は 401。`alice` の ID とパスワードで `POST /api/auth/login/` は 200 でない |
| TC-02 | `solo`（公式の組織のメンバー）が本人確認つきで退会 | 204。`solo` が DB に無い。`op_admin` は残る |
| TC-03 | `admin_a`（ほかに `admin_a2` がいる）が、自分の作った問題 1 つを持った状態で本人確認つきで退会 | 204。`admin_a` が DB に無い。問題は残り、`created_by` が `None`。`admin_a2` は管理者のまま |
| TC-04 | 最後の管理者: (a) `admin_b`（組織 B のただ 1 人の管理者）(b) `op_admin`（公式の組織のただ 1 人の管理者）(c) `admin_a2` を一般のメンバーにした後の `admin_a`（ほかに残るのは無効の `ghost_admin` と運営の `staff` だけ）が、それぞれ本人確認つきで退会 | どれも 400・`sub_message` が `ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください`。3 人とも DB に残り、役割は `admin` のまま |
| TC-05 | 運営: `staff`・`root` が本人確認つきで退会 | どちらも 403・`この操作を実行する権限がありません`。どちらも DB に残る |
| TC-06 | 断られる呼び出し: (a) 未ログイン (b) `alice` が本人確認なし (c) `alice` が古い印（`issue_reauth_token` の後に時刻を 6 分進める）(d) `alice` が `bob` の印（`issue_reauth_token(user=bob)`）| (a) 401 (b)(c)(d) 403・`この操作を実行する権限がありません`。どれも `alice` が DB に残る |
| TC-07 | 印: `GET /api/auth/me/` の `withdrawal_block` を、`alice`・`solo`・`admin_a`（`admin_a2` がいる）・`admin_b`・`op_admin`・`staff`・`root` で読む。続けて `admin_a2` を一般のメンバーにしてから `admin_a` でもう一度。パスキーのログインの応答の `user` にも欄があることを `LoginResponseSerializer(…).data` の鍵で見る | `null`・`null`・`null`・`"last_admin"`・`"last_admin"`・`"staff"`・`"staff"`。もう一度の `admin_a` は `"last_admin"`。応答の `user` に `withdrawal_block` の鍵がある |
| TC-08 | 同時の退会の確かめ直し: (1) `admin_a2` が API で退会した後に、前に取っておいた `admin_a` の物で `account_deletion.withdraw(user=admin_a)` を呼ぶ (2) `admin_a` を API の外で消した後に、古い `admin_a` の物で `withdraw` を呼ぶ (3) `alice` を `is_staff=True` にした後に、古い `alice` の物（`is_staff=False`）で `withdraw` を呼ぶ (4) 受け付けの後に管理者になった: `bob` を DB で `role="admin"` にした後に、古い `bob` の物（`role="user"`）で `withdraw` を呼ぶ。続けて組織 B に新しい一般のメンバー `carol` を作り、DB で `carol` を管理者に・`admin_b` と `bob` が消えた状態（`admin_b` を消す）で、古い `carol` の物（`role="user"`）で `withdraw` を呼ぶ | (1) `rest_framework.exceptions.ValidationError`（文が上の 400 と同じ）・`admin_a` が残る（組織 A の有効な管理者が 0 人にならない）(2) `Http404` (3) `rest_framework.exceptions.PermissionDenied`・`alice` が残る (4) `bob` はほかに `admin_b` がいるので消える。`carol` は組織 B のただ 1 人の管理者なので `ValidationError`・`carol` が残る（2 回目のロックで数え直す） |
| TC-08b | TC-08 (1) の失敗の注入を常設にする（計画レビュー W1）: 本物の `withdraw` を呼んだまま、`mock.patch.object(account_deletion, "_lock_withdrawal_rows", return_value=[<古い admin_a>, <古い admin_a2>])`（ロックせず、DB を読み直さず、呼ぶ前の物を返す）を当てて、TC-08 (1) と同じ呼び出しをする | 例外が出ず、`admin_a` が消えて組織 A の有効な管理者が 0 人になる（＝ロックの後に読み直す部分を外すと TC-08 (1) の期待が崩れる。本物の `withdraw` の数え直しが読み直した行に頼っていることを CI で守る・V1） |
| TC-09 | ログに個人の情報が出ない: `caplog` で TC-02 を流す | `account withdrawn user_id=<solo.pk>` の行が 1 つ。ログの文に `solo`（ユーザー ID）・メールアドレスが入らない |
| TC-10 | 経路のほかのメソッドが今のまま: `alice` が `GET`・`PATCH /api/auth/me/`（`{"email": "alice-i759@example.com"}`） | GET 200（本文に `user_id` が `"alice"`）・PATCH 200（DB の email が変わる）。本人確認を求めない |

## 消す処理と確かめ直し
| TC | 内容 | 期待値 |
|---|---|---|
| TC-11 | `delete_account` の atomic: `alice` の refresh を 1 つ作り、`mock.patch.object(User, "delete", side_effect=RuntimeError)` を当てて、atomic を張らずに `account_deletion.delete_account(user=alice)` を呼ぶ | `RuntimeError`。`BlacklistedToken` の数が呼ぶ前と同じ（refresh の失効だけが残らない）。今のコード（atomic なし）では 1 増えて落ちる（V4） |
| TC-12 | 確かめ直しの運営の条件: `alice` を DB で `is_staff=True` にした後に、古い `alice` の物（`is_staff=False`）で `account_deletion.remove_member(actor=admin_a, target=alice)` と `member_management.change_role(actor=admin_a, target=alice, role='admin')` を呼ぶ | どちらも `Http404`。`alice` が残り、役割は `user` のまま。今のコードでは消えて落ちる（V4） |
| TC-13 | 確かめ直しを足した後に、`test_I757_remove_member.py`・`test_I758_change_member_role.py` を変えずに流す | 全部通る |

## 変わる表・スキーマ
| TC | 内容 | 期待値 |
|---|---|---|
| TC-14 | （`backend/core/tests/test_I446_cross_api_tenant_isolation.py`）`OUT_OF_SCOPE` に `DELETE api/auth/me/` を足し、`test_route_table_matches_urlconf` を流す | 通る（足さないと「表に無い経路」で落ちる） |
| TC-15 | `backend/core/tests/test_I493_openapi_contract.py`（手順どおり `openapi.yaml`・`schema.d.ts` を作り直したもの） | 通る。`backend/openapi.yaml` の `User` に `withdrawal_block` がある |

## 画面（`frontend/src/components/settings/__tests__/WithdrawalCard.test.tsx`・新しい）
差し替え: `useAuth` を `{ user, withdraw }` を返す差し替えにする（`withdraw: vi.fn()`）。`passkeyService.reauthWithPassword` を `{ reauth_token: 'reauth-1', expires_in: 300 }` で返す。`react-hot-toast` の `toast.success`・`toast.error` を差し替える。`useNavigate` は `MemoryRouter` の中で描き、`/login` の道筋に「ログインの画面」の文字を置いて移ったことを見る。`QueryClient` は `clear` を見張る（`vi.spyOn`）。
| TC | 内容 | 期待値 |
|---|---|---|
| TC-16 | `withdrawal_block: null` の利用者で描く | 見出し（h2）「退会」・説明「退会すると、アカウントと学習の記録が消え、元に戻せません。」・押せるボタン「退会する」。理由の文は無い |
| TC-17 | `withdrawal_block: 'last_admin'` で描く | ボタン「退会する」が `disabled`。文「ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください。」が出て、ボタンの `aria-describedby` がその文の要素を指す。FG: 押せないボタンを押せる形に戻すと落ちる |
| TC-18 | `withdrawal_block: 'staff'` で描く | 見出し「退会」もボタンも無い（何も描かない） |
| TC-19 | ［退会する］→ ダイアログ → ダイアログの［退会する］→ 本人確認でパスワード → 確かめる。`withdraw` は成功する | ダイアログの名前（見出し）が `退会しますか？`・本文 `アカウントと学習の記録・パスキーが消え、元に戻せません。組織の科目と問題は残ります。`・ボタン「やめる」「退会する」がある。確定の後に `withdraw` が `'reauth-1'` で 1 回呼ばれ、`queryClient.clear` が呼ばれ、「ログインの画面」が出て、`toast.success` が `退会しました` で呼ばれる。道筋は `/login` で、`MemoryRouter` の履歴の一つ前に戻っても設定の画面でなく（`replace`）、`useAuth` の `user` を `null` にして描き直しても部品が何も描かない（計画レビュー W2） |
| TC-20 | (a) ダイアログの［やめる］(b) 確定の後の本人確認のダイアログを閉じる(c) `withdraw` が 400（`{"error": {"sub_message": "ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください"}}`）で失敗する | (a)(b) `withdraw` も `toast.error` も呼ばれず、画面は設定のまま（(a) は本人確認のダイアログも出ない）(c) `toast.error` がサーバーの文で呼ばれ、`toast.success` は呼ばれず、「ログインの画面」に移らない |

## 画面（そのほか）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-21 | （`frontend/src/contexts/__tests__/AuthContext.withdraw.test.tsx`・新しい）ログイン済みの状態（localStorage に `accessToken`・`refreshToken`・`user`）で `withdraw('reauth-1')` を呼ぶ。`authService.withdraw` は成功する | `authService.withdraw` が `'reauth-1'` で 1 回呼ばれ、ログアウトの API（`authService.logout`）は呼ばれない。localStorage の 3 つが消え、`user` が `null` になる。`authService.withdraw` が失敗したときは、localStorage も `user` もそのまま |
| TC-22 | （`frontend/src/pages/__tests__/Settings.test.tsx` に足す）設定の画面を描く（`WithdrawalCard` は差し替えて「退会の欄」の文字を出す） | 「退会の欄」が、画面の中のほかの欄（「学ぶ科目」の差し替えなど）より後ろにある（`compareDocumentPosition` で後ろ） |

## 決定論ゲート（自動実走）
<!-- この計画の確かめは pytest・Vitest（CI が PR ごとに流す）だけで、1 回流すゲートは置かない -->

## 実行記録（test-gate）
- 2026-12-14 23:58 `bash scripts/claude/gate-check.sh I759` → exit 0（GATE_CHECK: OK・コードレビュー 20261214_0043・敵対的レビュー 20261214_0049）。決定論ゲートは置いていない・pytest と Vitest は CI（review-gate の CI_WAIT: OK）が正なので手元で流し直していない
-
