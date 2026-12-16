# I776 レビュー: クイズで問題の画像を押すと画面ごと落ちる（ImageModal のアイコンの読み込み）

## 変更概要
- 拡大の画面の閉じるアイコンと、問題のプレビューの正解の印のアイコンの読み込みを、まとめて名前で読む書き方にそろえ、画像を押すと画面ごと落ちる不具合を直す。同じ書き方を ESLint で止め、E2E の問題に画像を足して流れを E2E で固定する

## 変更点
- `frontend/src/components/ImageModal.tsx`・`frontend/src/components/ProblemPreview.tsx`: アイコンの読み込みを `import { Close as CloseIcon } from '@mui/icons-material'`・`import { CheckCircle as CheckCircleIcon } from '@mui/icons-material'` に直した
- `frontend/eslint.config.mjs`: `no-restricted-imports` で `@mui/icons-material/*` を error にした
- `backend/accounts/management/commands/seed_e2e.py`: E2E Quiz Subject の問題に問題の画像・解説の画像（240×160 の PNG）を 1 枚ずつ付ける `_seed_problem_images` を足した
- 新しいテスト: `backend/accounts/tests/test_I776_seed_e2e_images.py`（TC-01）・`e2e/tests/image-modal.spec.ts`（TC-02〜TC-04）

## 影響範囲
- Backend/Frontend/DB/Config: seed_e2e（E2E・開発のデータ）・ImageModal・ProblemPreview・ESLint の設定・E2E。DB の表の変更なし

## テスト結果
- 自動: CI（7d008ac0）全部成功（Backend Tests・Frontend・E2E Tests (Playwright)・Harness）。手元: pytest TC-01 passed（Red を確かめた）・E2E 2 passed（Red を確かめた・失敗の注入 TC-05 で落ちる）・ESLint の失敗の注入 TC-06 OK・typecheck・lint 成功
- 手動: No.1〜No.5 すべて Claude が Playwright MCP で OK（開発のサーバー・本番のビルドの両方）

## 計画との差分
- あり: 種の画像を 1×1 から 240×160 に、画像の行と中身を update_or_create に（計画変更記録 2026-12-15 implement。1×1 では閉じるボタンが隠れて押せない）

## ロールバック
- PR を revert する（計画書の 7）

## 振り返り

### かんたんなまとめ
**良かった点**
- 直す前に、開発のサーバー・本番のビルド・問題管理のプレビューの 3 か所で本当に落ちることを確かめてから直した（理由: イシューの見立て〔本番でも落ちるか・プレビューも落ちるか〕を推測のままにせず、直した結果と比べられた）
- 単体テストでは再現しないと先に見抜き、開発のサーバーで動く E2E と ESLint で同じ書き方を止めた（理由: 元に戻すと落ちることを実際に確かめられた）

**今回の問題への直接の対処**
- アイコンを 1 つずつのファイルから読む書き方を、まとめて名前で読む書き方に直した。画面のビルドを Vite に移したとき（I551）から、この書き方では部品の代わりに入れ物が渡り、描くときに画面ごと落ちていた。→ ESLint で同じ書き方をエラーにし、E2E で「押す → 開く → 閉じる」を固定した
- テスト用の画像が小さすぎて閉じるボタンが隠れた。E2E を流してすぐ分かった。→ 画像を 240×160 にした

**同じ問題を次回から防ぐ改善**
- ビルドの道具を移したとき、移行の注意点（CommonJS の読み方の変更）に当たる書き方がコードにあるかを確かめていなかった。テスト用データに画像も無かったので、数週間見つからなかった。→ 計画書の書き方の手順書に「大きな版上げ・入れ替えでは、移行の注意点ごとにコードを検索して当たる箇所を挙げる」を足す（#778）
- 本番のビルドを画面で確かめる方法が手順書に無かった。手探りで起こした入れ物が止まらずに 2 つ残った。frontend の開発のイメージは、入口のスクリプトの名前のせいで、渡したコマンドを無視する。→ 手順書に、時間が来たら自分で終わる確かめ方を足し、入口の名前を直す（#778）

### 詳細
**良かった点**
- 手順 1（未知リスク先行）で直す前の再現を 3 か所で確かめ、調査結果の 4・7 を実測で埋めた
- E2E の Red（2 件とも落ちる）→ Green → 失敗の注入（1 か所ずつ戻す）まで確かめた

**是正処置（Corrective）**
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 技術選択 | Vite 8（Rolldown）は `"type": "module"` の下で CommonJS の既定の読み込みに `module.exports` を渡す。1 つずつのファイルのアイコンは CommonJS | 名前の読み込みに直し、ESLint `no-restricted-imports` で止めた・E2E で固定した（このイシュー） |
| C2 | ドキュメント | 計画書 9 の画像の大きさが計画変更の後に直っていなかった（台帳 F4） | 計画書を直した（このイシュー） |

**予防処置（Preventive）**
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | スキル・規約 | 計画の事前調査に、依存の大きな版上げ・入れ替えのときに移行の注意点をコードと突き合わせるステップが無かった | 計画書の書き方の「事前調査」に「依存の大きな版上げ・入れ替え: 移行ガイドの破壊的変更を一覧にし、項目ごとにコードを検索して当たる箇所・直すか・確かめ方を調査結果に書く」を足す（I778・#778） | `docs/runbooks/plan-writing-rules.md`（plan-reviewer は grill-me で決める） |
| P2 | スキル・規約 | 画面の確かめの手順書が開発のサーバーだけを前提にし、本番のビルドの確かめ方が無かった。開発のイメージの入口が土台のイメージの入口を上書きしていた | 手順書に「本番のビルドを、時間が来たら自分で終わる形で開いて確かめる」手順を足し、入口のスクリプトの名前を直す（I778・#778） | `docs/runbooks/frontend-verify.md`・`frontend/Dockerfile.dev` |

**なぜを繰り返す原因分析（P1）**
- Why 1: なぜ数週間見つからなかったか → 画像を押す流れを通るテストが無く、ビルドとテストは通っていた
- Why 2: なぜ I551 で気づかなかったか → 移行の注意点に当たる書き方を、計画でもレビューでもコードと突き合わせていなかった
- Why 3: なぜ突き合わせなかったか → 計画の事前調査の手順に、大きな版上げ・入れ替えの項目が無く、「ビルドとテストが通る」で確かめを終えていた
- 根本原因: 計画書の書き方の「事前調査」に、依存の大きな版上げ・入れ替えで移行の注意点をコードと突き合わせるステップが無かった（このイシューに限らず、どの依存の版上げでも起こりうる → 予防処置）

**見送り**
- 種の画像が 1×1 で閉じるボタンが隠れた件: implement の中でその場で捕まり、手戻りは数分（4 問の 2 に当たる）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan-issue] テストは開発のサーバーで動く E2E にし、Vitest の単体テストは作らない — Vitest は依存の既定の読み込みで default を取り出すので再現しない（計画書の調査結果の 5）
- [plan-issue] 種の画像は今の E2E Quiz Subject の問題に足す — 新しい科目を足すと利用者 A の「すべて」で科目を選ぶダイアログが出て、今の quiz-session.spec.ts の前提が崩れる
- [plan-issue] `git push -u` の上流の設定が `.git/config` のロック（`config.lock` が残っている）で書けなかった。push は済んでいる。上流の設定は後の push で `--set-upstream` を付けずに `origin <ブランチ>` で渡す — ロックのファイルは別のワークツリーの作業のものかもしれず、消さない（ユーザーへの確認待ちのまま・記憶の I734）
- [implement] 種の画像を 240×160 にし、画像の行と中身を update_or_create にした — 1×1 では拡大の画面が 1px で開いて閉じるボタンが隠れ、E2E が時間切れになった（計画変更記録）
- [implement] /simplify の指摘で、PNG を手で組み立てる処理を依存にある Pillow に置き換え、E2E の「落ちていない」の確かめを関数 expectNoCrash にまとめ、重複した待ちを消した。深さの観点の「CJS の包みを 1 つずつのファイルから既定の読み込みで読む形の全般を止める（vite の alias・規約に 1 行）」は見送った — 今の frontend/src に当たる形はほかに無く（整理役の確かめ）、範囲を広げる直しになるため
- [implement] 本番のビルドの確かめのために docker compose run で preview のコンテナを起こした。入口の docker-entrypoint.sh が引数を無視して開発のサーバーを起こしたもの（ポート 4173）と、直す前のビルドの preview（ポート 4174）の 2 つが止まらずに残った（見張りが docker stop を止めるため、ユーザーに止めてもらう）。直した後のビルドの preview（4175）は timeout 900 で自分で終わる
- [review-gate] コードレビューは OK（RISK: NO・敵対的レビュー不要）。台帳の Low 4 件（F1〜F4）は止めない指摘として retro に回す — 止める条件（変えた行の再現のある Blocker・High・Medium）に当たらない
- [test-gate] gate-check の dirty はユーザーの手元のメモ（docs/proposals/simple_pattern_check_20261212.md）だけだったので、一時的に移して流し、すぐ戻した — 前のイシューと同じ扱い（メモは触らない）
- [test-gate] 画面の確かめの中で、消えた利用者の古いトークンの延長（POST /api/auth/refresh/）が 500（simplejwt の中の User.DoesNotExist）になるのを見つけた。このイシューの変更と関係しない前からの不具合なので NG にせず、retro で別のイシューにする — 401 で断るのが正しい振る舞い。E2E の種の作り直し・利用者の削除の後に開いたままの画面で起きる
- [retro] 台帳の残り: F1・F2・F3（seed_e2e の画像・Low・アプリ本体）→ #764 に同梱（seed_e2e を扱うレビューの残りのイシュー）。F4（計画書 9 の「1×1 の PNG」の書き違い・Low）→ このイシューで直した（記録の場所だけで済むため、一覧には回さない）
- [retro] 計画の後に回した項目: 閉じるボタンの読み上げの名前 → #770 に同梱（アクセシビリティのイシュー）
- [retro] test-gate で見た「消えた利用者のトークン延長の 500」→ 既存の #726 にコメント（同じ不具合が起票済み）
- [retro] 改善案「依存の大きな版上げで移行の注意点をコードと突き合わせる手順・本番のビルドを画面で確かめる手順・frontend の開発のイメージの入口」→ 起票 I778（#778）— 実害（中心の流れが数週間壊れたまま・入れ物が 2 つ残った）があり、同梱先が無い
- [retro] 見送り: 種の画像が 1×1 で閉じるボタンが隠れた件 — implement の中の E2E と画面の確かめでその場で捕まり、手戻りは数分だった
- [close] develop への追従は不要（BLOCKED＝承認待ち）・gate-check OK。#751 に「6 は I776 で直した」とコメントした（計画書 9 の引き継ぎ）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
