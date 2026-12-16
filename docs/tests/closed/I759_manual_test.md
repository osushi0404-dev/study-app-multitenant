# I759 手動テスト: 会員とひとりの利用者が自分で退会する（根幹）

画面の確かめは Playwright MCP で行う（`docs/runbooks/frontend-verify.md`）。アカウントは組織 A のただ 1 人の管理者 `e2e_user_a@example.com`（パスワード欄には秘密の名前 `E2E_TEST_PASSWORD`）と、確かめのために作って退会で消す 2 人（共通の E2E の人は退会させない）。

下準備（No.2 の前に 1 回。DB の操作・承認なし・I725。パスワードは開発の DB の確かめ用の値）:
`docker compose exec -T backend python manage.py shell -c "from accounts.models import Organization as O, User as U; a=O.objects.get(name='E2E Org A'); s=O.objects.get(is_official=True); U.objects.create_user(user_id='i759_member', password='I759Verify-pass1', organization=a); U.objects.create_user(user_id='i759_solo', password='I759Verify-pass1', organization=s)"`
途中で失敗して残ったときは `docker compose exec -T backend python manage.py shell -c "from accounts.models import User as U; U.objects.filter(user_id__in=['i759_member','i759_solo']).delete()"` で消す。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `e2e_user_a@example.com` でログインし、`/settings` を開いていちばん下まで動かす | いちばん下（表示の設定・通知の設定の下）に見出し「退会」の欄があり、説明「退会すると、アカウントと学習の記録が消え、元に戻せません。」と、文「ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください。」が出る。赤い枠線の［退会する］は押せない（薄く表示され、押しても何も出ない） | Claude | OK（test-gate）: 見出しの順の最後が「退会」・［退会する］は disabled・説明の文が理由の文と一致。前回 OK（implement）: いちばん下（表示設定・通知設定の下）に「退会」の欄。説明と理由の文が出て、［退会する］は `disabled`・`aria-describedby` が理由の文を指す。見出しの順は アカウント情報・学習設定・組織の情報・パスキー・学ぶ科目・表示設定・通知設定・退会 | `.evidence/I759/settings-last-admin-1.png`,`.evidence/I759/tg-settings-last-admin.png` |
| 2 | ログアウトし、`i759_member`（ユーザー ID とパスワード）でログインして `/settings` のいちばん下の［退会する］を押し、ダイアログの［やめる］を押す | 理由の文は出ず、［退会する］が押せる。ダイアログに見出し「退会しますか？」・本文「アカウントと学習の記録・パスキーが消え、元に戻せません。組織の科目と問題は残ります。」・左に［やめる］・右に赤の塗りの［退会する］が出る。［やめる］でダイアログが閉じ、本人確認のダイアログは出ず、設定の画面のまま | Claude | OK（test-gate）: ダイアログの文と［やめる］・［退会する］が期待どおり・最初のフォーカスはダイアログ・［やめる］で閉じフォーカスは［退会する］へ。前回 OK（implement）: 理由の文は無く押せる。ダイアログの見出し・本文・［やめる］・赤の塗りの［退会する］が期待どおり。開いた直後のフォーカスはダイアログそのもの（確定のボタンでない）。［やめる］で閉じ、本人確認は出ず、フォーカスは［退会する］に戻った | `.evidence/I759/settings-member-confirm.png`,`.evidence/I759/tg-member-confirm.png` |
| 3 | もう一度［退会する］→ ダイアログの［退会する］→ 本人確認（パスワード）を通す | ログインの画面（`/login`）に移り、「退会しました」の知らせが出る。コンソールに新しいエラーが出ない（ログイン前の `/api/settings/` の 401 は既知）。DB に `i759_member` が無い（`U.objects.filter(user_id='i759_member').exists()` が `False`）。組織 A の問題の数は退会の前と同じ | Claude | OK（test-gate）: `/login` に「退会しました」・コンソールのエラー 0・DB に i759_member が無い（False）。前回 OK（implement）: `/login` に移り「退会しました」が出た。通信は本人確認 200 → `DELETE /api/auth/me/` 204 で終わり、その後の 401 などは無い。コンソールのエラー 0。DB に `i759_member` が無い（`exists()` が `False`）。組織 A の問題の数は前後で数えていない（`i759_member` は問題を作っていない。残ることは pytest の TC-01・TC-03 が確かめる） | `.evidence/I759/login-after-withdraw.png`,`.evidence/I759/tg-login-after-withdraw.png` |
| 4 | ログインの画面で `i759_member` とパスワードでもう一度ログインする | ログインできず、「ユーザーIDまたはパスワードが正しくありません。」の文（サーバーの文・`backend/accounts/serializers.py:169`）が知らせに出て、ログインの画面のまま | Claude | OK（test-gate）: 「入力内容にエラーがあります／ユーザーIDまたはパスワードが正しくありません。」でログインの画面のまま。前回 OK（implement）: 知らせ「入力内容にエラーがあります／ユーザーIDまたはパスワードが正しくありません。」が出て、ログインの画面のまま | `.evidence/I759/login-fails-after-withdraw.png`,`.evidence/I759/tg-login-fails.png` |
| 5 | `i759_solo`（ひとりの利用者）でログインし、`/settings` の［退会する］→ ダイアログの［退会する］→ 本人確認（パスワード）を通す | No.2・No.3 と同じ表示で退会でき、ログインの画面に「退会しました」が出る。DB に `i759_solo` が無い。「公式」の組織とその科目・問題の数は前と同じ | Claude | OK（test-gate）: `/login` に「退会しました」・コンソールのエラー 0・i759_ の人 0・公式の組織の科目 2・問題 2 は前後で同じ。前回 OK（implement）: 同じ表示で退会でき、`/login` に「退会しました」。DB に `i759_` の人が 0 人。「公式」の組織の科目 2・問題 2 は前後で同じ | `.evidence/I759/login-after-solo-withdraw.png`,`.evidence/I759/tg-login-after-solo.png` |
| 6 | `e2e_user_a@example.com` で幅 375px にして `/settings` のいちばん下を見る | 「退会」の欄が画面の幅に収まり（横に流れない）、文が折り返して全部読め、［退会する］が欠けずに出る | Claude | OK（test-gate）: 幅 375・中身の幅 375・欄 24〜351px・ボタンの高さ 44px。前回 OK（implement）: 画面の幅 375px・中身の幅 375px（横に流れない）。欄は 24〜351px に収まり、文は折り返して全部読め、［退会する］は高さ 44px で欠けない | `.evidence/I759/settings-375.png`,`.evidence/I759/tg-settings-375.png` |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I###/ 直下のファイル名（カンマ区切り）。確かめられない理由があるときは「理由: …」。
     書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| 2026-12-14 00:30 | 68322e23 の上の作業ツリー（implement・/simplify の前） | `/settings` の退会の欄（最後の管理者・幅 375）→ 一般のメンバーで［やめる］・確定 → 本人確認 → `/login` → 同じ ID でログイン → ひとりの利用者で退会 | e2e_user_a・i759_member・i759_solo（確かめ用に作って退会で消した） | 手動 No.1〜No.6 の期待結果 | 期待どおり（コンソールのエラー 0・確かめ用の 2 人は DB に残っていない） | settings-last-admin-1.png,settings-375.png,settings-member-confirm.png,login-after-withdraw.png,login-fails-after-withdraw.png,login-after-solo-withdraw.png |
| 2026-12-14 23:59 | 7a902a30（レビュー済みの HEAD・test-gate） | implement の時と同じ流れ（最後の管理者・幅 375・一般のメンバーで［やめる］・確定 → 本人確認 → `/login` → 同じ ID でログイン → ひとりの利用者で退会） | e2e_user_a・i759_member・i759_solo（作り直して退会で消した） | 手動 No.1〜No.6 の期待結果 | 期待どおり（コンソールのエラー 0・確かめ用の 2 人は DB に残っていない） | tg-settings-last-admin.png,tg-settings-375.png,tg-member-confirm.png,tg-login-after-withdraw.png,tg-login-fails.png,tg-login-after-solo.png |

結論: OK（test-gate でレビュー済みの HEAD 7a902a30 を確かめ直した）
