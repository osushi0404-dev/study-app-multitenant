# I540 レビュー: 通常のクイズを最後まで解いたら結果のまとめを出す

## 変更概要
- 通常のクイズ・苦手を優先で最後の問題に答えたら「結果を見る」→ 回を終える →「クイズ完了！」の画面を出す
- 全問に答えた後に既出の問題を出し直す仕組みを無くす（サーバーは `quiz_complete` を返す）
- 完了の画面の正答率・不正解数を答えた数で出す

## 変更点
- backend: `get_next_problem` から既出の問題を出し直す部分と `is_review_mode` を削除。`next_problem` は全部答えた回で 200 `{quiz_complete, total_problems, completed_problems, correct_answers}`（今日の復習の `review_complete` と 1 つの分岐にまとめた）
- frontend: 答えた後のボタンをモードによらず出し、最後は「結果を見る」。`quiz_complete` を受けたら `/end/` を送って「クイズ完了！」。正答率・不正解数は答えた数から。出し直しの通知・トースト・「○周目」を削除。`useQuizDisplayStats` は周の計算を消して `problemNumber`・`totalProblems` を返す
- テスト: 新規 `backend/problems/tests/test_I540_quiz_complete.py`・`frontend/src/pages/__tests__/QuizSession.complete.test.tsx`・E2E 1 件。出し直しに頼る既存のテスト（I166・I466・I452・I078）を直した

## 影響範囲
- Backend/Frontend/DB/Config: Backend（`problems/services/quiz_service.py`・`problems/views.py`）・Frontend（`pages/QuizSession.tsx`・`hooks/useQuizDisplayStats.ts`・`types/quiz.ts`）・E2E。DB・Config なし

## テスト結果
- 自動: CI（pytest・Vitest・E2E）が 2e6f01c6 で成功（review-gate の `CI_WAIT: OK`）。決定論ゲートは無し。手元では実装中に関係するテストを流して合格
- 手動: Claude が Playwright MCP で No.1〜4 を確かめて全部 OK（画面確認 5 行・`check-frontend-evidence.sh`・`check-manual-test-executor.sh` 合格）。人の手動テストは無し

## 計画との差分
- あり（計画変更記録の 4 行）: R4 の #706 の文言を外した／I078 のテストも直した／`QuizCompleteResponse` 型を足さなかった／TC-15 を 15b に分けた・画面の確かめで見つけた 2 件を後に回す項目に足した。どれも方式・範囲・受け入れ条件は変えない

## 振り返り

### かんたんなまとめ
**良かった点**
- 直す前のコードでテストが落ちることを先に確かめてから直した（理由: テストが本当に不具合を捕まえることを確かめられた。サーバー 3 件・画面 6 件が直す前に落ちた）
- 設計の確認で「同じ問題をもう一度出す仕組み」を無くすと決めておいたので、計画と実装で迷いが無かった（理由: 正しく動いていない仕組みを直すか消すかを先に決めたため）
- 実際の画面を自分で操作して、結果の画面・スマホの幅・「もう一度挑戦」まで確かめた

**今回の問題への直接の対処**
- レビューで残った細かい指摘 2 件（結果の画面の数の出どころ・古いコメント）と、計画で後に回した 4 件（問題数が途中で変わったときのボタンの文言・途中で「終了」した回・スマホの幅のボタンの折り返し・画像の拡大の部品の警告）を、1 件の後続のイシュー #751 にまとめた。どれも結果を見る流れ（幹）を先に作るために後に回したもので、データは壊れない

**同じ問題を次回から防ぐ改善**
- 新しい決まりは足さない。今回の想定外（古いテストが消した仕組みに頼っていた・ファイルの改行の形が変わった）は、どちらも流れの中（手元のテスト・コードの整理の点検）でその場で見つかり、手戻りが無かったため

### 詳細
#### 良かった点
- TDD の Red を backend（TC-01・02・04）・frontend（TC-10〜13・15・16）で確かめてから Green にした
- grill-me で出し直しの扱い（価値判断）を先に確定し、plan-review は OK・Warning 1 件だけで通った
- Playwright MCP で No.1〜4 と 375px を確かめ、`/simplify` の後にも通し直した

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 成果（残り） | 幹を先に（I708）で細部を後に回した・レビュー F1/F2 は Low | #751 に F1・F2 と計画の後に回す項目 4 行をまとめて起票 |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| なし | — | — | 下の見送りを参照 | — |

#### 見送り（手順 2.7）
- 計画の「使い手の洗い出し」が値の名前の grep だけで、消した仕組みに動きで頼るテスト（`test_I078_is_correct_exposure.py`）と古いコメント（F2）を拾えなかった。5 Whys: なぜ漏れた → 名前で探した → 動き（全部答えた回でも問題が出る）に頼るテストは名前を含まない → 計画の事前調査は「名前・形の消費箇所」を探す決まりで、「振る舞いに頼る箇所」は関係するテストを流して見つける前提。→ 実装の最初に関係するテストを流した時点で 1 件落ちて直し、手戻りは無かった（2.7 の 2: 流れの中で捕まった）。決まりを足さない
- Python の文字列で書き直した 2 ファイルの改行が CRLF から LF に変わり、差分が全行になった。→ `/simplify` の点検がその場で見つけ、元に戻した（2.7 の 2）。`.gitattributes` で全体の改行をそろえる案は、全ファイルの差分を生むので割に合わない
- サンドボックスとワークツリーの守りで、パイプ付きの `git push`・`git branch --set-upstream-to`・複合のコマンドが止まり、単体のコマンドに分け直した。→ 手順書（`docs/runbooks/danger-ops.md`・`worktree.md`）に書かれた既知の動きで、数分の手間だけ（2.7 の 1: 実害なし）

## ロールバック
- PR の revert だけで戻る（DB・設定の変更なし）

## 自律判断の記録
- [plan] 終わりの判定をサーバーの応答 `quiz_complete`（200）にし、画面は今日の復習と同じ流れで回を終える — 開き直した回・問題数の増減でもサーバーの判定で正しく終わり、問題の無い科目の 404 と区別できるため
- [plan] 応答の鍵を `quiz_complete` にし、今日の復習の `review_complete` は変えない — 今日の復習の画面とテストを変えずに済むため
- [plan] 不正解数を「答えた数 − 正解数」にし、ラベルは変えない — 正答率の分母（答えた数）と数を合わせるため
- [plan] #471・#536 を待たずに進める — どちらも未着手で、衝突は後に入るほうが合わせれば足りるため
- [plan] ブランチの上流の設定（`git branch --set-upstream-to`）は見張りの許す形の一覧に無く止められた。push はブランチ名を明示して送る — 上流が無くても `git push origin <branch>` で送れるため
- [plan-review] 計画レビューの Warning（R4 の #706 の行き先が後に回す項目の表に無い）に、R4 から #706 の文言を外して対応した — 今は起きていない仮定の話で、行き先を約束しないため
- [implement] `/simplify` の指摘を反映: 終わりの応答（views.py）と回を終える処理（QuizSession.tsx）を 1 つにまとめた・画面の「問題 N / M」の M をフックから返して 1 か所で計算・テストの問題作りは `i466_data.make_problem` を使う・古いコメントを直した・`types/quiz.ts` と `useQuizDisplayStats.ts` の改行を元の CRLF に戻した — 重複と差分の膨らみを減らすため
- [implement] `/simplify` の指摘のうち見送り: 「結果を見る」の後に次の問題を 1 回求める往復を省く案・ボタンの文言をサーバーの応答から決める案（どちらも計画で決めた「終わりの判定はサーバーの応答」の設計を変えるため）／`NextProblem` に終わりの印を足す案（view の判定 1 か所で足り、docstring に決まりを書いたため）／正答率をサーバーの `accuracy` に寄せる案（サーバーは小数 2 桁で、画面の整数の表示と変わるため）／苦手を優先の最後の 1 回の余分な 2 クエリ（回に 1 度だけで、先に空を確かめると毎回 1 クエリ増えるため）
- [implement] 画面の確かめで、開発の画面のコンソールに `ImageModal.tsx:48` の「type is invalid」の警告を見つけた。今回変えていない部品で I540 の前から出るので、後に回す項目に入れた
- [review-gate] コードレビューは OK（RISK: NO・敵対的レビューは不要）。台帳の Low 2 件（F1: 完了の画面がサーバーの数でなく画面の session の数を使う・F2: submit_answer の古いコメント）は止める指摘でないので直さず、retro に回す — review-gate の決まり（止めない指摘は台帳に残し retro が振り分ける）
- [retro] 台帳の残り: F1・F2 → #751（どちらもアプリ本体の Low・再現なしで、スクリプトが後続イシュー行きと判定）。一覧（backlog）行きは 0 件
- [retro] 計画の後に回した項目 4 行（R1・途中の終了・スマホの幅のボタン・ImageModal の警告）→ すべて #751
- [retro] 改善案: 予防処置は無し。使い手の洗い出しの漏れ・改行の形の変化・サンドボックスの手間はどれも流れの中で捕まり手戻りが無かったので見送り（理由は「## 振り返り」の見送り）
- [close] develop への追従は不要（mergeStateStatus=BLOCKED・承認待ち）。gate-check OK。PR の説明は本文をファイルに書いて `--body-file` で更新した（`--body` の中のバッククォートでコマンドがサンドボックスの中に入り失敗したため）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
