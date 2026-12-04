# I551 レビュー: 画面のビルドとテストの土台を Vite・Vitest に移す

## 変更概要
- 画面の組み立てを Create React App から Vite 8 に、テストを Jest から Vitest 5（user-event 14）に、ESLint を 10 に移した。依存の監査（開発の道具を含む high 以上）は 0 件

## 変更点
- `frontend/package.json`・lock: react-scripts を外し、Vite・Vitest・ESLint 10 ほかを devDependencies に。`"type": "module"`
- `frontend/vite.config.ts`（開発のサーバー・代理・許す host・テストの設定）・`frontend/eslint.config.mjs`（CRA の規則を移した）・`frontend/index.html` を直下へ・`src/vite-env.d.ts`
- 環境変数を `REACT_APP_` → `VITE_`（`import.meta.env`）。`docker-compose.yml` の画面の環境変数
- テスト 33 ファイルを `vi.*`・`userEvent.setup()` に
- 本番の Dockerfile を `npm ci` に・`.dockerignore` を足す・開発の起動の台本のキャッシュの場所
- CI: テストを Vitest に・監査を `--audit-level=high` に・ジョブ `Frontend Production Build` を足す。`test_i109_dependency_audit.sh`・`test_fix_review.sh` を合わせる
- 手順書・スキル（implement・fix-loop・test-gate）・規約 §16・README

## 影響範囲
- Backend/Frontend/DB/Config: Backend・DB なし。Frontend（組み立て・テスト・環境変数の名前）。Config（Docker・CI）。手元の `.env.local` などに `REACT_APP_` の名前で置いた値は名前を変えないと効かない。開発の Docker は `--renew-anon-volumes` で作り直す

## テスト結果
- 自動: TC-01〜TC-05 OK（TC-05 は失敗の注入 a・b も確かめた）。CI 9 ジョブすべて成功（Vitest 33 ファイル・234 件・新しいジョブ Frontend Production Build を含む）。CI の Harness Tests の 1 回目の失敗（test_fix_review.sh の語）は fix-loop で直した
- 手動: No.1〜7 すべて OK（全部 Claude。人の手動テストは無し）。E2E は手順書の上書きを重ねて 22 passed

## 計画との差分
- あり（小さい）: `"type": "module"` の追加・MemberManagement のクリップボードの差し替え方・監査のテストのジョブの取り出し方（計画変更記録 2026-12-04 implement）。/simplify で `process` を ESLint で止める規則を足した。fix-loop で `test_fix_review.sh` の語を直した（計画の消費箇所の漏れ）

## ロールバック
- この PR を revert する。開発の Docker は `docker compose up -d --build --renew-anon-volumes` で前の部品に作り直す（データに触れない）

## 振り返り

### かんたんなまとめ

#### 良かった点
- 計画の前に別の場所で移行を試したので、型チェック・テスト・監査 0 件が最初からほぼそのまま通った（理由: 版の組み合わせと規則の名前の変化を、計画の段階でつかめたため）
- テストの道具の入れ替えで落ちた 14 件（クリップボード）を、確かめる中身を変えずに直せた
- 見直しの手順（/simplify）で、Vite では効かない `process.env` の読み方を ESLint で止める守りを足せた（移行で消えた守りの補い）

#### 今回の問題への直接の対処
- CI のハーネスのテストが 1 件落ちた。fix-loop の手順の「Jest」を「Vitest」に直したのに、その語を確かめるテストを直す対象に挙げていなかったため。→ テストの語を「Vitest」にした（確かめの数と、壊すと落ちる確かめはそのまま）
- 組み立ての大きさの警告・`index.html` の参照切れ・テストのモックの後片付け・開発だけの出力の条件は、道具の入れ替えの範囲外として #693 にまとめた。テスト用の型の宣言を本番の型チェックから分ける件は、TypeScript を上げる #560 に同梱した

#### 同じ問題を次回から防ぐ改善
- 新しい決まりは足さない。語の書き換えを読むテストを探す決まり（計画の書き方の「消費箇所の全件列挙」）はすでにあり、今回の漏れは CI がすぐ見つけて 1 回の直しで済んだため（手順を足すと毎回の重さが増える分に見合わない）

### 詳細版

#### 良かった点
- 計画前の写しでの試し（spike）で、ESLint 10 と各プラグインの対応・規則の改名・TypeScript 4.9 での型チェック・監査 0 件を確かめてあった
- user-event 14 のクリップボードの読み取り専用の代わりの物を、`setup()` の後の `vi.spyOn` で扱い、確かめる中身を保った
- /simplify の高さの観点で、`no-undef` が切れている TypeScript でも `process` を止める規則を足した（標準入力で止まるのを確かめた）

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 予期しない問題 | スキルの語を読むハーネスのテスト（test_fix_review.sh:157）を消費箇所に挙げていなかった | 語を Vitest にした（fix-loop・診断メモ I551_fix_diagnosis_20261204_1233.md） |
| C2 | 技術選択 | 道具の入れ替えの範囲外として後に回した 2 項目とレビューの Low（F1・F3・F4） | #693 に起票 |
| C3 | 技術選択 | TypeScript 4.9 で tsconfig を分けられず、`vitest/globals` を本番の型チェックが読む（F2） | #560 に同梱のコメント |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| （なし） | | | | |

#### 5 Whys: スキルの語を読むテストの直し漏れ
- Why 1: CI の Harness Tests が落ちたのは、test_fix_review.sh が fix-loop の手順に「Jest」の語を求めていたから
- Why 2: 計画の消費箇所の一覧に、そのテストが無かったから
- Why 3: 計画の grep が、ワークフローのコマンド（監査の行）を読むテストには向いていたが、スキルの文の語を読むテストには向いていなかったから
- 根本原因: 計画の「消費箇所の全件列挙」で、書き換える語を `scripts/claude/tests/` の中まで grep する徹底が足りなかった（決まり自体はある）
- 一般化: 他のイシューでも起こりうるが、CI の Harness Tests が必ず捕まえ、直しは 1 回で済む。2.7 の 4 問: 実害は 1 回の手戻り（小）・既存の流れ（CI）がその場で捕まえた・決定論のチェックは既にある → 見送り

### 見送り
- 予防の決まりの追加（上の 5 Whys）: 既存の決まりと CI で足りる
- /simplify で見送った CI の Docker の層のキャッシュ: ジョブは 36 秒で、外部の action を足すほどの損失が無い
- /simplify で見送った組み立ての中の型チェックの重複: 組み立て自体が型の誤りを止める形を保つ
- /simplify で見送った `confusing-browser-globals` を依存にする件: 2022 年から変わらない一覧で、依存を増やす利点が小さい
- /simplify で見送った `api.ts` の基点と時間切れの重複: もとからある重複で、この移行と関係しない

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] ESLint は 10 系にし、10 に対応をうたわない `react`・`jsx-a11y`・`jest` の規則（40 個）は #517・#560 に回す — 9 系は保守が終わっていて、規約 §0 は公式が対応をうたう組み合わせを求めるため
- [plan] CI と定期の監査から `--omit=dev` も外す — 移行の後は組み立ての道具が devDependencies にあり、受け入れ条件（全部で 0 件）と範囲をそろえるため（強める向き）
- [plan] `@testing-library/react` を 16、`@types/node` を 24 にする — user-event 14 と同じ dom 10 にそろえ、TypeScript 4.9 で型チェックが通る組み合わせにするため（写しで確かめた）
- [plan] CI の変更（テストの手順・監査の水準・本番の組み立てのジョブ）は、イシューの実装対象と grill-me の決定の範囲の承認に当たるとみなし、この 3 つだけにする — 「止めて聞く条件」2 の GitHub Actions の変更の扱い（I683 と同じ）
- [plan-review] 2 回続けて BLOCKER だったが止めずに 3 回目を流す — 1 回目（監査の条件のテストの漏れ）と 2 回目（No.3 の確かめ方）は別の指摘で、どちらも計画を直して解消でき、範囲を広げずに済んだため（止める条件 3 に当たらない）
- [implement] テストの道具の入れ替え（Jest → Vitest）と依存のファイルの変更は承認済みとして進める — イシューの目的そのもので、ユーザーが `/grill-me` の回答と `/plan-issue I551` でこの範囲を決めたため
- [implement] package.json に `"type": "module"` を足す — Vite の設定を ES モジュールとして読ませる標準の形で、組み立ての警告が消える。画面のフォルダに CommonJS のファイルは無い
- [implement] MemberManagement のテストのクリップボードは `userEvent.setup()` の後に `vi.spyOn` で差し替える — user-event 14 が読み取り専用の代わりの物を置くため（前の差し替え方は 14 件が落ちた）
- [implement] 古くなった「CRA の resetMocks」の注記 5 か所を、道具に依らない文に直す（コードは変えない） — Vitest では当てはまらない説明が残ると読み手を誤らせるため
- [implement] 組み立ての「500 kB を超える塊」の警告はこのイシューでは直さない — 画面の大きさは CRA のときと同じ（約 1.5 MB）で、分割は道具の入れ替えの範囲外のため。振り返りで行き先を決める
- [implement] /simplify で直したもの: vi.mock の `__esModule: true`（23 か所・Vitest では意味が無い）を消す・Statistics のスパイを変数で持つ・`vite-env.d.ts` の `ImportMeta` の重複を消す・巻き上げの注記を直す・`.dockerignore` に `.claude` を足す・監査のテストのジョブの取り出しを test_i204 と同じ yaml の読み方にする・画面のコードで `process` を ESLint で止める（TypeScript では no-undef が切れているので `no-restricted-globals` に足す。標準入力で止まるのを確かめた） — 意図した動きを変えない整理と、移行で消えた守りの補い
- [implement] /simplify で直さないもの: モックの型の付け方を `vi.mocked` にそろえる（約 70 か所）・`react-router-dom` の差し替えの共通化・`userEvent.setup()` の共通の描画の補助・`clearMocks`/`mockReset` の設定（計画の「`mockReset` を設定しない」判断どおり）・`confusing-browser-globals` を依存に足す・CI の Docker の層のキャッシュ（計画の「docker build だけ」の範囲外）・組み立ての中の型チェックの重複（組み立て自体が型の誤りを止める形を保つ）・`api.ts` の基点と時間切れの重複（もとからある） — 範囲を大きく広げる書き換え、または計画で決めたことに反するため。振り返りで行き先を決める
- [fix-loop] CI の Harness Tests の失敗（test_fix_review.sh の TC-23 が fix-loop の手順に「Jest」の語を求めていた）は案 A（確かめの語を Vitest にする）で直す — 確かめの数と反証を保ったまま、手順の実態にそろえる最小の直し。道具に依らない形（案 B）は退行を見逃すので採らない
- [test-gate] 手元の E2E（No.6）は 1 回目の 5 件の失敗を、手順書の既知の落とし穴（e2e の origin とログインの回数の制限）として上書きのファイルを重ねて流し直し、22 passed で OK とした — 1 回目も画面は http://frontend:3000 で開けており（17 passed）、この変更の受け入れ条件（host の許可）に関わる失敗ではない。CI の E2E も成功
- [retro] 台帳の残り: F1・F3・F4 → #693（起票）・F2 → #560（同梱のコメント）。一覧（docs/reviews/backlog/I551.md）に回す行は 0 件 — スクリプトの振り分けどおり（どれもアプリ本体の Low・再現なし）。判定の仕組み・SECURITY=yes の行は無いので「最優先」は付けない
- [retro] 計画の後に回した項目: 分割の読み込み → #693・`index.html` のアイコン → #693（同じイシューにまとめた）。#517・#560 の行はもとから番号あり。「なし」の行（必須のチェックへの追加）は close でユーザーに頼む
- [retro] 改善案: スキルの語を読むテストの直し漏れの予防の決まりは見送り — 既存の「消費箇所の全件列挙」の決まりと CI の Harness Tests で捕まり、手戻りは 1 回。/simplify で見送った 5 件も見送り（理由は「## 振り返り」の見送り）
- [close] develop を取り込んだ（I684 の記録だけで、ブランチの変えたファイルに触れない）。取り込みの後も gate-check は OK
- [close] 新しいジョブ `Frontend Production Build` を必須のチェック（ブランチ保護）に加えるかは GitHub の設定なので、マージ依頼でユーザーに頼む（計画の後に回す項目の「なし」の行）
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
