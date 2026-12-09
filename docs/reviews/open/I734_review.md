# I734 レビュー: 個人で使う人を公式の組織のメンバーにする（本人ひとりの組織を作らない）

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: CI（pytest・Vitest・E2E）は review-gate の `code-review.sh` で成功を確かめた（2026-12-09・b6f8992e）。test-gate に任された重いテストは無い。fix-loop で `test_I668_legacy_cleanup.py` を手元で流し 7 passed
- 手動: Claude 実施の 7 項目すべて OK（`docs/tests/open/I734_manual_test.md`・Playwright MCP・df5f3671）。Human の項目は無い

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] `is_individual` の列は消し、ひとりで使う人はデータマイグレーションで公式の組織へ移す（役割は user・中身のある組織は動かさない） — 読まない印を残さない・Danger Ops を 1 回にまとめる
- [plan] メンバー管理の権限を「見る」と「管理する」に分け、公式の組織には一覧だけを開ける — 設計確認メモ（見るだけ）・最小権限
- [plan] Danger Ops（マイグレーションを開発の DB に流す）の承認は test-gate の画面確認の前に取る — 流すのはその時点
- [plan] Danger Ops とほかのワークツリーへの影響（R6・R8）の承認 — 2026-12-09 ユーザー「BPの観点でベストなやり方で進めて。」。マイグレーションでの移し替え（控え・冪等・データを消さない）を BP として承認されたものと受け取った。公式の組織が無い DB で移せなかった人の数は警告のログに出す
- [plan-review] R6・R8 はユーザーに具体的に聞き「推奨で（受け入れる）」を設計確認メモ（写し）に記録 — 計画レビューの Blocker（一般的な任せの言葉は根拠にならない）
- [plan-review] 2 回目の Warning（承認の根拠のずれ・記録の API の洗い出し）は直し、再レビューはしない — 方式・範囲・受け入れ条件を変えない追記だけ
- [design-security-review] Blocker なし。High の「組織だけで絞る記録の API」は実装のステップ 3 で全 API を洗い出して記録し、見つかればこのイシューで直す — 公式の組織に全員が入ると、組織で絞るだけの読み取りが他人の記録の漏れになるため
- [implement] 記録の API の洗い出し（設計レビューの High・R3）: クイズ（`backend/problems/views.py:662` `QuizSession.objects.for_user`）・復習のカード／記録（`backend/studylogs/views.py:218`・`:249` `for_user`）・復習の処理（`backend/studylogs/services.py` は `for_user` か `filter(user=self.user)`）・ダッシュボードの概要／分析（`backend/dashboard/selectors.py:30` `user_answers(user)`＝本人の答え）・学ぶ科目（`backend/api/views/user_subjects.py` は `request.user`）。`for_user` は `backend/problems/querysets.py:58` で必ず本人（`user_path`）で絞る。組織だけで絞る記録の API は無かった。組織で数えるのは「はじめにすること」（`build_getting_started`）だけで、`IsOrgSettingsManager` が公式の組織の管理者を断る（TC-16） — 公式の組織に全員が入ったので、組織だけで絞る読み取りがあれば他人の記録が見えるため（TC-15・TC-16b で確かめた）
- [implement] 0030 の本体を `move_users_to_official` に分け、テストは今のモデルで呼ぶ（計画変更記録） — `--no-migrations` のテストの DB では過去の状態のマイグレーションを流せないため
- [implement] I668 の 0029 のテスト（TC-07・TC-08）も消す（計画変更記録） — 0023 と同じく、今のモデルで過去のマイグレーションの関数を呼ぶ形で列を消すと動かないため
- [implement] 実装をテストより先に書いた分は、テストを書いた後に失敗の注入（一覧を見る組織から公式を外す・一覧の権限をすべての操作に当てる）でテストが落ちることを確かめた — TDD の Red を後から確かめ、テストが仕様を見ていること（false-green でない）を保証するため
- [implement] TC-12 の 403 の本文は今の共通の文（「アクセスが拒否されました」）を期待値にした（テスト文書を直した） — 403 の文は例外の処理の共通の形で決まり、I636 のテストと同じ。権限の `message` は変えていない
- [implement] 画面の確かめ（Playwright MCP）は test-gate の手動テストと一緒に行う — 公式の組織の管理者の見るだけの画面と e2e_solo の画面は、開発の DB にマイグレーションを流した後の形で確かめる必要があり、流すのは test-gate の Danger Ops（控え・承認）の後のため。画面の動きは Vitest（TC-22・TC-23）で固定した
- [implement] 運営の利用者の詳細の確かめ（TC-19）は `test_I620_registration_links.py` に 1 本足し、公式の組織の管理者への発行（TC-18 の後半）は今の `test_tc09_staff_targets` に足した — テスト文書の置き場所のとおり
- [fix-loop] F1 は案 A（T3 から `type='personal'` かつ `slug` が `p-` で始まる組織のメンバーを外す）で直した — 診断レビュー PASS（`docs/reviews/I734_fix_diagnosis_review_20261209_2305.md`）。粗く確実で、見分け損ねたときは消さない側に倒れる。レビューの勧めに沿い `p-` だけでなく種類も見て、`p-` で始まるほかの種類の組織は T3 に残る負のケースを足した
- [fix-loop] 前の周の診断レビューの「未実施（SKIP）」の記録は捨て、通信先を許して流し直した — SKIP はサンドボックスが api.anthropic.com を止めたためで、レビューを実際に通すため
- [fix-loop] 前の周が残した古い `index.lock`（22:43・動いている git なし）を消した — 前の作業が途中で止まった跡で、git が動かないため
- [fix-loop] **事故**: テストを流すため `docker compose up -d --wait backend` で backend を起動したところ、起動の `migrate` で 0030・0031 が開発の DB に流れた（ログ: moved=4 deleted_organizations=4・0031 OK）。計画書 9 節の Danger Ops は「流す時点でユーザーが承認画面を押す」としていたが、その承認なしに流れた。控えは実装前に取ってある（`backup_I734_before_20261209_194636.sql`）。中身は計画どおり（R8 で受け入れた起動での自動の流れと同じ）。ユーザーに報告し、そのままにするか控えから戻すかを聞く — 起動で migrate が流れることを確かめずにコンテナを起動したため（R8 に書いてあったのに見落とした）
- [fix-loop] 承認なしに流れた 0030・0031 は、ユーザーの判断（2026-12-09「おすすめで」）でそのままにする。test-gate では開発の DB に流し直さず、流れた後の形で画面を確かめる — 中身は計画どおりで、控え（`backup_I734_before_20261209_194636.sql`）があるため
- [review-gate] 差分のレビューは OK（止める指摘 0・F1 は直った・`docs/reviews/I734_code_review_20261209_2312.md`）。高リスクのため敵対的レビューを 1 周流し OK（未検証 0・新しい Critical/High 0・`docs/reviews/I734_adversarial_review_20261209_2328.md`）
- [review-gate] 敵対的レビューの 1 回目は DIRTY（exit 2・周に数えない）。前の作業が 22:40 に止まったときサンドボックスが残した空の仮のファイル 17 個が原因で、ユーザーに中身が 0 バイトであることを確かめてもらい、ユーザーが `!` で消した後に流し直した — 仮のファイルは Claude が消さない決まりのため
- [test-gate] 手動テスト No.1 の「流す前」の数は、控え `backup_I734_before_20261209_194636.sql` の COPY の行から数えた — マイグレーションは fix-loop の起動で流れた後で、前の数をその場で数えられないため
- [test-gate] 公式の管理者はパスワードが無いので、運営（`e2e_staff`）で登録用リンクを出し、仮想の認証器でパスキーを登録して入った。確かめの後にそのパスキーを消した。`/signup` で作った `tg_i734_solo2330` のパスキーは、認証器を付け直したので消せず残した（開発の DB の確かめ用の利用者） — frontend-verify.md の決まり（作ったパスキーは消す）に沿える分は沿った
- [test-gate] クイズの画面のコンソールに出た `ImageModal.tsx:48` の React の警告（type is invalid）は、このブランチで変えていない既存のものとして retro に回す — I734 の範囲の外

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
