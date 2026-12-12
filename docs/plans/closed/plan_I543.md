# I543 計画書: 新しく作った科目を組織の全員の「学ぶ科目」に入れる

## 基本情報
- **計画書ID**: plan_I543
- **関連イシュー**: #543
- **Draft PR**: #738
- **作成根拠資料**: docs/issues/open/I543.md（起点イシュー・GitHub #543 の本文の写し）
- **実装後評価**: docs/reviews/open/I543_review.md
- **作成日**: 2026-12-10

## 1. 背景/目的
- 組織の管理者が科目を作って問題を作っても、設定画面の「学ぶ科目」でチェックを入れるまで、ダッシュボードの「クイズを始める」の候補に出ない。同じ組織の利用者も同じ。ひとりで使う人（#734 の後は公式の組織の一般のメンバー）は、登録した直後は学ぶ科目が 0 件で、設定画面で選ぶまで公式の科目で学べない
- 目的: 科目を作ったら、作った時点で同じ組織にいる全員が設定画面を開かずにその科目で学べる。ひとりで使う人は登録の直後から公式の組織の科目で学べる

### 調査結果
**原因の概要**: 科目を作る処理が「だれが学ぶか」の記録を何も作らない一方、クイズの候補はその記録だけを見て絞っている。そのため、作った科目は誰かが設定画面で選ぶまで、どの利用者の候補にも出ない。

**詳細**:
1. 科目の作成 `backend/problems/views.py:67`（`SubjectViewSet.perform_create`）は `Subject` を保存し、組織の科目の一覧のキャッシュを消すだけで、`UserSubjectAccess`（`backend/problems/models.py:236`・`user`＋`subject` が一意）を作らない
2. クイズ・ダッシュボードの候補（`GET /api/user/subjects/`・`backend/api/views/user_subjects.py:29`、`backend/dashboard/selectors.py:166`）は `SubjectService.get_user_selected_subjects`（`backend/core/subject_service.py:132`）で、`UserSubjectAccess` の行の科目のうち、読む組織（`learning_org_id`＝自分の組織・`backend/problems/querysets.py:13`）のものだけを返す。利用者ごとに科目の番号の一覧をキャッシュする（キー `user_selected_subject_ids_<user.id>`・`backend/core/subject_service.py:30`）
3. そのキャッシュは `UserSubjectAccess` の保存・削除のシグナルで消す（`backend/problems/signals.py:35`）。`bulk_create` はシグナルを送らないので、まとめて書く処理は `invalidate_user_subjects_cache_now_and_on_commit` を自分で呼ぶ（I494 の `replace_user_subjects`・`backend/problems/services/user_subject_service.py:21`）
4. `/signup` のひとりで使う人の登録（`backend/accounts/signup.py:104` `complete_signup`）は、#734 の後は公式の組織（`is_official=True`）の一般のメンバー（`role='user'`）として利用者を作るが、`UserSubjectAccess` を作らない
5. 科目を作るほかの経路: 管理コマンド `seed_e2e`（`backend/accounts/management/commands/seed_e2e.py:106` ほか）と確かめ用のデータ（`backend/dashboard/verify_data.py:278`）は ORM で直接作り、学ぶ科目も明示して作る（E2E の前提の状態を作るためのもの）。`import_problems` は既存の科目に問題を足すだけで科目を作らない。Django の管理サイト（`backend/problems/admin.py:10`）は運営の道具。利用者の操作で科目ができるのは `POST /api/subjects/` だけ
6. 既存のテスト `backend/accounts/tests/test_I539_personal_org_signup.py:98`（I539 TC-12）は「学校・種類が既定の組織で管理者が科目を作っても、作った人の学ぶ科目は増えない」を確かめている。当時（I539 AC5）の決まりで、12-09 の grill-me のユーザー判断（同じ組織の全員に入れる）で決まりが変わった
7. 組織の無い管理者（`organization=None`・`IsOrgAdmin` は通す）が科目を作ると、組織の無い科目ができる（今の動き）。このとき「同じ組織の全員」を `organization_id=None` で引くと、組織の無い利用者の全員に当たる
8. 画面: ダッシュボードの科目の選び方（`frontend/src/components/SubjectSelector.tsx:26`）は表示のたびに `/api/user/subjects/` を読み直す。設定画面の「学ぶ科目」（`frontend/src/hooks/useUserSubjects.ts:29`）は TanStack Query の既定（`staleTime` 0）で開くたびに読み直す。画面の変更は要らない
9. E2E: `e2e/tests/signup.spec.ts:73`（I666 TC-25）は、ひとりで使う人が登録の後に「学ぶ科目を選ぶ」の導線から公式の科目を選ぶ流れを確かめている。変更の後は登録の直後に学ぶ科目があるので、この導線は出ない（直す）。`e2e/tests/dashboard-layout.spec.ts:142`（TC-27）は組織 A の `user_c` の学ぶ科目が 0 件であることに頼る。E2E で組織 A に科目を作るテストは無い（`grep` で確かめた）ので崩れない。新しい E2E で組織 A に科目を作らない
10. 関係するイシュー: #532（I494 のレビューの残り・学ぶ科目の置き換えの細部）・#737（I734 のレビューの残り・`signup.py` 周り）はまだ開いている。I543 は `replace_user_subjects` を変えず、`complete_signup` には行を足すだけなので、どちらが先でも衝突は小さい

## 2. 受け入れ条件
- [ ] AC1: 組織の管理者が `/subject-management` で科目を作り `/quiz-management` で問題を作ったあと、設定画面を開かずに、ダッシュボードの「科目を選択」にその科目が出て、選んで「クイズを始める」を押すとその科目のクイズが始まる
- [ ] AC2: 科目を作った時点で同じ組織にいる一般の利用者の `/api/user/subjects/` にも、その科目が出る（その利用者が前に一覧を読んでいても、古い一覧が返らない）
- [ ] AC3: 公式の組織で科目を作ると、公式の組織のメンバー（ひとりで使う人）の候補にも出る
- [ ] AC4: `/signup` でひとりで使う人として登録した直後、公式の組織の科目が全部候補に出る（ほかの組織の科目・組織の無い科目は出ない）
- [ ] AC5: ほかの組織の利用者・組織の無い利用者の学ぶ科目は変わらない（組織の無い管理者が科目を作っても、誰の学ぶ科目も増えない）
- [ ] AC6: 利用者が自分で外した科目が、別の科目を作ったときに戻らない（既存の科目を入れ直さない）
- [ ] AC7: 入れた科目は、利用者が設定画面の「学ぶ科目」で外せる（今の画面のまま）

## 3. 影響範囲
- Backend: `backend/problems/views.py`（科目の作成）・`backend/problems/services/user_subject_service.py`（入れる処理を 2 つ足す）・`backend/problems/signals.py`（何人分かのキャッシュをまとめて消す）・`backend/core/cache_service.py`（キャッシュをまとめて消す 1 メソッド）・`backend/accounts/signup.py`（ひとりで使う人の登録）・テスト（新規 2 ファイル・`test_I539_personal_org_signup.py` の TC-12 を消す）
- Frontend: なし（`frontend/src` は変えない。候補は今の画面がそのまま読む）
- E2E: `e2e/tests/signup.spec.ts` の TC-25（登録の直後に公式の科目でクイズを始められる形に直す）
- DB: なし（`UserSubjectAccess` の行が増えるだけ。マイグレーションなし）
- Config/Infra: なし
- 変えない（意図して除外）: `backend/accounts/serializers.py`（運営が利用者を作る `/admin/users` の登録）・登録用リンク（後から加わる生徒が科目を選ぶ形は #744）・`seed_e2e`・`verify_data.py`（E2E と確かめ用のデータの前提の状態を明示して作るもので、利用者の操作ではない）・`replace_user_subjects`（I494・#532 の対象）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 「学ぶ科目に入れる」処理を、学ぶ科目の書き換えのサービス（`problems/services/user_subject_service.py`・I494）に 2 つ足し、ビューと登録の処理からはそれを呼ぶだけにする（Fat View にしない・規約 §6・§7）
- 入れる相手は科目の組織（`subject.organization_id`）だけで決める。リクエストの値から組織を決めない（規約 §5）。組織の無い科目は誰にも入れない
- まとめて 1 回で書き（`bulk_create(ignore_conflicts=True)`）、科目の作成と同じトランザクションの中で行う（どちらかだけが残らない）
- `bulk_create` はシグナルを送らないので、入れた利用者全員の科目のキャッシュを、まとめて今と確定の後に消す（I494 と同じ消し方）

### 変更点
1. **科目を作った時点の組織の全員に入れる**（AC1〜AC3・AC5・AC6）
   - `backend/problems/services/user_subject_service.py` に足す:
     ```python
     def add_subject_to_org_members(*, subject: Subject, granted_by) -> int:
         """作った科目を、その時点で科目の組織にいる全員（作った管理者を含む）の学ぶ科目に入れる（I543）
         組織の無い科目は誰にも入れない（organization_id=None で引くと組織の無い利用者全員に当たるため）。
         入れた人数を返す。既存の科目を入れ直す処理ではない（外した科目は戻らない）"""
     ```
     - `subject.organization_id is None` なら何もせず 0 を返す
     - 利用者の番号を `User.objects.filter(organization_id=subject.organization_id).values_list('pk', flat=True)` で 1 回で取る（有効・無効を問わない。無効の人に入れても害は無く、戻ったときに学べる）
     - `UserSubjectAccess.objects.bulk_create([...], ignore_conflicts=True)`（`granted_by` は作った管理者）
     - 入れた利用者のキャッシュを、下の 3 で足す関数でまとめて消す
     - `logger.info('subject added to members', extra={'subject_id', 'organization_id', 'added'})`（個人情報を出さない・規約 §11）
   - `backend/problems/views.py` の `SubjectViewSet.perform_create`: 今の `transaction.atomic()` の中で、`serializer.save(...)` の後に `add_subject_to_org_members(subject=serializer.instance, granted_by=self.request.user)` を呼ぶ
2. **ひとりで使う人の登録で、公式の組織の科目を全部入れる**（AC4）
   - `backend/problems/services/user_subject_service.py` に足す:
     ```python
     def add_org_subjects_to_user(*, user) -> int:
         """利用者が読む組織（available_subjects）の科目を全部、その人の学ぶ科目に入れる（I543）。入れた件数を返す"""
     ```
     - 科目は `available_subjects(user)`（読む組織の科目・組織の無い利用者は空・組織の無い科目は含めない）から取る
     - `bulk_create(ignore_conflicts=True)`・`granted_by=None`（本人が選んだのではなく登録の処理が入れた。招待の登録〔`accounts/serializers.py:118`〕と同じ）・その人のキャッシュを `invalidate_user_subjects_cache_now_and_on_commit(user)` で消す
   - `backend/accounts/signup.py` の `complete_signup`: 「ひとりで使う」の分岐で `_create_user` の後（同じ `transaction.atomic()` の中）に `add_org_subjects_to_user(user=user)` を呼ぶ。組織で使う人の分岐では呼ばない（新しい組織には科目が無い）
   - import は関数の外に置く。循環の import になるときだけ関数の中に置く（`accounts/serializers.py:117` と同じ形）
3. **何人分かの科目のキャッシュをまとめて消す**
   - `backend/core/cache_service.py` に `invalidate_subjects_cache_many(self, cache_keys: Iterable[str]) -> None` を足す（`_generate_key` で作ったキーを `default_cache.delete_many` で 1 回で消す。空なら何もしない）
   - `backend/problems/signals.py` に `invalidate_users_subjects_cache_now_and_on_commit(user_ids: Iterable[int]) -> None` を足す（キーは `user_subjects_cache_key` で作る。今消し、`transaction.on_commit` でもう一度消す。I494 の 1 人分と同じ考え方）
4. **古い決まりのテストを消す**
   - `backend/accounts/tests/test_I539_personal_org_signup.py` の TC-12（`test_subject_created_in_shared_orgs_is_not_selected`）を消し、冒頭の説明から「学校などで管理者が作った科目は学ぶ科目に増えない」と TC-12 を外し、「I543 で決まりが変わったので消した（同じ組織の全員に入れる。確かめは I543 の TC-01）」と書く
5. **E2E の TC-25 を新しい流れに直す**（AC4 の画面を通す確かめ）
   - `e2e/tests/signup.spec.ts` の TC-25: 登録の後、「学ぶ科目を選ぶ」から選ぶ手順を消し、ダッシュボードの「科目を選択」で「E2E ひとり用の科目」を選んで「クイズを始める」を押すと問題文が出る形にする（設定画面を開かない）。開発の DB では公式の組織にほかの科目もありうるので、科目は明示して選ぶ。冒頭の説明の「本人だけの組織に入り」（古い）も「公式の組織のメンバーになり、登録の時点で公式の科目が学ぶ科目に入る（I543）」に直す

## 5. 実装手順（ステップ）
1. 何人分かのキャッシュの消し方（変更点 3）と、科目の作成で組織の全員に入れる処理（変更点 1）を、テストを先に書いて足す → TC-01〜TC-07
2. ひとりで使う人の登録で公式の科目を入れる（変更点 2） → TC-08・TC-09（ステップ 1 の後。サービスのファイルが同じ）
3. I539 の TC-12 を消す（変更点 4。ステップ 1 と同時に。消さないとステップ 1 で落ちる）
4. E2E の TC-25 を直す（変更点 5。ステップ 2 の後） → TC-10
- 再起動: 要らない（ファイルの削除・サービスの停止は無い）

## 6. テスト計画
### 自動
- 単体・結合（pytest・API を通す）: `backend/problems/tests/test_I543_new_subject_members.py`（TC-01〜TC-07）・`backend/accounts/tests/test_I543_signup_official_subjects.py`（TC-08・TC-09。I666 の登録の手助け〔`signup`・`ind_input` など〕を import して、本物のパスキーの検証を通す）
- E2E（Playwright）: `e2e/tests/signup.spec.ts` の TC-25 を直す（TC-10。直す前のコードでは「クイズを始める」が押せず落ちる）
- 組織の境界のテスト（TC-02・TC-05・TC-09）・壊れたデータが残らないこと（TC-01 の作成と同じトランザクション。失敗時に科目だけ・行だけが残らないことは同じ `atomic` の中に置くことで守り、差し替えて例外を起こすテストは作らない〔下の 9 の理由〕）
- 新しい E2E で組織 A に科目を作らない（`dashboard-layout.spec.ts` TC-27 の 0 件の前提を崩さない）
- テストのレベル: 振る舞いの要（だれの候補に出るか・キャッシュ・組織の境界・量で増えないクエリの数）は API を通す pytest。画面の変更は無いので Vitest は作らない。登録から学ぶまでの流れは既存の E2E の TC-25 を直して使う
### 手動
- `docs/tests/open/I543_manual_test.md`（実施者は全部 Claude・Playwright MCP。新しい組織を `/signup` で作って AC1・AC7 を画面で確かめる）

## 7. ロールバック
- この PR を revert する。DB の構造は変えないので、マイグレーションの戻しは要らない
- 変更の後に入った `UserSubjectAccess` の行は revert しても残る（利用者が設定画面で選んだのと同じ状態で、壊れたデータではない）。消す必要は無い

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: ほかの組織の利用者・組織の無い利用者の学ぶ科目に入る（組織の無い科目を `organization_id=None` で引くと、組織の無い利用者全員に当たる） | 入れる相手は `subject.organization_id` だけで決め、`None` なら何もしない。ほかの組織・組織の無い利用者に行が増えないことを TC-02・TC-05 で確かめる（TC-05 は `None` の判定を外すと落ちることを確かめる） | 回避 |
| R2: `bulk_create` がシグナルを送らず、前に一覧を読んだ利用者にキャッシュの古い一覧が返る（AC2 が画面で起きない） | 入れた利用者全員のキャッシュを今と確定の後に消す。LocMem のキャッシュで「先に読む → 作る → 読み直す」を TC-04 で確かめる（消す呼び出しを外すと落ちる） | 回避 |
| R3: 公式の組織など人数の多い組織で、作るたびに人数分の行と処理が増える | 利用者の番号の取得 1 回・`bulk_create` 1 回・キャッシュの削除 1 回にし、人数でクエリの数が増えないことを TC-07 で確かめる。行の数そのもの（人数×科目数）は今の規模で問題にならない（後に回す項目） | 回避 |
| R4: I539 の TC-12 と逆の決まりになり、I539 の意図（招待用の組織で勝手に増えない）が失われる | 12-09 の grill-me でユーザーが「同じ組織の全員に入れる・いらない人は設定画面で外せる」と決めた（設計確認メモ）。TC-12 は消し、理由をテストの冒頭に書く | 回避 |
| R5: ひとりで使う人の E2E（TC-25）が、開発の DB の公式の組織にほかの科目があると別の科目のクイズを始める | 科目を「科目を選択」で明示して選んでから始める | 回避 |
| R6: 登録済みの利用者（開発の DB）には、今ある科目は入らない | 一括の入れ直しはしない（設計確認メモ・本番の環境はまだ無い）。必要なら設定画面で選ぶ | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 科目を作った時点で同じ組織にいる全員（作った管理者を含む）の学ぶ科目に入れる。ほかの組織の利用者には入れない。いらない人は設定画面で外せる
- 既存の科目を後から入れ直さない（外した科目は戻らない）。登録済みの人への一括の入れ直しもしない（Danger Ops にしない）
- 招待で後から入る人は登録の画面で選ぶので変えない（`backend/accounts/serializers.py` は除外）
  - 2026-12-10 implement で訂正: この確かめは誤りだった。後から加わる道は管理者の「メンバーを追加」の登録用リンク（`backend/accounts/registration_links.py:137`・`frontend/src/pages/PasskeySetup.tsx`）だけで、そこに科目を選ぶ欄は無い（選ぶ欄があった古い画面は I668 で撤去）。ユーザー判断（2026-12-10）: 生徒が登録の画面で学ぶ科目を選ぶ形を、別イシュー #744 で作る。I543 の範囲は変えない（`serializers.py`・登録用リンクは変えない）
- ひとりで使う人は `/signup` の登録で公式の組織の科目を全部入れる。これから足す分は「同じ組織の全員に入れる」でそのまま届き、公式の組織だけの特別な決まりは作らない
- 「まだ選んでいない科目があります」の案内は作らない（後に回す）
- 画面は変えない（UI の配置・文言の変更は無い）

Claude が決めた（技術的な選択と理由）:
- 処理の置き場所は `problems/services/user_subject_service.py`（学ぶ科目の書き換えの I494 のサービス）。ビュー・登録の処理は呼ぶだけ（規約 §6・§7。Fat View にしない）。シグナル（Subject の post_save）では入れない（規約 §7「シグナルに業務の処理を書かない」・呼び出しの流れが追えなくなる）
- 入れる相手は `subject.organization_id` の利用者全員で、有効・無効を問わない（無効の人に入れても読めないので害は無く、戻ったときに学べる。条件を増やさない）
- 組織の無い科目（組織の無い管理者が作ったもの）は誰にも入れない（R1。組織をまたぐ例外を作らない・C3）
- `granted_by`: 科目の作成は作った管理者、登録は `None`（登録の処理が入れた。招待の登録と同じ）
- キャッシュはまとめて消す（`delete_many` 1 回）。1 人ずつ消すと人数分の Redis の往復になる（R3）
- `ignore_conflicts=True`: 作ったばかりの科目に行は無いはずだが、同時の保存（I494 の置き換え）と重なっても一意の制約で落ちないため
- 登録で入れる処理は「ひとりで使う」の分岐でだけ呼ぶ（組織で使う人の新しい組織には科目が無く、呼ぶ意味が無い）
- 失敗の注入（例外を起こして科目だけが残らないことを確かめる）テストは作らない: 同じ `transaction.atomic()` の中に置くことは差分を読めば分かり、差し替えが要るテストは設計の歪みのしるし（plan-writing-rules 6）。壊れたデータが残らないことは、作成と行の追加を同じトランザクションに置く設計で守る
- E2E は新しく足さず、既存の TC-25 を直す（AC4 の画面の流れ）。AC1 の画面の流れ（管理者が作る → 候補に出る）は、組織 A に科目を作ると TC-27 の前提（`user_c` の 0 件）を崩すので E2E にせず、API の結合テスト（TC-01）と Claude の画面確認（手動 No.1）で確かめる
- 一覧 該当なし: 実装対象のファイル（`backend/problems/views.py`・`backend/accounts/signup.py`・`backend/problems/services/user_subject_service.py`・`backend/problems/signals.py`・`backend/core/cache_service.py`）に当たる行は無い。`FILE=-` の行（I224 F9・I223 B1〜B4）はハーネスの話でこのイシューと関係しないので残す

要件適合性・業務ロジック:
- 受け入れ条件はイシューの 6 つ＋「外せる」（設計確認メモの「いらない人は設定画面で外せる」を AC7 に書いた。今の画面のまま）。範囲を超える仕様は足していない
- マルチテナント: 入れる相手は科目の組織のメンバーだけ。組織はリクエストの値でなく `subject.organization_id`（作った管理者の組織）と `available_subjects(user)`（利用者の組織）で決める
- エッジケース: 組織の無い管理者（誰にも入れない・TC-05）・自分で外した科目（戻らない・TC-06）・公式の組織に科目が 0 件（登録で 0 件入る＝今と同じ・TC-08 の中で科目 0 の公式も確かめる）

セキュリティ:
- 新しい API・入力は無い。認可は今の `IsAuthenticated`＋`IsOrgAdmin`（`SubjectViewSet.get_permissions`）のまま
- 機密データ: ログは番号と件数だけ（メールアドレス・名前を出さない）
- OWASP: SQL は ORM だけ。XSS・CSRF に関わる変更は無い
- 依存の追加なし。bandit は MEDIUM 以上を直す（LOW は `# nosec` で抑える）・npm audit は high/critical を直す（どちらも今回は依存を変えない）

P3/P5/P8 影響なし: DB の構造の変更・外部 API・非同期処理・新しいインフラは無い（行が増えるだけ。トランザクションは上の 4 の修正アプローチに書いた）
P6 影響なし: 画面の変更は無い。性能（人数で増えないクエリの数）は R3・TC-07
P9 影響なし: 新しい個人情報を扱わない（学ぶ科目の行を同じ組織の中で増やすだけ・組織をまたがない）

Danger Ops: 無（既存の利用者への一括の更新はしない。本番の環境はまだ無い）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 「まだ選んでいない科目があります」の案内（旧案 C） | #746 | 幹を先に（I708）。設計確認メモで後に回すと決めた |
| 人数の多い組織での、科目を作るたびの行の数（人数×科目数）への対策 | #746 | 幹を先に（I708）。量の対策。今は小さい組織と公式の組織だけ |
| 登録用リンク（メンバーを追加）から後で加わる生徒が、登録の画面で学ぶ科目を選ぶ | #744 | 2026-12-10 ユーザー判断で別イシュー（実装中に、後から加わる人に科目を選ぶ場所が無いと分かった） |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 科目の作成で学ぶ科目に入るのは、科目の組織のメンバーだけ。ほかの組織の利用者と組織の無い利用者には入らない。組織の無い管理者が科目を作っても誰にも入らない（TC-02・TC-05。TC-05 は `None` の判定を外すと落ちる） |
| V2 | 2 | 読んで可 | 前に一覧を読んだ利用者に、作った科目が古いキャッシュで隠れない（TC-04 は LocMem のキャッシュを本当に通し、消す呼び出しを外すと落ちる） |
| V3 | 3 | 読んで可 | ひとりで使う人の登録で入るのは公式の組織の科目だけ。ほかの組織の科目・組織の無い科目は入らない（TC-09） |

## 計画変更記録
- 2026-12-10 implement: 計画書の記載: [TC-04 は `member_a` が先に一覧を読む → 作る → 読み直す] → 採った方法: 先に `member_a` に組織 A の科目を 1 つ持たせ、作る前にキャッシュに値が入っていることも確かめる — 理由: 学ぶ科目が 0 件の利用者はキャッシュに入らない作り（`get_user_selected_subjects` は空の一覧を保存しない）で、最初の形は消す呼び出しを外しても通った（偽の合格）。計画レビューのやり直し: 不要（テストの下準備の追記だけで、方式・範囲・受け入れ条件は変えない）
- 2026-12-10 implement: 計画書の記載: [招待で後から入る人は登録の画面で選ぶので変えない] → 採った方法: 事実を訂正し（後から加わる道の登録用リンクに選ぶ欄は無い）、後から加わる人の分は別イシュー #744 に回した（後に回す項目に 1 行） — 理由: /simplify の直す深さの点検役の指摘で分かった。ユーザーに聞き、「生徒が登録の画面で選ぶ形を別イシューで」と決まった。計画レビューのやり直し: 不要（I543 の範囲・方式・受け入れ条件は変えない）
- 2026-12-10 implement: /simplify で、1 人分のキャッシュの消し方を複数人分の関数を呼ぶ形にまとめ（`invalidate_user_subjects_cache_now_and_on_commit` は `invalidate_users_subjects_cache_now_and_on_commit([user.id])` を呼ぶ。使われなくなった `invalidate_user_subjects_cache` を消した）、計画に無い「空なら抜ける」分岐を消した — 理由: 同じ消し方が 2 か所に並んだため（動きは同じ）。計画レビューのやり直し: 不要

## レビュー結果
- [20261210_0142 判定: ✅ 完了](../../reviews/closed/I543_plan_review_20261210_0142.md)

## セキュリティレビュー結果

**実施日**: 2026-12-10

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | マルチテナント | 組織の無い管理者が作った科目（`organization=None`）の相手を `organization_id=None` で引くと、組織の無い利用者全員に入る | `subject.organization_id is None` なら何もしない（変更点 1）。TC-05 で確かめ、判定を外すと落ちることを確かめる |
| Medium | マルチテナント | 入れる相手・入れる科目の組織をリクエストの値から決めると、ほかの組織に入れられる | 相手は保存した科目の `organization_id`（`perform_create` が `request.user.organization_id` で決める。`SubjectSerializer` の `fields` に組織は無く、本文で組織を指定できない・`backend/problems/serializers.py:67`）、登録は `available_subjects(user)` だけで決める。TC-02・TC-09 |
| Low | 認証・認可 | ひとりで使う人（公式の組織の一般のメンバー）が科目を作れると、公式の組織の全員の学ぶ科目に科目を入れられる | 認可は今のまま `IsAuthenticated`＋`IsOrgAdmin`（`role == 'admin'`）。ひとりで使う人は `role='user'` なので 403（`backend/problems/views.py:35` の説明・I734 のテストで確かめ済み）。この判定を変えない |
| Low | 機密情報 | ログに利用者の情報が出る | ログは科目・組織の番号と件数だけ（変更点 1）。メールアドレス・名前・科目名を出さない |

入力検証: 新しい入力は無い（科目名の検証は今のシリアライザのまま）。OWASP: ORM だけで SQL を組み立てない・画面の変更は無い（XSS・CSRF の面は変わらない）。ファイル操作・外部通信・依存ライブラリ: なし。

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `POST /api/subjects/` | 組織 A の管理者 | 科目を作り、組織 B の利用者の学ぶ科目に入れようとする（本文に `organization` を足す） | 入るのは組織 A のメンバーだけ。本文の組織は無視される | Yes: TC-02（組織 B・組織の無い利用者の行が増えない） | No | なし | Medium |
| 2 | `POST /api/subjects/` | 組織の無い管理者 | 科目を作り、組織の無い利用者全員の学ぶ科目に入れる | 組織の無い科目は誰にも入らない | Yes: TC-05（失敗の注入つき） | No | なし | Medium |
| 3 | `POST /api/subjects/` | ひとりで使う人（公式の一般のメンバー） | 科目を作って公式の組織の全員に配る | 403 で断る（作れない） | No（I734 のテストで確かめ済みの今の認可で、変えない） | No | なし | Low |
| 4 | `POST /api/auth/signup/complete/` | 未認証（登録する人） | 「ひとりで使う」で登録し、ほかの組織の科目・組織の無い科目を自分の学ぶ科目に入れさせる | 入るのは公式の組織の科目だけ（`available_subjects`） | Yes: TC-09 | No | なし | Medium |
| 5 | `POST /api/subjects/` | 組織の管理者 | 何度も科目を作り、メンバーの学ぶ科目を増やし続ける | 同じ組織の中だけで、利用者は設定画面で外せる | No（同じ組織の管理者の正当な操作の範囲） | No | 量で困るときの対策は後に回す項目 | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 2件 | 3件 |
| Low     | 2件 | 2件 |

### 残余リスク処遇
（retro・2026-12-10）High 以上の残りは無い。
- 設計レビューの Medium 2 件・シナリオ 1・2・4: 対処どおり実装し、TC-02・TC-05・TC-09 で確かめた（TC-05 は失敗の注入で落ちることも確かめた）。残りなし
- 設計レビューの Low 2 件・シナリオ 3: 認可は変えず、ログは番号と件数だけ（コードレビューで確かめた）。残りなし
- シナリオ 5（量）: 同じ組織の中の正当な操作で、組織の分離は崩れない。量の対策は #746 に回した
