# I665 手動テスト: 「公式」の組織と、ひとりの利用者に公式の科目・問題を見せる仕組み

前提: 開発の環境（`docker compose up`）。手順 1 の前に、開発の DB に公式の組織が無いことを Django の shell で確かめて記録する（あれば、その組織と管理者を使い、手順 1 は「すでにあります」の `CommandError` が出ることを確かめる。E2E の種データが作った「E2E 公式」のときは、`issue_registration_link e2e_official_admin` で出した登録用リンクでその管理者に入る・`docs/runbooks/common-commands.md`「「公式」の組織」）。仮想の認証器は Playwright MCP の `browser_run_code_unsafe` で CDP から足す（`e2e/tests/registration-link.spec.ts` と同じ設定）。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `docker compose exec backend python manage.py create_official_organization 公式の学習 tg_i665_official tg_i665_official@example.com` を流し、出た URL を開いてパスキーを登録する | 標準出力に「登録用リンク（… まで・1 回だけ）:」と `/passkey-setup#token=` の URL。登録の後ログインして `/dashboard` が開き、メニューに「問題管理」「科目管理」がある | Claude | OK（開発の DB には E2E の種データの「E2E 公式」が既にあり、コマンドは「「公式」の組織はすでにあります」の CommandError。前提の決めどおり、`issue_registration_link e2e_official_admin` の URL でパスキーを登録してログイン → `/dashboard`、メニューは「ダッシュボード・問題管理・科目管理・学習統計・設定」） | Playwright MCP（`docs/runbooks/frontend-verify.md`） |
| 1b | 手順 1 の管理者でまだ科目を作らない状態で、ログアウトし、`/signup` →「ひとりで使う」→ ユーザーID `tg_i665_solo0` で登録する。ダッシュボードと設定の「学ぶ科目」を見る（公式の科目が 0 件のとき・AC9） | ダッシュボードと「学ぶ科目」に「まだ科目がありません」が出て、「組織の管理者」「管理者が科目を用意する」の文が無い | Claude | OK（implement の画面確認で確かめた: 公式の組織が無く公式の科目が 0 件の状態で `/signup`→ひとりで使う → ダッシュボードと「学ぶ科目」に「まだ科目がありません」、管理者の文なし。test-gate の時点では E2E の科目があり、0 件の状態を作るには開発のデータを消す必要があるので作り直さなかった。同じ表示は TC-11・TC-19・TC-20 で固定） | Playwright MCP。前に公式の組織の科目が 0 件であることを shell で確かめる |
| 2 | 手順 1 の管理者で、科目管理で科目「I665 公式の科目」を作り、問題管理でその科目に選択問題（正解 1 つ）を 1 問作る | 科目の一覧に「I665 公式の科目」、問題の一覧に作った問題が出る（ふつうの組織の管理者と同じ画面と操作） | Claude | OK（科目管理に「I665 公式の科目」、問題管理に「I665 の公式の問題」が出た。「問題を作成しました」） | Playwright MCP |
| 3 | ログアウトし、`/signup` →「ひとりで使う」→ ユーザーID `tg_i665_solo`・メールアドレスを入れて仮想の認証器で登録する。設定の「学ぶ科目」を開く | `/dashboard` が開く。メニューは「ダッシュボード」「学習統計」「設定」だけ（「問題管理」「科目管理」「メンバー管理」が無い）。「学ぶ科目」に「I665 公式の科目」が出て、ほかの組織の科目（開発の DB にある組織の科目・共有の「個人用」組織の科目）が出ない | Claude | OK（tg_i665_solo01500。`/dashboard` が開き、メニューは「ダッシュボード・学習統計・設定」だけ。「学ぶ科目」は「E2E ひとり用の科目」「I665 公式の科目」の 2 つだけ。DB で `is_individual=True`・`role='user'`） | Playwright MCP。DB で `tg_i665_solo` の組織が `is_individual=True`・`role='user'` であることも shell で確かめる |
| 4 | 手順 3 の利用者で「I665 公式の科目」を選んで保存し、ダッシュボードからクイズを始めて 1 問答える | 手順 2 の問題文が出て、答えると正誤と解説の画面になる。学習統計に回答 1 件が出る | Claude | OK（「I665 の公式の問題」が出て、答えると「正解です！」と解説「I665 の解説」。学習統計は解いた問題数 1 問・正答率 100%） | Playwright MCP |
| 5 | ログアウトし、手順 1 の公式の組織の管理者でログインする。学習統計・ダッシュボードを開き、メニューを見る | 手順 4 の回答が出ない（管理者本人の記録だけ。0 件）。メニューに「メンバー管理」が無い（公式の組織はメンバーを持たない） | Claude | OK（e2e_official_admin。ダッシュボードと学習統計は「まだ記録がありません」。メニューに「メンバー管理」が無い） | Playwright MCP |
| 6 | ログアウトし、開発の DB のふつうの組織の利用者（`docs/runbooks/frontend-verify.md` のアカウント）でログインし、設定の「学ぶ科目」・ダッシュボードを開く。続けて、ブラウザのアドレス欄で手順 2 の科目の詳細の API（`/api/subjects/<id>/`）を開く | 「I665 公式の科目」がどこにも出ない。API は 404 | Claude | OK（e2e_user_c。ダッシュボード・「学ぶ科目」に公式の科目が出ない。`GET /api/subjects/45/` は 404、`GET /api/subjects/` に「I665 公式の科目」が無い） | Playwright MCP（API は `browser_evaluate` でトークンつきの fetch） |

## 画面確認
<!-- 書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| 2026-12-08 14:40 | 未コミット（implement 中） | `/signup`「ひとりで使う」で登録 → `/dashboard` → `/settings#learning-subjects`（公式の組織が無い状態・shell で 0 件を確認） | tg_i665_chk287933（この確かめのために作った開発の DB の利用者） | 両方に「まだ科目がありません」。「管理者が科目を用意」「組織の管理者」の文が無い。メニューは「ダッシュボード」「学習統計」「設定」だけ | 期待どおり（`main` の文を読んで確かめた） | 理由: この時点で画像を撮らず、文の取り出しで確かめた。同じ表示は TC-19・TC-20（Vitest）で固定 |

| 2026-12-08 15:27〜15:31 | 49119776 | 手順 1〜6 の画面（登録用リンク・科目管理・問題管理・/signup・設定・クイズ・学習統計） | e2e_official_admin・tg_i665_solo01500・e2e_user_c | 手順の表のとおり | 手順の表のとおり。コンソールの ImageModal.tsx:48 の警告（React.jsx: type is invalid）は I665 で変えていない部品の既存のもの | learning-subjects-c-1.png |

結論: 合格（Claude の分は全部 OK・Human の項目なし）
