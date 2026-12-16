# I760 手動テスト: 組織の管理者が組織を解約する（根幹）

画面の確かめは Playwright MCP で行う（`docs/runbooks/frontend-verify.md`）。アカウントは、確かめのために作って解約で消す組織「I760 確かめ」の管理者 `i760_admin` とメンバー `i760_member`（パスワードは開発の DB の確かめ用の値）と、組織 A のただ 1 人の管理者 `e2e_user_a@example.com`（パスワード欄には秘密の名前 `E2E_TEST_PASSWORD`。組織 A は運営が属しているので解約しない）。共通の E2E の組織は解約しない。

下準備（No.1 の前に 1 回。DB の操作・承認なし・I725）:
`docker compose exec -T backend python manage.py shell -c "from accounts.models import Organization as O, OrganizationCategory as C, User as U; from problems.models import Subject as S, Problem as P; c=C.objects.filter(is_active=True).exclude(slug='personal').first(); o=O.objects.create(name='I760 確かめ', slug='i760-verify', type='school', category=c); U.objects.create_user(user_id='i760_admin', password='I760Verify-pass1', organization=o, role='admin'); U.objects.create_user(user_id='i760_member', password='I760Verify-pass1', organization=o); s=S.objects.create(name='I760 科目', slug='i760-subject', organization=o); P.objects.create(subject=s, organization=o, question='I760 問題')"`
途中で失敗して残ったときは `docker compose exec -T backend python manage.py shell -c "from accounts.models import Organization as O; O.objects.filter(slug='i760-verify').delete()"` で消す。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `i760_admin` でログインし、`/settings` を開く | いちばん下の「退会」の欄のすぐ上に、赤い枠の欄で見出し「組織の解約」があり、説明「解約すると、組織と、メンバー全員のアカウント・科目・問題・画像・学習の記録が消え、元に戻せません。」と、赤い枠線の押せる［組織を解約する］が出る。いちばん下の「退会」の欄（赤い枠）には「ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください。」が出て、［退会する］は押せない | Claude | OK（implement）: 「組織の情報」の直後に h2「組織の解約」・説明の文・押せる［組織を解約する］。「退会」の欄の理由の文は「…ほかの人を管理者にするか、組織を解約してください。」で［退会する］は押せない | `.evidence/I760/settings-org-deletion.png` |
| 2 | ［組織を解約する］を押し、ダイアログの［やめる］を押す | ダイアログに見出し「本当に組織を解約しますか？」・本文「組織と、メンバー全員のアカウント・パスキー・科目・問題・画像・学習の記録が消え、元に戻せません。」・左に［やめる］・右に赤の塗りの［解約する］が出る。開いた直後のフォーカスは［解約する］でない。［やめる］でダイアログが閉じ、本人確認のダイアログは出ず、設定の画面のまま | Claude | OK（implement）: ダイアログの見出し・本文・［やめる］・［解約する］が期待どおり。開いた直後はどのボタンにもフォーカスが無い（ダイアログそのもの）。［やめる］で閉じ、本人確認は出ず、フォーカスは［組織を解約する］へ戻った | `.evidence/I760/confirm-dialog.png` |
| 3 | もう一度［組織を解約する］→ ダイアログの［解約する］→ 本人確認（パスワード）を通す | ログインの画面（`/login`）に移り、「組織を解約しました」の知らせが出る。通信は本人確認 200 → `DELETE /api/organization/` 204 で終わる。コンソールに新しいエラーが出ない（ログイン前の `/api/settings/` の 401 は既知）。DB に組織 `i760-verify`・`i760_admin`・`i760_member`・科目 `i760-subject` が無い（どれも `exists()` が `False`）。組織 A・「公式」の組織の科目と問題の数は解約の前と同じ | Claude | OK（implement）: `/login` に移り「組織を解約しました」。通信は本人確認 200 → `DELETE /api/organization/` 204 で終わる。コンソールのエラー 0。DB に `i760-verify`・2 人・科目が無い（どれも False）。組織 A の科目 4・問題 1、公式の組織の科目 2・問題 2 は前後で同じ | `.evidence/I760/login-after-deletion.png` |
| 4 | ログインの画面で `i760_member` とパスワードでログインする | ログインできず、「ユーザーIDまたはパスワードが正しくありません。」の文が知らせに出て、ログインの画面のまま | Claude | OK（implement）: 「ユーザーIDまたはパスワードが正しくありません。」でログインの画面のまま | `.evidence/I760/login-fails-after-deletion.png` |
| 5 | `e2e_user_a@example.com` でログインし、`/settings` を開く | 「組織の解約」の欄が「退会」の欄のすぐ上に出る（押さない）。「退会」の欄には「ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください。」が出る | Claude | OK（implement）: 「組織の情報」の下に「組織の解約」の欄。退会の欄の理由の文は「…ほかの人を管理者にするか、組織を解約してください。」 | `.evidence/I760/settings-375.png` |
| 6 | 「公式」の組織の一般のメンバー（下準備と同じ形で `i760_solo` を「公式」の組織に作る・終わったら消す）でログインし、`/settings` を開く | 「組織の情報」の欄も「組織の解約」の欄も出ない | Claude | OK（implement）: h2 は アカウント情報・学習設定・パスキー・学ぶ科目・表示設定・通知設定・退会 で、「組織の情報」「組織の解約」は無い | `.evidence/I760/settings-official-member.png` |
| 7 | `e2e_user_a@example.com` で幅 375px にして `/settings` の「組織の解約」の欄を見る | 欄が画面の幅に収まり（横に流れない）、文が折り返して全部読め、［組織を解約する］が欠けずに出る（高さ 44px） | Claude | OK（implement）: 幅 375・中身の幅 375（横に流れない）・欄 24〜351px・［組織を解約する］の高さ 44px | `.evidence/I760/settings-375.png` |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I760/ 直下のファイル名（カンマ区切り）。確かめられない理由があるときは「理由: …」。
     書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| 2026-12-15 13:00 | 5e122799 の上の作業ツリー（implement・/simplify の前） | `/settings` の解約の欄 → ［やめる］→ 確定 → 本人確認 → `/login` → 消えたメンバーでログイン → e2e_user_a で欄と退会の文・幅 375 → 公式の組織のメンバーで欄が無い | i760_admin・i760_member・i760_solo（確かめ用に作って消した）・e2e_user_a | 手動 No.1〜No.7 の期待結果 | 期待どおり（コンソールのエラー 0・確かめ用の組織と人は DB に残っていない） | settings-org-deletion.png,confirm-dialog.png,login-after-deletion.png,login-fails-after-deletion.png,settings-375.png,settings-official-member.png |
| 2026-12-15 13:39 | 590467e9（レビュー済みの HEAD・test-gate） | i760_admin で `/settings` → 解約の欄・退会の理由の文 → ［組織を解約する］→ ダイアログ →［解約する］→ 本人確認 → `/login` | i760_admin・i760_member（作って解約で消した） | 手動 No.1〜No.3 の期待結果（fix-loop の差分は登録用リンクの完了のロックの順番とログの引数だけで、No.4〜No.7 の画面と処理には触れない） | 期待どおり。本人確認 200 → `DELETE /api/organization/` 204 → `/login` に「組織を解約しました」。コンソールのエラー 0。DB の組織・2 人・科目はどれも残っていない（False False False） | login-after-deletion-head.png |
| 2026-12-15 14:09 | 作業ツリー（close の後の置き場所の変更・implement） | i760_admin で `/settings` を開き、見出しの並び・解約の欄の枠の色を読む → 幅 375 で解約の欄と退会の欄を見る | i760_admin（作って消した） | 手動 No.1・No.5・No.7 の期待結果（解約の欄はいちばん下の退会のすぐ上・赤い枠） | 期待どおり。見出しの並びは アカウント情報・学習設定・組織の情報・パスキー・学ぶ科目・表示設定・通知設定・組織の解約・退会。欄の枠は rgb(211, 47, 47) 1px solid。幅 375 で中身の幅 375・欄 24〜351px・ボタンの高さ 44px。コンソールのエラー 0 | settings-deletion-bottom.png,settings-deletion-bottom-375.png |
| 2026-12-15 14:49 | 作業ツリー（close の後・2 回目の退会の欄の赤い枠・implement） | i760_admin で `/settings` を開き、見出しの並びと欄の枠の色を読む → 幅 375 で退会の欄を見る | i760_admin（作って消した） | 手動 No.1・No.5・No.7 の期待結果（解約の欄と退会の欄の両方が赤い枠・ほかの欄はふつうの枠） | 期待どおり。並びは …通知設定・組織の解約・退会。解約と退会の枠は rgb(211, 47, 47) 1px solid、通知設定の欄は枠なし。幅 375 で中身の幅 375・退会の欄 24〜351px。コンソールのエラー 0 | settings-danger-cards.png,settings-danger-cards-375.png |

結論: OK（確かめたコードはレビュー済みの HEAD と同じ。f078f328 の後に frontend・backend の差分は無い・test-gate）
