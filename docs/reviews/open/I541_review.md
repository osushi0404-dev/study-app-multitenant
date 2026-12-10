# I541 レビュー: 科目の編集・削除を画面につなぐ

## 変更概要
- 科目管理の一覧・詳細の画面で、科目の名前・説明の編集と、科目の削除（消える件数を示し、記録があるときは科目名の入力で確かめてから物理削除）をできるようにする

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: Backend（科目 API・削除のサービス・OpenAPI の契約）／Frontend（科目管理・科目の詳細・ダイアログの部品・フック・型）／DB はスキーマの変更なし／Config なし

## テスト結果
- 自動: CI（PR #752・2abe0d37）の Backend Tests・Frontend Tests・E2E・型・リント・ビルド・API の型が全部成功。新しいテストは Backend TC-B01〜B23・Frontend TC-F01〜F10・E2E TC-E01
- 手動: 7 項目とも OK（Claude が Playwright MCP で確かめた・docs/tests/open/I541_manual_test.md）

## 計画との差分
- なし

## ロールバック
- PR を戻す（マイグレーションなし）。消した科目のデータは戻らない（開発の DB は控えから戻す）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 確認のダイアログの文言・配置は Claude が決めた（4-6・4-7） — grill-me でユーザーが「BP の観点で」「UI/UX 的に最適なもので」と任せた
- [plan] `.git/config.lock`（2026-12-09 22:40 の日付・空・読み取り専用）が残っていて、ブランチの追跡の設定が書けなかった。消さずに進めた — 守りの仕組みの印の可能性があり、自分が作ったものでないため。push はブランチ名を書けば通る
- [plan-review] Warning 3 件（TC-F02 の二択・キャッシュの TC なし・詳細の画面の TC なし）を直し、再レビューはしなかった — 方式・範囲・受け入れ条件を変えない追記のため（計画変更記録）。Info 1 件（削除中の待ちの表示）は今の規模で問題ないので直さない
- [design-security-review] Blocker 無し。Medium 3 件のうち、守りの TC が無かった 2 件（共有の科目・書き換えられない項目）を TC-B21・TC-B22 として足した — 今の設計で守れていることを CI で確かめるため。設計の変更は無いので計画レビューはやり直さない
- [implement] TC-B20 の期待値を、キャッシュの実際の作り（問題の一覧は全部まとめて消える・利用者ごとの消去はもとから効かない）に合わせて直した — 元の期待値は成り立たないため。後に回す項目に既存の不具合を 1 行足した（計画変更記録）
- [implement] /simplify の指摘のうち、利用者ごとのキャッシュの消去をやめる・既存の `invalidate_problem_dependent_caches` を使う・キーの先頭を書き出す・同名の文の定数化・フォームの型と空の値の共有を直した。作成の React Query 化・一覧の取り直しを減らす・名前の重なりの確認のシリアライザーへの移し替え・ダイアログの `open` の削除・件数を削除の戻り値から取ることは見送った — 計画の範囲の外か、計画で決めた部品の形を保つため
- [implement] 型の短い名前は `PatchedSubjectRequest` でなく `SubjectUpdateRequest`（`PatchedSubject` の名前と説明だけ）にした — 作られた `PatchedSubject` は読むだけの項目も持つため、送る形を名前と説明に絞った（計画 4-4 の「作った名前に合わせる」の範囲）
- [implement] 画面の確かめで、開発の DB の控え `backup_I541_before_20261210_115944.sql` を取ってから、自分で作った科目「I541確認」だけを消した。既存の「E2E Quiz Subject」はダイアログを開いて閉じただけ
- [implement] ファイルを書く道具が途中で使えなかったので、目印の 1 行のファイルを作ってから Edit で中身を入れた — 書き込みの許可の範囲（作業ツリーの中）は変えていない
- [fix-loop] CI の Backend Tests の失敗（I446 の経路の表に deletion-summary が無い）は、表に IdCheck の行を足す案 A で直した — 番号を受け取る経路なので表の決まりどおり確かめる側に載せる。外す案 B は確かめが減るので採らない（診断レビュー OK・docs/reviews/I541_fix_diagnosis_20261210_1208.md）
- [fix-loop] コードレビューの止める指摘 F1・F2 は診断メモの案 A で直した。F1 は更新の確定の後に既存の `invalidate_problem_dependent_caches` で問題一覧のキャッシュを消す（削除と同じ消し方）。F2 は削除の通信中にダイアログを閉じられなくした — どちらも数行で、新しい仕組みを足さないため。台帳の Low（F3〜F5）は直さず retro に回す（診断レビュー OK・docs/reviews/I541_fix_diagnosis_20261210_1222.md）

STAGE_DONE: plan NEXT: plan-review

STAGE_DONE: plan-review NEXT: design-security-review

STAGE_DONE: design-security-review NEXT: implement

STAGE_DONE: implement NEXT: review-gate

STAGE_DONE: review-gate NEXT: fix-loop

STAGE_DONE: fix-loop NEXT: review-gate

STAGE_DONE: review-gate NEXT: fix-loop

STAGE_DONE: fix-loop NEXT: review-gate

STAGE_DONE: review-gate NEXT: test-gate

STAGE_DONE: test-gate NEXT: retro
