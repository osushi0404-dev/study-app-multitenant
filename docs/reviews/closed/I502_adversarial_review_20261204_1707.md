# 敵対的レビュー [I502]（別プロセス・2026-12-04 17:07）

- 見た範囲: 60be00b1bf6772a1492d88efdf0bf31f80a342b6...50b5d878b6cb90fdf19080791f8ee9adbb640f8b
- 所要時間: 26 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I502.md の「## 必ず確かめる項目」（5 項目）
- 引き継ぎ: 引き継がない（I502_adversarial_review_20261204_1651.md の REVIEWED_COMMIT 60be00b1bf6772a1492d88efdf0bf31f80a342b6 から HEAD までに記録の場所の外が変わった: frontend/src/services/__tests__/api.refresh.test.ts frontend/src/utils/__tests__/redirect.test.ts frontend/src/utils/redirect.ts）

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
| 1 | 報告あり | 22 秒 | 0 | 0 | $0.1668 | ― | ― | ― |
| 2 | 報告あり | 19 秒 | 0 | 0 | $0.1470 | ― | ― | ― |
| 3 | 報告あり | 17 秒 | 0 | 0 | $0.1427 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I502] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | テストの範囲 | TC-11 は結合テストで、確かめる戻り先は 3 値だけ（`%2F%2Fevil.example`・`https%3A%2F%2Fevil.example`・`javascript%3Aalert(1)`）。`/\evil.example`・`/\t/evil.example` と、畳みで `//` になる形は、`safeNextPath` の単体テスト（TC-09）だけで確かめている。ただし `Login` が `safeNextPath` を通すことは TC-11 の 3 値で落ちるので確かめられている。TC-09 の単体の関数が同じ関数を使うため、実害は無い。 | `Login.test.tsx:122-130` | 静的読解 |

V1: 前回の周の Medium（畳んだ後の `//`）は `redirect.ts:20` で直っている。`/.//evil.example` などは origin が同じで pathname が `//evil.example` になる。20 行目の確かめで null になる。この点は前の周の P1-E1 の実測で裏付けがある。新たな抜け道は見つからなかった。

- 先頭が `/` でない値は 12 行目で、`//` と `/\` で始まる値も同じ行で落ちる。
- `/\t/evil.example` は origin の比べで落ちる。
- `%2F%2Fevil.example` は `URLSearchParams` が復号すると `//evil.example` になり、12 行目で落ちる。
- `javascript:` は先頭が `/` でないので落ちる。

V5: TC-15 は次の点を確かめている。
- `setAuthToken('expired-access')` で既定のヘッダーを入れたうえで、ログアウトの通信が 1 件で、本文が `current-refresh` であること。
- `Authorization` が未定義であること。
- 延長の通信が 0 件であること。
- ローカルの 3 つが消えること。

`setAuthToken` の既定のヘッダーが外れていることは、ヘッダー未定義の確認で足りる。

V4: TC-13 は、`/api/auth/refresh/` の応答の status が 200 であること、URL が `/dashboard` のままであること、refresh が前と違い空でないことを確かめている。

探索した仮説:
- 畳みの後の `//`
- バックスラッシュ
- タブ
- 百分率符号化
- `javascript:`
- `/login/` の変形（これは既知の F5）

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
| Low | 落ち方の質 | TC-16 は元の要求の `_retry = true` を外すと落ちる。ただし落ち方はメモリ切れ（Jest のヒープ不足）になり、`toHaveLength(1)` の表明が効く形ではない。外すとやり直しの 401 でまた延長が始まり、`refreshPromise` が `finally` で空になるため延長が際限なく続く。テストは落ちるので false-green ではない。落ち方が不安定で、CI のワーカーごと落ちる恐れがある。 | `api.refresh.test.ts:89-98`、`api.ts:127-137` | 静的読解。`docs/reviews/open/I502_review.md` に書かれた失敗の注入の結果（`JavaScript heap out of memory`）と一致する。 |
| Low | 落ち方の質（既知の再掲） | TC-04 は延長の通信側の `_retry` を外すと、自己待ちのデッドロックによるタイムアウトで落ちる。これは前の周の観点 2 の Low と同一で、新規には数えない。 | `api.ts:130,164` | 静的読解 |

V2 の確認結果は次のとおり。
- TC-03 は、まとめ（`refreshAccessTokenOnce`）を外すと落ちる。GET が 3 本、延長のモックは常設の `reply`、延長の件数を 1 件と確かめているため、延長が 3 件になって落ちる。
- TC-04 は、延長の通信側の `_retry`（`REFRESH_TOKEN_REQUEST`）を外すと落ちる。延長の 401 が応答インターセプタに入って自己待ちになり、タイムアウトで落ちる。
- 前の周の Medium（元の要求側の `_retry` を確かめるテストが無い）は TC-16 で塞がれている。
  - 延長が 200 でも GET が常に 401 の場合に、延長が 1 件・GET が 2 件であることを確かめている。
  - 実装を再確認しているだけのテストではなく、`_retry` を外すと挙動が変わる。

探索した仮説:
- まとめを外す。
- 延長の通信側の `_retry` を外す。
- 元の要求側の `_retry` を外す。
- TC-05 の `reply` 関数が、`localStorage` を書き換えたうえで 401 を返す。この形で別タブの経路が実際に通る。

> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I502] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 機密情報の記録 | `Register.tsx` は、登録の失敗時に axios のエラーを丸ごと出す。さらに `error.response?.data` も出す。登録の本文にはパスワードが入る。ただし登録は本イシューの変更の範囲外で、既知の `AuthContext.logout` と要求インターセプタの指摘と同種。 | `frontend/src/pages/Register.tsx:291-292` | 静的読解 |

V3 の対象である延長・ログアウト・利用者の確かめ・ログインの失敗の記録は、`describeError` を通っている（`api.ts:177`・`auth.service.ts:49`・`AuthContext.tsx:67`・`Login.tsx:93`）。

開発用の通信の記録は 3 か所とも `loggableData` を通る。このうち `/auth/` を含む URL の中身は隠される（前回の確認どおり）。

差分が追加した `safeNextPath` の修正と TC-16 は、トークンやパスワードの記録に影響しない。

探索した仮説:
- 本イシューで触った経路に、生のエラーを出す箇所が残っている。見つからなかった。
- 前回の確認以外の経路で、トークンが記録に出る。見つからなかった。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 50b5d878b6cb90fdf19080791f8ee9adbb640f8b
ROUNDS: 1
VERDICT: OK
