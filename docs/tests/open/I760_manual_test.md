# I760 手動テスト: 組織の管理者が組織を解約する（根幹）

画面の確かめは Playwright MCP で行う（`docs/runbooks/frontend-verify.md`）。アカウントは、確かめのために作って解約で消す組織「I760 確かめ」の管理者 `i760_admin` とメンバー `i760_member`（パスワードは開発の DB の確かめ用の値）と、組織 A のただ 1 人の管理者 `e2e_user_a@example.com`（パスワード欄には秘密の名前 `E2E_TEST_PASSWORD`。組織 A は運営が属しているので解約しない）。共通の E2E の組織は解約しない。

下準備（No.1 の前に 1 回。DB の操作・承認なし・I725）:
`docker compose exec -T backend python manage.py shell -c "from accounts.models import Organization as O, OrganizationCategory as C, User as U; from problems.models import Subject as S, Problem as P; c=C.objects.filter(is_active=True).exclude(slug='personal').first(); o=O.objects.create(name='I760 確かめ', slug='i760-verify', type='school', category=c); U.objects.create_user(user_id='i760_admin', password='I760Verify-pass1', organization=o, role='admin'); U.objects.create_user(user_id='i760_member', password='I760Verify-pass1', organization=o); s=S.objects.create(name='I760 科目', slug='i760-subject', organization=o); P.objects.create(subject=s, organization=o, question='I760 問題')"`
途中で失敗して残ったときは `docker compose exec -T backend python manage.py shell -c "from accounts.models import Organization as O; O.objects.filter(slug='i760-verify').delete()"` で消す。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `i760_admin` でログインし、`/settings` を開く | 「組織の情報」の欄のすぐ下に見出し「組織の解約」の欄があり、説明「解約すると、組織と、メンバー全員のアカウント・科目・問題・画像・学習の記録が消え、元に戻せません。」と、赤い枠線の押せる［組織を解約する］が出る。いちばん下の「退会」の欄には「ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください。」が出て、［退会する］は押せない | Claude |  |  |
| 2 | ［組織を解約する］を押し、ダイアログの［やめる］を押す | ダイアログに見出し「本当に組織を解約しますか？」・本文「組織と、メンバー全員のアカウント・パスキー・科目・問題・画像・学習の記録が消え、元に戻せません。」・左に［やめる］・右に赤の塗りの［解約する］が出る。開いた直後のフォーカスは［解約する］でない。［やめる］でダイアログが閉じ、本人確認のダイアログは出ず、設定の画面のまま | Claude |  |  |
| 3 | もう一度［組織を解約する］→ ダイアログの［解約する］→ 本人確認（パスワード）を通す | ログインの画面（`/login`）に移り、「組織を解約しました」の知らせが出る。通信は本人確認 200 → `DELETE /api/organization/` 204 で終わる。コンソールに新しいエラーが出ない（ログイン前の `/api/settings/` の 401 は既知）。DB に組織 `i760-verify`・`i760_admin`・`i760_member`・科目 `i760-subject` が無い（どれも `exists()` が `False`）。組織 A・「公式」の組織の科目と問題の数は解約の前と同じ | Claude |  |  |
| 4 | ログインの画面で `i760_member` とパスワードでログインする | ログインできず、「ユーザーIDまたはパスワードが正しくありません。」の文が知らせに出て、ログインの画面のまま | Claude |  |  |
| 5 | `e2e_user_a@example.com` でログインし、`/settings` を開く | 「組織の解約」の欄が「組織の情報」の下に出る（押さない）。「退会」の欄には「ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください。」が出る | Claude |  |  |
| 6 | 「公式」の組織の一般のメンバー（下準備と同じ形で `i760_solo` を「公式」の組織に作る・終わったら消す）でログインし、`/settings` を開く | 「組織の情報」の欄も「組織の解約」の欄も出ない | Claude |  |  |
| 7 | `e2e_user_a@example.com` で幅 375px にして `/settings` の「組織の解約」の欄を見る | 欄が画面の幅に収まり（横に流れない）、文が折り返して全部読め、［組織を解約する］が欠けずに出る（高さ 44px） | Claude |  |  |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I760/ 直下のファイル名（カンマ区切り）。確かめられない理由があるときは「理由: …」。
     書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: OK / NG
