# I760 レビュー: 組織の管理者が組織を解約する（根幹）

## 変更概要
- 組織の管理者が設定の画面から組織を解約し、組織とその中のすべてを消せるようにする（`DELETE /api/organization/`・設定の画面の「組織の解約」の欄）
- 退会の欄の「ほかに管理者がいない」ときの理由の文を、解約できる組織とできない組織で分ける。退会のロックを 1 回にする（I759 の F1）

## 変更点
- （implement で書く）

## 影響範囲
- Backend/Frontend/DB/Config: Backend は accounts（views・account_deletion・registration_links）とスキーマ。Frontend は設定の画面・AuthContext・organization.service・新しいフック。DB・Config の変更なし

## テスト結果
- 自動: CI（590467e9）で Backend・Frontend・E2E・ハーネスのテストが全部成功。手元では I760・I759・I757・I758・I678・I620・I446・I744 のテストと OpenAPI の契約のテストが通った（fix-loop の後 101 passed）。gate-check OK
- 手動: No.1〜No.7 を Claude が Playwright で確かめて全部 OK（implement の時点）。レビュー済みの HEAD でも No.1〜No.3（解約の流れ）を確かめ直して OK。人の手動テストは無い

## 計画との差分
- なし

## ロールバック
- PR を戻す（revert）。マイグレーションなし。開発の DB は控え `backup_I760_before_20261215_123813.sql` から戻せる

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 確認のダイアログの本文・確定のボタンの言葉（「解約する」）・失敗の文を、委任（2026-12-15「UI/UX 的に最適なものにして」）の範囲で決めた — 退会の欄と同じ部品・同じ形にそろえる
- [plan] 退会のロックは同じ組織の管理者の行も 1 回で取る形にした（R3）— 2 回目のロックをやめるのがいちばん単純に F1 の行き詰まりを無くせる
- [plan] `git push -u` の上流の設定が `.git/config` のロック（`config.lock`）で書けなかった。push はブランチ名を書いて行う — 返事待ちの `config.lock` には触らない
- [plan-review] 計画レビューの Warning 2 件（運営のいる組織の退会の案内・TC-01 のログインの期待）を計画とテスト文書に反映し、再レビューはしない — 方式・範囲・受け入れ条件を変えない追記だけ
- [design-security-review] Blocker 0 件。CASCADE がほかの組織の行に及ぶ形（RESTRICT の 500 を含む）は Low とし、TC-01 の数で守る — 今の作りでそうした行は作られず、起きても全部戻る側に倒れる
- [implement] ユーザーの依頼（2026-12-15）: スキーマの型を作る `npm --prefix tools/api-types ci` で registry.npmjs.org への通信の承認が出た。必須かを retro で検討し、必須でなければ承認なしにする案を出す — 道具が入っていれば ci を飛ばす案・通信先を許す設定（安全装置の変更なのでユーザーの判断）を比べる
- [implement] ユーザーの依頼（2026-12-15・2 件目）: 確かめ用の人を作る `docker compose exec -T backend python manage.py shell -c "…create_user(… password=…)"` が、見張りの「コンテナ内の操作に危ない語（password）」で承認になった。DB のデータの操作は承認なし（I725）なので、語の判定が要るかを retro で検討する
- [implement] /simplify: 直したのは 1 件（解約のログに `actor.organization_id` を使い、一時の変数を消した）。見送ったのは次のとおり — (1) 2 枚の欄のダイアログの組み立てを部品にまとめる・フックが `reauth` を返す形: 計画に無い新しい部品になり、今の写しは 15 行で直しやすい (2) 欄と設定の画面の `can_manage_members` の二重の判定: 計画 F4 で意図して二重にした (3) `problems/signals.py` の科目の割り当ての削除の後の処理が 1 行ずつ利用者を読む（解約で「人数 × 科目数」の問い合わせ）: 計画の外のファイルで前からある形。retro で後続に回すかを決める (4) 「解約できるか」の判定を 1 つの印にまとめる: R7 と後に回す項目（#673）の範囲 (5) 確かめ直しの共通の関数: 条件が外す操作と少し違い、今は 1 か所ずつ
- [implement] `Write` の道具がこの段階で使えなかったので、新しいファイルは `Edit`（空の元の文から作る）で作った — 中身は同じ
- [fix-loop] F1（登録の完了と解約の行き詰まり）は案 A（登録の完了で利用者の行をリンクの行より先にロックする）で直した — 発行・退会・外す・解約と同じ「利用者 → リンク」の順にそろい、前からある発行と完了の食い違いも無くなる。案 B（解約でリンクを先に取る）は発行と逆になり、案 C（行き詰まりをつかまえる）は継ぎ当てなので採らなかった（診断レビュー PASS）
- [fix-loop] 既存の I636 の同時使用のテストの失敗の注入（行の鍵を外す）は、新しい利用者の行の鍵も一緒に外す形に直した — 外さないと新しい鍵で一列になり、注入が効かなくなるため（確かめている中身は同じ）
- [review-gate] 敵対的レビューの前に、ユーザーのメモ docs/proposals/simple_pattern_check_20261212.md（未コミット）を一時の場所へ移し、終わってから元へ戻した — 作業ツリーの汚れ（DIRTY）で止まるため。中身は変えていない
- [test-gate] レビュー済みの HEAD では手動 No.1〜No.3 だけを確かめ直し、No.4〜No.7 は implement の時点の結果を使った — fix-loop と /simplify の差分は登録用リンクの完了のロックの順番と解約のログの引数だけで、No.4〜No.7 の画面と処理には触れないため
- [retro] 台帳の残り 0 件（F1 は fix-loop で直した）。計画の後に回した項目 5 件はすべて #673（check-plan-followups OK）
- [retro] ユーザーの 2 つの承認の質問（npm の置き場への通信・見張りの「password」の語）→ #766 に同梱（コメント済み）— 承認の見直しのイシューで、手順書・見張りの変更が要るため
- [retro] /simplify で見送った「解約できるかの判定の散らばり」「科目の割り当ての削除の問い合わせの多さ」→ #673 に同梱（コメント済み）
- [retro] ロックの順番の見落としを計画レビューの観点に足す案は見送り — コードレビューがその場で捕まえ、手戻りは 1 回だけ
- [retro] 残余リスク処遇: Low 5 件は受け入れ（計画書のセキュリティレビュー結果に記入）

## 振り返り

### かんたんなまとめ
**良かった点**
- 組織の解約の流れ（確認 → 本人確認 → 消す → ログイン画面）を、画面でも自動テストでも確かめてから渡せた（理由: 人の手動テストを残さず、Claude が全部確かめられた）
- 退会と解約の画面の流れを 1 つの部品にまとめ、退会のロックを 1 回にして、前のイシュー（I759）から引き継いだ行き詰まりを無くせた

**今回の問題への直接の対処**
- 登録用リンクで登録を終えるのと組織の解約が同時に起きると、行き詰まって片方が失敗しうる、とレビューで分かった。計画ではロックの順番を「利用者どうし」でしか考えておらず、一緒に消える登録用リンクの行を見落としていた。→ 登録を終える処理で、利用者の行をリンクの行より先に取るように直した（ほかの操作とも順番がそろう）

**後に回したもの**
- ユーザーから指摘のあった 2 つの承認の画面（npm の置き場への通信・「password」の語での見張りの確認）は、承認の見直しのイシュー #766 にまとめて入れた（理由: 手順書・見張りの変更なので、このイシューでは直せない）
- 「解約できるか」の判定が 4 か所に散らばっている点と、解約のときの問い合わせの多さは、解約の細部のイシュー #673 に入れた

**新しく足す改善: なし**
- ロックの順番の見落としは、今の流れのコードレビューでその場で捕まり、直しも 1 回で済んだので、新しい手順は足さない

### 詳細
#### 良かった点
- 手動テスト No.1〜7 を Playwright で全部 Claude が実施（人の分 0）。fix-loop の後もレビュー済みの HEAD で No.1〜3 を確かめ直した
- useSessionEndingAction で退会と解約の流れを共通化、_lock_withdrawal_rows の 1 回ロックで I759 F1 を解消

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 技術選択 | ロックの順番の検討が利用者の行どうしに限られ、CASCADE で消える行（登録用リンク）を先にロックする別の処理（登録の完了）との順番を見ていなかった | fix-loop で complete_link_registration が利用者の行 → リンクの行の順に取るよう修正（7330b7dc）・順番を確かめる TC と失敗の注入 |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | スキル・規約 | 承認の画面の判定（サンドボックスの通信の許可・見張りの危ない語）が I725 の「DB の操作は承認なし」とそろっていない | #766 に同梱（型の生成で ci を飛ばす条件・見張りの「password」の語の扱いの見直し） | docs/runbooks/common-commands.md・scripts/claude/hooks/pretooluse_guard.py・.claude/settings.json |

#### 見送り
- ロックの順番の見落としを計画レビューの観点に足す — 既存のコードレビューがその場で捕まえ、手戻りは fix-loop 1 回だけ（2.7 の問 2）。観点を足すと毎回の計画レビューが重くなる
- 敵対的レビューの前にユーザーのメモを移して戻す手間 — 既に知られた扱いで、手間は小さい
- implement 段階で write() が使えない — Edit で代わりにでき、実害なし
- [close] develop への追従は要らなかった（BLOCKED＝承認待ち）。gate-check OK。fix-loop の診断メモ（I760_fix_diagnosis_20261215_1310.md）は移す仕組みの対象外で、これまでのイシューと同じく docs/reviews/ に残した
- [close の後] ユーザーの依頼（「はい、いちばん下に移して枠も赤くして」）で、解約の欄を退会の欄のすぐ上に移し、枠を赤にする。記録を open に戻し、計画変更記録を書いて implement からやり直す — マージ前の BP の確認で Claude が勧め、ユーザーが UI を決めた。受け入れ条件・方式・範囲は変えないので計画レビューはやり直さない
- [implement（置き場所の変更）] /simplify: 直したのは 3 件（欄の部品のコメントから置き場所の説明を外す・画面の側の出し分けの理由をコメントに書く・TC-18 の待ちを解約の欄で待つ形にする）。見送り: (1) TC-18 を入れ物の隣の要素で比べる形 — Testing Library の ESLint が直接のノードの操作を禁じる (2) 退会の欄も赤い枠にする — 見た目の判断でユーザーの依頼の外（マージ依頼で伝える）
- [fix-loop] F2（TC-18 が見出しの無い欄の割り込みを見逃す）は案 A（差し替えの欄の印を文書の順に並べ、最後の 2 つを確かめる）で直した — 隣の要素を直接見る案はテストの ESLint の決まり（no-node-access）に反するため採らなかった（診断レビュー PASS）
- [test-gate（置き場所の変更の後）] 画面の確かめは implement の時点の結果を使った — その後の差分は TC-18 のテストとコメントだけで、画面の描画は変わらないため
- [retro（置き場所の変更の後）] 台帳の残り: F2 は fix-loop で直した（ほかに open なし）。新しい改善案: なし — 置き場所の見直しはマージ前の BP の確認で見つかり、その場で直せた。退会の欄も赤い枠にするかは見た目の判断なので、マージ依頼でユーザーに伝える（起票しない）
- [close（2 回目）] develop への追従は要らなかった・gate-check OK。PR の説明の置き場所の行を直した
- [close の後・2 回目] ユーザーの依頼（「UI/UX的に揃えたほうがいいなら揃えて」→ 揃えるのがよいと判断して報告 →「はい、1周延長して退会の欄も赤くして」）で、退会の欄の枠も赤にする。敵対的レビューはユーザーの承認で 1 周延長する（--round-limit 3）。記録を open に戻し、implement からやり直す
- [implement（退会の欄の赤い枠）] /simplify: 4 観点とも指摘なし。枠の色は単体テストで固定せず、画面の確かめで見た（MUI の見た目の値で、Testing Library の決まりでは直接のノードの操作になるため）
- [review-gate（延長の周）] 1 回目（I760_adversarial_review_20261215_1456.md）は exit 3: 観点 1 の報告の判定の行が引用の記号（> ）付きで書かれ、機械が読めなかった（終わり方「報告なし」・14 秒・最後のツール呼び出しは Grep）。本文は「反証失敗（新規指摘なし）」だが合格に数えず、決まりどおり 1 回だけやり直す（ROUNDS: 0 で周に数えない）
- [test-gate（退会の欄の赤い枠の後）] 画面の確かめは implement の時点の結果を使った — 確かめたコードと レビュー済みの HEAD で frontend・backend の差分が無いため
- [retro（退会の欄の赤い枠の後）] 台帳の残り 0 件。改善案: 敵対的レビューのレビュー役が判定の行を引用の記号つきで書き、読み取れなかった件は見送り — 決まり（報告の無い観点を合格に数えない）がその場で止め、1 回のやり直しで通った。続くようならレビュー役の出力の形の見直しとして起票する
- [close（3 回目）] develop への追従は要らなかった・gate-check OK。PR の説明に退会の欄の赤い枠を足した

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
STAGE_DONE: close NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
STAGE_DONE: close NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
