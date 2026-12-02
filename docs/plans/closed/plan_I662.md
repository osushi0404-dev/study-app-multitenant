# I662 計画書: 画面の依存の致命的な脆弱性を 0 件にする（npm audit）

## 基本情報
- **計画書ID**: plan_I662
- **関連イシュー**: #662
- **Draft PR**: #682
- **作成根拠資料**: docs/issues/open/I662.md（起点イシュー・GitHub #662 の本文の写し）
- **実装後評価**: docs/reviews/open/I662_review.md
- **作成日**: 2026-12-02

## 1. 背景/目的
- 定期の依存監査（`.github/workflows/dependency-audit.yml`）が 2026-12-01 に、画面（`frontend/`）の依存に致命的（critical）な脆弱性があると知らせた。PR ゲート（`.github/workflows/ci.yml:127-129` の `npm audit --audit-level=critical --omit=dev`）も同じ判定なので、画面を触る PR が CI で止まる（#663 の続きもこれを待っている）
- 目的: 致命的を 0 件にして、PR ゲートと定期の監査を通る状態に戻す。画面の動きは変えない

### 調査結果
**原因の概要**: 画面を作る古い道具一式（Create React App）が引き込む部品のうち 3 つ（cross-spawn・glob・websocket-driver）に、新しく致命的な穴が公開された。2 つは自動の修正で上がるが、websocket-driver は古い道具の制約で自動では上がらないため、版の下限を 1 行で指定する。

**詳細**:
1. 2026-12-02 に `npm audit --audit-level=critical --omit=dev`（develop と同じ `frontend/package-lock.json`）を流した結果: 計 78 件（low 3・moderate 22・high 15・critical 38）・exit 1。イシューの起票時（12-01・critical 1 件）より増えている（新しい公開情報が加わった）
2. critical の大もとは 3 つ。残りの 35 件はこれらに頼る道具（eslint 一式・jest 一式・webpack-dev-server・react-scripts など）として数えられている
   - `cross-spawn` >=7.0.0 <7.1.0（GHSA-ghv9-86vm-4v8m）: 7.0.6 → 7.1.2 で直る
   - `glob` >=9.0.0 <13.0.7（`sucrase` の下・GHSA-3g3m-2fjr-6pw4）: `sucrase` 3.35.0 → 3.35.1 で glob を使わなくなる（tinyglobby に置き換わる）
   - `websocket-driver` <0.8.1（`sockjs` → `faye-websocket` の下・GHSA-c4gv-fww2-jp3r ほか 4 件）: `faye-websocket` 0.11.4 は `websocket-driver: >=0.5.1` を許すが、`npm audit fix` は react-scripts を 0.0.0 に下げる案しか出さず、ロックファイルの 0.7.5 が残る
3. 一時ディレクトリの写し（`package.json`・`package-lock.json`）で試した結果（npm 11.11.0・`npm_config_cache` を `$TMPDIR` の下に）:
   - `npm audit fix --package-lock-only --omit=dev` の後: 計 25 件・critical 1 件（websocket-driver だけ）
   - さらに `package.json` の `overrides` に `"websocket-driver": ">=0.8.1"` を足して `npm install --package-lock-only` を流すと 0.8.3 に解決され、計 24 件（low 9・moderate 4・high 11・critical 0）・`npm audit --audit-level=critical --omit=dev` が exit 0
   - ロックファイルで版が変わる部品は 12 個だけ: cross-spawn 7.0.6→7.1.2・http-proxy-middleware 2.0.10→2.0.12・node-forge 1.4.2→1.4.4・sucrase 3.35.0→3.35.1・terser 5.43.1→5.51.4・ws 8.21.0→8.23.1・ws 7.5.12→7.5.14・websocket-driver 0.7.5→0.8.3・websocket-extensions 0.1.4→0.3.0・新しく tinyglobby 0.2.17・fdir 6.5.0・picomatch 4.0.7。メジャーは変わらない（新しく入る 3 つを除く）。ただし websocket-driver 0.7→0.8・websocket-extensions 0.1→0.3 は 0.x のマイナー上げで、semver では互換が保証されない（R3）、`engines.node` は Node.js 18（CI・`frontend/Dockerfile:2`・`frontend/Dockerfile.dev:2`）を満たす
4. 残る 24 件（下の 8 の R2・9 の「後に回す項目」で扱う）:
   - high 11: `react-router`（GHSA-wrjc-x8rr-h8h6・GHSA-337j-9hxr-rhxg・GHSA-7m2v-44vx-v55w・GHSA-x8j4-g9rr-8j87。直るのは 7.18.3 以上）と、react-scripts の下の `svgo`・`@svgr/plugin-svgo`・`@svgr/webpack`・`serialize-javascript`・`rollup-plugin-terser`・`workbox-build`・`workbox-webpack-plugin`・`webpack-dev-middleware`・`webpack-dev-server`・`react-scripts`（直す案は react-scripts 0.0.0 だけ＝壊れる）
   - moderate 4: `react-router-dom`・`css-minimizer-webpack-plugin`・`sockjs`・`uuid`
   - low 9: jest 27 一式と jsdom の下（`@tootallnate/once`）
5. react-router の high は本番の画面に入る。中身は「`<Link>`・`useNavigate` にバックスラッシュやタブを含む移動先を渡すと外のサイトへ飛ぶ」「`matchPath` の ReDoS」「SSR の復元（このアプリは SPA で使わない）」。`frontend/src` で外から来た値（URL のクエリなど）を移動先に使う箇所は無い（`frontend/src/pages/Login.tsx:49` の戻り先は、アプリ自身がルートの守りで持たせた `location.state.from.pathname` だけ）。道筋は `frontend/src/constants/routes.ts` などアプリが決めた形だけ
6. 残りの差を直すイシューはすでにある（`rules/react-coding-standards-integrated.md` §16）: #551（Node.js 26・Vite・Vitest に移り、Create React App と Jest をやめる）・#562（React Router 8 に上げ、`react-router` にそろえる）。新しく起票しない
7. CI に本番の組み立て（`npm run build`）のジョブは無い（`.github/workflows/ci.yml` の画面のジョブは型チェック・ESLint＋監査・Jest だけ）。E2E（`.github/workflows/e2e.yml:29`）は `docker compose up` の開発サーバー（`frontend/Dockerfile.dev`・webpack-dev-server）を通るので、開発サーバーの部品（ws・http-proxy-middleware）の更新は E2E で通る（retro で訂正: webpack-dev-server 4 の既定の通信は ws なので、sockjs → websocket-driver の道は E2E でも通らない。code-review F1）。本番の組み立てで使う terser の更新は CI で通らないので、test-gate で本番のイメージ（`frontend/Dockerfile`）を組み立てて確かめる
8. 規約との照合: `rules/react-coding-standards-integrated.md` §0・§1 は Vite・React Router 8 を前提にしているが、§16 が「その行のイシュー（#551・#562）で直し、ほかのイシューでその道具・版を先に入れない」と決めている。この計画は道具を変えずに版の範囲の中で上げるだけなので、§16 に沿う

## 2. 受け入れ条件
- [ ] 画面の依存の監査（`npm audit --audit-level=critical --omit=dev`・PR ゲートと定期の監査と同じ判定）で、致命的が 0 件になり、判定が通る
- [ ] 依存の更新で画面の動きが変わらない: CI の型チェック・ESLint・Jest・E2E が通り、本番のイメージが組み立てられる
- [ ] 版の大きさ（メジャー）が変わる上げ・道具の入れ替えをしない（React Router・Create React App は #562・#551 のまま）
- [ ] 残る high 以下の指摘の一覧と、それぞれを直すイシュー（#551・#562）が計画書にあり、両イシューにコメントで渡っている

## 3. 影響範囲
- Backend: なし
- Frontend: `frontend/package.json`（`overrides` に 1 行）・`frontend/package-lock.json`（上の 12 個の部品の版）。`frontend/src` は変えない
- DB: なし
- Config/Infra: `frontend/Dockerfile`（`npm ci --only=production`）・`frontend/Dockerfile.dev`・CI の `npm ci` は新しいロックファイルを読むだけで、ファイルは変えない。手元の開発環境は、取り込んだ後に `docs/runbooks/common-commands.md`「開発環境起動」のコマンドで作り直す（`docs/runbooks/dependency-audit.md`「取り込んだあと手元でやること」）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 版の範囲の中で上がる部品は、npm の自動修正（`npm audit fix`）に任せる。自分で版を書かない
- 自動で上がらない websocket-driver だけ、`overrides` で下限を決める。すでにある `overrides`（`nth-check`・`postcss`・`underscore`）と同じ書き方（`>=` の下限）にそろえる
- ロックファイルは `--package-lock-only` で作り、`frontend/node_modules` を触らない（手元の開発環境に影響させない。CI と Docker は `npm ci` でロックファイルから入れる）

- `frontend/package.json` の `overrides`:
  ```json
  "overrides": {
    "nth-check": ">=2.0.1",
    "postcss": ">=8.4.31",
    "underscore": "^1.13.8",
    "websocket-driver": ">=0.8.1"
  }
  ```
- `frontend/package-lock.json`: `npm audit fix --package-lock-only --omit=dev` と `npm install --package-lock-only` の結果（版が変わるのは 1 の調査結果 3 の 12 個）

## 5. 実装手順（ステップ）
1. `frontend/` で `npm audit fix --package-lock-only --omit=dev` を流し、ロックファイルを上げる（npm のキャッシュは `$TMPDIR` の下。`~/.npm` はサンドボックスで書けない）
2. `frontend/package.json` の `overrides` に `"websocket-driver": ">=0.8.1"` を足し、`npm install --package-lock-only` でロックファイルに反映する（ステップ 1 の後）
3. 監査が通ることを確かめる → TC-01（手元で 1 回・CI でも流れる）。版の変わった部品が調査結果 3 の 12 個だけかを、差分を読んで確かめる（レビューで見る）
4. commit（push は review-gate の最初）。CI の確かめ → TC-02

## 6. テスト計画
### 自動
- TC-01: 監査の判定（CI の `frontend-lint` ジョブの `npm audit` の段）が通る
- TC-02: CI の型チェック・ESLint・Jest・E2E が通る（依存の更新で動きが変わらない）
- 新しいテストは作らない: 変えるのは依存の版だけで、画面のコードは変えない。`overrides` の値をテストに写すのは「設定ファイルの中身をテストにもう一度書いて照合するもの」に当たる（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）。致命的が戻れば、PR ゲートと毎日の監査が止める
### 手動
- M1（Claude・test-gate）: 本番のイメージ（`frontend/Dockerfile`・Node.js 18）が組み立てられる。CI に本番の組み立てのジョブが無く、terser の更新は CI を通らないため

## 7. ロールバック
- この PR の revert（`frontend/package.json`・`frontend/package-lock.json` が元に戻る）。DB・データには触れない。戻すと監査の critical が戻り、PR ゲートが止まる

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 上げた部品（terser・ws・http-proxy-middleware など）の小さな版の違いで、組み立て・開発サーバー・テストが壊れる | 版の大きさが変わらない範囲だけにする。CI の型チェック・ESLint・Jest・E2E（開発サーバーを通る）と、test-gate の本番のイメージの組み立て（M1）で確かめる | 回避 |
| R2: high 11 件・moderate 4 件・low 9 件が残る。react-router の high は本番の画面に入る | PR ゲートと定期の監査の判定は critical だけ（`docs/runbooks/dependency-audit.md`）で、この基準は変えない。react-router の指摘は、外から来た値を移動先に使う箇所が無いので今すぐは当たらない（調査結果 5）。残りは作る時・開発サーバー・テストの道具だけで、本番に配る画面には入らない。直すのは #562・#551 | 受け入れ |
| R3: websocket-driver を 0.8 に、websocket-extensions を 0.3 に上げると（どちらも 0.x のマイナー上げ）、0.7 前提の faye-websocket・sockjs（開発サーバーの再読み込みの通信）が動かない | faye-websocket の依存の範囲（`>=0.5.1`）の中。開発サーバーの既定の通信は ws で、sockjs の道は既定では使われないので、壊れても影響は開発サーバーの sockjs を選んだときの再読み込みだけ（本番に入らない。retro で訂正・code-review F1） | 回避 |
| R4: 手元の npm（11.11.0）で作ったロックファイルが、CI の npm（Node.js 18 付属）の `npm ci` と食い違う | ロックファイルの形式は同じ（`lockfileVersion: 3`）。食い違えば CI の `npm ci` がどのジョブでも落ちて気づく | 回避 |
| R5: 実装から CI までのあいだに新しい critical が公開され、この変更と関係なく TC-01 が落ちる | 落ちたら `npm audit --omit=dev --json` の指摘を、計画書の調査結果 2 の 3 つの大もとと比べて切り分ける。新しい公開情報が原因なら、版の範囲の中で直せるものは fix-loop で同じ方法（`npm audit fix`・`overrides`）で直し、計画変更記録に書く | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 直す範囲は critical を 0 件にするところまで。やり方は `npm audit fix` と `overrides` の `"websocket-driver": ">=0.8.1"`
- React Router の版上げと CRA → Vite は、すでにある #562・#551 で扱う（新しく起票しない）
- 完了の条件は監査の判定が通り、CI が通ること。残る high は一覧と処遇を書いて受け入れる
- react-router の high は今すぐの危険が小さいので #562 で直す

Claude が決めた（技術的な選択と理由）:
- ロックファイルは `--package-lock-only` で作る — `frontend/node_modules`（手元の開発環境）を触らず、CI・Docker と同じく `npm ci` でロックファイルから入れる形にそろえるため
- `npm audit fix` に `--omit=dev` を付ける — 判定（PR ゲート）と同じ範囲だけを上げ、devDependencies（axios-mock-adapter など）の版を巻き込まないため
- `overrides` の書き方は既存の 3 行と同じ `>=` の下限 — 決まった版に固定すると、次の修正版が来たときにまた手で直すことになるため
- 本番の組み立ては CI に無いので test-gate で確かめる（M1） — イシューの完了の条件の「本番ビルドが CI で通る」は、CI にそのジョブが無いため、test-gate の確かめに置き換える（確かめる中身は同じ。受け入れ条件 2 に反映した）
- CI に本番の組み立てのジョブを足すことはしない — イシューの範囲（関所を通す）の外で、`ci.yml` の変更は高リスクの判定（`guard_path_trigger`）に当たる。組み立ては #551（Vite への移行）で作り直す
- 新しい自動テストは作らない — 理由は 6 の自動
- 一覧（`docs/reviews/backlog/`）の該当: `FILE=frontend/package.json`・`FILE=frontend/package-lock.json` の行は無し。`FILE=-` の行（I223 B1〜B4・I224 F9）はどれもハーネスの別の件で、このイシューと関係が無いので残す
- 一覧 docs/reviews/backlog/I223.md B1〜B4: 残す — bot の停止・ハーネスの件で、依存の版と関係が無い
- 一覧 docs/reviews/backlog/I224.md F9: 残す — ハーネスの実測の件で、依存の版と関係が無い

セキュリティ・ベストプラクティスのチェック:
- 入力の検証・認証・認可・機密データ・OWASP Top 10: コードを変えないので影響なし
- 追加・更新する依存の既知の脆弱性: 調査結果 3 のとおり、上げた後に `npm audit` を流して critical 0 件を確かめた。残る high 以下は 8 の R2（受け入れ）
- 判定の基準: npm audit は PR ゲート・定期の監査とも critical で止める（`docs/runbooks/dependency-audit.md`。この計画では変えない）。high は #551・#562 で直す
- P3/P5/P8 影響なし（DB・外部 API・非同期処理・新しいインフラなし。依存のファイルを変えるが、`frontend/Dockerfile`・`frontend/Dockerfile.dev`・`docker-compose.yml` の入れ方は変えない。3 の Config/Infra に書いた）
- P6 影響なし（画面のコードを変えない）
- P9 影響なし（個人情報・テナントのデータを扱わない）
- 高リスク判定: 当たらない（アプリの条件のどれにも当たらず、変えるのは `frontend/package.json`・`frontend/package-lock.json` だけ）

Danger Ops（有無）:
- 無

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| react-router・react-router-dom の high/moderate（GHSA-wrjc-x8rr-h8h6・GHSA-337j-9hxr-rhxg・GHSA-7m2v-44vx-v55w・GHSA-x8j4-g9rr-8j87）を、版上げで消す指摘として渡す（コメント・retro で書く） | #562 | 直るのは 7.18.3 以上でメジャーが変わる。#562（React Router 8 へ）で消える |
| CI に本番の組み立て（`npm run build`）のジョブを足す（コメント・retro で書く） | #551 | 今の CI は型チェック・ESLint＋監査・Jest だけで本番の組み立てを通らない。`ci.yml` の変更はこのイシューの範囲の外で、組み立ての道具は #551（Vite へ）で入れ替わるので、そこで組み立てのジョブを足す |
| 本番の Dockerfile（`frontend/Dockerfile`）で組み立てが落ちるのを直す（`npm ci --only=production` で devDependencies の `eslint-plugin-security` が入らず、`eslintConfig` が読めない。I013 から・develop でも再現） | #551 | test-gate で見つけた前からの不具合で、今回の変更（依存の版）と関係なく、直すには Dockerfile か ESLint の設定を変える（範囲の外）。#551 の Vite への移行で組み立てが替わるので、そこへの同梱か別イシューかは retro で決める |
| react-scripts の下の high/moderate/low（svgo・@svgr・serialize-javascript・rollup-plugin-terser・workbox・webpack-dev-middleware・webpack-dev-server・css-minimizer-webpack-plugin・sockjs・uuid・jest 27 一式・jsdom）を、移行で消す指摘として渡す（コメント・retro で書く） | #551 | 直す案が react-scripts 0.0.0（壊れる）だけ。#551（Vite・Vitest へ）で消える |

## 計画変更記録
- 2026-12-02 plan-review: 計画書の記載: [「CI に本番の組み立てのジョブを足すことはしない」（表に行が無い）] → 採った方法: [後に回す表に行き先 #551 の行を足し、R5（新しい公開情報で TC-01 が落ちたときの切り分け）を足した] — 理由: 計画レビューの Blocker・Warning への対応。方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 要（Blocker の対応のため）

## レビュー結果
- [20261202_1832 判定: ✅ 完了](../../reviews/closed/I662_plan_review_20261202_1832.md)
- [20261202_1831 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I662_plan_review_20261202_1831.md)
- 2026-12-02 plan-review: 計画書の記載: [「どれも版の大きさ（メジャー）は変わらず」・R3 は websocket-driver だけ] → 採った方法: [0.x のマイナー上げ（websocket-driver・websocket-extensions）を明記し、R3 に websocket-extensions を足した] — 理由: 計画レビュー 2 回目（OK）の Warning への対応。言い直しだけ。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-02 test-gate: 計画書の記載: [手動テスト M1「本番のイメージ（`frontend/Dockerfile`）が組み立てられる」] → 採った方法: [同じ Node.js 18 の土台イメージ（同じ指紋）で全部の依存を入れて `npm run build` を流す] — 理由: 本番の Dockerfile は変更の前の develop でも devDependencies の欠けで落ちる（前からの不具合）ため、このままでは今回の変更を確かめられない。確かめる中身（新しいロックファイルで本番の組み立てが通るか）は同じ。前からの不具合は後に回す表へ。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件を変えない）
- 2026-12-02 retro: 計画書の記載: [調査結果 7・R3「websocket-driver の更新は E2E で通る」] → 採った方法: [E2E は sockjs の道を通らないと訂正し、影響の範囲を書き直した] — 理由: code-review F1（Low）。記述の訂正だけ。計画レビューのやり直し: 不要
