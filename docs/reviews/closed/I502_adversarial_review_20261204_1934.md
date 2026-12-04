# 敵対的レビュー [I502]（別プロセス・2026-12-04 19:34）

- 見た範囲: 50b5d878b6cb90fdf19080791f8ee9adbb640f8b...1dbb2e741dca4dab47cfa31f1cae65b5b670aca2
- 所要時間: 39 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I502.md の「## 必ず確かめる項目」（5 項目）
- 引き継ぎ: 引き継がない（I502_adversarial_review_20261204_1707.md の REVIEWED_COMMIT 50b5d878b6cb90fdf19080791f8ee9adbb640f8b から HEAD までに記録の場所の外が変わった: .claude/skills/fix-loop/SKILL.md .claude/skills/implement/SKILL.md .claude/skills/test-gate/SKILL.md .github/workflows/ci.yml .github/workflows/dependency-audit.yml docker-compose.yml docs/runbooks/common-commands.md docs/runbooks/dependency-audit.md docs/runbooks/frontend-verify.md frontend/.dockerignore frontend/.env.development frontend/.env.production frontend/Dockerfile frontend/Dockerfile.dev frontend/README.md frontend/docker-entrypoint.sh frontend/eslint.config.mjs frontend/index.html frontend/package-lock.json frontend/package.json frontend/public/index.html frontend/src/components/AIQuestionGenerator.tsx frontend/src/components/AccessibilityProvider.tsx frontend/src/components/__tests__/AccessibilityProvider.test.tsx frontend/src/components/__tests__/ExplanationText.test.tsx frontend/src/components/__tests__/ImageUploadArea.test.tsx frontend/src/components/__tests__/Layout.members.test.tsx frontend/src/components/__tests__/MediaImage.test.tsx frontend/src/components/__tests__/ProblemImageList.test.tsx frontend/src/components/__tests__/ProblemPreview.test.tsx frontend/src/components/__tests__/QuizChoices.test.tsx frontend/src/components/__tests__/TodayReviewCard.test.tsx frontend/src/components/members/__tests__/StaffCredentialsCard.test.tsx frontend/src/components/settings/__tests__/LearningSubjectsCard.test.tsx frontend/src/components/settings/__tests__/PasskeyReauthDialog.test.tsx frontend/src/components/settings/__tests__/PasskeysCard.test.tsx frontend/src/contexts/__tests__/AuthContext.passkey.test.tsx frontend/src/contexts/__tests__/NotificationContext.test.tsx frontend/src/hooks/__mocks__/useMediaImage.ts frontend/src/pages/UserCreate.tsx frontend/src/pages/UserEdit.tsx frontend/src/pages/__tests__/Dashboard.test.tsx frontend/src/pages/__tests__/Login.test.tsx frontend/src/pages/__tests__/MemberManagement.test.tsx frontend/src/pages/__tests__/PasskeySetup.test.tsx frontend/src/pages/__tests__/QuizManagement.source.test.tsx frontend/src/pages/__tests__/QuizSession.review.test.tsx frontend/src/pages/__tests__/QuizSession.source.test.tsx frontend/src/pages/__tests__/QuizSession.start.test.tsx frontend/src/pages/__tests__/QuizSession.test.tsx frontend/src/pages/__tests__/QuizSession.weak.test.tsx frontend/src/pages/__tests__/Register.test.tsx frontend/src/pages/__tests__/Settings.test.tsx frontend/src/pages/__tests__/Statistics.test.tsx frontend/src/react-app-env.d.ts frontend/src/services/__tests__/api.refresh.test.ts frontend/src/services/__tests__/api.test.ts frontend/src/services/__tests__/auth.service.test.ts frontend/src/services/api.ts frontend/src/setupProxy.js frontend/src/setupTests.ts frontend/src/utils/apiResponseUtils.ts frontend/src/vite-env.d.ts frontend/vite.config.ts rules/react-coding-standards-integrated.md scripts/claude/tests/test_fix_review.sh scripts/claude/tests/test_i109_dependency_audit.sh）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 35 秒 | 0 | 0 | $0.3390 | ― | ― | ― |
| 2 | 報告あり | 26 秒 | 0 | 0 | $0.2933 | ― | ― | ― |
| 3 | 報告あり | 22 秒 | 0 | 0 | $0.2828 | ― | ― | ― |

## 実験
- ⛔ 実験の後に作業ツリーが変わった（この周の実験はすべて無効。ファイルは消していない・戻していない）: docs/reviews/open/I502_review.md

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I502] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | V1 | `/login/`（末尾スラッシュ）は `pathname === LOGIN_PATH` の完全一致を通り抜けるため、ログイン画面が戻り先になりうる。同じサイトの中なので、よそのサイトへ飛ぶ形ではない。既知の F5 と同じ。 | `frontend/src/utils/redirect.ts:21` | 静的読解 |

反証失敗（Critical/High の新規指摘なし）。探索した仮説は次の 3 本。

1. **戻り先の検証の抜け道**（`safeNextPath`）
   - `//evil.example` と `/\evil.example` は、先頭の文字の確認で落ちる。
   - `https://evil.example` と `javascript:alert(1)` は、`/` で始まらないので落ちる。
   - `%2F%2Fevil.example` は、`/` で始まらないので落ちる。クエリから取り出すときに一度復号されて `//evil.example` になる場合も、先頭の `//` の確認で落ちる。
   - `/\t/evil.example` は、`new URL` がタブを取り除いて `//evil.example` と読み、origin の比べで落ちる。
   - `/.//evil.example`・`/a/..//evil.example` は、`.` の区間を畳んだ後の `pathname` の `//` の確認で落ちる。
   - `Login.tsx:56-57` は、`next` と `state.from` のどちらもこの関数を通してから使う。
   - TC-09 の `redirect.test.ts:19-26` は、単体で上の値を直接確かめる。
   - TC-11（`Login.test.tsx:124-132`）は `%2F%2Fevil.example`・`https%3A%2F%2Fevil.example`・`javascript%3Aalert(1)` の 3 つで、ログイン後にダッシュボードへ移ることまで確かめる。
   - `/\evil.example` と `/\t/evil.example` は、TC-11 ではなく TC-09 の単体テストだけが見る。単体で落ちるうえ、`Login.tsx` が必ずこの関数を通すので、抜けにはならない。
2. **V5**（TC-15・`auth.service.test.ts:51-69`）
   - 手順は次のとおり。
     - `setAuthToken('expired-access')` と `localStorage` への保存を行う。
     - logout を 401 で返す。
     - refresh の URL に 200 を返すモックを置く。
   - 確かめている内容は次の 5 点。
     - logout の呼び出しが 1 回だけであること。
     - 本文が `{ refresh: 'current-refresh' }` であること。
     - `Authorization` ヘッダーが無いこと。
     - 延長の呼び出しが 0 回であること。
     - トークンが消えること。
   - `api.ts:68-70` は `skipAuthHeader` のときに `config.headers.delete('Authorization')` を呼ぶ。`setAuthToken` が `defaults.headers.common` に入れた既定のヘッダーも、ここで外れる。
3. **V4**（TC-13・`e2e/tests/auth.spec.ts:46-61`）
   - 本物のサーバーにログインした後、`accessToken` を `invalid-access` に差し替えて `/dashboard` を開き直す。
   - `/api/auth/refresh/` の応答が 200 であること、画面が `/dashboard` に残ること、`refreshToken` が前と変わっていることを確かめる。

実験は流していない。上の確認はすべて読みで足りた。

> ITEM: V1 RESULT=read
> ITEM: V5 RESULT=read
> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I502] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解（`api.ts` と `api.refresh.test.ts` を読んだ。実験は実行していない） |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。

1. **TC-03 が「まとめ」を外しても通る。**
   - `refreshAccessTokenOnce`（`api.ts:147-154`）を外し、各 401 が `refreshAccessToken` を直接呼ぶと、3 件の 401 が 3 回の POST を起こす。
   - TC-03 のモックは `.reply`（`replyOnce` ではない）なので 3 回とも成功する。
   - `expect(refreshCalls(mock)).toHaveLength(1)`（87 行）は 3 回になって落ちる。落ちる向きは正しい。
   - 3 件を `Promise.all` で同時に投げているので、まとめる条件の検証にもなっている。
2. **TC-04 が `_retry` を外しても通る。**
   - 延長のリクエストは `REFRESH_TOKEN_REQUEST`（`_retry: true`、`api.ts:26`）付きで送られる。
   - `_retry: true` を外す、または 127 行の `!originalRequest._retry` の条件を外すと、延長の 401 もこのインターセプタに入る。
   - そこで `refreshAccessTokenOnce` が、走っている自分自身の Promise を待つ。デッドロックして時間切れ（タイムアウト）で落ちる。
   - 通ってしまう（false-green になる）経路は見つからなかった。
3. **TC-04 / TC-16 が実装の再確認になっている。**
   - TC-04 は、延長の呼び出しが 1 回、3 つのトークンが消えること、移動が 1 回で宛先が `/login?reason=session_expired&next=...` であることを確かめている。実装の内部の呼び出しではなく、見える結果で確かめている。
   - `originalRequest._retry = true`（128 行）だけを外す変更は、TC-16（再度 401 でも延長が 1 回）が落とす。TC-04 の役目ではなく、TC-16 が受け持っている。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V3 RESULT=not_done
> ITEM: V4 RESULT=not_done
> ITEM: V5 RESULT=not_done
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I502] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | V3 | `AuthContext.logout` の catch が、axios のエラーを丸ごと `console.error('Logout error:', error)` に出している。ただし `authService.logout`（`auth.service.ts:49`）は API の失敗を `describeError` で自分で受けるので、ここに届くのは想定外の例外だけ。計画の残余リスク処遇で #484 に回すと明記済み。 | `frontend/src/contexts/AuthContext.tsx:233` | 静的読解（Grep と Read） |
| Low | V3 | 要求インターセプタのエラー側が `console.error('Request interceptor error:', error)` で、エラーを丸ごと出している。要求を組み立てる段階の例外にだけ当たる。これも計画で #484 に回すと明記済み。 | `frontend/src/services/api.ts:97` | 静的読解 |

どちらも既知の扱いなので、`NEW_CRITICAL` と `NEW_HIGH` の件数には数えない。

反証失敗（Critical/High の新規指摘なし）。探索した仮説は次の 3 つ。
- 延長・ログアウト・利用者の確かめ・ログインの失敗の記録に、トークンやパスワードが出る経路が残っていないか。
  - `api.ts:177`、`auth.service.ts:49`、`AuthContext.tsx:67`、`Login.tsx:93` はいずれも `describeError`（status か短い文だけを返す）を通している。
  - 開発の通信の記録（`api.ts:88-123`）は、`/auth/` を含む URL の本文を出さない（`loggableData`）。
  - `/auth/` の外では本文・params を出す。トークンやパスワードを運ぶ API は `/auth/` 配下なので、通常の書き方では漏れない。
- `X-User-Actions` や `Authorization` のヘッダーが記録に出ていないか。記録に出しているのは status・data・params だけで、ヘッダーは出していない。
- 触る範囲の外に axios のエラーを丸ごと出す箇所が残っていないか。残りは上の 2 件と、計画で #484 に回した 42 か所だけ。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 1dbb2e741dca4dab47cfa31f1cae65b5b670aca2
ROUNDS: 1
VERDICT: HIGH
