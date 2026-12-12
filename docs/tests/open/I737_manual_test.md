# I737 手動テスト: 公式の組織を止められないようにする・I734 のレビューの残り

前提: マイグレーション 0032 を開発の DB に流し、`seed_e2e --scenario tenant_isolation` を流した開発の環境で確かめる（画面は Playwright MCP・`docs/runbooks/frontend-verify.md`）。公式の組織の管理者は `e2e_official_admin`（`seed_e2e` の `_official_org_and_admin` が、公式の組織の最初の管理者として使う・作る。この DB では 2026-12-12 に公式の組織のただ 1 人の管理者だと確かめた）。パスワードが無いので、I734 と同じく `e2e_staff` でログインし、`/admin/users` の `e2e_official_admin` の編集画面の「パスキーと登録用リンク」から登録用リンクを出し、そのリンクを開いて仮想の認証器でパスキーを登録して入る（確かめの後、そのパスキーを `/settings` から消す）。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `docker compose exec -T backend python manage.py showmigrations accounts` を流し、`manage.py shell` で公式の組織を `is_active=False` にして `save()` してみる（`transaction.atomic()` の中・失敗を受けて戻す） | `0032_official_organization_always_active` に `[X]`。`save()` は `IntegrityError`（制約の名前 `official_organization_always_active`）で断られ、公式の組織は `is_active=True` のまま・メンバーのパスキーの数は変わらない | Claude | OK: `0032_official_organization_always_active` は `[X]`。`save()` は `IntegrityError`（文に `official_organization_always_active`）で断られ、公式の組織（id 48）は `is_active=True` のまま・メンバーのパスキーは 6 → 6 | 2026-12-12・`manage.py shell`（`transaction.atomic()` の中） |
| 2 | 公式の組織の管理者（`e2e_official_admin`・前提の手順で入る）でログインし、左のメニューを見て、「メンバー一覧」を押す | 左のメニューに「メンバー一覧」があり、「メンバー管理」は無い。`/members` が開き、見出し「メンバー一覧」、その下に「このページは見るだけです。メンバーの学習の記録は表示されません。」。表の列は「ユーザーID」「メールアドレス」「役割」だけで、`e2e_solo` の行にメールアドレス。「メンバーを追加」のボタン・登録用リンク・パスキーの操作は無い | Claude | OK: メニューは ダッシュボード・問題管理・科目管理・メンバー一覧・学習統計・設定（「メンバー管理」は無い）。上の帯の題も「メンバー一覧」。見出し「メンバー一覧」・その下に説明の文。列は「ユーザーID」「メールアドレス」「役割」だけで、`e2e_solo` の行に `e2e_solo@example.com`（8 行）。追加・登録用リンク・パスキーの操作は無い | 画面確認 1 行目。登録用リンクは `issue_registration_link e2e_official_admin` で出した（計画変更記録）。確かめの後、作ったパスキー（Linux の Chrome）を `/settings` からパスキーの本人確認で消した（画面確認 2 行目） |
| 3 | 組織 B の管理者（`e2e_user_b@example.com`）でログインし、左のメニューの「メンバー管理」を押す | 左のメニューは「メンバー管理」（「メンバー一覧」は無い）。見出し「メンバー管理」・「メンバーを追加」のボタンと各行の操作が今までどおり出る。「このページは見るだけです。」の文は無い | Claude | OK: メニューは「メンバー管理」（「メンバー一覧」は 0）。見出し「メンバー管理」・「メンバーを追加」1 つ・各行の「登録用リンク」20 個。「このページは見るだけです。」の文は 0 | 画面確認 3 行目 |
| 4 | 2・3 の画面でブラウザのコンソールを見る | 新しいエラーが無い（ログイン前の `/api/settings/` の 401 は既知） | Claude | OK: error はログイン前の `/api/settings/` の 401（既知）だけ。warning は 0 | `browser_console_messages`（level=error・all） |

## 画面確認
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| 2026-12-12 15:07 | 891d4cd4（画面は確かめた後に変えていない） | 登録用リンクでパスキーを登録して入り、`/members` を開く | e2e_official_admin | メニューと見出しが「メンバー一覧」・説明の文・見るだけの表 | メニュー・帯・見出しとも「メンバー一覧」・説明の文あり・8 行・操作なし | members-official-admin-1.png |
| 2026-12-12 15:07 | 891d4cd4 | `/settings` で確かめに作ったパスキーを消す | e2e_official_admin | パスキーを消せる | パスキーの本人確認の後に「パスキーを削除しました」・残り 0 | （画像なし・`browser_run_code_unsafe` で文と件数を確かめた） |
| 2026-12-12 15:08 | 891d4cd4 | ログインして左のメニューの「メンバー管理」を押す | e2e_user_b@example.com | 今までどおりの管理の画面・説明の文なし | 「メンバー管理」・「メンバーを追加」・各行の操作あり・説明の文なし | members-org-b-admin-1.png |

結論: Claude 実施の 4 項目すべて OK（2026-12-12・implement の中で Playwright MCP と `manage.py` で確かめた）。Human の項目は無い
