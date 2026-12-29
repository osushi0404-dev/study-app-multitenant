# I840 計画書: I814 のレビューの残り（見張りの実測・ログアウトの E2E の認証・手元の E2E の手順・設定のテストの失敗の注入）

## 基本情報
- **計画書ID**: plan_I840
- **関連イシュー**: #840
- **Draft PR**: #843
- **作成根拠資料**: docs/issues/open/I840.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I840_review.md
- **作成日**: 2026-12-29

## 1. 背景/目的
- I814 でスマホの E2E とスマホ用の MCP を足した。そのレビューの残りを片付ける。
- 目的は 4 つ: マージ後に見張りの効き目を実機で測る／ログアウトのテストが共有の認証を無効にしないようにする／手元の E2E の手順の足りない説明を補う／設定のテストが壊れた設定で落ちることをテストの中で確かめる。

### 調査結果
**原因の概要**: ログアウトのテストだけが、ほかのテストと同じログイン情報を使ってログアウトしている。ログアウトするとその情報の延長の券（refresh トークン）が使えなくなるので、後に流れるスマホのテストは延長できない状態で動く。

**詳細**:
1. `e2e/tests/auth.spec.ts:83` のログアウトのテストが `e2e/.auth/user_a.json` を使う。`backend/accounts/views.py:631` の `logout_view` は渡された refresh トークンだけを無効にする（利用者の全部のトークンではない）。だから、テストの中で新しくログインすれば共有のトークンは無効にならない。
2. アクセストークンの期限は 60 分（`backend/core/settings.py:206`）。E2E 全体は CI で約 2 分・手元で 3.3 分なので、今は実害が出ていない（F1 は再現なし）。
3. 同じファイルの I502 のテストには、すでに自前でログインする関数 `loginAsUserC` がある（describe の中）。これをファイルの共通の関数にすれば、ログアウトのテストでも使える。
4. **#817（2026-12-29 マージ）の影響**: e2e コンテナのイメージが `v1.65.2` から `v1.66.1` になった。`e2e/package.json` の `@playwright/test` は 1.65.2 のまま（1.66.0 に上げる #821 が未マージ）。
   - 12-29 の実測: `docker compose … run --rm e2e npx playwright test tests/settings.spec.ts --project=chromium-authed --retries=0` は、globalSetup の `chromium.launch` が `Executable doesn't exist at /ms-playwright/chromium_headless_shell-1255/…` で落ちる（exit 1）。
   - 既定のコマンド（`docker compose … run --rm e2e`）は、中で `npx playwright install chromium webkit` を流すので通る。12-29 の実測: exit 0・66 passed・4 skipped・1 flaky（3.3 分。6 つの project すべて）。上書きのファイルは `RATELIMIT_ENABLE=false`・`WEBAUTHN_RP_ID=frontend`・`WEBAUTHN_ALLOWED_ORIGINS=http://frontend:3000` の 3 行（上の 1 ファイル指定の実測は `RATELIMIT_ENABLE=false` の 1 行）。
   - CI は `npm ci && npx playwright install --with-deps chromium webkit` をホストで流し、このイメージを使わないので影響しない（`.github/workflows/e2e.yml`）。
5. 上の 4 の全体の実測（3 行のファイル）では、回数の制限で落ちなかった。`RATELIMIT_ENABLE=false` を重ねる手順書の 8 節の方法は、スマホの project にも効く。ただし全体にはパスキーを使う spec（`passkey`・`registration-link`・`signup`）が入り、backend の既定（RP ID が `localhost`）では通らないので、全体を流すときは `WEBAUTHN_*` の 2 行も要る。手順書でその 3 行を案内しているのは `passkey.spec.ts` を 1 本流す行（86 行）だけで、回数の制限の行（84 行）は 1 行だけのファイルを案内している。
6. **見張りの実測を Claude が流せるか**: `bash scripts/claude/check-permission-prompt.sh mcp mcp__playwright-mobile__browser_take_screenshot '{"filename": "backend/x.png"}'` を 2 回流し、どちらも exit 2（`claude -p が失敗しました`）。サンドボックスの中で動き、`registry.npmjs.org` への接続が止められた。`backend/x.png` は書かれていない。
   - 中で動いた理由: `.claude/hooks/unreviewed.py:67` の `NOT_SIMPLE_RE` に `{` `}` が入っていて、JSON の引数があると外で動かす形に付け替えない。安全の側に倒れる設計どおりの動き。ただし理由は表示されず、`docs/runbooks/danger-ops.md` の文字の一覧も「かっこ」とだけ書いている。
   - **実測の結果（2026-12-29・ユーザーが `!` で実行・develop b9608e81 の見張り）**: exit 12（見張りが止めた）。`backend/x.png` は作られていない。受け入れ条件 1 を満たし、見張りの直しは要らない。
7. 4 の実測の 1 flaky は `auth.spec.ts:46`（I502 TC-13）。refresh の応答が 401 で、再試行で通った。原因は確かめていない（仮説: アクセストークンを無効に書き換えた直後に前の画面の通信が先に延長を済ませ、その応答を受け取る前に画面を移った）。

## 2. 受け入れ条件
- [ ] I814 のマージ後に、スマホ用の MCP で `backend/` への保存を見張りが止める（終了コード 12）ことを確かめ、結果を記録した
- [ ] ログアウトのテストが共有の storageState（`e2e/.auth/*.json`）の refresh トークンを無効にしない。CI の E2E が緑
- [ ] `e2e/playwright.config.ts` の `workers: 1` が残り、コメントが今の決定（続ける理由）と合っている
- [ ] 手順書の 8 節の方法で、手元でスマホの project を続けて流しても、回数の制限で globalSetup が落ちない
- [ ] `test_i187_frontend_verify_config.sh` の ③④⑦ が、壊した写しで落ちることをテストの中で確かめる

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし（手元の確かめで E2E の利用者が作り直される。控えは I840_before で取得済み）
- Config/Infra: `e2e/playwright.config.ts`（コメントだけ）・`e2e/tests/auth.spec.ts`・`docs/runbooks/frontend-verify.md`・`scripts/claude/tests/test_i187_frontend_verify_config.sh`

## 4. 変更点一覧（具体）

### 修正アプローチ
- 本番の動きは変えず、テスト・手順書だけを直す。見張りの実測は最初に行い、止まらなければ計画を直してから進める。

### 4-1. 見張りの実測（変更なし・確かめだけ）
- 調査結果 6 のコマンドを、ユーザーが `!` で流す。exit 12 なら合格。
- exit 0（止まらない）なら `backend/x.png` を消さずに作業用のフォルダへ移し、原因と直し方をこの計画書に足して plan-review を通し直す。見張りの変更は「止めて聞く条件」2 に当たるので、ユーザーの承認も取る。

### 4-2. `e2e/tests/auth.spec.ts`: ログアウトのテストが自前でログインする
- `loginAsUserC` を「トークンの延長と期限切れ（I502）」の describe の中からファイルの先頭の側へ移す（中身は変えない）。
- ログアウトのテストを次の形にし、`test.use({ storageState: … user_a.json })` と、使わなくなる `import * as path` を消す:
```ts
// テストの中で新しくログインし、ほかのテストと共有する .auth/*.json の refresh トークンを無効にしない（I840）
test.describe('ログアウトフロー', () => {
  test('ログアウト後にログイン画面に戻る', async ({ page }) => {
    await page.goto('/login');
    await loginAsUserC(page);
    await expect(page).toHaveURL(/dashboard/);
    await page.click('[data-testid="user-menu-button"]');
    await page.click('[data-testid="logout-button"]');
    await expect(page).toHaveURL(/login/);
  });
});
```
- ファイルの先頭のコメントのうち、`user_a.json` の上書きを説明している 2 行を消す。

### 4-3. `e2e/playwright.config.ts`: `workers: 1` のコメント
- 値は変えない。「仮の手当て」の文を、続ける理由に書き換える:
```ts
  // どの project も同じ利用者（user_a）で入り、クイズを始めるとその利用者の前の回が終わるので、1 本ずつ流す（I814）。
  // 利用者を分けて並べても縮むのは CI で 1 分ほどなので、この形を続ける（I840）
  workers: 1,
```

### 4-4. `docs/runbooks/frontend-verify.md` 8 節
- 「続けて流すとログインのレート制限…」の行（84 行）: 上書きのファイルを、流す spec によらず同じ 3 行（`RATELIMIT_ENABLE=false`・`WEBAUTHN_RP_ID=frontend`・`WEBAUTHN_ALLOWED_ORIGINS=http://frontend:3000`）にする。全体を流すと 1 回だけでもログインが 5 回を超えることも書く（計画変更記録 implement）。
- パスキーの行（86 行）: パスキーを使う spec の名前（`passkey`・`registration-link`・`signup`）を挙げ、手順は 84 行を指すだけにする。
- 1 行足す: イメージ（`docker-compose.yml` の `e2e`）と `@playwright/test`（`e2e/package.json`）の版がずれている間は、`npx playwright test …` を直接指定する形が `Executable doesn't exist` で落ちる。避け方は、既定のコマンド（中でブラウザを入れる）で全体を流すか、組の Dependabot の PR をマージして版をそろえること（`docs/runbooks/dependency-audit.md`「一緒にマージすべき組」）。

### 4-5. `scripts/claude/tests/test_i187_frontend_verify_config.sh`: 失敗の注入を組み込む
- 今の判定（python の部分）は変えない。`MCP_JSON`・`SETTINGS_JSON` のどちらも渡されていないときだけ、判定の後に失敗の注入を行う（渡されたときは今までどおり判定だけ。自分を呼び直すときに繰り返さないため）。
- 渡されたかの判定は、今の 8〜9 行目の既定値の代入より前に取る。呼び直す先は `"${BASH_SOURCE[0]}"`（TC-03 の FG で、写しのスクリプトが自分を呼ぶため）。
- `mktemp -d` の中に `.claude/settings.json` の写しを作り、1 か所だけ壊して自分を `SETTINGS_JSON=<写し>` で呼び、終了コードと `FAIL` の行の印の組を比べる。本物のファイルは書き換えない。

| ケース | 写しの壊し方 | 期待 |
|---|---|---|
| G0 | 壊さない | exit 0・FAIL なし |
| G1 | allow から `mcp__playwright-mobile__browser_snapshot` を抜く | exit 1・FAIL は ③ だけ |
| G2 | allow に `mcp__playwright-mobile__browser_run_code_unsafe` を足す | exit 1・FAIL は ④a と ④b |
| G3 | allow に `mcp__playwright-mobile`（サーバー全体）を足す | exit 1・FAIL は ④b だけ |
| G4 | 見張りの matcher を `mcp__playwright__.*`（古い形）に戻す | exit 1・FAIL は ⑦a と ⑦b |

- 全体の終了コードは、本物の判定と G0〜G4 がすべて期待どおりのときだけ 0。

## 5. 実装手順（ステップ）
1. 見張りの実測（4-1）→ 手動テスト No.1。**済み（2026-12-29・exit 12）**
2. 4-2 の前に、共有のトークンが無効になることを一時のテストで再現する → TC-02（直す前）
3. 4-2・4-3 を直す → TC-02（直した後）・TC-01
4. 4-5 を直す → TC-03
5. 4-4 を直す → TC-04。その後、直した手順のとおりに手元で続けて 2 回流す → 手動テスト No.2（test-gate）
- 2 と 3 は順に行う。4・5 は 3 と並行してよい。
- develop に #821 が入ったら（版がそろったら）取り込み、手元の確かめを project 指定の形に切り替えてよい。

## 6. テスト計画
### 自動
- TC-01〜TC-04（docs/tests/open/I840_auto_test.md）
### 手動
- No.1 見張りの実測・No.2 手元で続けて流す（docs/tests/open/I840_manual_test.md）

## 7. ロールバック
- PR を revert する。設定・データの変更は無い。

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 見張りが実機で止まらない | ステップ 1 で最初に確かめ、止まらなければ計画を直す | 回避 |
| R2: イメージと `@playwright/test` の版のずれで、手元の project 指定の実行が落ちる | 既定のコマンドで流す（実測済み）。版をそろえるのは #821（I835） | 回避 |
| R3: 失敗の注入が、壊したのと違う理由で落ちて合格に見える | 終了コードだけでなく、FAIL の印の組が期待と同じことを比べる。壊さない写し（G0）が通ることも確かめる | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 利用者は分けない・`workers: 1` を続ける・Redis のキーを消す手順は足さない・見張りの実測を最初に行う
- ログアウトのテストは自前でログインする
Claude が決めた（技術的な選択と理由）:
- ログアウトのテストの利用者は e2e_user_c: 同じファイルにある関数をそのまま使え、重複を増やさない。ログアウトで無効になるのは、その場でログインしたトークンだけ
- 共有のトークンが無効にならないことのテストは常設にしない: 実害が出るのは E2E が 60 分を超えたときだけで、CI が落ちれば気づける（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）。直す前後で 1 回ずつ確かめる
- 版のずれの説明を 8 節に足す: #817 のマージで実際に落ちるようになり、次にずれたときも同じことが起きるため。版そのものはこのイシューでは変えない（#821・I835 の範囲）
- 失敗の注入は同じスクリプトに入れる: 判定と壊し方を並べて置け、`SETTINGS_JSON` の仕組みがすでにあるため
- 一覧 I586.md S1: 残す — 対になる F3（`worktree.md`）と一緒に直す指摘で、このイシューは `worktree.md` を触らない
- 一覧 I223.md B1〜B4・I224.md F9: 残す — bot の停止と過去の実測の話で、このイシューのファイルに関わらない
Danger Ops: 無

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 外で動く一覧のスクリプトが、引数の `{` `}` などで付け替わらずに中で動くとき、理由が表示されない。`docs/runbooks/danger-ops.md` の文字の一覧にも波かっこ・`\` が明記されていない（調査結果 6） | #613 | 見張りの部品（`.claude/hooks/unreviewed.py`）の変更で、このイシューの範囲の外。安全の側に倒れているので急がない |
| `auth.spec.ts` の I502 TC-13 が手元で 1 回落ちた（refresh が 401・再試行で通る）原因の確かめ（調査結果 7） | #694 | 原因が画面の側の動きにあるかもしれず、テストの直しだけで済むか分からない。CI では落ちていない |
| `docker-compose.yml` の e2e の準備（`npm install`・`npx playwright install`）を `command` から `entrypoint` へ移し、`npx playwright test …` を直接指定しても準備が走るようにする（`MODULE_NOT_FOUND` と版のずれの落とし穴を根本から無くす案） | #578 | `docker-compose.yml` は計画の範囲の外で、直すのに人の承認が要る。見張りの判定への影響も確かめが要る |
| e2e コンテナのイメージと `@playwright/test` の版をそろえる（#821 のマージの後も 1.66.1 と 1.66.0 でずれている。close で実測） | #835 | Dependabot の PR の受け取りの範囲。それまでは既定のコマンドで流せる（調査結果 4） |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | ログアウトのテストが `.auth/*.json` を読まず、その場のログインのトークンだけを無効にする（TC-02） |
| V2 | 2 | 読んで可 | G1〜G4 が、壊した所に当たる印だけで落ちることを比べていて、別の理由の失敗を合格にしない（TC-03） |
| V3 | 3 | 読んで可 | 見張りの実測の結果が記録され、受け入れ条件 1 を満たす（手動テスト No.1） |

## 計画変更記録
- 2026-12-29 plan-review: 指摘 3 件を反映（後に回す項目の表に版をそろえる件の行を足す・TC-02 の流し方と合否の取り方・4-5 の判定の位置と呼び直す先）。方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 要（Blocker の直しのため）
- 2026-12-29 plan-review（2 回目）: 全体を流すときの上書きのファイルは 3 行であることを、4-4・調査結果 4・5・手動テスト No.2 に書いた。TC-02 の一時のテストの import も書いた。3 回目（OK）の Info 2 件（No.2 を流す順番・project を絞る書き方）も反映した。方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 要（Blocker の直しのため）
- 2026-12-29 implement: 計画書の記載: 4-4「パスキーを使わない spec を 1 ファイルだけ流すときは、今までどおり 1 行でよい」 → 採った方法: 流す spec によらず、いつも同じ 3 行のファイルを重ねる。手順は 84 行に 1 回だけ書き、パスキーの行は原因とそこへの参照だけにする — 理由: spec がパスキーを使うかを見分ける手間と、同じ手順の 2 か所の写しを無くせる（/simplify の指摘。3 行で全体が通ることは実測済み）。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は変えない）

## レビュー結果
- [20261229_1645 判定: ✅ 完了](../../reviews/closed/I840_plan_review_20261229_1645.md)
- [20261229_1643 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I840_plan_review_20261229_1643.md)
- [20261229_1641 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I840_plan_review_20261229_1641.md)
