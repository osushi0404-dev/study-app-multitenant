# 診断レビュー [I666]
## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| Info | 影響調査 | 自分で grep して確かめた。この文言の参照は `e2e/tests/auth.spec.ts:94` と `Login.test.tsx:148`（「出ない」ことの確認）だけで、メモの記載と一致した。`/register` を使う E2E も auth.spec.ts のこのテストだけだった。 | e2e/tests |
| Info | 対応方針 | 案 A では、押して `/register` に移る部分（auth.spec.ts:94-95）を `page.goto('/register')` に置き換えることになる。URL の確認は残してよい。 | auth.spec.ts:94-95 |
| Info | 根本原因 | 根本原因は、計画で入口を変えたのに、implement の影響範囲の grep が `frontend/src` だけで `e2e/` を含めていなかったこと。因果は成立している。同じ見落としを防ぐため、影響範囲の grep を e2e と docs まで広げる手順の改善を retro で扱うとよい。ただし修正のゲートではない。 | 診断メモ「根本原因」 |
## 影響調査の網羅性評価
同型の見落としを調べている。範囲は e2e、frontend/src、docs/runbooks。`/register` を前提にする別の E2E も調べ済みで、私の再 grep でも追加の参照は無かった。docs/tests/closed の参照は過去の記録なので、修正の対象外で問題ない。代替案 B と C の棄却理由は計画（入口は 1 つ）と #668 の範囲に沿っている。推奨案 A は根本原因に的確で、副作用も無い。

VERDICT: OK
