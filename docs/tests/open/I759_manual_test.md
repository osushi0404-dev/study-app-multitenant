# I759 手動テスト: 会員とひとりの利用者が自分で退会する（根幹）

画面の確かめは Playwright MCP で行う（`docs/runbooks/frontend-verify.md`）。アカウントは組織 A のただ 1 人の管理者 `e2e_user_a@example.com`（パスワード欄には秘密の名前 `E2E_TEST_PASSWORD`）と、確かめのために作って退会で消す 2 人（共通の E2E の人は退会させない）。

下準備（No.2 の前に 1 回。DB の操作・承認なし・I725。パスワードは開発の DB の確かめ用の値）:
`docker compose exec -T backend python manage.py shell -c "from accounts.models import Organization as O, User as U; a=O.objects.get(name='E2E Org A'); s=O.objects.get(is_official=True); U.objects.create_user(user_id='i759_member', password='I759Verify-pass1', organization=a); U.objects.create_user(user_id='i759_solo', password='I759Verify-pass1', organization=s)"`
途中で失敗して残ったときは `docker compose exec -T backend python manage.py shell -c "from accounts.models import User as U; U.objects.filter(user_id__in=['i759_member','i759_solo']).delete()"` で消す。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `e2e_user_a@example.com` でログインし、`/settings` を開いていちばん下まで動かす | いちばん下（表示の設定・通知の設定の下）に見出し「退会」の欄があり、説明「退会すると、アカウントと学習の記録が消え、元に戻せません。」と、文「ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください。」が出る。赤い枠線の［退会する］は押せない（薄く表示され、押しても何も出ない） | Claude |  |  |
| 2 | ログアウトし、`i759_member`（ユーザー ID とパスワード）でログインして `/settings` のいちばん下の［退会する］を押し、ダイアログの［やめる］を押す | 理由の文は出ず、［退会する］が押せる。ダイアログに見出し「退会しますか？」・本文「アカウントと学習の記録・パスキーが消え、元に戻せません。組織の科目と問題は残ります。」・左に［やめる］・右に赤の塗りの［退会する］が出る。［やめる］でダイアログが閉じ、本人確認のダイアログは出ず、設定の画面のまま | Claude |  |  |
| 3 | もう一度［退会する］→ ダイアログの［退会する］→ 本人確認（パスワード）を通す | ログインの画面（`/login`）に移り、「退会しました」の知らせが出る。コンソールに新しいエラーが出ない（ログイン前の `/api/settings/` の 401 は既知）。DB に `i759_member` が無い（`U.objects.filter(user_id='i759_member').exists()` が `False`）。組織 A の問題の数は退会の前と同じ | Claude |  |  |
| 4 | ログインの画面で `i759_member` とパスワードでもう一度ログインする | ログインできず、「ユーザーIDまたはパスワードが正しくありません。」の文（サーバーの文・`backend/accounts/serializers.py:169`）が知らせに出て、ログインの画面のまま | Claude |  |  |
| 5 | `i759_solo`（ひとりの利用者）でログインし、`/settings` の［退会する］→ ダイアログの［退会する］→ 本人確認（パスワード）を通す | No.2・No.3 と同じ表示で退会でき、ログインの画面に「退会しました」が出る。DB に `i759_solo` が無い。「公式」の組織とその科目・問題の数は前と同じ | Claude |  |  |
| 6 | `e2e_user_a@example.com` で幅 375px にして `/settings` のいちばん下を見る | 「退会」の欄が画面の幅に収まり（横に流れない）、文が折り返して全部読め、［退会する］が欠けずに出る | Claude |  |  |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I###/ 直下のファイル名（カンマ区切り）。確かめられない理由があるときは「理由: …」。
     書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: 未実施
