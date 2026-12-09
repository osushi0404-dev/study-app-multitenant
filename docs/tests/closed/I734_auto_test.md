# I734 自動テスト: 個人で使う人を公式の組織のメンバーにする（本人ひとりの組織を作らない）

実行コマンド（例）: `docker compose exec backend pytest accounts/tests/test_I734_official_members.py problems/tests/test_I734_official_reads.py` / `docker compose exec frontend npx vitest run src/components/members src/pages/__tests__/MemberManagement.test.tsx`（正は CI。手元では関係するファイルだけを流す）

結果:
- backend（2026-12-09 implement・手元）: `test_I734_official_members.py` 16 件・`test_I734_official_reads.py` 4 件が通過。直した既存のテスト 9 本を合わせて 204 件が通過。失敗の注入 2 つ（公式の組織を一覧を見られる組織から外す → TC-07・TC-14 が落ちる／一覧の権限をすべての操作に当てる → TC-13 が落ちる）で落ちることを確かめた
- frontend（2026-12-09 implement・手元）: `MemberManagement`・`Layout.members`・`components/members`・`LearningSubjectsCard`・`Dashboard` の 5 本 102 件が通過。`npm run build`（型チェックとビルド）が通過

## テストケース

共通の前提（pytest の fixture）: 有効な公式の組織 `official`（`is_official=True`）と、その管理者 `op_admin`（`role='admin'`）、ほかの組織 `org_a`（学校）とその管理者 `a_admin`・メンバー `a_user`、公式の科目 `off_subj`（問題 1 問 `off_prob`）、組織 A の科目 `a_subj`（問題 1 問）。ひとりで使う人 `solo1`・`solo2` は公式の組織の `role='user'`（メールアドレスあり）。

### マイグレーション（`backend/accounts/tests/test_I734_official_members.py`・0030 の本体 `move_users_to_official` を今のモデルで呼ぶ。「本人ひとりの組織」は対象の組織の QuerySet として渡す。`--no-migrations` のため・計画変更記録）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | 中身の無い本人ひとりの組織 2 つ（各 `role='user'` 1 人・うち 1 人は学ぶ科目 1 件とクイズのセッション 1 件）を作り、本体を流す | 2 人の `organization_id == official.id`・`role == 'user'`。2 つの組織の行は無い。学ぶ科目・セッションの件数は流す前と同じ |
| TC-02 | 中身の無い本人ひとりの組織の `role='admin'` の人（古い `/register` の形）を作り、本体を流す | その人は公式の組織の `role == 'user'`（公式の管理者にならない） |
| TC-03 | 本人ひとりの組織を 4 つ作り、本体を流す: (a) 科目を 1 つ持つ（管理者 1 人）(b) 問題を 1 つ持つ（科目は別の組織のもの・`Problem.organization` だけがこの組織）(c) 画像（`MediaAsset`）を 1 つ持つ (d) `is_staff=True` の人だけ | 4 つとも組織の行が残り、中の人の `organization_id` と `role` は変わらない。科目・問題・画像は残る |
| TC-03b | 中身の無い本人ひとりの組織に、一般の人 1 人と `is_staff=True` の人 1 人がいる状態で 本体を流す | 一般の人だけが公式の組織の `role='user'` に移る。運営の人は元の組織に残り、組織の行は消えない |
| TC-04 | TC-01 の後にもう一度 本体を流す／公式の組織が無い状態で流す | 2 回目は組織の数・人の所属が変わらない。公式の組織が無いときは何も変わらない（本人ひとりの組織と人が残る） |

### 登録（同じファイル）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-05 | `POST /api/auth/signup/options/`（`kind=individual`）→ `POST /api/auth/signup/complete/`（パスキーの検証は今の I666 のテストと同じ差し替え） | 200。作られた利用者は `organization_id == official.id`・`role == 'user'`。組織の数は登録の前と同じ |
| TC-06 | 公式の組織が無い（または `is_active=False`）ときの options・complete | どちらも 400 `{"error": {"details": {"kind": ["いまは「ひとりで使う」で登録できません"]}}}`（形は今の I666 の 400 と同じ）。利用者も組織も増えない |
| TC-07 | `GET /api/auth/me/` を TC-05 の人・`op_admin`・`a_admin` で呼ぶ | TC-05 の人: `is_individual_user: true`・`can_view_members: false`・`can_manage_members: false`。`op_admin`: `is_individual_user: false`・`can_view_members: true`・`can_manage_members: false`。`a_admin`: `can_view_members: true`・`can_manage_members: true`。どれも `organization_is_individual` の鍵が無い |

### 読む組織（`backend/problems/tests/test_I734_official_reads.py`）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-08 | `solo1` で公式の科目の一覧（`GET /api/subjects/`）とクイズの開始（今の I665 のテストと同じ API） | 一覧に `off_subj` だけ。クイズのセッションが作られ、`off_prob` が出る |
| TC-09 | `solo1` で `POST /api/subjects/`・`POST /api/problems/`・`PATCH /api/subjects/<off_subj>/`・`DELETE /api/problems/<off_prob>/` | どれも 403 |
| TC-10 | `a_user`・`a_admin` で `GET /api/subjects/`・`GET /api/subjects/<off_subj>/`・公式の問題の画像の配信。`solo1` で `GET /api/subjects/<a_subj>/` | 組織 A の人の一覧に `off_subj` が無く、ID 指定は 404。`solo1` の `a_subj` は 404 |
| TC-11 | `solo1` が公式の問題に答えた記録を、`solo1` の学習の記録の一覧・ダッシュボードの概要で読む | 記録が 1 件出る（組織が同じになった後も読める） |

### メンバー管理（`backend/accounts/tests/test_I734_official_members.py`）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-12 | `solo1` で `GET /api/members/` | 403（本文の `main_message` は今の 403 の共通の文「アクセスが拒否されました」・I636 と同じ）。本文に `solo2` が出ない |
| TC-13 | `op_admin` で `POST /api/members/`（`{"user_id": "x734"}`）・`GET /api/members/<solo1>/passkeys/`・`POST` と `DELETE /api/members/<solo1>/registration-link/`・`DELETE /api/members/<solo1>/passkeys/<uuid>/`（本人確認の印つき） | どれも 403。利用者・登録用リンク・パスキーの件数は変わらない |
| TC-14 | `op_admin` で `GET /api/members/` | 200。`results` は `op_admin`・`solo1`・`solo2` の 3 件（運営・ほかの組織の人は無い）。`solo1` の行に `email: "solo1@example.com"`・`role: "user"` |
| TC-15 | `solo1` で `solo2` のクイズのセッション・回答・学習の記録を ID で指定する（今の各 API の詳細） | どれも 404 |
| TC-16 | `op_admin` で `PATCH` の組織の情報（I678 の API）・`GET /api/dashboard/getting-started/` | どちらも 403（今の I678 の文） |
| TC-16b | `op_admin` で `solo1` のクイズのセッション・回答・学習の記録を ID で指定する。`op_admin` でダッシュボードの概要・分析を読む | ID 指定はどれも 404。ダッシュボードの数字は `op_admin` 本人の記録だけ（`solo1` の解答 1 件を数えない） |
| TC-17 | `a_admin` で `GET /api/members/`・`POST /api/members/` | 200（組織 A の人だけ・`email` の鍵がある）・201（今までどおり） |

### 運営の登録用リンク（`backend/accounts/tests/test_I620_registration_links.py` を直す）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-18 | （`test_tc09_staff_targets` に足した）運営（`is_staff`）が `POST /api/admin/users/<solo1>/registration-link/`・`<op_admin>` に発行 | `solo1` は 400（「個人利用の利用者には発行できません」）。`op_admin` は 201 |
| TC-19 | （`test_i734_tc19_admin_user_detail_flag`）`GET /api/admin/users/<solo1>/` | `is_individual_user: true`。`organization_is_individual` の鍵が無い |

### 片付け・種データ
| TC | 内容 | 期待値 |
|---|---|---|
| TC-20 | `backend/accounts/tests/test_I668_legacy_cleanup.py` を直す: T2 を外し、T1・T3 の数え方と消し方が今までどおり。0029 のテスト（TC-07・TC-08）は消す（計画変更記録） | 公式の組織の一般のメンバー（メールアドレスあり）は T3 に数えない |
| TC-21 | `seed_e2e` を流す（今の I636 のテスト `test_I636_member_access.py` の種データの確かめ） | `e2e_solo` は公式の組織の `role='user'`。`e2e-org-solo` の組織は作られない |

### 画面（Vitest）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-22 | `MemberManagement` を `can_view_members: true`・`can_manage_members: false` で描く（MSW で一覧 2 件・1 件はメールアドレス null） | 見出し「メンバー管理」。表の列見出しが「ユーザーID」「メールアドレス」「役割」。メールアドレスの列に `solo1@example.com` と「—」。「メンバーを追加」のボタン・「登録用リンク」「操作」の列が無い。読み込み中・失敗（［再読み込み］）・0 件（「メンバーはまだいません」）を出し分ける |
| TC-23 | `Layout` のメニュー: `can_view_members: true`・`can_manage_members: false` | 「メンバー管理」のリンクが出る。`can_view_members: false` では出ない |
| TC-24 | `StartQuizCard`（`isIndividual`）・`LearningSubjectsCard`・`StaffCredentialsCard` の今のテストを `is_individual_user` に直す | 今の期待値のまま通る（公式の科目が 0 件の文・運営の欄の「使えません」の文） |

### E2E
- 今の `e2e/tests/signup.spec.ts` TC-25（ひとりで使う → 学ぶ科目を選ぶ → クイズ）がそのまま通る（CI）

## 決定論ゲート（自動実走）
（このイシューの確かめは pytest・Vitest・E2E で、CI が PR ごとに流す。grep などの決定論ゲートは作らない。理由は計画書の V5）

## 再発防止記録（fix-loop・2026-12-09・コードレビュー F1）
- なぜ失敗したか: 片付けの T3（以前の共通の招待リンクのメンバー）は「公式でない組織の role='user'・メールアドレスあり」で見分け、同じ形のひとりで使う人を `is_individual=False` で外していた。I734 で列を消したときに代わりの手がかりを入れなかったので、0030 で公式の組織へ移らなかったひとりで使う人（公式の組織が無い DB・中身のある本人ひとりの組織）が T3 に当たり、`--execute` で消えた
- 何を変えたか: `backend/accounts/legacy_cleanup.py` の T3 から、本人ひとりの組織の形（`type='personal'` かつ `slug` が `p-` で始まる。0023・I734 より前の `/signup` が作った形）の組織のメンバーを外した。テストに、移らなかったひとりで使う人（`p-0123456789ab`・role=user・メールあり）を足し（TC-02・TC-03 で数えない・残る）、TC-20b `test_tc20_solo_org_exclusion_needs_personal_type_and_prefix`（`p-` でも種類が personal でない組織のメンバーは T3 に数えて消す）を足した
- セキュリティ上の考慮点: 認可・入力・露出の変更は無い（DEBUG の開発の DB だけで流す管理コマンド）。見分け損ねたときは消さない側に倒れる
- 次回どう防ぐか: 見分けに使う列を消すときは、その列を読む所（`grep is_individual`）ごとに「代わりの手がかり」か「対象から外す」かを計画に書く
- 確かめた結果: `docker compose exec -T backend python -m pytest accounts/tests/test_I668_legacy_cleanup.py` 7 passed。失敗注入: 本人ひとりの組織の除外を外す → TC-02・TC-03・TC-20b の 3 本が落ちる／種類の条件を外す → TC-20b が落ちる（どちらも戻して 7 passed）

## 実行記録
| 日時 | コマンド | 終了コード | 結果 |
|---|---|---|---|
| 2026-12-09 23:07 | `docker compose exec -T backend python -m pytest accounts/tests/test_I668_legacy_cleanup.py`（fix-loop） | 0 | 7 passed |
| 2026-12-09 23:18 | CI（pytest・Vitest・E2E・ハーネス）を `bash scripts/claude/code-review.sh I734` が待って確かめた | 0 | CI_WAIT: OK（b6f8992e） |
| 2026-12-09 23:29 | `docker compose exec -T frontend npm run typecheck`（画面確認の前） | 0 | 型の誤りなし |
| 2026-12-09 23:29 | test-gate に任された重いテスト | ― | 無し（決定論ゲートは作らない・計画書の V5） |
