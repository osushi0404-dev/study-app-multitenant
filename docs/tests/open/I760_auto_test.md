# I760 自動テスト: 組織の管理者が組織を解約する（根幹）

実行コマンド（例）: `docker compose exec -T backend python -m pytest accounts/tests/test_I760_delete_organization.py accounts/tests/test_I759_withdraw.py accounts/tests/test_I757_remove_member.py accounts/tests/test_I758_change_member_role.py accounts/tests/test_I678_organization_settings.py core/tests/test_I446_cross_api_tenant_isolation.py core/tests/test_I493_openapi_contract.py` / `docker compose exec -T frontend npx vitest run src/components/settings src/pages/__tests__/Settings.test.tsx src/contexts src/hooks`

結果（implement・2026-12-15）:
- backend: Red の時点で `test_I760_delete_organization.py` の 15 件のうち 11 件が落ちた（TC-02・TC-04 は今の権限・今の振る舞いを確かめる TC なので通る）。Green の後、`test_I760_delete_organization.py`・`test_I759_withdraw.py`・`test_I757_remove_member.py`・`test_I758_change_member_role.py`・`test_I678_organization_settings.py`・`test_I620_registration_links.py`・`test_I446_cross_api_tenant_isolation.py` で 286 passed、`test_I493_openapi_contract.py` で 11 passed（失敗 0）。`spectacular --fail-on-warn` は警告 0
- frontend: Red の時点で新しい・直した TC が落ちた（前の理由の文・部品が無い）。Green の後、`src/components/settings`・`src/contexts`・`src/hooks`・`src/services`・`src/components/__tests__`・`Settings.test.tsx`・`MemberManagement.test.tsx` で 29 files・186 passed（失敗 0）。`npm run build`（tsc＋vite build）成功

下準備（`backend/accounts/tests/test_I760_delete_organization.py`・新しい）: `test_I759_withdraw.py` と同じ形で、組織 A（種類 school）・組織 B・公式の組織・共有の personal 組織（slug `personal`）を作り、`admin_a`・`admin_a2`（組織 A の管理者）・`alice`（組織 A の一般のメンバー・パスワードあり）・`admin_b`・`bob`（組織 B）・`solo`・`op_admin`（公式の組織のメンバーと管理者）・`shared_admin`（共有の personal 組織の管理者）を作る。組織 A と組織 B のそれぞれに、科目 1・問題 1（選択肢 2）・画像 1（中身つき）と問題への紐づけ 1・メンバーのクイズの回 1（回答 1）・間隔反復のカード 1・学ぶ科目の割り当て 1・パスキー 1・登録用リンク 1 を作る。本人確認の印は `passkeys.issue_reauth_token(user=…)` をヘッダー `HTTP_X_REAUTH_TOKEN` で渡す。呼び出しは `client.delete("/api/organization/", **reauth)`。応答の文は `response.json()["error"]["sub_message"]`。有無の確かめは毎回 DB から読み直す。`FORBIDDEN = "この操作を実行する権限がありません"`。

## 解約する（`test_I760_delete_organization.py`）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | `alice` と `admin_a2` の refresh（`RefreshToken.for_user`）と access を先に取っておく。解約の前に組織 B・公式の組織の物の数を表ごとに数えておく。`admin_a` が本人確認つきで `DELETE /api/organization/` | 204・本文なし。組織 A の Organization・User（3 人）・Passkey・RegistrationLink・Subject・Problem・Choice・MediaAsset・MediaAssetContent・ProblemMediaAsset・QuizSession・QuizAnswer・SpacedRepetitionCard・UserSubjectAccess がどれも 0 件（組織 A の id・3 人の id で絞って数える）。組織 B・公式の組織の同じ表の数は解約の前と同じ。取っておいた refresh で `POST /api/auth/refresh/` は 401、access（`HTTP_AUTHORIZATION="Bearer …"`）で `GET /api/auth/me/` は 401。`alice` の ID とパスワードで `POST /api/auth/login/` は 400 で、応答の本文（JSON の文字列）に `ユーザーIDまたはパスワードが正しくありません。` が入る（解約の前に同じ呼び出しが 200 であることを先に確かめておく。正しい ID とパスワードだったことの裏付け・計画レビュー W2） |
| TC-02 | 権限の足りない人: (a) `alice`（一般のメンバー）(b) `op_admin`（公式の組織の管理者）(c) `shared_admin`（共有の personal 組織の管理者）が、それぞれ本人確認つきで解約 | どれも 403・`sub_message` が `FORBIDDEN`。3 つの組織と全員が DB に残る |
| TC-03 | 断られる呼び出し: (a) 未ログイン (b) `admin_a` が本人確認なし (c) `admin_a` が古い印（`issue_reauth_token` の後に時刻を 6 分進める）(d) `admin_a` が `admin_a2` の印 | (a) 401 (b)(c)(d) 403・`FORBIDDEN`。どれも組織 A と全員が残る |
| TC-04 | GET・PUT が今のまま: `admin_a` が `GET /api/organization/`・`PUT /api/organization/`（組織名を変える）を本人確認なしで呼ぶ | GET 200（本文の `name` が組織 A の名前）・PUT 200（DB の組織名が変わる）。本人確認を求めない |
| TC-05 | 運営のいる組織: 組織 A に `staff`（`is_staff=True`・`role="user"`）を足してから、`admin_a` が本人確認つきで解約 | 400・`sub_message` が `運営のアカウントが所属しているため、この組織は解約できません`。組織 A・全員（`staff` を含む）・科目・問題が残る |
| TC-06 | 同時の解約の確かめ直し: (1) `admin_a2` が API で解約した後に、前に取っておいた `admin_a` の物で `account_deletion.delete_organization(actor=admin_a)` を呼ぶ (2) 組織 B で、`admin_b` を DB で `role="user"` にした後に、古い `admin_b` の物（`role="admin"`）で呼ぶ (3) 組織 B で、`admin_b` を DB で `is_active=False` にした後に、古い物で呼ぶ | (1) `Http404`（組織 A はもう無い・エラーで壊れたデータは無い）(2)(3) `Http404`・組織 B と全員が残る。(2) は、確かめ直しがロックの後に読み直した行でなく呼ぶ前の物（`role="admin"`）を見ると組織 B が消えて落ちる（失敗の注入を別に置かなくても、この TC が読み直しを守る・V3） |
| TC-07 | 失効と削除の atomic: `alice` の refresh を 1 つ作り、`mock.patch.object(Organization, "delete", side_effect=RuntimeError)` を当てて、atomic を張らずに `account_deletion.delete_organization(actor=admin_a)` を呼ぶ | `RuntimeError`。`BlacklistedToken` の数が呼ぶ前と同じ（失効だけが残らない）。組織 A と全員が残る |
| TC-08 | ログに個人の情報が出ない: `caplog` で TC-01 の解約を流す | `organization deleted organization_id=<組織 A の pk> deleted_by=<admin_a.pk> members=3` の行が 1 つ。ログの文に組織名・ユーザー ID（`admin_a`・`alice`）・メールアドレスが入らない |

## 退会の理由の文とロック（`test_I759_withdraw.py` の直し・`test_I760_delete_organization.py`）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-09 | （`test_I759_withdraw.py` の TC-04・TC-04c の期待を直す）最後の管理者の退会: (a) `admin_b`（組織 B）(b) `op_admin`（公式の組織）(c) TC-04c の `admin_a`（組織 A） | (a)(c) 400・`ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください` (b) 400・`ほかに管理者がいないため退会できません`。3 人とも残る。直す前のコードでは (a)(b)(c) とも前の文なので落ちる |
| TC-10 | `test_I759_withdraw.py`・`test_I757_remove_member.py`・`test_I758_change_member_role.py` を（TC-09 の文の直しのほかは）変えずに流す。TC-08 (4)（受け付けの後に管理者になった人）は 2 回目のロック無しで同じ期待になる | 全部通る |

## 変わる表・スキーマ
| TC | 内容 | 期待値 |
|---|---|---|
| TC-11 | （`backend/core/tests/test_I446_cross_api_tenant_isolation.py`）`OUT_OF_SCOPE` に `DELETE api/organization/` を足し、`test_route_table_matches_urlconf` を流す | 通る（足さないと「表に無い経路」で落ちる） |
| TC-12 | `backend/core/tests/test_I493_openapi_contract.py`（手順どおり `openapi.yaml`・`schema.d.ts` を作り直したもの） | 通る。`backend/openapi.yaml` の `/api/organization/` に `delete`（応答 `204`）がある |

## 画面（`frontend/src/components/settings/__tests__/OrganizationDeletionCard.test.tsx`・新しい）
差し替え: `WithdrawalCard.test.tsx` と同じ（`useAuth` を `{ user, deleteOrganization }` を返す差し替えに・`passkeyService.reauthWithPassword` は `{ reauth_token: 'reauth-1', expires_in: 300 }`・`toast` の差し替え・`MemoryRouter` に `/login` の「ログインの画面」・`queryClient.clear` の見張り）。
| TC | 内容 | 期待値 |
|---|---|---|
| TC-13 | `can_manage_members: true` の利用者で描く / `false` で描く / `user: null` で描く | true: 見出し（h2）「組織の解約」・説明「解約すると、組織と、メンバー全員のアカウント・科目・問題・画像・学習の記録が消え、元に戻せません。」・押せるボタン「組織を解約する」。false・null: 見出しもボタンも無い |
| TC-14 | ［組織を解約する］→ ダイアログの［解約する］→ 本人確認でパスワード → 確かめる。`deleteOrganization` は成功する | ダイアログの名前が `本当に組織を解約しますか？`・本文 `組織と、メンバー全員のアカウント・パスキー・科目・問題・画像・学習の記録が消え、元に戻せません。`・ボタン「やめる」「解約する」。確定の後に `deleteOrganization` が `'reauth-1'` で 1 回呼ばれ、`queryClient.clear` が呼ばれ、「ログインの画面」が出て、`toast.success` が `組織を解約しました` で呼ばれる。履歴の一つ前に戻っても設定の画面でない（`replace`） |
| TC-15 | (a) ダイアログの［やめる］(b) 本人確認のダイアログを閉じる (c) `deleteOrganization` が 400（`{"error": {"sub_message": "運営のアカウントが所属しているため、この組織は解約できません"}}`）で失敗する | (a)(b) `deleteOrganization` も `toast.error` も呼ばれず、画面は設定のまま（(a) は本人確認のダイアログも出ない）(c) `toast.error` がサーバーの文で呼ばれ、`toast.success` は呼ばれず、「ログインの画面」に移らず、ボタンがまた押せる |

## 画面（そのほか）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-16 | （`frontend/src/contexts/__tests__/AuthContext.withdraw.test.tsx` に足す）ログイン済みの状態で `deleteOrganization('reauth-1')` を呼ぶ。`organizationService.delete` は成功する / 失敗する | 成功: `organizationService.delete` が `'reauth-1'` で 1 回呼ばれ、`authService.logout` は呼ばれない。localStorage の `accessToken`・`refreshToken`・`user` が消え、`user` が `null`。失敗: localStorage も `user` もそのまま。今の `withdraw` の TC はそのまま通る |
| TC-17 | （`WithdrawalCard.test.tsx` を直す）`withdrawal_block: 'last_admin'` で (a) `can_manage_members: true` (b) `can_manage_members: false` で描く | (a) 文「ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください。」(b) 文「ほかに管理者がいないため退会できません。」。どちらもボタンは `disabled` で `aria-describedby` がその文を指す。直す前のコードでは (a)(b) とも前の文なので落ちる。ほかの TC（TC-16〜TC-20 of I759）は、フックへの置き換えの後もそのまま通る |
| TC-18 | （`frontend/src/pages/__tests__/Settings.test.tsx` に足す。`OrganizationDeletionCard` は差し替えて「組織の解約の欄」の文字を出す）(a) `can_manage_members: true` (b) `false` で設定の画面を描く | (a) 「組織の解約の欄」が出て、見出し「通知設定」より後ろにあり、欄を包む行のすぐ次の行が「退会の欄」を包む行（いちばん下の退会のすぐ上・計画変更記録 2026-12-15 close の後）(b) 「組織の解約の欄」が無い |

## 決定論ゲート（自動実走）
<!-- この計画の確かめは pytest・Vitest（CI が PR ごとに流す）だけで、1 回流すゲートは置かない -->

## 実行記録（close の後の置き場所の変更・implement・2026-12-15）
- TC-18 を「いちばん下の退会のすぐ上」の期待に直し、元の置き場所のままで落ちる（Red）ことを確かめた。直した後 `Settings.test.tsx`・`src/components/settings` で 7 files・61 passed。Settings.tsx を元に戻す失敗の注入で TC-18 が落ちることを確かめた。ESLint 指摘なし・`npm run build` 成功

## 実行記録（close の後・2 回目・退会の欄の赤い枠・implement・2026-12-15）
- 枠の書き方を `components/settings/dangerCard.ts` の `dangerCardProps` にまとめ、解約の欄と退会の欄で使う。枠の色は単体テストで固定しない（MUI の見た目の値で、Testing Library の決まりでは直接のノードの操作になる。画面の確かめで見る）。`src/components/settings`・`Settings.test.tsx` で 61 passed・ESLint 指摘なし・`npm run build` 成功

## 実行記録（test-gate・退会の欄の赤い枠の後）
- 2026-12-15 14:58 `bash scripts/claude/gate-check.sh I760` exit 0。CI（f078f328）は全部成功（review-gate で確認）。重いテストなし

## 実行記録（test-gate・置き場所の変更の後）
- 2026-12-15 14:26 `bash scripts/claude/gate-check.sh I760` exit 0。CI（b6f45174）は全部成功（review-gate で確認）。test-gate に回された重いテストなし

## 実行記録（test-gate）
- 2026-12-15 13:21 `bash scripts/claude/gate-check.sh I760` exit 0（GATE_CHECK: OK）。決定論ゲートの宣言なし・test-gate に回された重いテストなし。pytest・Vitest・E2E は CI（590467e9）が全部成功（review-gate で確認）
-

## 再発防止記録（fix-loop・2026-12-15・コードレビュー F1）
- なぜ失敗したか: 登録用リンクでの登録の完了は「リンクの行 → 利用者の行」、組織の解約は「組織の行 → 利用者の行 → CASCADE でリンクの行」の順にロックしていた。順番が逆なので、同時に走ると行き詰まり、片方が 500 になりえた。計画のロックの順番の検討が、利用者の行どうしの順番しか見ていなかった
- 何を変えたか: `complete_link_registration` の atomic の最初で、リンクの行より先に利用者の行を `_lock_user_row` でロックする（消えていれば使えないリンクとして 400）。順番は全部「利用者の行 → リンクの行」にそろった（発行・退会・外す・解約と同じ）。`account_deletion.py` の docstring のロックの順番を直した
- セキュリティ上の考慮点: 認証・認可・テナントの境界は変わらない。リンクの確かめ直しはロックの中のまま
- 次回どう防ぐか: 新しくロックを取る処理を足すときは、利用者の行だけでなく、CASCADE で消える行（リンク・パスキー）をロックするほかの処理との順番も確かめる（診断メモ docs/reviews/I760_fix_diagnosis_20261215_1310.md）
- 確かめた結果: 新しい `test_i760_complete_locks_user_before_link`（complete の中で users の FOR UPDATE が registration_links の FOR UPDATE より先に出る）を足した。`_lock_user_row` の鍵を外す失敗の注入で落ちる（StopIteration）ことを確かめた。既存の `test_i636_concurrent_without_row_lock_both_succeed` の失敗の注入は、新しい利用者の行の鍵も一緒に外す形に直した。`test_I620_registration_links.py`・`test_I744_link_subjects.py`・`test_I760_delete_organization.py` で 101 passed。ruff・bandit は指摘なし

## 再発防止記録（fix-loop・2026-12-15・コードレビュー F2）
- なぜ失敗したか: TC-18 の「解約の欄は退会のすぐ上」を見出し（h2）の並びで代わりに確かめたため、見出しの無い差し替えの欄（パスキーの欄）が間に入っても通った
- 何を変えたか: 差し替えの欄の印（data-testid の末尾 -card）を文書の順に集め、最後の 2 つが解約の欄・退会の欄であることを確かめる形を足した（見出しの確かめも残す）
- セキュリティ上の考慮点: 該当なし
- 次回どう防ぐか: 「すぐ隣」を確かめるテストは、見出しの無い欄も含めた全部の欄の並びで見る（診断メモ docs/reviews/I760_fix_diagnosis_20261215_1417.md）
- 確かめた結果: `Settings.test.tsx` 10 passed・ESLint 指摘なし。パスキーの欄の行を解約の欄と退会の欄の間へ移す失敗の注入で、新しい確かめ（276 行）が落ちることを確かめた
