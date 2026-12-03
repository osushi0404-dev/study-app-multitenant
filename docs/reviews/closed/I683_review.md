# I683 レビュー: 画面の Node.js を 26 に上げ、React Router を 7 に上げて本番の high の脆弱性を消す

## 変更概要
- 画面の Node.js を 18 から 26 に（CI・定期の監査・Docker）、`react-router-dom` を 6 から 7.18.7 に上げ、本番の画面に入る React Router の high の脆弱性を消す。Jest 27 が 7 系を読めるようにする設定を足し、規約 §16 と #551・#562 の範囲を直す

## 変更点
- `.github/workflows/ci.yml`（4 か所）・`.github/workflows/dependency-audit.yml`: `node-version` を '18' → '26'
- `frontend/Dockerfile`・`frontend/Dockerfile.dev`: 土台を `node:26-alpine@sha256:0b8e30…129f` に
- `frontend/package.json`・`package-lock.json`: `react-router-dom` `^7.18.7`（`react-router` 7.18.7・`cookie`・`set-cookie-parser` が入り、`@remix-run/router` が抜けた）。Jest の `moduleNameMapper`（`^react-router/dom$`）
- `frontend/src/setupTests.ts`: jsdom に無い `TextEncoder`・`TextDecoder` を補う
- `rules/react-coding-standards-integrated.md` §16: Node.js の行から Node.js 18 を外し、React Router の行を 7 に
- GitHub #551・#562 のタイトルと本文: 済んだ分を範囲から外した

## 影響範囲
- Backend/Frontend/DB/Config: Frontend（依存・Jest の設定）・Config（CI・Docker）・文書（規約 §16）

## テスト結果
- 自動: CI すべて合格（e41d8eb9・Frontend Type Check・Lint & Security・Tests 234 件・API Types・Backend 2 つ・Harness Tests・E2E）。1 回目は Harness Tests の 1 本が実時間の揺れで落ち、流し直しで合格（fix-loop）。手元で Node.js 26 の Docker の中の TC-01〜03 OK
- 手動: No.1〜7 すべて OK（実施者はすべて Claude）。監査の react-router 0 件・本番の Dockerfile は前からの理由だけで落ちる（develop と同じ）・開発の Docker が Node.js 26・画面の道筋（戻り先・移動・知らない道筋・守られたページ）が変わらない・#551・#562 の本文

## 計画との差分
- あり（小さい・計画変更記録）: `setupTests.ts` の補いを既存の Web Crypto の補いと同じ形にした・lock に React Router 7 の依存 2 つが入った

## ロールバック
- PR を revert する（DB・データの変更は無い）。#551・#562 の本文は GitHub の編集の履歴から戻す

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] Node.js は 26 にする（24 に下げない）— Node.js 26 の Docker の中で型チェック・Jest・組み立て・ESLint・API の型の道具が通った（計画書の調査結果 2）
- [plan] Jest のつなぎ（`moduleNameMapper`・`TextEncoder`）で 7 系を読ませる — Jest を上げる案・`react-router` の import に変える案は #551・#562 の範囲と重なる。つなぎは #551 で消える
- [plan] ワークフローの `node-version` の書き換えは、イシューの実装対象（ユーザーが選んだ範囲）として止めずに進める — 値だけに限り、権限・secrets・トリガーは変えない（計画書 V1）
- [plan] 新しい自動テストは足さない — 振る舞いを変えない版上げで、壊れたら既存の Jest・E2E が CI で落とす
- [plan-review] 1 回目の Blocker 2 件（TC-03 の合否の向き・後に回す項目の表の漏れ）を直してやり直し、2 回目で完了（高リスク: Yes・`.github/*` の変更）。2 回目の Warning 2 件はテスト文書だけ直し、やり直さない — 方式・範囲・受け入れ条件を変えないため
- [design-security-review] Blocker・High なし（Low 4 件・シナリオ Low 4 件）。新しい自動テストは足さず、V1〜V4 と手動 No.1・No.4 で確かめる — 画面の動き・認証・API を変えない版上げで、守りの要は版（V3）と差分の範囲（V1・V4）
- [implement] `setupTests.ts` の `TextEncoder` の補いは、同じファイルの Web Crypto の補いと同じ形（`globalThis`・無いときだけ）にした — 書き方をそろえ、将来 jsdom が持ったときに上書きしない（計画変更記録）
- [implement] lock は作業用の写しで `npm install --package-lock-only` で作り直し、差が `react-router`・`react-router-dom`・その依存（`cookie`・`set-cookie-parser`・抜けた `@remix-run/router`）だけであることを確かめてから入れた — 手元の `frontend/node_modules` は開発の Docker の保存領域で空のため
- [implement] `/simplify` は 4 人のレビュー役を立てず、4 つの観点を自分で見た（直す点なし）— 差分がコード 6 行と版の書き換えだけで、立てる手間に見合わない
- [implement] #551・#562 のタイトルと本文を、I683 で済んだ分（Node.js 26・React Router 6→7）を外す形に書き換えた。#551 には I683 のつなぎの設定を消すことを実装対象に足した — 受け入れ条件 4
- [fix-loop] CI の Harness Tests（`test_i202_ledger_cleanup.sh` の L6 通し・W4）の失敗は、I683 の変更によらない実時間の揺れと判断し、コードを変えずに CI を流し直す — 手元の同じコミットで合格・I683 はハーネスのスクリプトに触れない・同じ種類の揺れが一覧（I210 F2・F3）にある。落ちたジョブだけの流し直しは App の権限が無く使えないので、review-gate の push で全体を流し直す（診断レビュー PASS）
- [review-gate] CI は流し直しで全部合格（Harness Tests を含む）。基本レビュー OK（止める指摘なし・台帳は Low 3 件で retro へ）、敵対的レビュー 1 周目 OK（V1〜V4 確認済み・未検証 0）→ test-gate へ
- [test-gate] 手動 No.5 の「コンソールに error が無い」は、開発用サーバーの自動再読み込みの接続（`ws://localhost:3000/ws`）のエラーが出たが OK とした — ワークツリーの画面のポート（3030）と開発用サーバーの既定の違いによる前からのもので（Node.js 18 のころの I431・I446 の記録にもある）、道筋・React Router によるエラーではない
- [test-gate] 確かめ用の利用者が DB にいなかったので、決まりどおりユーザーに `seed_e2e` を頼み、流してもらってから続けた
- [retro] 台帳の残り F1・F2・F3（どれも Low・再現なし・アプリ本体）→ #551 にコメントで同梱（ビルドの土台を移すときに片付く。F1 は Jest のつなぎの設定・F2 は本番の Dockerfile の `--only=production`・F3 は `@types/node` の版）
- [retro] 計画書 8 の R2 の処遇の欄を「受け入れ」だけに直した — 欄に説明を足していたため振り分けのスクリプトが受け入れと読めなかった（記録の場所の直し）。F1 はアプリ本体なので、読めても後続に回る
- [retro] 計画の後に回した項目 5 行はすべて行き先あり（#551・#562）。`check-plan-followups.sh` exit 0
- [retro] 改善案: (1) PR の CI が作られないまま CI 待ちが上限まで待つ → #438 に同梱 (2) ハーネスのテストの実時間の揺れ → #442 に同梱 (3) つないだ形で流したスクリプトがサンドボックスの中で動き診断レビューが SKIP → #613 に発生の記録 (4) 確かめ用の利用者がいない → 見送り（決まりどおりユーザーに頼んで 1 往復で済んだ・#643 に seed_e2e の話がある）(5) 計画レビューの TC の合否の向き → 見送り（計画レビューがその場で捕まえた）(6) 開発用サーバーの自動再読み込みの接続のエラー → 見送り（#644 に登録済み）
- [close] develop への追従は不要（mergeStateStatus=BLOCKED・承認待ちだけ）。gate-check OK（レビュー済みの後は記録の場所だけ）
- [close] fix-loop の診断メモ `docs/reviews/I683_fix_diagnosis_20261203_0915.md` は close の回収の形（`_review_` を含む名前）に当たらないので、決まりどおり `docs/reviews/` に残した

## 振り返り

### かんたんなまとめ

**良かった点**
- 計画を書く前に、Node.js 26 の入れ物の中で型チェック・テスト・組み立てを実際に流した。そのため「26 で動くか分からない」という一番の不安を、実装の前に消せた（理由: 動かなかったときに計画を作り直す手戻りが無かった）
- 画面のコードを 1 行も変えずに React Router を上げられた。前もって、変わる点（相対パスの解き方・移動の待たせ方）が今の画面に当たらないことを確かめていた
- 画面の確かめで、ログイン後に元のページへ戻ること・管理者だけの画面に入れないことまで見て、どれも前と同じだった

**今回の問題への直接の対処**
- レビューの残りの軽い指摘 3 件（テストのつなぎの設定・本番用の組み立ての古い書き方・Node.js の型の版）は、どれも画面の組み立ての土台を移す #551 で片付くので、#551 に書き足した
- 計画書のリスクの表で、受け入れたリスクの欄に説明を書き足していたため、振り分けの仕組みが読めなかった。欄を決まりの形に直した

**同じ問題を次回から防ぐ改善**
- PR を作っても CI がまったく始まらず、待つ仕組みが 14 分ほど気づかずに待ち続けた。待つ仕組みが「まだ終わっていない」と「そもそも始まっていない」を区別していないため。→ 始まっていないときは早めに止めて送り直しを案内する案を、CI 待ちを直すイシュー #438 に書き足した
- ハーネスのテストの 1 本が、CI の機械が遅いときだけ落ちた。テストが実際の時間（5 秒など）で待つ作りのため。→ テストを速くするイシュー #442 に、同時に流す前に時間に頼る待ちを無くす案を書き足した
- 診断レビューを別のコマンドとつないで流したため、レビューが動かずに素通りしかけた。すでに #613 で扱っている問題なので、起きた記録だけを足した

### 詳細

#### 良かった点
- 計画前のスパイク（Node.js 26 の Docker で tsc・Jest・build・ESLint・api-types）で未知リスクを先に潰した
- React Router 6→7 の future flag ごとの当たり方を調査結果に残し、画面のコードの変更を 0 にした
- 画面の確かめで戻り先・移動・知らない道筋・守られたページを Playwright MCP で確認

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | ベストプラクティス | 台帳 F1〜F3 はビルドの土台（Jest・本番の Dockerfile・型定義）の話で、このイシューの範囲外 | #551 にコメントで同梱 |
| C2 | ドキュメント | 計画書 8 の処遇の欄に説明を書き足し、`code-review.sh --route` が受け入れと読めなかった | 欄を「受け入れ」だけに直した（記録の場所） |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | 予期しない問題 | CI 待ちが「ジョブが未完了」と「実行が作られていない」を区別しない | CI 待ちに「push から一定時間たっても最新のコミットに実行が 0 件なら別の理由で止める」を足す（#438 に同梱） | `scripts/claude/code-review.sh`・`.claude/skills/review-gate/SKILL.md` |
| P2 | 予期しない問題 | ハーネスのテストが偽の CI を実時間の上限で待ち、CI の混み具合で揺れる | 同時に流す前に、実時間に頼る待ちを無くす（#442 に同梱） | `scripts/claude/tests/test_i202_ledger_cleanup.sh` |

#### 5 Whys: CI が始まらないのに待ち続けた
- 理想: review-gate の CI 待ちが、実行が作られていないことを数分で見分けて止める
- Why 1: CI 待ちは「未完了のジョブ」を数えるだけで、ジョブの元になる実行が無い状態も「未完了」に数えた
- Why 2: 実行が作られないこと（GitHub 側の取りこぼし）を想定した分岐が無かった
- Why 3: 今までは PR を作れば必ず実行が作られていたため、待ちの判定は終わり方（成功・失敗・時間切れ）だけを決めていた
- 根本原因: CI 待ちの判定に「始まっていない」の状態が無い（一般化できる・予防処置）

#### 見送り
- 確かめ用の利用者がいなかった: 決まりどおりユーザーに頼み、1 往復で済んだ。#643 に seed_e2e の話がある
- 計画レビューの TC の合否の向き: 計画レビューがその場で捕まえ、手戻りは小さい
- 開発用サーバーの自動再読み込みの接続のエラー: #644 に登録済み

#### 残余リスク処遇（design-security-review）
- 設計 Low 4 件・シナリオ Low 4 件はどれも V1〜V4 と手動 No.1・No.4〜6 で確かめ済みで、残る不確かさは「将来のコードが外の値を移動先に使う」こと（規約 §11 とレビューで見る）。新しいイシューにしない

#### 設計ルール昇格
- 今回のセキュリティのレビューで新しい種類の問題は見つからなかった（版上げと CI の値の書き換えだけ）。昇格なし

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
