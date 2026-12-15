# I776 手動テスト: クイズで問題の画像を押すと画面ごと落ちる（ImageModal のアイコンの読み込み）

画面の確かめは Playwright MCP で行う（`docs/runbooks/frontend-verify.md`）。アカウントは組織 A の管理者 `e2e_user_a@example.com`（パスワード欄には秘密の名前 `E2E_TEST_PASSWORD`）。

下準備（No.1 の前に 1 回。DB の操作・承認なし・I725）: E2E の種を開発の DB に流す（`docker compose run --rm --no-deps e2e-init sh -c 'python manage.py seed_e2e --scenario tenant_isolation --password "$E2E_TEST_PASSWORD" && python manage.py seed_e2e --scenario quiz_session --password "$E2E_TEST_PASSWORD"'`。流し方が違ったときは implement で直して記録する）。組織 A の「E2E Quiz Subject」の問題に問題の画像・解説の画像が 1 枚ずつ付く。

本番のビルドの開き方（No.4・No.5）: frontend のコンテナで `npm run build` をし、成果物を `vite preview` で、ブラウザから開ける番号（例: 4173）に出して開く（開き方は implement の手順 1 で決めて備考に書く）。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | 開発のサーバー（`http://localhost:3020`）で `e2e_user_a` でログインし、`/dashboard` の［クイズを始める］→ 問題の画像を押す → 右上の×を押す → 1 つ目の選択肢を押す | 画像を押すと暗い背景の拡大の画面に画像が大きく出て、右上に×が出る。×で拡大の画面が閉じ、問題と選択肢がそのまま見える。選択肢を押すと答えの結果が出る。「画面を表示できませんでした。再読み込みしてください。」は出ない。コンソールに `Element type is invalid` が出ない | Claude | OK（implement）: 拡大の画面に画像が出て右上に×。×で閉じ、問題と選択肢がそのまま。選択肢で「正解です！」。エラーの画面は出ない。コンソールのエラーはログイン前の `/api/settings/` の 401（既知）だけ | `.evidence/I776/dev-quiz-question-modal.png` |
| 2 | No.1 の続きで、解説の下の画像を押す → ×を押す | 拡大の画面に解説の画像が出て、×で閉じ、解説と答えの結果がそのまま見える。コンソールのエラーが増えない | Claude | OK（implement）: 解説の画像が拡大の画面に出て、×で閉じ、解説と「正解です！」がそのまま。エラーは増えない | `.evidence/I776/dev-quiz-explanation-modal.png` |
| 3 | `/quiz-management` で「E2E テスト用の問題文です。」の行の［プレビュー］を押す → プレビューの問題の画像を押す → ×を押す → プレビューの［閉じる］を押す | プレビューに、正解の選択肢「正解の選択肢」の横に丸のチェックの印つきの緑の「正解」が出る。画像を押すと拡大の画面が開き、×で閉じるとプレビューに戻る。［閉じる］で問題管理の一覧に戻る。落ちない。コンソールに `Element type is invalid` が出ない | Claude | OK（implement）: 「正解の選択肢」の行に丸のチェックの印つきの「正解」。画像の拡大の画面が開き、×でプレビューに戻り、［閉じる］で一覧。コンソールのエラー 0 | `.evidence/I776/dev-preview-correct-icon.png`・`dev-preview-modal.png` |
| 4 | 直した後のコードの本番のビルドを開き、No.1・No.2 と同じ操作をする | No.1・No.2 と同じ結果（拡大の画面が開いて×で閉じる・落ちない・コンソールに `Element type is invalid` が出ない） | Claude | OK（implement）: 問題の画像・解説の画像とも拡大の画面が開き×で閉じた。エラーの画面は出ない。コンソールのエラーはログイン前の 401（既知）だけ | 開き方: `docker compose run --rm --no-deps -p 4175:4175 --entrypoint sh frontend -c 'npx vite build --outDir /tmp/i776-build-fixed && timeout 900 npx vite preview --outDir /tmp/i776-build-fixed --host --port 4175 --strictPort'` で `http://localhost:4175`。`build-quiz-question-modal.png`・`build-quiz-explanation-modal.png` |
| 5 | （直す前の確かめ・implement の手順 1）直す前のコードで、開発のサーバーと本番のビルドの両方で No.1 の画像を押す、開発のサーバーで No.3 の［プレビュー］を押す | 見立てでは、どれも画面全体のエラーの画面になり、コンソールに `Element type is invalid` が出る。結果（本番のビルドで落ちたか）を計画書の調査結果の 7 に書く | Claude | OK（implement・直す前）: 3 つとも画面全体のエラーの画面。開発のサーバーは `Element type is invalid`、本番のビルドは `Minified React error #130` | 自動テスト文書の TC-07。`before-fix-dev-quiz.png`・`before-fix-build-quiz.png` |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I776/ 直下のファイル名（カンマ区切り）。確かめられない理由があるときは「理由: …」。
     書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| 2026-12-15 16:28 | 作業ツリー（直す前・implement の手順 1） | 開発のサーバーでクイズの問題の画像を押す → 問題管理のプレビュー → 本番のビルド（`vite preview`・4174）で問題の画像を押す | e2e_user_a | 手動 No.5（直す前は落ちる） | 3 つとも「画面を表示できませんでした。再読み込みしてください。」。コンソールは `Element type is invalid`（開発）・`Minified React error #130`（本番のビルド） | before-fix-dev-quiz.png,before-fix-build-quiz.png |
| 2026-12-15 16:50 | 作業ツリー（直した後・implement） | 開発のサーバーで問題の画像 → ×→ 答える → 解説の画像 → ×、問題管理のプレビュー → 正解の印 → 画像 → ×→［閉じる］ | e2e_user_a | 手動 No.1〜No.3 | 期待どおり。新しいコンソールのエラー 0 | dev-quiz-question-modal.png,dev-quiz-explanation-modal.png,dev-preview-correct-icon.png,dev-preview-modal.png |
| 2026-12-15 16:54 | 作業ツリー（直した後・implement） | 本番のビルド（`vite preview`・4175）で問題の画像 → ×→ 答える → 解説の画像 → × | e2e_user_a | 手動 No.4 | 期待どおり。コンソールのエラーはログイン前の 401（既知）だけ | build-quiz-question-modal.png,build-quiz-explanation-modal.png |
| 2026-12-15 17:04 | 7d008ac0（レビュー済みの HEAD・test-gate） | 開発のサーバーで問題の画像 → ×→ 答える → 解説の画像 → × | e2e_user_a | 手動 No.1・No.2 | 期待どおり（エラーの画面なし・「正解です！」）。コンソールに `Element type is invalid` は無い。ログイン前に、E2E の種の作り直しで消えた利用者の古いトークンの延長 `POST /api/auth/refresh/` が 500（`User.DoesNotExist`）。このイシューの変更と関係しない前からの不具合（自律判断の記録・retro で起票） | head-quiz-question-modal.png |

結論: OK（No.1〜No.5 すべて Claude・確かめたコードはレビュー済みの HEAD と同じ。7d008ac0 の後に frontend・backend・e2e の差分は無い・test-gate）
