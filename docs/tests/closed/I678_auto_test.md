<!--
## 自動テスト品質基準
各テストケースが以下を満たすことを確認してください:
- アサーションに具体的な期待値（status_code の数値・body の具体フィールド等）があるか
- 「正常レスポンスを確認」のような曖昧な記述になっていないか
- 他テナントデータへのアクセス拒否テストが含まれているか（認可変更がある場合）
- テストが実装詳細をトレースするだけでなく、仕様を検証する形になっているか
-->

# I678 自動テスト: 登録後の「はじめにすること」の案内と組織の情報の編集

実行コマンド（例）: `docker compose exec backend pytest accounts/tests/test_I678_organization_settings.py dashboard/tests/test_I678_getting_started.py` / `docker compose exec frontend npx vitest run src/components/dashboard/__tests__/GettingStartedCard.test.tsx src/components/settings/__tests__/OrganizationInfoCard.test.tsx src/pages/__tests__/Dashboard.test.tsx src/pages/__tests__/Settings.test.tsx`（正は CI。手元では関係するファイルだけ流す）

結果:
- backend（2026-12-09 implement・手元）: TC-01〜TC-09 の 33 件 OK。実装の前は失敗（Red）を確かめた。権限クラスを外すと TC-04 が 5 件落ちること（false-green でない）も確かめて戻した。裏側の全テスト 1058 件 OK（I446 の経路の表に新しい経路を足した後）
- TC-10（契約）: `spectacular --validate --fail-on-warn` が警告なしで通り、型を作り直した
- frontend（2026-12-09 implement・手元）: TC-11〜TC-14 は実装の前に失敗（Red）を確かめた後に OK。画面の全テスト 290 件 OK・`npm run build` OK
- E2E（2026-12-09 implement・手元の e2e コンテナ）: TC-15（`tests/signup.spec.ts` の TC-24 の続き）OK・TC-25 も OK

## 共通の準備（pytest）
- カテゴリー: `active`（`is_active=True`）・`active2`（`is_active=True`）・`inactive`（`is_active=False`）・`personal`（`slug='personal'`）
- 組織（すべて `category=active`）: `org_a`（ふつう・`type='school'`）・`org_b`（ふつう・`type='corporate'`）・`org_untyped`（ふつう・`type='personal'`・slug は personal 以外）・`org_individual`（`is_individual=True`）・`org_official`（`is_official=True`）・`org_shared`（`type='personal'`・`slug='personal'`）・`org_inactive`（`is_active=False`）
- 利用者: 各組織に `role='admin'` を 1 人。`org_a` に `role='user'` を 1 人
- `APIClient.force_authenticate` で入る（`backend/accounts/tests/test_I636_member_access.py` と同じ）

## backend: 組織の情報の API（`backend/accounts/tests/test_I678_organization_settings.py`）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | `org_a` の管理者が `GET /api/organization/` | 200・`{"name": "<org_a の名前>", "type": "school", "category_id": <active の id>}`（キーはこの 3 つだけ） |
| TC-02 | 今の値が選べない組織の GET: (a) `org_untyped` の管理者 (b) `org_a` のカテゴリーを `inactive` にした後 (c) `personal` にした後 | (a) 200・`type` が `null` (b)(c) 200・`category_id` が `null` |
| TC-03 | `org_a` の管理者が `PUT /api/organization/` に `{"name": "  新しい名前  ", "type": "corporate", "category_id": <active2>, "slug": "x", "is_individual": true, "is_official": true, "is_active": false, "id": <org_b の id>, "organization_id": <org_b の id>}` | 200・`{"name": "新しい名前", "type": "corporate", "category_id": <active2>}`。DB の `org_a` は name・type・category だけが変わり、`slug`・`is_individual=False`・`is_official=False`・`is_active=True` は前のまま |
| TC-04 | 対象外の利用者（パラメータ化）: 認証なし・`org_a` のメンバー・`org_individual` の管理者・`org_official` の管理者・`org_shared` の管理者・`org_inactive` の管理者が GET と PUT（正しい本文） | 認証なし 401。ほかは 403 で `body["error"]["main_message"]` が文字列。PUT の後、その組織の name・type・category は前のまま。403 の根拠: どれも `User.can_manage_members` が false（メンバーは `role` が admin でない／ほかの 4 つは組織が `Organization.objects.invitable()` に入らない。`org_inactive` は `is_active=False` で外れる）。テストの中で、各利用者の `can_manage_members` が false であることも assert する |
| TC-05 | 入力の誤り（パラメータ化）: name が `""`・`"   "`・101 文字／type が `"personal"`・`"other"`／category_id が `inactive`・`personal`・存在しない id・`"abc"`／3 つの欄のどれかが欠ける | 400・`body["error"]["main_message"] == "入力内容にエラーがあります"`・`body["error"]["details"]` に誤った欄のキー（`name`・`type`・`category_id`）。空・空白だけの name は `details["name"] == ["組織名を入力してください"]`、選べないカテゴリーは `details["category_id"] == ["選べないカテゴリーです"]`。DB の `org_a` は変わらない。100 文字の name は 200 |
| TC-06 | 組織の分離: `org_a` の管理者が PUT した後の `org_b`。`org_b` の管理者が GET | `org_b` の name・type・category は前のまま。`org_b` の管理者の GET は `org_b` の値で、`org_a` の新しい名前を含まない |

## backend: はじめにすることの API（`backend/dashboard/tests/test_I678_getting_started.py`）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-07 | `org_a` の管理者が `GET /api/dashboard/getting-started/`。次の順に足しながら見る: (0) 管理者だけ (1) `org_a` に運営の利用者（`is_staff=True`）を足す (2) 科目を 1 つ (3) その科目に削除済み（`is_deleted=True`）の問題だけ (4) 削除されていない問題を 1 問 (5) `org_a` にメンバー（`role='user'`）を 1 人 | (0)(1) `{"has_subject": false, "has_problem": false, "has_other_member": false}` (2) `has_subject` が true (3) `has_problem` が false のまま (4) `has_problem` が true (5) 3 つとも true |
| TC-08 | 組織の分離: `org_b` に科目・問題・メンバーがあり、`org_a` には何も無い。`org_a` の管理者が GET | 200・3 つとも false |
| TC-09 | 対象外の利用者（パラメータ化・TC-04 と同じ 6 種類）が GET | 認証なし 401・ほかは 403 |

## API の型

| TC | 内容 | 期待値 |
|---|---|---|
| TC-10 | 既存の `backend/core/tests/test_I493_openapi_contract.py` と CI の型の食い違いの検査 | 作り直した `backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` で通る（新しいテストは作らない） |

## frontend（Vitest）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-11 | `GettingStartedCard`（`frontend/src/components/dashboard/__tests__/GettingStartedCard.test.tsx`。API は `vi.mock('../../../services/api')` で差し替え）: (a) 3 つとも false (b) `has_subject` だけ true (c) 3 つとも true (d) 取得の失敗 | (a) 見出し `getByRole('heading', { name: 'はじめにすること' })`。`getByRole('link', { name: '科目を作る' })` の `href` が `/subject-management`、`getByRole('link', { name: 'メンバーを招く' })` の `href` が `/members`。「問題を取り込む」は `getByRole('link', { name: '問題を取り込む' })` が `aria-disabled="true"` で `href` 属性が無い。「準備中」の文字がある。`getByRole('link', { name: '問題管理' })` の `href` が `/quiz-management`。「まだ」の文字が 3 つ (b) 「済み」の文字が 1 つ・「まだ」が 2 つ (c) 見出し「はじめにすること」が無い（`queryByRole` が null） (d) 「はじめにすることを読み込めませんでした」と「再読み込み」のボタン。押すと取り直しの呼び出しが 1 回増える |
| TC-12 | `Dashboard.test.tsx` に足す: (a) `can_manage_members: true` の利用者 (b) `can_manage_members: false` の管理者（`role='admin'`） | (a) 見出し「はじめにすること」が出る (b) 出ない。`/dashboard/getting-started/` を呼ばない |
| TC-13 | `OrganizationInfoCard`（`frontend/src/components/settings/__tests__/OrganizationInfoCard.test.tsx`）: (a) GET の値が欄に入る (b) 組織名を変えて「保存」 (c) サーバーが 400 `details.name: ['組織名を入力してください']` (d) GET の `type: null`・`category_id: null` (e) 組織名を空にして欄を離れる (f) GET が 500 | (a) 「組織名」の欄の値・「学校」が選ばれている・カテゴリーの選択 (b) `apiClient.put` が `/organization/` に `{ name: '新しい名前', type: 'school', category_id: <id> }` で 1 回。成功の通知「組織の情報を保存しました」・`refreshUser` が 1 回 (c) 組織名の欄に「組織名を入力してください」 (d) 種類のどれも選ばれていない・保存すると「組織の種類を選んでください」「カテゴリーを選んでください」が出て PUT を呼ばない (e) 「組織名を入力してください」 (f) 「組織の情報を読み込めませんでした」と「再読み込み」のボタン。押すと GET の呼び出しが 1 回増える |
| TC-14 | `Settings.test.tsx` に足す: (a) `can_manage_members: true` (b) `false` | (a) 見出し「組織の情報」が出る (b) 出ない |

## E2E（Playwright）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-15 | `e2e/tests/signup.spec.ts` の TC-24 を伸ばす: 組織で登録してダッシュボードが開いた後 → 設定で組織名を変えて保存 → 科目管理を開く | ダッシュボードに見出し「はじめにすること」と「科目を作る」「問題を取り込む」「メンバーを招く」・「準備中」。設定に「組織の情報」が出て、保存の後に「組織の情報を保存しました」。科目管理の見出しが「科目管理 — <新しい組織名>」 |

## 決定論ゲート（自動実走）
<!--
  決定論ゲートは置かない。守る決まり（認可・組織の分離・ほかの欄が変わらない）は pytest・Vitest・E2E が CI で毎回確かめる
  （docs/runbooks/plan-writing-rules.md「決定論テストの対象の選び方」）。
-->

## 再発防止記録（fix-loop 2026-12-09・CI の Backend Tests）
- なぜ失敗したか: commit の時の lint（ruff E501）の直しで `OrganizationSettingsSerializer` の docstring を折り返し、スキーマの description が変わったのに、`backend/openapi.yaml`・`schema.d.ts` を作り直さずに commit した（手元の全テストは折り返しの前に流していた）
- 何を変えたか: `spectacular --file openapi.yaml --validate --fail-on-warn` と `npm --prefix tools/api-types run generate` で作り直した（差は説明文だけ）
- セキュリティ上の考慮点: なし（説明文の文字だけ。値・認可は変わらない）
- 次回どう防ぐか: commit の時に裏側のファイルを直したら、commit の直前に契約のテスト（`core/tests`）を流す
- 確かめた結果: `core/tests` 159 件 OK（作り直しの後）

## 実行記録（test-gate 2026-12-09）
- gate-check.sh I678: exit 0（GATE_CHECK: OK・HEAD はコードレビュー 4a98fa97 と敵対的レビューの後に記録だけ）
- 決定論ゲート: 宣言なし（重いテストの委譲なし）。pytest・Vitest・E2E は CI（PR #730・4a98fa97）が全部合格
