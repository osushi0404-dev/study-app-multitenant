# I737 手動テスト: 公式の組織を止められないようにする・I734 のレビューの残り

前提: マイグレーション 0032 を開発の DB に流し、`seed_e2e --scenario tenant_isolation` を流した開発の環境で確かめる（画面は Playwright MCP・`docs/runbooks/frontend-verify.md`）。公式の組織の管理者は `e2e_official_admin`（`seed_e2e` の `_official_org_and_admin` が、公式の組織の最初の管理者として使う・作る。この DB では 2026-12-12 に公式の組織のただ 1 人の管理者だと確かめた）。パスワードが無いので、I734 と同じく `e2e_staff` でログインし、`/admin/users` の `e2e_official_admin` の編集画面の「パスキーと登録用リンク」から登録用リンクを出し、そのリンクを開いて仮想の認証器でパスキーを登録して入る（確かめの後、そのパスキーを `/settings` から消す）。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `docker compose exec -T backend python manage.py showmigrations accounts` を流し、`manage.py shell` で公式の組織を `is_active=False` にして `save()` してみる（`transaction.atomic()` の中・失敗を受けて戻す） | `0032_official_organization_always_active` に `[X]`。`save()` は `IntegrityError`（制約の名前 `official_organization_always_active`）で断られ、公式の組織は `is_active=True` のまま・メンバーのパスキーの数は変わらない | Claude |  |  |
| 2 | 公式の組織の管理者（`e2e_official_admin`・前提の手順で入る）でログインし、左のメニューを見て、「メンバー一覧」を押す | 左のメニューに「メンバー一覧」があり、「メンバー管理」は無い。`/members` が開き、見出し「メンバー一覧」、その下に「このページは見るだけです。メンバーの学習の記録は表示されません。」。表の列は「ユーザーID」「メールアドレス」「役割」だけで、`e2e_solo` の行にメールアドレス。「メンバーを追加」のボタン・登録用リンク・パスキーの操作は無い | Claude |  | 画面確認 |
| 3 | 組織 B の管理者（`e2e_user_b@example.com`）でログインし、左のメニューの「メンバー管理」を押す | 左のメニューは「メンバー管理」（「メンバー一覧」は無い）。見出し「メンバー管理」・「メンバーを追加」のボタンと各行の操作が今までどおり出る。「このページは見るだけです。」の文は無い | Claude |  | 画面確認 |
| 4 | 2・3 の画面でブラウザのコンソールを見る | 新しいエラーが無い（ログイン前の `/api/settings/` の 401 は既知） | Claude |  | `browser_console_messages` |

## 画面確認
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論:
