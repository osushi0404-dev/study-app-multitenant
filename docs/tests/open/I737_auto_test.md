# I737 自動テスト: 公式の組織を止められないようにする・I734 のレビューの残り

実行コマンド（例）: `docker compose exec -T backend python -m pytest accounts/tests/test_I737_official_org_followups.py accounts/tests/test_I668_legacy_cleanup.py accounts/tests/test_I734_official_members.py accounts/tests/test_I619_passkeys.py core/tests/test_I446_cross_api_tenant_isolation.py` / `docker compose exec -T frontend npx vitest run src/components/__tests__/Layout.members.test.tsx src/pages/__tests__/MemberManagement.test.tsx`

結果:
- backend（2026-12-12 implement・手元・コミット 891d4cd4）: `test_I737_official_org_followups.py` 5 件（TC-01・TC-01c・TC-04a・TC-04b）・`test_I668_legacy_cleanup.py` 8 件（TC-05・TC-06）・`test_I734_official_members.py`（TC-03）・`test_I446_cross_api_tenant_isolation.py` 132 件（TC-07〜TC-09）が通過。関係する既存のテスト（`test_I619_passkeys.py`〔TC-02〕・`test_I636_member_access.py`・`test_I665_official_org.py`・`test_I678_organization_settings.py`・`test_I620_registration_links.py`・`dashboard/tests/test_I678_getting_started.py`）を合わせて 194 件が通過
  - 直す前に落ちることを確かめた: TC-01・TC-01c（`DID NOT RAISE IntegrityError`。ログに「passkeys deleted on deactivation … count=1」＝F2 の再現）・TC-04a（`e2e-org-solo` が残る）・TC-05（出力に `i668_staff_member` が出る）
  - TC-09 の失敗の注入: (i) ダッシュボードは「消す前と後の応答が違う」で落ちる (ii) クイズの回は「同じ組織の別の利用者: 200」で落ちる（一時のテストで落ちる理由を確かめ、消した）
- frontend（同）: `Layout.members.test.tsx` 4 件・`MemberManagement.test.tsx` 21 件が通過。直す前に落ちることを確かめた: TC-10（見出しが「メンバー管理」→ 見出しだけ直した後も「—」が 1 つで落ちる）・TC-11 (a)（「メンバー一覧」が無い）。`npm run build`（`tsc --noEmit`＋`vite build`）が通過

## 公式の組織は常に有効（F2・F3）（`backend/accounts/tests/test_I737_official_org_followups.py`・新しい）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | 公式の組織（`is_official=True`）とメンバー（`role='user'`）を作り、メンバーにパスキーを 1 つ付ける。(a) `org.is_active = False; org.save()`（`transaction.atomic()` の中）(b) `Organization.objects.filter(pk=org.pk).update(is_active=False)`（同）(d) `org.refresh_from_db(); org.is_active = False; org.full_clean()` | (a)・(b) はどれも `IntegrityError` で、例外の文に制約の名前 `official_organization_always_active` を含む（ほかの制約で断られたのと見分ける）。(d) は `ValidationError` で、メッセージに「公式の組織は無効にできません」を含む。終わった後、DB の公式の組織は `is_active=True`、メンバーのパスキーは 1 つのまま（`Passkey.objects.filter(user=member).count() == 1`）。失敗の注入: 制約が無い今のコードでは (a)・(b) が通って落ちる（実装前に落ちることを確かめる） |
| TC-01c | 公式の組織が 1 つも無い状態（別のテスト・メンバーもパスキーも作らない。先頭で `Organization.objects.filter(is_official=True).count() == 0` を確かめる）で、(c1) `Organization.objects.create(is_official=True, is_active=False, ...)`（`transaction.atomic()` の中）(c2) 無効のふつうの組織（`is_official=False`・`is_active=False`）を作り、`Organization.objects.filter(pk=それ).update(is_official=True)`（同） | (c1)・(c2) とも `IntegrityError` で、例外の文に `official_organization_always_active` を含む。終わった後、`Organization.objects.filter(is_official=True).count() == 0`。公式の組織が無いので一意の制約（`unique_official_organization`）には当たらない（false-green にならない）。失敗の注入: 制約が無い今のコードでは (c1)・(c2) が通って落ちる |
| TC-02 | ふつうの組織を無効にしたときのパスキーの削除（今の `backend/accounts/tests/test_I619_passkeys.py` の `test_tc09_deactivation_deletes_passkeys` を変えずに流す） | 今までどおり通る（組織 A を `save()` で無効にすると、組織 A の人のパスキーが 0・組織 B の人は 1） |
| TC-03 | `backend/accounts/tests/test_I734_official_members.py` の `test_tc06_individual_signup_without_official` から `{"is_active": False}` の引数を消す（`{"is_official": False}` は残す） | 残した引数で今までどおり通る（options・complete とも 400・`kind` が `SIGNUP_UNAVAILABLE`・組織と利用者の数が変わらない） |

## seed・片付け・テストの名前（F5〜F7）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-04 | （`test_I737_official_org_followups.py`）`settings.DEBUG = True` で、(a) 利用者も科目も無い `slug='e2e-org-solo'` の組織を作ってから `seed_e2e --scenario tenant_isolation` を流す (b) `e2e-org-solo` の組織に利用者 `i737_keep`（`role='user'`）を入れてから流す | (a) `Organization.objects.filter(slug='e2e-org-solo').exists()` が偽 (b) その組織と `i737_keep` が残る（`exists()` が真）。どちらも `e2e_solo` は公式の組織の `role='user'`。失敗の注入: 片付けの無い今のコードでは (a) が落ちる（実装前に落ちることを確かめる） |
| TC-05 | （`test_I668_legacy_cleanup.py` に足す `test_tc07_member_target_excludes_staff`）組織 A に運営 `i668_staff_member`（`is_staff=True`・`is_superuser=False`・`role='user'`・メールあり）を作り、`cleanup_legacy_register_data` を数えるだけで流す → `--execute` で流す | 数えたときの出力に `i668_staff_member` が出ず、T3 の人数は今の `world` と同じ（`利用者 1`・`i668_legacy_member` だけ）。`--execute` の後も `i668_staff_member` が残る。失敗の注入: `is_staff=False` の無い今のコードでは落ちる（実装前に落ちることを確かめる） |
| TC-06 | `test_I668_legacy_cleanup.py` の `test_tc20_solo_org_exclusion_needs_personal_type_and_prefix` を `test_tc20b_solo_org_exclusion_needs_personal_type_and_prefix` に変える（中身は変えない） | 今までどおり通る（名前だけの変更。番号のそろいはレビューで見る） |

## 同じ組織のほかの人の記録（F8）（`backend/core/tests/test_I446_cross_api_tenant_isolation.py` を広げる）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-07 | `world` の同じ組織の別の利用者（`a2_i446`）の回に回答（`QuizAnswer`・`problem_a`・`is_correct=True`）を 1 つ足し、今のテスト（`test_id_check`・`test_list_check`・`test_own_check`・`test_staff_only_check`・`test_route_table_matches_urlconf`・`test_checks_fail_when_scope_removed`）を流す | 今のテストが全部そのまま通る |
| TC-08 | 新しい `test_list_unchanged_without_other_users_records`: `ListCheck` の経路のうち GET のもの全部（呼ぶ人は各 `ListCheck` の `actor`）で、`django.utils.timezone.now` を同じ時刻に差し替えて 1 回呼ぶ → キャッシュを空にする → `a2_i446`・`b_i446` の `QuizAnswer`・`QuizSession`・`SpacedRepetitionReview`・`SpacedRepetitionCard` を消す → キャッシュを空にする → もう一度呼ぶ | 2 回とも 200 で、`_masked` した本文が同じ（`assert first == second`）。消す前に、ほかの人の記録が 1 件以上あったことも確かめる（消す件数が 0 で見かけだけ通らないように） |
| TC-09 | 新しい `test_checks_fail_when_scope_is_org_only`（2 つの場合）: (i) `dashboard.selectors.user_answers` を `lambda user: QuizAnswer.objects.filter(problem__subject__organization_id=user.organization_id)` に差し替えて、`GET api/dashboard/overview/` で TC-08 の判定（`_run_unchanged_check`）を流す (ii) `problems.views.QuizSessionViewSet.get_queryset` を `lambda self: QuizSession.objects.filter(subject__organization_id=self.request.user.organization_id)` に差し替えて、`GET api/quiz/<pk>/` の `IdCheck` で `_run_id_check` を流す | どちらも `AssertionError` が出る（`pytest.raises(AssertionError)`）。差し替えない形では同じ判定が通る（TC-07・TC-08） |

## 画面（F4・F9）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-10 | （`frontend/src/pages/__tests__/MemberManagement.test.tsx` の I734 TC-22 を直す）`can_view_members: true`・`can_manage_members: false` で描く。MSW の一覧を 3 件（メールアドレスが `solo1@example.com`・null・空文字 `''`）にする | 見出し（`getByRole('heading', { level: 1 })`）が「メンバー一覧」。見出しの下に「このページは見るだけです。メンバーの学習の記録は表示されません。」が出る。メールアドレスの列に `solo1@example.com` が 1 つ、「—」が 2 つ（null と空文字の行）。今の確かめ（「メンバーを追加」のボタン・「登録用リンク」「操作」の列が無い・読み込み中・失敗・0 件の出し分け）はそのまま。失敗の注入: 今のコードでは見出しと「—」の数で落ちる（実装前に落ちることを確かめる） |
| TC-11 | （`frontend/src/components/__tests__/Layout.members.test.tsx` を直す）(a) I734 TC-23: `can_view_members: true`・`can_manage_members: false` (b) TC-20: `can_manage_members: true`・`can_view_members: true` | (a) メニューに「メンバー一覧」が出て、「メンバー管理」は出ない (b) 「メンバー管理」が科目管理のすぐ後に出て、「メンバー一覧」は出ない。今の確かめ（使えない管理者・一般の利用者には出さない）はそのまま。失敗の注入: 今のコードでは (a) が落ちる |
| TC-12 | （`MemberManagement.test.tsx` の今の管理できる管理者のテスト）`can_manage_members: true` で描く | 見出しが「メンバー管理」のまま。「このページは見るだけです。」の文が出ない（`queryByText` が null） |

## 決定論ゲート（自動実走）
<!-- この計画の確かめは pytest・Vitest（CI が PR ごとに流す）だけで、1 回流すゲートは置かない -->

## 実行記録（test-gate）
- 2026-12-12 15:25 `bash scripts/claude/gate-check.sh I737` → exit 0（コードレビュー OK・敵対的レビュー OK）。1 回目は I737 と関係のない未コミットのメモで `REASON=dirty`（退避して確かめ直し、すぐ戻した）
- 決定論ゲート（重いもの）は無い。pytest・Vitest は CI（review-gate で成功を確かめた）
- `bash scripts/claude/check-frontend-evidence.sh I737` → exit 0・`bash scripts/claude/check-manual-test-executor.sh I737` → exit 0
