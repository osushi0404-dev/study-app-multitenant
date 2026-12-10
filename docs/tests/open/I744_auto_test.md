# I744 自動テスト: 登録用リンクから登録する生徒が、登録の画面で学ぶ科目を選べるようにする

実行コマンド（例）: `docker compose exec -T backend pytest accounts/tests/test_I744_link_subjects.py accounts/tests/test_I620_registration_links.py` / `docker compose exec -T frontend npx vitest run src/pages/__tests__/PasskeySetup.test.tsx` / E2E は `e2e/tests/registration-link.spec.ts`（CI が流す）

結果:
- backend: 2026-12-10 `test_I744_link_subjects.py` 16 passed・`test_I620_registration_links.py`・`test_I636_member_access.py`・`problems/tests` と合わせて 346 passed（TC-01 の期待値の並びを直した: DB の名前の順で「A-数学」が先）。Red: 実装前は科目を扱う 9 件が落ちた。TC-10 の失敗の注入: 置き換えをトランザクションの外（パスキーの作成の前）に動かすと TC-10 が `assert {61} == {62}` で落ち、戻すと 16 passed
- frontend: 実装前のため未実行

## 下準備（pytest 共通）
- 組織 A（科目「A-数学」〔説明「A の説明」〕・「A-英語」）・組織 B（科目「B-国語」）・組織の無い科目「共有」を作る。組織 C は科目なし
- 組織 A の管理者 `admin_a`・まだ登録していない生徒 `alice`（`create_member` と同じ `password=None`・`last_login=None`）、組織 C の生徒 `carol`、組織 A の登録済みの生徒 `dave`（`last_login` あり・学ぶ科目は「A-英語」）
- リンクは `admin_a`（組織 C は C の管理者）が `POST /api/members/<id>/registration-link/` で発行し、WebAuthn の応答は `SoftAuthenticator` で作る（検証は差し替えない）

## pytest（`backend/accounts/tests/test_I744_link_subjects.py`）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | `alice` のリンクで `POST /api/auth/registration-links/options/` | 200。`subjects` が `[{"id": <A-数学>, "name": "A-数学", "description": "A の説明"}, {"id": <A-英語>, "name": "A-英語", "description": ""}]`（名前の順・この 3 つの項目だけ）。「B-国語」「共有」の id は含まれない |
| TC-02 | `dave`（`last_login` あり）のリンクで options | 200。`subjects` が `null` |
| TC-03 | `carol`（組織 C・科目なし）のリンクで options | 200。`subjects` が `[]` |
| TC-04 | 使用済み・失効・期限切れ・形の誤りのリンクで options（パラメータ化） | 400。`error.sub_message` が「このリンクは使えません。管理者に新しいリンクを発行してもらってください」。本文に `subjects` のキーが無い |
| TC-05 | `alice` は登録の前に「A-英語」が学ぶ科目に入っている（I543 の状態）。complete に `subject_ids: [<A-数学>]` | 200。`alice` の `UserSubjectAccess` の科目が `{A-数学}` だけ（A-英語は外れる）・`granted_by` は `alice`。応答の `access` で `GET /api/user/subjects/` が `[{"id": <A-数学>, "name": "A-数学", "problem_count": 0}]`（再発防止: 直す前は 0 件） |
| TC-06 | `alice` の complete に `subject_ids: []`、と `subject_ids` を送らない（2 通り） | 400。`error.sub_message` が「科目を最低1つ選択してください」・`error.details.subject_ids` が同じ文の 1 件。`alice` のパスキー 0 件・リンクの `used_at` が空・`UserSubjectAccess` は登録の前のまま |
| TC-07 | `alice` の complete に `[<A-数学>, <B-国語>]`・`[<A-数学>, <共有>]`・`[<A-数学>, 999999]`（パラメータ化） | 400。`error.sub_message` が「選択された科目の一部が無効です」（3 通りとも同じ）。パスキー 0 件・`used_at` が空・`UserSubjectAccess` は登録の前のまま |
| TC-08 | `carol`（科目なし）の complete に `subject_ids` を送らない | 200。`carol` の `UserSubjectAccess` が 0 件・パスキー 1 件 |
| TC-09 | `dave`（作り直し）の complete に `subject_ids: [<B-国語>]` | 200。`dave` の `UserSubjectAccess` が `{A-英語}` のまま |
| TC-10 | 先に `admin_a` の認証器で別の人を登録しておき、同じ認証器で `alice` の complete に `subject_ids: [<A-数学>]`（パスキーの重複で失敗させる） | 400。`error.sub_message` が「この端末のパスキーはすでに登録されています」。`alice` の `UserSubjectAccess` は登録の前（`{A-英語}`）のまま・`used_at` が空。**失敗の注入（実装の時に 1 回）**: 置き換えをトランザクションの外（パスキーの作成の前）に動かすと TC-10 が落ちることを確かめ、結果をこの文書の結果欄に書いてから戻す |
| TC-11 | OpenAPI の契約（`core/tests/test_I493_openapi_contract.py`）と画面の型（CI の `API Types Up To Date`） | 作り直した `backend/openapi.yaml`・`schema.d.ts` が食い違わない（CI が確かめる） |

- 今までの `test_I620_registration_links.py`・`test_I636_member_access.py` が変更なしで通る（組織 A に科目が無く、`subject_ids` を送らない）

## Vitest（`frontend/src/pages/__tests__/PasskeySetup.test.tsx` に足す）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-12 | options が `subjects: [{id: 1, name: '数学', description: '数の科目'}, {id: 2, name: '英語', description: ''}]` | 名前「学ぶ科目」の `group` の中に、チェック済みのチェックボックス「数学」「英語」が出る。説明「学びたい科目を選んでください。あとから設定画面で変えられます」と「数の科目」が出る |
| TC-13 | TC-12 から「数学」「英語」の両方を外す → 「英語」を付け直す | 両方を外すと「学ぶ科目を 1 つ以上選んでください」が `group` の中の `alert` として出て、ボタン「パスキーを登録」が `disabled`。付け直すと文が消え、ボタンが押せる |
| TC-14 | TC-12 から「数学」を外して「パスキーを登録」 | `completeRegistrationLink` が `{ token, challengeId: 'c-1', credential, subjectIds: [2] }` で 1 回呼ばれる |
| TC-15 | options が `subjects: null`、`subjects: []`（2 通り） | 「学ぶ科目」の `group` が無い。押すと `subjectIds: []` で呼ばれる |

## E2E（`e2e/tests/registration-link.spec.ts` の TC-30 に足す）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-16 | 準備データで組織 B に「E2E Org B の科目」と問題を置き、TC-30 のリンクの画面 → 登録 → ダッシュボード | リンクの画面の `group`「学ぶ科目」の中でチェックボックス「E2E Org B の科目」がチェック済み。登録の後、「科目を選択」で「E2E Org B の科目」を選び `start-quiz-button` を押すと URL が `/quiz?subject=<数字>` になり「E2E Org B の問題文です。」が出る |

## 決定論ゲート（自動実走）
なし（pytest・Vitest・E2E は CI が PR ごとに流す。文書の文言のゲートは作らない・`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）

## 再発防止記録（fix-loop・2026-12-10・close の後の BP 確認から）
- なぜ失敗したか: 0 件の文はフォーカスが動かずに出るのに、読み上げソフトに知らせる手段（`role="alert"`・ライブリージョン）を付けていなかった（WCAG 2.1 AA 4.1.3）。設定画面の同じ作りを写した
- 何を変えたか: `frontend/src/components/registration/LinkSubjectsField.tsx` の 0 件の文の `FormHelperText` に `role="alert"` を付けた。TC-13 で、科目の欄の中の `alert` にこの文が入ることを確かめる
- セキュリティ上の考慮点: なし（表示の属性だけ）
- 次回どう防ぐか: 設定画面の同じ穴と、複数の端末の案内（MUI の `Alert` の既定の `role="alert"` で、開いたときに割り込んで読まれる）は #749 に足した
- 確かめた結果: Vitest `src/pages/__tests__/PasskeySetup.test.tsx` 14 passed。失敗の注入（`role="alert"` を外す）で TC-13 が「Unable to find an accessible element with the role "alert"」で落ち、戻して 14 passed。ESLint エラーなし
