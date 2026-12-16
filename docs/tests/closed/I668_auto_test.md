# I668 自動テスト: 今の /register と共通の招待リンク /register/<slug> の撤去・開発用のデータの作り直し

実行コマンド（例）: `docker compose exec backend pytest accounts/tests/test_I668_legacy_cleanup.py` / `docker compose exec frontend npm run typecheck`（pytest・Vitest・E2E は CI が PR ごとに流す。手元では関係するファイルだけ）

結果:
- backend（2026-12-09・手元）: `accounts`・`core`・`problems`・`dashboard` の pytest 949 件が合格（/simplify の後に関係するファイルを流し直して 126 件合格）。ruff 合格。OpenAPI の作り直しで差分なし（撤去した API は契約の外）
- frontend（2026-12-09・手元）: `npm run typecheck`・`npm run build`・変えたファイルの ESLint・関係する Vitest 21 ファイル 156 件が合格
- 画面（Playwright MCP・2026-12-09）: 未ログインで `/register`・`/register/e2e-org-a` を開くと `/login` に移り、ログインの画面（「ユーザーIDまたはメールアドレス」の欄）が出る

## テストケース

新しいテストのファイル: `backend/accounts/tests/test_I668_legacy_cleanup.py`（TC-01〜TC-08）。共通の準備（fixture）で、同じ DB に次を並べる:
- 公式の組織（`is_official=True`）と、その管理者（メールあり）・科目・問題
- ふつうの組織 A（`is_individual=False`）: 管理者（メールあり）・メールの無いメンバー・メールのあるメンバー（`legacy_member`）・`is_superuser` のメンバー（メールあり）・科目・問題・メンバーの学習の記録（`QuizSession`）
- 共有の「個人用」組織（`slug='personal'`・`type='personal'`・`is_individual=False`）: 利用者 1 人・科目 1 つ
- 以前の `/register` のひとりの利用者の組織（`is_individual=True`）: `role='admin'` の利用者（`legacy_solo`）・科目 1 つ・問題 1 つ
- `role='user'` で科目の無いひとりの利用者の組織（`/signup` の形・`new_solo`）

| TC | 何を確かめるか | 手順 | 期待値 |
|---|---|---|---|
| TC-01 | 古い形のデータが消える（AC4） | `call_command('cleanup_legacy_register_data', '--execute')` | 共有の組織・`legacy_solo` の組織とその利用者・科目・問題・`legacy_member` が DB に無い（`Organization.objects.filter(pk=...).exists()` が False など、対象ごとに 1 つずつ） |
| TC-02 | 既定は数えるだけで消さない | `--execute` を付けずに流す | 消す前と全テーブルの件数が同じ。標準出力に「T1: 組織 1」「T2: 組織 1」「T3: 利用者 1」（件数）と `legacy_solo`・`legacy_member` の `user_id` が出て、どのメールアドレスも出ない |
| TC-03 | 残すべきものが残る（AC4・V1） | TC-01 と同じ | 公式の組織・その管理者・科目・問題、組織 A・その管理者・メールの無いメンバー・科目・問題・メールの無いメンバーの学習の記録、`new_solo` とその組織が残る（それぞれ `exists()` が True） |
| TC-04 | T3 の外し方（V1） | 公式の組織に `role='user'` でメールのある利用者を足してから TC-01 と同じ | `is_superuser` のメンバーと公式の組織の利用者が残る |
| TC-05 | `DEBUG` が偽なら止まる（V2） | `override_settings(DEBUG=False)` で `--execute` を付けて流す | `CommandError` が出て、全テーブルの件数が変わらない |
| TC-06 | 2 回目は何もしない（冪等） | `--execute` を 2 回流す | 2 回目の出力の件数がすべて 0 で、例外が出ない |
| TC-07 | 0029 が中身の無い共有の組織を消す（AC5） | 利用者・科目・問題・画像の無い共有の組織を作り、0029 の関数を `django.apps.apps` で呼ぶ | その組織が無い |
| TC-08 | 0029 が中身のある共有の組織を残す（AC5・V3） | 共有の組織を 4 つ（利用者だけ・科目だけ・問題だけ・画像だけを持つ）作って 0029 の関数を呼ぶ | 4 つとも残る |
| TC-09 | 種のデータ（seed_e2e）が新しい決まりで作られる（AC3） | `backend/accounts/tests/test_I636_member_access.py` の seed_e2e のテストを直す: `seed_e2e --scenario tenant_isolation` を 2 回流す | `e2e_user_c`・`e2e_staff` の `email` が `None`、`e2e_user_a`・`e2e_user_b`・`e2e_solo` の `email` が `<user_id>@example.com`、`e2e_solo` の `role` が `'user'`、5 人とも 1 人ずつ（2 回流しても増えない） |
| TC-10 | 確かめ用のデータ（verify_i487）が新しい決まりで作られる（AC3） | `backend/dashboard/tests/test_I513_seed_dashboard_verify.py` を直す: (a) 利用者がいない DB で流す (b) `verify_i487` をメールあり・確かめ用の組織で先に作ってから流す (c) `verify_i487` をほかの組織で先に作ってから流す | (a)(b) とも `User.objects.get(user_id='verify_i487').email` が `None` (c) `VerifyDataError`（文に `verify_i487` を含む）で何も作らない |
| TC-11 | 撤去した経路が残らず、残った経路がすべて分類されている（AC2・V4） | `backend/core/tests/test_I446_cross_api_tenant_isolation.py` を直して流す | 合格（経路の一覧に、撤去した 6 経路〔登録 2・validate-field・validate-slug・公開の科目一覧 2〕が無く、分類漏れも無い） |
| TC-12 | 撤去に合わせて直したテストが通る | CI の backend（pytest 全体・`core/tests/test_I493_openapi_contract.py` を含む）。直すファイルは計画 4.6 | 全部合格。`test_I127_throttling.py` の未認証は、テスト専用の経路（既定のスロットルだけが効く）で 3 回が 200・4 回目が 429 と `Retry-After` |
| TC-13 | 画面の撤去で型・テストが壊れない（AC1） | CI の frontend（`npm run typecheck`・`npm run lint`・Vitest） | 全部合格（`Register`・`usePublicSubjects`・`validation`・`PasswordStrengthIndicator`・`getSubjects`・`register` を参照する箇所が残っていない） |
| TC-14 | メンバーがユーザー ID でログインして E2E が通る（AC3） | CI の E2E（`e2e/global-setup.ts` が `e2e_user_c` でログインして storageState を作る・`auth.spec.ts` の `loginAsUserC`） | 全部合格 |

FG（失敗の注入）の確かめ（実装のときに行い、結果をここに書く）:
- TC-03: 片付けの T3 の条件から `is_official=False` を外した写しで流すと、公式の組織の利用者が消えて TC-04 が落ちること・T2 の条件を `is_individual=True` だけにすると `new_solo` が消えて TC-03 が落ちること
- TC-05: `DEBUG` の確かめを外すと TC-05 が落ちること
- TC-08: 0029 の条件から利用者の確かめを外すと TC-08 が落ちること
（どれも一時的にコードを書き換えて流し、戻す）
結果（2026-12-09・手元で 1 つずつ流し、元のファイルに戻ったことを diff で確かめた）:
- T3 から `is_official=False` を外す → TC-04 が落ちた
- T2 の条件を `is_individual=True` だけにする → TC-03 が落ちた
- `DEBUG` の確かめを外す → TC-05 が落ちた
- 0029 の条件から利用者の確かめを外す → TC-08 が落ちた

## 実行記録
- 2026-12-09 test-gate: 決定論ゲートで test-gate に委譲されたものは無し（pytest・Vitest・E2E は CI が PR #722 で流して成功・review-gate が確かめた）。`bash scripts/claude/gate-check.sh I668` exit 0
