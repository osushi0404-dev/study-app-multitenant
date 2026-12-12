# I758 手動テスト: 組織の管理者がメンバーを管理者にする・メンバーに戻す

画面の確かめは Playwright MCP で行う（`docs/runbooks/frontend-verify.md`）。アカウントは組織 A の管理者 `e2e_user_a@example.com` と、組織 A のメンバー `e2e_user_c`（ログインはユーザー ID とパスワード）。パスワード欄には秘密の名前 `E2E_TEST_PASSWORD`。`e2e_user_c` は E2E の前提（メンバーで、問題管理のメニューが出ない）なので、No.5 で必ずメンバーに戻す。No.3〜No.5 の途中で失敗して管理者のまま残ったときは、`docker compose exec -T backend python manage.py shell -c "from accounts.models import User; User.objects.filter(user_id='e2e_user_c').update(role='user')"` で戻す（DB の操作・承認なし・I725）。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `e2e_user_a@example.com` でログインし、`/members` を開く | （2026-12-13 計画変更で書き直し）`e2e_user_c` の行の役割が「メンバー」で、操作の欄に［登録用リンク］［パスキー］と、右端に［その他の操作］（⋮）が 1 行に並ぶ。⋮ を開くと［管理者にする］・区切り・赤の［組織から外す］。自分（`e2e_user_a`）の行は「（自分は操作できません）」で、⋮ が無い | Claude | 未実施（計画変更の後にやり直す。変更前の結果: OK・`.evidence/I758/members-a-1.png`） | |
| 2 | `e2e_user_c` の行の［管理者にする］を押し、ダイアログの［やめる］を押す | ダイアログに見出し「e2e_user_c さんを管理者にしますか？」・本文「管理者は、問題・科目・メンバーを管理できます。ほかの人を組織から外すこともできます。」・左に［やめる］・右に青の塗りの［管理者にする］が出る。［やめる］でダイアログが閉じ、役割は「メンバー」のまま。本人確認のダイアログは出ない | Claude | OK（implement）: 見出し・本文・［やめる］・青の塗りの［管理者にする］が期待どおり。［やめる］で閉じ、役割は「メンバー」のまま・本人確認は出ない | `.evidence/I758/members-a-2.png` |
| 3 | もう一度［管理者にする］→ ダイアログの［管理者にする］→ 本人確認（パスワード）を通す | 「e2e_user_c さんを管理者にしました」の知らせが出て、`e2e_user_c` の行の役割が「管理者」に、ボタンが［メンバーに戻す］に替わる。コンソールに新しいエラーが出ない（ログイン前の `/api/settings/` の 401 は既知） | Claude | OK（implement）: 知らせ「e2e_user_c さんを管理者にしました」・役割が「管理者」・ボタンが［メンバーに戻す］に替わった。コンソールのエラー 0 | `.evidence/I758/members-a-3.png` |
| 4 | ログアウトし、`e2e_user_c` でログインする | 横のメニューに「問題管理」「科目管理」「メンバー管理」が出て、`/quiz-management`・`/subject-management`・`/members` を開くと中身（一覧）が出る（権限がない旨の表示にならない） | Claude | OK（implement）: メニューに「問題管理」「科目管理」「メンバー管理」が出た。`/quiz-management` は問題の一覧、`/subject-management` は「科目管理 — E2E Org A」、`/members` は一覧（自分の行は「（自分は操作できません）」・`e2e_user_a` の行に［メンバーに戻す］） | `.evidence/I758/quiz-management-c-1.png`・`.evidence/I758/members-c-1.png` |
| 5 | ログアウトし、`e2e_user_a@example.com` でログインして `/members` の `e2e_user_c` の行の［メンバーに戻す］→ ダイアログ →［メンバーに戻す］→ 本人確認 | ダイアログに見出し「e2e_user_c さんをメンバーに戻しますか？」・本文「問題・科目・メンバーの管理ができなくなります。アカウントと学習の記録はそのまま残ります。」。確定の後に「e2e_user_c さんをメンバーに戻しました」の知らせが出て、役割が「メンバー」・ボタンが［管理者にする］に戻る。続けて `e2e_user_c` でログインし直すと、メニューに「問題管理」「科目管理」が無く、`/quiz-management` を開くと権限がない旨の表示になる | Claude | OK（implement）: ダイアログの見出し・本文が期待どおり。知らせ「e2e_user_c さんをメンバーに戻しました」・役割「メンバー」・［管理者にする］に戻った。`e2e_user_c` で入り直すとメニューは「ダッシュボード」「学習統計」「設定」だけで、`/quiz-management` は「このページにアクセスする権限がありません。管理者権限が必要です。」。DB の `e2e_user_c` の役割は `user`（元のまま） | `.evidence/I758/members-a-4.png`・`.evidence/I758/members-a-5.png`・`.evidence/I758/quiz-management-c-2.png` |
| 6 | `e2e_user_a@example.com` で幅 375px にして `/members` を開く | 表は横に流れる枠の中に出て、各行の［その他の操作］（⋮）が欠けずに押せる（枠を横に動かすと見える） | Claude | 未実施（計画変更の後にやり直す） | |
| 7 | （2026-12-13 計画変更）`e2e_user_a@example.com` で横幅 1280 にし、`i620_member` に登録用リンクを発行した状態で `/members` を開き、`e2e_user_c` の行の［その他の操作］（⋮）を開いて［管理者にする］→ 確定 → 本人確認、続けて［メンバーに戻す］→ 確定 | リンクを発行中の行でも［登録用リンク］［パスキー］［リンクを取り消す］［その他の操作］が表の中に収まる（表が横に流れない）。メニューの項目は［管理者にする］・区切り・赤の［組織から外す］。知らせ「…管理者にしました」「…メンバーに戻しました」が出る。ダイアログを閉じた後のフォーカスが［その他の操作］に戻る。コンソールのエラー 0 | Claude | 未実施 | |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I###/ 直下のファイル名（カンマ区切り）。確かめられない理由があるときは「理由: …」。
     書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| 2026-12-13 02:30 | 3fa13185 の上の作業ツリー（implement・/simplify の前） | `/members` で `e2e_user_c` を［管理者にする］（［やめる］も）→ `e2e_user_c` で入り直して問題管理・科目管理・メンバー管理 → `e2e_user_a` で［メンバーに戻す］→ `e2e_user_c` で入り直して `/quiz-management`・375px で横に動かす | e2e_user_a・e2e_user_c | 手動 No.1〜No.6 の期待結果 | 期待どおり（コンソールのエラー 0・`e2e_user_c` はメンバーに戻した） | members-a-1.png,members-a-2.png,members-a-3.png,quiz-management-c-1.png,members-c-1.png,members-a-4.png,members-a-5.png,members-a-6.png,quiz-management-c-2.png |
| 2026-12-13 02:36 | 3fa13185 の上の作業ツリー（/simplify の後・共通の確認の部品） | `/members` で `e2e_user_c` の行の［外す］のダイアログ（I757）と［管理者にする］のダイアログを開き、どちらも［やめる］ | e2e_user_a | 共通の部品にしても［外す］は赤の塗り・文言が前と同じ、［管理者にする］は青の塗り | 期待どおり（何も変えずに閉じた） | members-a-7.png,members-a-8.png |
| 2026-12-13 02:50 | e35e54c7（レビュー済み・コードは ee7f8710 のまま） | `/members` で `e2e_user_c` を［管理者にする］→ 本人確認 → ［メンバーに戻す］（本人確認の印の使い回し） | e2e_user_a | 知らせ「…管理者にしました」「…メンバーに戻しました」・役割とボタンが替わる | 期待どおり（コンソールのエラー 0・DB の `e2e_user_c` は `user` に戻った）。No.4・No.6 は implement の結果を使う（/simplify の後の変更はダイアログの部品だけで、02:36 と同じ画面を確かめた） | members-a-9.png,members-a-10.png |

結論: 未確定（2026-12-13 計画変更。No.1・No.6・No.7 をやり直す）
