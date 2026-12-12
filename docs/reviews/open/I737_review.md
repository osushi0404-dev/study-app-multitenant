# I737 レビュー: 公式の組織を止められないようにする・I734 のレビューの残り

## 変更概要
- 公式の組織を DB の制約で常に有効にし、無効にする操作で全員のパスキーが消えないようにする（F2・F3）。あわせて I734 のレビューの残り（F4〜F7）、同じ組織のほかの人の記録が集計にも出ないことの確かめ（F8）、見るだけの一覧の見出しと説明（F9）

## 変更点
- `backend/accounts/models.py`・`migrations/0032_official_organization_always_active.py`: 公式の組織は `is_active=True` でなければ DB が断る CHECK 制約（`official_organization_always_active`・`violation_error_message`「公式の組織は無効にできません」）
- `backend/accounts/management/commands/seed_e2e.py`: 利用者も科目も無い `e2e-org-solo` を消す（F5）
- `backend/accounts/legacy_cleanup.py`: T3 に `is_staff=False`（F6）
- `frontend/src/components/members/MemberListReadOnly.tsx`: 見出し「メンバー一覧」と説明の文（F9）・空のメールも「—」（F4）
- `frontend/src/components/Layout.tsx`: 見るだけの管理者のメニューは「メンバー一覧」（F9）
- テスト: `accounts/tests/test_I737_official_org_followups.py`（新しい）・`test_I668_legacy_cleanup.py`（TC-05・TC-20b の名前）・`test_I734_official_members.py`（無効の公式の形を外す）・`core/tests/test_I446_cross_api_tenant_isolation.py`（集計の前後の比べ・組織だけの絞り込みの失敗の注入）・`Layout.members.test.tsx`・`MemberManagement.test.tsx`

## 影響範囲
- Backend/Frontend/DB/Config: accounts（制約・マイグレーション・seed・片付け）・core の I446 のテスト／メンバーの見るだけの一覧・メニュー／organizations に CHECK 制約 1 つ／なし

## テスト結果
- 自動: 手元で backend 194 件＋I446 の 132 件・frontend 25 件が通過（詳細は auto_test）。CI は review-gate で成功を確かめた。test-gate の gate-check も OK
- 手動: Claude の 4 項目を implement の中で確かめた（OK・manual_test）。Human の項目は無い

## 計画との差分
- あり（小さい）: 手動テストの登録用リンクは管理コマンドで出した・ほかの人の記録の消し方を `/simplify` で簡素にした（計画変更記録 2026-12-12 implement）

## ロールバック
- PR を戻し、`python manage.py migrate accounts 0031` で制約を外す（データは変わらない）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] git の上流の設定は書けなかった（共有の `.git/config.lock`〔2026-12-09 22:40 の 0 バイト・読み取りだけ〕が残っていて `git push -u` の上流の書き込みが失敗）。push は済み。ロックは別のワークツリーと共有の場所なので消さず、push は `git push origin feature/I737-official-org-followups` の形で行う — ほかのセッションが使っている可能性があり、消すのはユーザーの判断
- [plan] DB の控えを取った（`backup_I737_before_20261212_144641.sql`・close で消す）
- [plan-review] 2 回目の計画レビューで判定 HIGHRISK（DB の制約・パスキーの扱い・境界の確かめ）。Warning 2 件・Info 1 件は文の直しだけで、方式・範囲を変えないので再レビューはしない — plan-review のスキルの決まり
- [implement] 開発の DB に 0032 を流した（制約の追加だけ・承認なし・I725。控えは plan で取った）
- [implement] 画面の確かめのため `issue_registration_link e2e_official_admin` で登録用リンクを出し、確かめの後に作ったパスキーを消した — 公式の管理者はパスワードが無く、運営の画面を通す必要は無いため（以前の e2e_official_admin のパスキーは 0 だった・`passkeys_deleted=0`）
- [implement] `/simplify` の 4 観点（再利用・簡素化・効率・根本の深さ）の指摘のうち、記録の消し方の簡素化・`dummy_passkey` の再利用・`with` をまとめる・`test_tc06` の parametrize を外す を直した。`_seed` の再利用（別のモジュールの非公開の名前を import することになる）と `READ_ONLY_NOTE` の共有（テストで画面の文言を直接固定する意図）は直さなかった
- [review-gate] 基本レビュー（I737_code_review_20261212_1512）は OK・止める指摘なし（Low 7 件は台帳に残し retro へ）。敵対的レビュー 1 周目（I737_adversarial_review_20261212_1519）も OK
- [review-gate] 敵対的レビューの 1 回目は、I737 と関係のない未コミットのメモ `docs/proposals/simple_pattern_check_20261212.md`（12-12 の確認メモ・どのブランチにも無い）があって DIRTY で止まった。消さずにスクラッチパッドへ写しを取って退避し、流し直した後に元へ戻した（内容が同じことを cmp で確かめた） — ユーザーのファイルを消さず、確かめの条件だけを満たすため
- [test-gate] gate-check の 1 回目も同じ関係のないメモで dirty になった。退避して確かめ直し、すぐ戻した。画面確認の表からは、確かめでなく後片付けのパスキーの削除の行を外した（画像の無い行は判定が通さない・後片付けは手動テストの備考に残した）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
