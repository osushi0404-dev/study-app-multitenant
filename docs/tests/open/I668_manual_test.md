# I668 手動テスト: 今の /register と共通の招待リンク /register/<slug> の撤去・開発用のデータの作り直し

前提: app-1 で実装を取り込み、`docker compose up -d --build --renew-anon-volumes` で起動し直す（消したファイル・ルート・マイグレーション 0029 を読み直すため）。画面は Playwright MCP（`docs/runbooks/frontend-verify.md`）。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| M-01 | ログインしていない状態で `/register` と `/register/e2e-org-a` を開く。次に `e2e_user_a` でログインして同じ 2 つを開く | 未ログイン: どちらも URL が `/login` になり、ログイン画面（「パスキーでログイン」のボタン）が出る。ログイン中: どちらも URL が `/dashboard` になる。登録の画面（「パスワード確認」の欄）はどの場合も出ない。コンソールに新しいエラーが出ない | Claude |  | AC1 |
| M-02 | `docker compose exec -T backend python manage.py shell -c` で Django のテストのクライアントから、未ログインで `POST /api/auth/register/`・`POST /api/auth/register/e2e-org-a/`・`POST /api/auth/validate-field/`・`GET /api/organizations/validate-slug/e2e-org-a/`・`GET /api/subjects/public/?slug=e2e-org-a`・`GET /api/organizations/subjects/public/?slug=e2e-org-a` を送る | 6 つとも状態コード 404 | Claude |  | AC2 |
| M-03 | 控えを取る（`bash scripts/claude/db-backup.sh I668_before`）。片付けのコマンドを数えるだけで流す（`docker compose exec -T backend python manage.py cleanup_legacy_register_data`） | 控えのファイル `backup_I668_before_<日時>.sql` ができる。出力の件数: T1 が組織 1、T2 が組織 22 以下、T3 が利用者 5 以下（計画 9 の見込みを上限とする。超えたら流さずに対象を調べ直す）。`user_id` の一覧が、計画 9 の Danger Ops の見込みの一覧（T2 は `i539_` で始まる人・`i620_solo`・`e2e_solo`、T3 は `verify_i487`・`e2e_user_c`・`e2e_staff`・`trial_org_1116`・`i539_mt_school`）の中だけで、公式の組織の管理者・`tg_i665_` で始まる人・ふつうの組織の管理者が無い。この一覧をユーザーに示す | Claude |  | ここでユーザーの承認を受けて止まる（Danger Ops）。承認の言葉と日付を review に残す |
| M-04 | 承認の後に `DANGER_OK=1 docker compose exec -T backend python manage.py cleanup_legacy_register_data --execute` を流し、種を作り直す（`docker compose --profile e2e run --rm --no-deps e2e-init`〔compose に書いた migrate・`seed_e2e` の 2 つの scenario を、パスワードをコマンドに書かずに流す〕と `docker compose up -d dashboard-verify-seed`）。もう一度数えるだけで流す | 2 回目の数えるだけの件数がすべて 0。読むだけの問い合わせ `docker compose exec -T backend python manage.py shell -c "from accounts.models import User, Organization; from problems.models import Subject; print(Organization.objects.filter(slug='personal', is_individual=False).count(), User.objects.filter(organization__is_individual=True, role='admin').count(), User.objects.filter(organization__is_individual=False, organization__is_official=False, role='user', is_superuser=False).exclude(email__isnull=True).exclude(email='').count(), Organization.objects.filter(is_official=True).count(), Subject.objects.filter(organization__is_official=True, name='E2E ひとり用の科目').count(), User.objects.filter(user_id__startswith='tg_i665_').count())"` の出力が `0 0 0 1 1 2` | Claude |  | AC3・AC4 |
| M-05 | `e2e_user_c`（ユーザー ID）と `E2E_TEST_PASSWORD` でログインする。次に `e2e_solo` でログインする | `e2e_user_c`: `/dashboard` に移り、メニューに「問題管理」「科目管理」「メンバー管理」が無い。`e2e_solo`: `/dashboard` に移り、メニューに「問題管理」「科目管理」「メンバー管理」が無い | Claude |  | AC3 |
| M-06 | `verify_i487`（ユーザー ID）でログインし、ダッシュボードを開く。`docker compose logs dashboard-verify-seed` の期待値と比べる | ログインできる。ダッシュボードの数字が期待値と同じ | Claude |  | AC3 |

## 画面確認
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  | M-01・M-05・M-06 |  |  |  |  |

結論: 未実施
