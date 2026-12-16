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

## 振り返り

### かんたんなまとめ
- 良かった点: 公式の組織を止めると全員のパスキーが消える問題を、画面や API の入口ごとに塞ぐのではなく、DB の決まり 1 つで止めた。どの入口から操作しても同じく断られる（理由: 塞ぎ漏れが起きない）
- 良かった点: 直す前に新しいテストが落ちることを確かめ、他人の記録が集計に混ざるかを調べるテストでは、わざと壊して落ちることも 1 つずつ確かめた（理由: 見かけだけ通るテストを防げた）
- 良かった点: 計画レビューの 1 回目で、テストの組み方が矛盾している点（組織の削除が連鎖して別の決まりにぶつかる）が見つかり、実装の前に直せた
- 今回の問題への直接の対処: レビューで止めなかった小さな指摘 7 件（片付けで運営も消える以前の穴・テストの名前・説明文の食い違いなど）は、まとめて #764 に起票した。急ぎではないので後に回す
- 同じ問題を次回から防ぐ改善: 今回は新しい仕組みを足さない。作業フォルダに関係のないメモが残っていて確かめが 2 回止まったが、その場で退避して戻すだけで済み、止め方自体は正しかったため

### 詳細
#### 良かった点
- F2 を DB の CHECK 制約（`official_organization_always_active`）で塞ぎ、F3（他の入口の確かめ）も同じ制約で解消した
- TDD の Red を全項目で確かめた（TC-01・TC-01c・TC-04a・TC-05・TC-10・TC-11）。I446 の前後比較は 2 種の失敗の注入で落ちることを確かめた
- plan-review 1 回目の BLOCKER（TC-01c の矛盾・false-green）を実装前に解消した
- design-security-review・基本レビュー・敵対的レビュー（1 周）とも OK

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | ベストプラクティス | 台帳の残り F1〜F7（個々の書き漏れ・F1 は I668 からの以前の穴・F4 は相手のモデルを手で並べた） | 後続 #764 に起票（優先度低） |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| （なし） | | | | |

#### 見送り
- 作業ツリーの関係のない未コミットのファイルで DIRTY: その場で捕まり手戻り無し（問 2）・判定は正しい
- 共有の `.git/config.lock`: 手戻り無し・消すかはユーザーの判断
- 残余リスク処遇（security-review）: 計画書の Low のみ。受け入れ（新しい後続は不要）。設計ルールへの昇格: 「状態を変えると副作用（データの削除）が走るモデルは、副作用を許さない状態を DB の制約で止める」は既存の plan-reviewer の観点（データを壊さない）の範囲で、足す観点は無い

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
- [retro] 台帳の残り 7 件（F1〜F7・すべて Low・再現なし・アプリ本体）は 1 件の後続 I764（#764・track:app・優先度低）にまとめた。F1→#764・F2→#764・F3→#764・F4→#764・F5→#764・F6→#764・F7→#764。判定の仕組み・SECURITY=yes に当たる行は無いので「最優先」は付けない
- [retro] 計画の後に回した項目は、check-plan-followups が exit 0（F10→#761・サービスの一時停止→#675。どちらも番号つき）
- [retro] 改善案「作業ツリーに残った関係のない未コミットのメモで、反証レビューと gate-check が止まった」は見送り — その場で捕まり、退避して戻すだけで手戻りが無かった（2.7 の問 2）。判定の止め方は正しい（作業ツリーの変化を比べられないため）。メモそのものの扱い（コミットするか・消すか）は close でユーザーに伝える
- [retro] 改善案「共有の `.git/config.lock` が残っていて上流を書けない」は見送り — push は名前を付けて流せば足り、手戻りが無い。ロックを消すかはユーザーの判断なので close で伝える
- [close] develop への追従は不要（BLOCKED＝承認待ち）。gate-check は、関係のないメモを一時的に退避して OK を確かめ、すぐ戻した
- [close] DB の控え `backup_I737_before_*.sql` を消す。確かめに作ったパスキーは implement で消し済み（e2e_official_admin のパスキー 0）
- [close] 共有の `.git/config.lock`（0 バイト・12-09）は消さずに残す — 別のワークツリーと共有の場所で、消すかはユーザーの判断

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
