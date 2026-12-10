# I543 自動テスト: 新しく作った科目を組織の全員の「学ぶ科目」に入れる

実行コマンド（例）: `docker compose exec backend pytest problems/tests/test_I543_new_subject_members.py accounts/tests/test_I543_signup_official_subjects.py accounts/tests/test_I539_personal_org_signup.py` / E2E は CI（`e2e/tests/signup.spec.ts`）

結果:
- backend（2026-12-10 implement・手元）: Red で TC-01〜TC-04・TC-06〜TC-09 の 8 件が落ちることを確かめた（TC-05・公式 0 件・組織で使う人の 3 件は今と同じ動きを確かめるので直す前から通る）。実装の後、I543 の 11 件と関係する既存のテスト（I539・I494・I666・I734・I006・I104）の計 88 件が通った
- 失敗の注入（plan-review の Warning）:
  - TC-04: キャッシュを消す呼び出しを外すと落ちた（`{'数学'} == {'数学', '試し英単語'}`）。最初の形（学ぶ科目 0 件の利用者で確かめる）は 0 件がキャッシュに入らないため外しても通ったので、先に 1 科目を持たせ、作る前にキャッシュに値が入っていることを確かめる形に直した
  - TC-05: `organization_id is None` の判定を外すと落ちた（組織の無い利用者 2 人に行ができ `2 == 0`）
  - TC-07: 1 人ずつ `create` する形に変えると落ちた（クエリの数 `10 == 30`）
  - どれも戻した後に通ることを確かめた
- e2e: TC-10 は CI で確かめる（手元の e2e コンテナはパスキーの設定の上書きが要る・frontend-verify.md §8）

## 共通の下準備
- 組織 A（学校）・組織 B（学校）・公式の組織（`is_official=True`）。組織 A に管理者 `admin_a`（`role='admin'`）と一般の利用者 `member_a`（`role='user'`）、組織 B に一般の利用者 `member_b`、組織の無い利用者 `user_none`（`role='user'`）、公式の組織に管理者 `official_admin` と一般の利用者 `solo`
- 科目の作成は `POST /api/subjects/`（本文 `{"name": "<名前>", "description": ""}`・`format="json"`）を管理者のトークンで呼ぶ。応答は `201`、本文の `id` が作った科目
- 候補は `GET /api/user/subjects/`（応答 `200`・科目の配列。各要素の `name` で比べる）

## テストケース

### `backend/problems/tests/test_I543_new_subject_members.py`
| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | `admin_a` が「試し英単語」を作る（AC1・AC2） | `POST` が `201`。`UserSubjectAccess` に (`admin_a`, 作った科目)・(`member_a`, 作った科目) の 2 行があり、`granted_by` は `admin_a`。`admin_a`・`member_a` の `GET /api/user/subjects/` が `200` で、`name` の一覧に「試し英単語」がある |
| TC-02 | 組織の境界（AC5）: `member_b`・`user_none` の作る前と作った後 | 作った科目を指す `UserSubjectAccess` は組織 A の 2 人分だけ（`filter(subject=作った科目).count() == 2`）。`member_b`・`user_none` の `UserSubjectAccess` の件数が作る前と同じ。`member_b` の `GET /api/user/subjects/` の `name` に「試し英単語」が無い |
| TC-03 | 公式の組織で `official_admin` が科目を作る（AC3） | `POST` が `201`。`solo` の `GET /api/user/subjects/` の `name` にその科目がある。組織 A の 2 人には入らない |
| TC-04 | キャッシュ（AC2・R2）: キャッシュの置き場を全部 LocMem にして（I494 のテストと同じ `override_settings(CACHES=...)`）、`member_a` が先に `GET /api/user/subjects/` を読む → `admin_a` が作る → `member_a` がもう一度読む | （0 件はキャッシュに入らないので、先に `member_a` に組織 A の科目「数学」を持たせる）1 回目の `name` の集合が `{"数学"}` で、作る前にキャッシュのキーに値が入っている。2 回目は `{"数学", "試し英単語"}`。失敗の注入: `add_subject_to_org_members` の中のキャッシュを消す呼び出しを外すと、2 回目が `{"数学"}` で落ちる（結果は上） |
| TC-05 | 組織の無い管理者（`organization=None`・`role='admin'`）が科目を作る（AC5・R1） | `POST` が `201`。作った科目を指す `UserSubjectAccess` が 0 行で、`user_none` の行も増えない。失敗の注入: `organization_id is None` の判定を外すと `user_none` に行ができて落ちる（実装時に確かめて結果を書く） |
| TC-06 | 外した科目が戻らない（AC6）: 組織 A に科目「数学」「英語」があり、`member_a` が `PUT /api/user/subjects/`（`{"subject_ids": [英語の id]}`）で「数学」を外す → `admin_a` が「物理」を作る | `member_a` の `GET /api/user/subjects/` の `name` の集合が `{"英語", "物理"}`（「数学」が無い） |
| TC-07 | 人数でクエリの数が増えない（R3）: 組織 A のメンバーが 2 人のときと 12 人のときに、それぞれ科目を 1 つ作る | `CaptureQueriesContext` で数えた `POST` のクエリの数が 2 つの場合で同じ。12 人のとき作った科目を指す `UserSubjectAccess` が 12 行。失敗の注入: 1 人ずつ `create` する形に変えると数が違って落ちる（実装時に確かめて結果を書く） |

### `backend/accounts/tests/test_I543_signup_official_subjects.py`
（`accounts/tests/test_I666_signup.py` の下準備〔`categories`・`official`・`_settings`〕と手助け〔`signup`・`ind_input`・`org_input`・`bearer`〕を import して使う。パスキーの検証は本物を通す）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-08 | ひとりで使う人の登録（AC4）: 公式の組織に科目「公式の数学」「公式の英語」を置いてから `/signup` で「ひとりで使う」を登録する。あわせて、公式の組織に科目が 0 件のときの登録と、組織で使う人の登録も流す | 登録の応答が `200`（I666 と同じ）。ひとりで使う人の `UserSubjectAccess` の科目の集合が公式の 2 科目と同じで、`granted_by` は `None`。`bearer` で読んだ `GET /api/user/subjects/` の `name` の集合が `{"公式の数学", "公式の英語"}`。公式の科目が 0 件のときは 0 行で、登録は `200`。組織で使う人（新しい組織の管理者）の行は 0 |
| TC-09 | 組織の境界（AC4・AC5・V3）: ほかの組織の科目「ほかの科目」と組織の無い科目「共有の科目」を置いてから、ひとりで使う人を登録する | その人の `UserSubjectAccess` に「ほかの科目」「共有の科目」が無い。`GET /api/user/subjects/` の `name` にも無い |

### `backend/accounts/tests/test_I539_personal_org_signup.py`
- TC-12（`test_subject_created_in_shared_orgs_is_not_selected`）を消す（決まりが変わった。確かめは TC-01）。ほかの TC はそのまま通る

### `e2e/tests/signup.spec.ts`
| TC | 内容 | 期待値 |
|---|---|---|
| TC-10 | I666 TC-25 を直す（AC4）: `/signup` で「ひとりで使う」を登録 → ダッシュボードで「科目を選択」から「E2E ひとり用の科目」を選ぶ → 「クイズを始める」 | 設定画面を開かずに、URL が `/quiz?subject=<番号>` になり「E2E ひとり用の問題文です。」が見える。直す前のコード（学ぶ科目 0 件）では「科目を選択」に科目が無く落ちる（CI で確かめる） |

## 決定論ゲート（自動実走）
<!-- 決定論ゲートは置かない（振る舞いの確かめは pytest・E2E で CI が PR ごとに流す） -->
