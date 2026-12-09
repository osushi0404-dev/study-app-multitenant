# I734 レビュー: 個人で使う人を公式の組織のメンバーにする（本人ひとりの組織を作らない）

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動:
- 手動:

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

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
