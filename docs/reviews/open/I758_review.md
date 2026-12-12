# I758 レビュー: 組織の管理者がメンバーを管理者にする・メンバーに戻す

## 変更概要
- 組織の管理者が、メンバー管理の画面から、自分以外のメンバーを管理者にし、自分以外の管理者をメンバーに戻せるようにする（`PATCH /api/members/<pk>/role/`・本人確認つき）

## 変更点
- Backend: `PATCH /api/members/<pk>/role/`（`MemberViewSet.change_role`・`IsOrgMemberManager`＋`HasRecentReauth`・本文は `role` だけ〔`MemberRoleSerializer`〕・200 で変えた後の `Member`）。書き換えは新しい `accounts/member_management.py` の `change_role`。2 人の行のロックと確かめ直しを `lock_manageable_target` に移し、外す（`account_deletion.remove_member`・I757）と共通にした
- Backend: OpenAPI の契約に `/api/members/{id}/role/` を足し、`openapi.yaml`・`schema.d.ts` を作り直した。横断のテストの表に新しい経路を足した
- Frontend: 行に［管理者にする］／［メンバーに戻す］（確認のダイアログ → 本人確認 → 変更 → 知らせ・一覧の読み直し）。確認のダイアログは共通の `ConfirmActionButton` にし、［外す］（I757）も同じ部品を使う

## 影響範囲
- Backend/Frontend/DB/Config: Backend `accounts`（`MemberViewSet`・役割の入力・新しい `member_management.py`・`account_deletion.py`）・`core/openapi.py`／Frontend メンバー管理の画面／DB なし／Config なし

## テスト結果
- 自動: 手元で pytest 239 件・Vitest 38 件・build が通過（詳細は `docs/tests/open/I758_auto_test.md`。正は CI）
- 手動: 画面の確かめ No.1〜No.6 は implement で Claude が OK。test-gate でレビュー済みのコードの管理者にする・戻すを確かめ直して OK（`docs/tests/open/I758_manual_test.md`）。人の手動テストは無い
- test-gate: `gate-check.sh` OK（CI は review-gate で OK）

## 計画との差分
- あり: 確認のダイアログを共通の部品 `ConfirmActionButton.tsx` にし、`RemoveMemberAction.tsx` を包みに替えた（/simplify の指摘・振る舞いは同じ）。計画変更記録に書いた

## ロールバック
- PR を revert する。DB の変更は無い。変えた役割は残るので、戻したい人は revert の前に画面で戻す（開発の DB の控え `backup_I758_before_20261213_014520.sql`）

## 振り返り

### かんたんなまとめ
- 良かった点: 受け入れ条件 AC1〜AC7 をすべて満たした（pytest・Vitest・画面の確かめ）。計画レビューの指摘で、「同時に戻し合っても管理者が 0 人にならない」ことの確かめを、守りを外すと落ちる形で常に CI が流すテストにできた。役割の変更が「すぐに効く」ことも、変える前に作った本物のログインの印で確かめた
- 良かった点: 整理の段階で、［外す］（I757）とほぼ同じ確認のダイアログの写しを見つけ、共通の部品にした（今後のメンバーの操作で写しが増えない）
- 今回の問題への直接の対処: 新しいイシューは立てない。レビューの残り 4 件（どれも軽い）と、計画で後に回した 4 件は、管理者の管理の細部をまとめて扱う #669 に書き足した
- 次回から防ぐ改善: 新しいものは無し。2 回続けて起きた「手元の未コミットのメモで確かめの仕組みが止まる」「`.git/config` のロックで上流が設定できない」は、どちらもユーザーの返事待ちの手元のファイルが原因で、仕組みの穴ではない（close の報告で改めてお伝えする）

### 詳細
#### 良かった点
- AC1〜AC7 を満たした。TC-08b（`mock.patch` で確かめ直しを弱めると管理者が 0 人になる）を常設にし、TC-08 が見かけだけのテストでないことを CI で守る
- TC-02 は変える前に作った access トークンを使い回し、役割の変更が次の呼び出しから効くことを API の 200/403 で確かめた
- /simplify の 3 つの点検が同じ写しを指摘し、`ConfirmActionButton` に共通化した

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 成果（細部） | 幹を先に（I708）で、役割の変更の細部・レビューの Low 4 件を今回の範囲の外にした | #669 にコメントで同梱（計画の後に回す項目 4 件・F1〜F4・受け入れた Low の残余 3 件） |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| （なし） | — | — | — | — |

#### 見送り（4 問の判定）
- 手元の未コミットのメモ（`docs/proposals/simple_pattern_check_20261212.md`）で反証のレビューと gate-check が DIRTY で止まった（I757 に続き 2 回目）: 実害は数分の手戻りだけで、その場で捕まった（4 問の 2）。原因はユーザーの返事待ちのメモで、仕組みの穴ではない。メモの扱いをユーザーに決めてもらえば無くなる → close で改めて伝える
- push の後に `.git/config.lock` で上流が設定できない: 同じくユーザーの返事待ちのロックのファイル。`git push origin <ブランチ>` で困らない → close で改めて伝える
- 共通の確認ダイアログを計画の段階で見つけられなかった: /simplify がその場で捕まえ、手戻りは小さい（4 問の 2）
- 前に python を置いた複合のコマンドで docker が中で動いて失敗した（1 回）: 既知の決まり（I599）で、すぐに分けて流し直した（4 問の 2）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] ダイアログと知らせの文は、設計確認でユーザーが「UI/UX 的にベストなものに」と委ねた範囲として Claude が決めた（計画書 9 の表）— 確定したボタンの文言と I757 の文の形に合わせた
- [plan] push の後に上流の設定が `.git/config` のロック（`.git/config.lock` が残っている）で書けなかった。ロックのファイルは消さず、上流なしで進めた — 前から残っているロックで、扱いはユーザーの返事待ち（記憶）。push は `git push origin <ブランチ>` で行える
- [plan-review] Warning 2 件（TC-02 を本物の JWT に・TC-08 の失敗の注入を常設の TC-08b に）と手動の戻し方の Info を直した。応答を target_now から返す Info は採らない — 集計の注釈を持つのは target の側で、ロック後に書き換わる経路は無い
- [design-security-review] Blocker・High は無し。Low の残余（印の 5 分の使い回し・戻される前に受け付けた 1 件・戻された人が発行したリンク）は受け入れの候補として retro で処遇を決める — 今の資格情報の操作・I757 と同じ設計で、データの破壊・組織の越境に当たらない
- [implement] 確認のダイアログを共通の部品にした（計画変更記録）— /simplify の 3 つの点検が同じ写しを指摘。振る舞いは I757 の画面のテストと画面の確かめで同じことを確かめた
- [implement] /simplify の効率・テストの下準備の重なりの指摘は採らない（計画変更記録）— 計画で決めた応答の形・イシューごとのテストのファイルの形
- [implement] 画面の確かめに使った `e2e_user_c`（E2E の前提はメンバー）は、確かめの最後にメンバーに戻し、DB でも `user` を確かめた — E2E の前提を壊さない
- [review-gate] コードレビューは OK（Low 4 件は台帳に残し retro で振り分ける）。反証のレビューは 1 周で OK（V1〜V4 確認済み）
- [review-gate] 反証のレビューが手元の未コミットのメモ（`docs/proposals/simple_pattern_check_20261212.md`・前のイシューからの返事待ち）で DIRTY になったので、レビューの間だけスクラッチパッドへ移し、終わってから戻した — 消さずに作業ツリーを比べられる状態にするため（I757 と同じ扱い）
- [test-gate] gate-check が未コミットのメモで dirty になったので、レビューのときと同じくスクラッチパッドへ移して流した。メモは流れの最後（close の後）に戻す — この流れで作ったものでも実装の一部でもなく、ユーザーの返事待ちのメモ（消さない）
- [test-gate] 画面の確かめは、レビュー済みのコードで管理者にする・戻すを流し直し、No.4・No.6 は implement の結果を使った — /simplify の後の変更は確認のダイアログの部品だけで、その画面は 02:36 に確かめ済み
- [retro] 台帳の残り F1〜F4（どれも Low・再現なし・アプリ本体）→ #669 にコメントで同梱（一覧 0 件）
- [retro] 計画の後に回した項目 4 件 → すべて #669（コメントで同梱・check-plan-followups OK）
- [retro] 残余リスク（Low 3 件）は受け入れ、#669 に同梱。改善案の新規起票 0 件・予防処置 0 件（見送り 4 件の理由は「## 振り返り」）
- [close] develop への追従は不要（BLOCKED＝承認待ち）・gate-check OK。記録を closed へ移し、PR の説明を埋めた
- [close] 未コミットのメモ（`docs/proposals/simple_pattern_check_20261212.md`）はマージ依頼の後に元の場所へ戻す — ユーザーの返事待ちのメモで、このイシューではコミットしない
- [close→plan] マージの前にユーザーから「BP の観点（UI/UX を含む）で問題ないか」と聞かれ、「BP の観点でベストなやり方で進めて」と依頼された。横幅 1280 でリンクを発行中の行の［外す］が表の外に押し出されていることを画面で確かめた（`.evidence/I758/layout-1280.png`）ので、記録を open へ戻し、行の役割の変更と［外す］を［その他の操作］（⋮）のメニューにまとめる計画変更をした。あわせてレビューの F3 を直す。方式・受け入れ条件が変わるので計画レビューから通り直す — 知っている表示の崩れを残したままマージしないため。ほかの Low（F1・F2・F4）は #669 のまま
- [plan-review] 計画変更の後の計画レビュー: 2 回目は Blocker 1 件（後に回す項目の表の書き漏れ 3 件）→ 表に足して流し直し、3 回目は HIGHRISK（Warning 1 件は影響範囲の書き直しで済ませた）。高リスクなので設計のセキュリティレビューを通り直す
- [design-security-review] 計画変更は画面だけ（API・権限・入力は変えない）なので、追加のリスクは無しとし、計画書のセキュリティレビュー結果に追加の確かめを書いた
- [implement] 計画変更の実装: 行の役割の変更と［外す］を［その他の操作］（⋮）のメニューへ移し（部品は `git mv` で名前を変えた・消していない）、知らせを応答の役割で決めた。画面で確かめて、確定の後にフォーカスがページの本体へ落ちることを見つけ、処理の間はボタンでなくメニューの項目を押せなくした（TC-17・失敗の注入で落ちることを確かめた）。フォーカスを戻す自前の処理は MUI と同じことの写しだったので書かなかった。⋮ は行ごとに位置がそろうよう右端に置いた
- [implement] 画面のテスト（Vitest）: メンバー管理 34 件＋部品 6 件が通る・ESLint・型チェック・ビルドもきれい。TC-16（知らせ）・TC-17（処理の間のフォーカス）は直しを外すと落ちることを確かめた
- [review-gate] 計画変更の後のコードレビューは OK（Low の F5〜F7 は台帳に残す）・反証のレビューも 1 周で OK（通算 2 周目）。未コミットのメモは前と同じくスクラッチパッドへ移して流した
- [test-gate] 計画変更の後: gate-check OK。手動テストの No.2・No.3・No.5 の手順を ⋮ を通る形に書き直し（コードレビュー F7・記録の場所だけ）、レビュー済みのコードで ⋮ の流れを確かめ直した。人の手動テストは無い

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
STAGE_DONE: close NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
