# I776 手動テスト: クイズで問題の画像を押すと画面ごと落ちる（ImageModal のアイコンの読み込み）

画面の確かめは Playwright MCP で行う（`docs/runbooks/frontend-verify.md`）。アカウントは組織 A の管理者 `e2e_user_a@example.com`（パスワード欄には秘密の名前 `E2E_TEST_PASSWORD`）。

下準備（No.1 の前に 1 回。DB の操作・承認なし・I725）: E2E の種を開発の DB に流す（`docker compose run --rm --no-deps e2e-init sh -c 'python manage.py seed_e2e --scenario tenant_isolation --password "$E2E_TEST_PASSWORD" && python manage.py seed_e2e --scenario quiz_session --password "$E2E_TEST_PASSWORD"'`。流し方が違ったときは implement で直して記録する）。組織 A の「E2E Quiz Subject」の問題に問題の画像・解説の画像が 1 枚ずつ付く。

本番のビルドの開き方（No.4・No.5）: frontend のコンテナで `npm run build` をし、成果物を `vite preview` で、ブラウザから開ける番号（例: 4173）に出して開く（開き方は implement の手順 1 で決めて備考に書く）。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | 開発のサーバー（`http://localhost:3020`）で `e2e_user_a` でログインし、`/dashboard` の［クイズを始める］→ 問題の画像を押す → 右上の×を押す → 1 つ目の選択肢を押す | 画像を押すと暗い背景の拡大の画面に画像が大きく出て、右上に×が出る。×で拡大の画面が閉じ、問題と選択肢がそのまま見える。選択肢を押すと答えの結果が出る。「画面を表示できませんでした。再読み込みしてください。」は出ない。コンソールに `Element type is invalid` が出ない | Claude | | |
| 2 | No.1 の続きで、解説の下の画像を押す → ×を押す | 拡大の画面に解説の画像が出て、×で閉じ、解説と答えの結果がそのまま見える。コンソールのエラーが増えない | Claude | | |
| 3 | `/quiz-management` で「E2E テスト用の問題文です。」の行の［プレビュー］を押す → プレビューの問題の画像を押す → ×を押す → プレビューの［閉じる］を押す | プレビューに、正解の選択肢「正解の選択肢」の横に丸のチェックの印つきの緑の「正解」が出る。画像を押すと拡大の画面が開き、×で閉じるとプレビューに戻る。［閉じる］で問題管理の一覧に戻る。落ちない。コンソールに `Element type is invalid` が出ない | Claude | | |
| 4 | 直した後のコードの本番のビルドを開き、No.1・No.2 と同じ操作をする | No.1・No.2 と同じ結果（拡大の画面が開いて×で閉じる・落ちない・コンソールに `Element type is invalid` が出ない） | Claude | | |
| 5 | （直す前の確かめ・implement の手順 1）直す前のコードで、開発のサーバーと本番のビルドの両方で No.1 の画像を押す、開発のサーバーで No.3 の［プレビュー］を押す | 見立てでは、どれも画面全体のエラーの画面になり、コンソールに `Element type is invalid` が出る。結果（本番のビルドで落ちたか）を計画書の調査結果の 7 に書く | Claude | | 自動テスト文書の TC-07 |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I776/ 直下のファイル名（カンマ区切り）。確かめられない理由があるときは「理由: …」。
     書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
