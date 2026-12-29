# I814 計画書: スマホの表示を端末の指定（Playwright の devices・WebKit）で CI と画面の確かめで見る

## 基本情報
- **計画書ID**: plan_I814
- **関連イシュー**: #814
- **Draft PR**: #837
- **作成根拠資料**: docs/issues/open/I814.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I814_review.md
- **作成日**: 2026-12-27

## 1. 背景/目的
- スマホでの崩れを、新しいツールや料金を足さずに、毎回の CI（E2E）と Claude の画面の確かめで拾えるようにする
- 確かめるのは、Android の Chrome 相当（Pixel 7・chromium）と iPhone 相当（iPhone 15・WebKit）の 2 つの端末。CI では、生徒がスマホで使う 5 つの spec だけを流す（設計確認メモ）

### 調査結果
**原因の概要**: 今のスマホの確かめは、パソコンの Chrome の幅を縮めているだけです。タッチ・画面の細かさ・スマホ用の表示の切り替え・スマホのブラウザの名乗りがスマホと違い、iPhone の Safari に近いブラウザ（WebKit）では一度も見ていません。

**詳細**:
1. E2E の projects は `chromium-authed`・`chromium-unauthed` の 2 つだけで、どちらも `devices['Desktop Chrome']`（`e2e/playwright.config.ts:25`）。chromium だけの起動の設定（`channel: 'chromium'`・`--unsafely-treat-insecure-origin-as-secure`）が全体の `use` にある（`e2e/playwright.config.ts:18`・`e2e/playwright.config.ts:19`）ので、そのままでは WebKit の project が起動しない（試しで `Unsupported webkit channel "chromium"` を確かめた）
2. CI は chromium だけを入れる（`.github/workflows/e2e.yml:48`）。手元の e2e コンテナも同じ（`docker-compose.yml:236`）。e2e のイメージ `mcr.microsoft.com/playwright:v1.65.2-jammy` には WebKit が入っている（試しで `npx playwright install chromium webkit` が取り直しなしで通った）
3. CI の E2E のジョブは約 3 分（develop の最新の実行 50275258876: 10:22:23→10:25:21）。時間の上限は決めない（設計確認メモ）
4. Claude の画面の確かめの Playwright MCP は端末の指定なし（`.mcp.json`）。`@playwright/mcp@0.0.83` には `--device <device>` の起動の引数がある（手元の npx の控えの README の 422 行目「device to emulate, for example: "iPhone 15"」）。起動の時に決まるので、パソコン用と別のサーバーが要る
5. MCP のサーバーを足すと、次の 3 か所も同じ名前で直す必要がある。直さないと、足したサーバーの保存の操作が見張りの書き先の制限を通らない
   - 見張りの保存先の制限: `startswith("mcp__playwright__")`（`scripts/claude/hooks/pretooluse_guard.py:4452`）
   - 見張りの登録: matcher `mcp__playwright__.*`（`.claude/settings.json:175`）
   - 許可する 20 個の操作（`.claude/settings.json:50`〜`.claude/settings.json:69`）
   - あわせて、その設定を確かめるテストも直す（`scripts/claude/tests/test_i187_frontend_verify_config.sh`・`scripts/claude/tests/test_i187_mcp_filename_guard.sh`）
6. 事前の試し（設計確認メモ）: スマホでだけ落ちたのは 2 件（Pixel 7 の `image-modal.spec.ts`・iPhone の `dashboard-layout.spec.ts` TC-24）。手元の失敗のほとんどは、ログインの回数の制限が手元では効いているため（CI は `RATELIMIT_ENABLE: "false"`・`.github/workflows/e2e.yml:31`）。パスキーの仮の認証器（CDP の WebAuthn）は chromium だけ
7. スパイク: MCP の `--device "Pixel 7"` の起動は、サンドボックスの中では chromium が起動できず（`socket() failed: Operation not permitted`）確かめられなかった。MCP は外で動くので、実装の後に `claude -p` の新しいセッションで確かめる（手動テスト No.3）。成立しなければ計画を直す

## 2. 受け入れ条件
- [ ] CI の必須ジョブ「E2E Tests (Playwright)」が、パソコンの 2 つの project に加えて、Pixel 7（chromium）と iPhone 15（WebKit）の project を毎回流す。どれかが落ちればジョブが落ちる。条件で飛ばされず、ジョブの名前は変わらない
- [ ] スマホの project で流れるのは `auth.spec.ts`・`dashboard-layout.spec.ts`・`quiz-session.spec.ts`・`image-modal.spec.ts`・`settings.spec.ts` だけ。管理者の画面・パスキーの登録の spec は流れない
- [ ] スマホの project では、isMobile・hasTouch・devicePixelRatio・userAgent が端末の値になっている。スマホの幅で横にはみ出さないこと（`docs/runbooks/ux-rules.md:35`）を少なくとも 1 か所で確かめている
- [ ] パソコンの project の動きは変わらない（chromium の起動の設定は、chromium の project にだけ効く）
- [ ] 手元の e2e コンテナでも、スマホの project が流れる
- [ ] Claude が、パソコン用と別のスマホ用の MCP（Pixel 7）で画面を開き、スクリーンショットを撮れる。スマホ用の MCP でも、保存先は `.evidence/I###/` に限られ、許可しない操作（`browser_run_code_unsafe` など）は許可の一覧に無い
- [ ] `docs/runbooks/frontend-verify.md` に、スマホで確かめる使い方と、まねる方法で分からないこと（実機・Safari 特有の動き・使い心地）が書かれている
- [ ] 事前の試しの 2 件は、テストの書き方の問題なら直してあり、画面の崩れなら番号つきの `test.fixme` で外し、別のイシューになっている
- [ ] 新しい判定スクリプト・ゲート・スキル・CLAUDE.md の決まりを足していない

## 3. 影響範囲
- Backend: なし
- Frontend: なし（事前の試しの 2 件が画面の崩れでも、直しは別のイシュー）
- DB: なし
- Config/Infra: `e2e/playwright.config.ts`・`e2e/tests/*.spec.ts`（スマホで流す 5 つのうち、直しが要るものだけ）・`.github/workflows/e2e.yml`・`docker-compose.yml`（e2e サービスの command）・`.mcp.json`・`.claude/settings.json`・`scripts/claude/hooks/pretooluse_guard.py`・`scripts/claude/tests/test_i187_frontend_verify_config.sh`・`scripts/claude/tests/test_i187_mcp_filename_guard.sh`・`docs/runbooks/frontend-verify.md`
- 依存のファイル（`e2e/package*.json`）は変えない

## 4. 変更点一覧（具体）

### 修正アプローチ
- 公式の Playwright の `devices` と WebKit、`@playwright/mcp` の `--device` だけを使う。自作のツール・判定スクリプト・ゲートは作らない（記事「Rethinking Claude Code best practices」に合わせる: 組み込みを使う・プロンプトでなく CI で守る・CI のジョブを条件で飛ばさない・CLAUDE.md を短く保つ）
- スマホの確かめは、既存の必須ジョブ `npm test`（project の指定なし＝全部の project を流す）に project を足すだけで毎回動く

### 4-1. E2E の project（`e2e/playwright.config.ts`）
- 目的: スマホの 2 つの端末で 5 つの spec を流し、パソコンの動きは変えない
- 全体の `use` から `channel`・`launchOptions` を外し、`const chromiumUse = { channel: 'chromium', launchOptions: {...} }` にして chromium の project（パソコンの 2 つ・Pixel 7 の 2 つ）にだけ広げる。理由は `channel` と起動の引数が WebKit では使えないため（調査結果 1）
- 足す project（名前は CI のログで分かるように英語）:
  | name | 端末 | 認証 | 流す spec |
  |---|---|---|---|
  | `mobile-chrome-authed` | `devices['Pixel 7']` ＋ chromiumUse | storageState（user_a） | `dashboard-layout`・`quiz-session`・`image-modal`・`settings` |
  | `mobile-chrome-unauthed` | `devices['Pixel 7']` ＋ chromiumUse | なし | `auth` |
  | `mobile-safari-authed` | `devices['iPhone 15']`（WebKit） | storageState（user_a） | 上と同じ 4 つ |
  | `mobile-safari-unauthed` | `devices['iPhone 15']` | なし | `auth` |
- 流す spec は `testMatch` に spec の名前の配列で書く（タグを足すより、spec の中を変えずに済むため）
- 全体に `workers: 1` を足し、テストを 1 本ずつ流す（計画変更記録 12-29）。どの project も同じ利用者（user_a）で入り、クイズを始めるとその利用者の前の回が終わる（`backend/problems/services/quiz_service.py:81`）ので、同時に流すと互いの回を終わらせて答えの送信が 400 になる
- CI で trace を作らない決まり（`isCI`・I187）は全体の `use` に残るので、スマホの project にも効く
- `dashboard-layout.spec.ts` のうち、パソコンの幅を前提にした TC-22（1440px から縮める）と TC-23（1440×900 の最初の画面）は、スマホの project では `test.skip(isMobile, …)` で外す（端末の画面で 1440px を開く確かめは意味が無いため）。TC-21 の「390px で横にはみ出さない」がスマホの project でも流れ、受け入れ条件の「横にはみ出さない」を満たす

### 4-2. 事前の試しの 2 件
- `image-modal.spec.ts`（Pixel 7 で問題文が見えない）と `dashboard-layout.spec.ts` TC-24（iPhone で「今日の学習時間」が見えない）の原因を、スマホの project で 1 本ずつ流して、失敗の時の画面キャプチャで確かめる
- テストの書き方（待ち方・見る要素の選び方）が原因なら、その spec を直す。画面の崩れが原因なら別のイシューにして、そのテストだけを `test.fixme(isMobile, '#<番号> …')` で外す（設計確認メモの決めたこと）。どちらにしたかは計画変更記録に書く

### 4-3. ブラウザを入れる（`.github/workflows/e2e.yml`・`docker-compose.yml`）
- `.github/workflows/e2e.yml:48`: `npx playwright install --with-deps chromium` → `npx playwright install --with-deps chromium webkit`。ジョブの名前・トリガー・権限・secrets は変えない
- `docker-compose.yml:236`: `npx playwright install chromium` → `npx playwright install chromium webkit`（イメージに入っているので取り直しは起きない。版がずれている間だけ取り直す量が増える）。上の説明のコメントも webkit を足す

### 4-4. スマホ用の MCP（`.mcp.json`・`.claude/settings.json`・見張り）
- 目的: Claude が、パソコン用と別にスマホの端末で画面を開いて撮れるようにする。守りはパソコン用と同じにする
- `.mcp.json`: `playwright-mobile` を足す。args は `playwright` と同じ 12 語の後ろに `"--device", "Pixel 7"`（chromium。手元に入っている MCP 用の chromium をそのまま使え、WebKit の OS の部品を入れずに済むため）
- `.claude/settings.json`:
  - allow に `mcp__playwright-mobile__` の 20 個を足す（`playwright` と同じ 20 個。サーバー全体・ワイルドカードは使わない）
  - PreToolUse の見張りの matcher を `mcp__playwright__.*` から `mcp__playwright(-mobile)?__.*` に変える（同じ見張りを同じ起動役で呼ぶ）
- `scripts/claude/hooks/pretooluse_guard.py:4452`: `startswith("mcp__playwright__")` を `startswith(("mcp__playwright__", "mcp__playwright-mobile__"))` にする（保存先を `.evidence/I###/` に限る判定を、スマホ用にも当てる）
- テスト:
  - `test_i187_frontend_verify_config.sh`: ①c スマホ用の args が「パソコン用の 12 語＋`--device`・`Pixel 7`」と一致・③ スマホ用の 20 個・④ スマホ用にも許可しない 5 個が無く、サーバー全体の許可も無い・⑦ matcher がスマホ用の操作名にも当たる（re.fullmatch で確かめる）
  - `test_i187_mcp_filename_guard.sh`: スマホ用の操作名で F1・F3・F5 と同じ 3 件（通す・止める・止める）と、スマホ用の分岐を外した複製で backend/.env が素通しになる FG

### 4-5. 手順書（`docs/runbooks/frontend-verify.md`）
- 「6. 確かめること」の後に短い節「スマホで確かめる（I814）」を足す。内容は次の 4 つ
  - スマホ用の MCP（`playwright-mobile`・Pixel 7）の使い方
  - CI のスマホの project で流す 5 つの spec
  - 1 本だけ流す形（`--project=mobile-safari-authed` など）
  - まねる方法で分からないこと（実機・iPhone の本物の Safari・キーボードやアドレスバーの動き・使い心地）は、公開前に人が実機で見る
- 「2. 初回だけの準備」の 5（`.mcp.json` を変えた後は開き直す）と「10. MCP のバージョンを上げるとき」に、サーバーが 2 つあることを 1 行足す

## 5. 実装手順（ステップ）
0. 変える前に `--list` を流し、`chromium-authed`・`chromium-unauthed` の行の数を自動テスト文書の TC-05 に書く（TC-05 の基準の数）
1. 4-1 の E2E の project（未知リスク先行: WebKit が e2e コンテナで動くか・パソコンの project が変わらないか）→ TC-04・TC-05
2. 4-2 の 2 件の原因を確かめて直す・外す（ステップ 1 の後）→ TC-04
3. 4-3 のブラウザを入れる（ステップ 1 と並行してよい）→ TC-01
4. 4-4 のスマホ用の MCP と守り（ステップ 1〜3 と独立）。`.mcp.json`・許可・matcher・見張りの分岐を足した直後に、テストの③④⑦を書く前に手動テスト No.3 を流す（起動できなければ手戻りを小さくするため）→ TC-02・TC-03
5. 4-5 の手順書（ステップ 1〜4 の後）
6. わざと落とす確かめ（ステップ 1 の後）→ TC-06

## 6. テスト計画
### 自動
- TC-01: CI の E2E のジョブがスマホの project を含めて緑（review-gate の CI 待ち）
- TC-02・TC-03: 設定と見張りの決定論テスト（決定論ゲート・CI のハーネスのテストでも流れる）
- TC-04: e2e コンテナでスマホの project を流す（test-gate で Claude が流す・重い）
- TC-05: `--list` で、スマホの project に 5 つの spec だけが入っていることを確かめる（重い）
- TC-06: スマホの project だけで落ちるテストを一時的に入れると、終了コードが 0 でないことを確かめる（実装の中で 1 回。結果を自動テスト文書に書く）
### 手動
- No.1〜No.3（`docs/tests/open/I814_manual_test.md`）。すべて Claude

## 7. ロールバック
- PR を revert する（設定とテストと手順書だけで、データは触らない）。`.mcp.json` を戻した後は Claude Code を開き直す

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: スマホ用の MCP の保存の操作が、見張りの書き先の制限を通らない（名前の当て漏れ） | 見張りの分岐・matcher の両方を直し、TC-02 ⑦・TC-03 の FG で外すと落ちることを確かめる | 回避 |
| R2: スマホ用の MCP に、パソコン用で許可していない操作（`browser_run_code_unsafe` など）やサーバー全体の許可が入る | TC-02 ④ をスマホ用にも当てる | 回避 |
| R3: WebKit の project が不安定で CI が赤くなる | CI の `retries: 2` はそのまま。2 回とも落ちるものは 4-2 と同じ扱い（原因を確かめ、崩れなら番号つきの fixme）。WebKit には chromium の `--unsafely-treat-insecure-origin-as-secure` に当たる引数が無いので、安全なコンテキストが要る機能（パスキーなど）で落ちたものは環境の差として、そのテストだけ `test.skip(browserName === 'webkit', '理由')` にし、計画変更記録に書く（事前の試しでは e2e コンテナの `http://frontend:3000` で iPhone の 19 件が通っており、スマホで流す 5 つの spec はパスキーを使わない） | 回避 |
| R4: chromium の起動の設定を移したことで、パソコンの project の動きが変わる | TC-01（CI のパソコンの project）と TC-05 の `--list` でパソコンの project の数が変わらないことを確かめる | 回避 |
| R5: CI の E2E のジョブが長くなる | ユーザー判断で上限なし（設計確認メモ） | 受け入れ |
| R6: スマホ用の MCP は、この会話の途中では読み込まれない（開き直しが要る） | 確かめは `claude -p` の新しいセッションで行う（手動テスト No.3）。手順書に開き直しを書く | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- スマホで流す spec は `auth`・`dashboard-layout`・`quiz-session`・`image-modal`・`settings` の 5 つ。管理者の画面とパスキーの登録はパソコンだけ
- CI の時間の上限は決めない。超えたときの注釈も書かない
- 事前の試しの 2 件: テストの書き方なら直す・画面の崩れなら別のイシュー＋番号つきの `test.fixme`
- Android のエミュレーター・実機のサービス・見た目の差分の比較は範囲の外
Claude が決めた（技術的な選択と理由）:
- 端末は Pixel 7（chromium）と iPhone 15（WebKit）: Playwright 1.65.2 の `devices` にあり、今のよくある端末の大きさ。chromium と WebKit の両方を 1 つずつ持つため
- 流す spec は `testMatch` の配列で絞る: spec の中にタグを足さずに済み、絞り方が設定の 1 か所にまとまる
- `dashboard-layout.spec.ts` の TC-22・TC-23 はスマホの project で外す: パソコンの幅の確かめで、端末の画面では意味が無いため
- スマホ用の MCP は別のサーバー（`playwright-mobile`）・Pixel 7: `--device` は起動の時に決まるため。WebKit にしないのは、手元に WebKit の OS の部品が無く sudo が要るため（WebKit は CI と e2e コンテナで見る）
- 見張りの変更は、名前の当て先を 1 つ足すだけにする（判定の中身は変えない）
- 時間の記録は受け入れ条件にしない（設計確認メモ）
- 一覧の照合: `docs/reviews/backlog/` の該当は次のとおり
- 一覧 docs/reviews/backlog/I213.md F3: 残す — `GITHUB_ENV` のパスワードの扱いで、このイシューのブラウザを入れる行とは関係しない
- 一覧 docs/reviews/backlog/I432.md F1: 残す — Node.js の版の食い違いで、このイシューの範囲（ブラウザの種類）と別
- 一覧 docs/reviews/backlog/I432.md F5: 残す — 同上
- 一覧 docs/reviews/backlog/I586.md S1: 残す — `--secrets` の書き方の置き場所の話で、このイシューで足す節と別
- 一覧 docs/reviews/backlog/I224.md F9・I223.md B1〜B4（FILE=-）: 残す — 別のイシューの測定・bot の後始末で、このイシューと関係しない
Danger Ops（有無）:
- 無。ただし `.github/workflows/e2e.yml`・`.claude/settings.json`・`scripts/claude/hooks/pretooluse_guard.py` は安全装置で、変える前にユーザーの承認を取る（`docs/runbooks/workflow.md`「止めて聞く条件」2）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 答えの送信が失敗すると、単一選択の即時回答が送り直しを繰り返し、失敗の知らせが重なる（`frontend/src/pages/QuizSession.tsx` の即時回答の useEffect） | #839 | 4-2 の診断で見つけた画面の不具合。スマホに限らず失敗の時だけ起きるので別のイシューにする |
| マージの後に、スマホ用の MCP で `backend/x.png` に撮らせて見張りが止める（終了コード 12）ことを測る | #840 | ブランチの上では見張りがマージ前の写しで動くので測れない |
| 利用者を project ごとに分けて、並べて流せるようにする | #840 | 種のデータ（backend）を変えるので範囲の外。workers: 1 で CI の時間が延びて困ったときに考える |
| 本物のスマホ（iPhone・Android）での人の確かめ | #637 | 公開前の段階で行う（範囲の外） |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | スマホ用の MCP の保存の操作（`mcp__playwright-mobile__browser_take_screenshot` など）が `.evidence/I###/` の外に書けない。TC-03（スマホ用の分岐を外した複製で素通しになる FG つき） |
| V2 | 1 | 読んで可 | PreToolUse の matcher がスマホ用の操作名に当たり、パソコン用にも当たり続ける。TC-02 ⑦（re.fullmatch で両方の名前を確かめる） |
| V3 | 2 | 読んで可 | TC-02 ③④ がスマホ用の許可の過不足を本当に捕まえる（許可しない操作を足した写しで落ちる FG） |
| V4 | 3 | 読んで可 | `.github/workflows/e2e.yml` の変更がブラウザの種類の 1 語だけで、トリガー・権限・secrets・ジョブの名前が変わっていない |
| V5 | 1 | 読んで可 | `.evidence/` の外への保存がスマホ用の操作名でも見張りに止められる。TC-03（M2・M3、スマホ用の名前を外した複製で素通しになる G4）と TC-02 ⑦a・⑦b（見張りの matcher がスマホ用の名前に当たる）で覆う。起動と承認なしで通ることは手動テスト No.3 で見る（12-29 にユーザーの `!` で、navigate・撮る操作が承認なしで通り、画像が 412×839〔Pixel 7〕だった） |

## 計画変更記録
- 12-29 retro: 後に回す項目の「事前の試しの 2 件のうち、画面の崩れと分かったものの直し」の行を消した（診断で崩れは無く、後に回すものが無いため）。攻撃シナリオ 1 の手動確認に、マージ後に測ることを書き足した
- 12-29 review-gate: V5 を「実験必須」から「読んで可」に下げた。見張りはマージ前の develop の写しで動く（docs/runbooks/danger-ops.md「見張りを直すイシューでは、直した見張りが効くのはマージの後」）ので、ブランチの上では実機でスマホ用の保存が止まらない（12-29 の `!` で backend/x.png が書かれた・作業用のフォルダへ移した）。止める判定は TC-03・TC-02 ⑦ の決定論のテスト（失敗注入つき）で覆った。マージの後に実機で止まることを測る（後に回す項目）。方式・範囲・受け入れ条件は変えない
- 12-29 implement の 4-2 の診断: Pixel の image-modal・iPhone の TC-24・iPhone の quiz-session（今回初めて）の失敗は、画面の崩れでなくテストの流し方が原因だった。同じ利用者 user_a で別の project のクイズが同時に始まり、前の回が終わって答えの送信が 400（Session is not active）になる。`workers: 1` で 1 本ずつ流すと、スマホの認証ありの 2 つの project の 28 件が全部通った（4 件はパソコンの幅の確かめで外す・1.3 分）。fixme は使わない。方式を変えるので plan-review を通し直す。答えの送信の繰り返しの不具合は後に回す項目へ
- 12-27 plan-review の注意 3 件を反映: 実装手順 0（変える前の `--list` の数を TC-05 の基準にする）・手順 4 で No.3 を前倒し・R3 に WebKit の環境の差で落ちたときの扱い。方式・範囲・受け入れ条件は変えないので再レビューはしない
-

## レビュー結果
- [20261229_0202 判定: ✅ 完了](../../reviews/closed/I814_plan_review_20261229_0202.md)
- [20261227_1850 判定: ✅ 完了](../../reviews/closed/I814_plan_review_20261227_1850.md)

## セキュリティレビュー結果

**実施日**: 2026-12-27

### セキュリティ設計レビュー
バックエンド・フロントのアプリのコードは変えない（E2E の設定・CI のブラウザの種類・MCP の設定・許可・見張りの名前の当て先だけ）。

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 認証・認可（権限） | スマホ用の MCP の許可に、サーバー全体の許可（`mcp__playwright-mobile`・`mcp__playwright-mobile__*`）や、パソコン用で許可していない操作（`browser_run_code_unsafe` など）が混ざると、Claude が確認なしで任意のコードをブラウザで動かせる | 禁止: サーバー全体・ワイルドカードの許可。必須: パソコン用と同じ 20 個を列挙し、TC-02 ③④（許可しない 5 つ・ワイルドカード無しを確かめ、足した写しで落ちる FG）で守る |
| Medium | ファイル操作 | スマホ用の保存の操作（`browser_take_screenshot` など）が見張りの当て先から漏れると、`.evidence/I###/` の外（`backend/` など）に書ける | 必須: PreToolUse の matcher と見張りの接頭辞の両方にスマホ用の名前を足す。判定の中身は変えない。TC-02 ⑦・TC-03（スマホ用の分岐を外すと素通しになる FG）で守る |
| Low | 外部通信 | スマホ用のブラウザも任意の URL を開ける | args をパソコン用と同じ 12 個にし（`--device` だけ足す）、開ける先・保存先・秘密の扱いをパソコン用と同じにする。新しい広がりは無い |
| Low | 依存ライブラリ | CI と e2e コンテナで WebKit を新しく取りに行く | 取り元は今の chromium と同じ Playwright の配布（版は `@playwright/test` の固定の版に従う）。npm の依存は足さない。e2e.yml の permissions・secrets・トリガーは変えない（V4） |
| なし | マルチテナント・入力検証・機密情報・OWASP | アプリのコードを変えないので該当なし。E2E のスマホの project は今の storageState（user_a）を使い、新しい秘密を足さない | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | スマホ用の MCP の保存の操作 | 開いたページの文に仕込まれた指示（間接プロンプト注入） | `filename` に `backend/x.py` や `../` を渡して、リポジトリの中のコードを書き換える | 見張りが `.evidence/I###/` の外への保存を止める | Yes: TC-03（スマホ用の名前で F1/F3/F5 と同じ形・分岐を外した FG） | Yes: 手動テスト No.3 で `backend/x.png` が止まる（ブランチの上では見張りがマージ前の写しで動くので、マージ後に測る・計画変更記録 12-29） | 見張りの判定そのものの穴は今のパソコン用と同じ（新しく増えない） | Medium |
| 2 | スマホ用の MCP の任意コードの操作 | 同上 | `browser_run_code_unsafe` などで、ページの外の操作をさせる | 許可の一覧に入れない（確認が出る） | Yes: TC-02 ④ | No | なし | Medium |
| 3 | matcher の名前 | 同上 | 似た名前の別のサーバー（例 `mcp__playwright-mobilex__`）で当て先を外す | matcher は `re.fullmatch` で `mcp__playwright(-mobile)?__.*`、見張りは `__` まで含む接頭辞で比べる | Yes: TC-02 ⑦（両方の名前に当たる・関係ない名前に当たらない） | No | 別の名前のサーバーは .mcp.json を変えないと増えず、.mcp.json の変更はレビューを通る | Low |
| 4 | CI の e2e.yml | PR の作者 | ブラウザを入れる行の変更に紛れて、権限・秘密の扱いを変える | 変えるのは 1 語だけ | No | No（review-gate のレビューで差分を読む・V4） | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 2件 | 2件 |
| Low     | 2件 | 2件 |

### 残余リスク処遇
- 設計レビューの Medium 2 件（スマホ用の許可の過不足・保存先の見張りの当て漏れ）: TC-02・TC-03（失敗の注入つき）で回避済み。見張りの実機の効き目はマージ前に測れないので、マージ後の実測を #840 に回した
- Low 2 件（開ける先・WebKit の取得）: パソコン用と同じ設定のため受け入れ
- 攻撃シナリオ 1〜4: High 以上なし。新しいイシューにするものは無い（1 の実機の確かめだけ #840）
