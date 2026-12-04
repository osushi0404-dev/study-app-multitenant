# 敵対的レビュー [I502]（別プロセス・2026-12-04 16:51）

- 見た範囲: origin/develop...60be00b1bf6772a1492d88efdf0bf31f80a342b6
- 所要時間: 64 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I502.md の「## 必ず確かめる項目」（5 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |
| V2 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 60 秒 | 1 | 0 | $0.6111 | ― | ― | ― |
| 2 | 報告あり | 28 秒 | 0 | 0 | $0.2718 | ― | ― | ― |
| 3 | 報告あり | 30 秒 | 0 | 0 | $0.2807 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 実行した
~~~
docker compose exec -T frontend node -e "for (const v of ['/./\\\\evil.example','/.//evil.example','/a/..//evil.example','/\t/evil.example']) { const u = new URL(v, 'http://localhost:3000'); console.log(JSON.stringify(v), u.origin, JSON.stringify(u.pathname)); }"
~~~
出力の先頭:
~~~
is_error=false
"/./\\evil.example" http://localhost:3000 "//evil.example"
"/.//evil.example" http://localhost:3000 "//evil.example"
"/a/..//evil.example" http://localhost:3000 "//evil.example"
"/\t/evil.example" http://evil.example "/"
~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I502] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | 戻り先の判定 | `safeNextPath` が返す値の先頭が `//` になる場合がある。入り口の検査は元の文字列の先頭が `//` か `/\` かどうかだけを見る。`new URL` が `.` の区間を畳んだあとの pathname は再検査していない。`/./\evil.example`・`/.//evil.example`・`/a/..//evil.example` は検査を通り、返り値が `//evil.example` になる。origin は同じなので origin の比べも通る。この値で `navigate('//evil.example')` を呼ぶと、`history.pushState` が別オリジンの URL として `SecurityError` を出すと推定される。よそのサイトへの転送にはならず、ログイン成功後に画面が壊れる程度の影響にとどまる。ただし、計画書 R1 の「同じサイトのパスだけを通す」の不変条件には反する。直し方は、返り値が `/` で始まり `//` で始まらないことを最後にもう一度確かめること。`pathname` が `//` で始まるなら null にする。 | `frontend/src/utils/redirect.ts:17-20` | P1-E1 の結果: `"/./\\evil.example"`・`"/.//evil.example"`・`"/a/..//evil.example"` はいずれも origin が `http://localhost:3000`、pathname が `"//evil.example"`。`navigate` で `SecurityError` になる点は静的な推定で、実測していない。 |
| Low | 戻り先の判定（補足） | `/\t/evil.example` は P1-E1 で origin が `http://evil.example` になった。origin の比べで確かに落ちるので、計画どおり安全。TC-09 がこの値で確かめている。 | `redirect.ts:18` | P1-E1 の結果。問題なし。 |

V1・V5・V4 は、よそのサイトへの転送の穴も、計画書の記述との食い違いも見つからなかった。上の Medium は、V1 の「`//` で始まる値が `/dashboard` になる」に隣り合う別の抜け道だ。このため V1 の確認は、計画に挙がった 6 値については成立する。ただし `//` を畳みで作る形は TC-09・TC-11 が確かめていない。

## 項目ごとの確認結果
- V1: 計画に挙がった 6 値は、TC-09 の `safeNextPath` の単体テストと、TC-11 のログイン画面の結合で `/dashboard` になることを確かめている。畳みで先頭が `//` になる形は確かめていない。
- V5: TC-15 は `setAuthToken` の既定のヘッダー、logout の窓口の 401、延長の送信が 0 件、ヘッダーが未定義、本文が今の refresh であることを確かめている。
- V4: TC-13 は本物のサーバーに対して延長の応答 200 と refresh の入れ替わりを見ている。

> ITEM: V1 RESULT=experiment EXP=P1-E1
> ITEM: V5 RESULT=read
> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I502] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | false-green | 元の要求側の `originalRequest._retry = true`（`api.ts:128`）を外しても、TC-01〜TC-07 はすべて通る。そのため「延長が成功したのに、やり直した要求がまた 401 になったとき、延長を繰り返さない」という保証が無い。<br>・TC-01・TC-02・TC-03・TC-05 は、やり直しの GET が必ず 200 を返す。<br>・TC-04 と TC-06 は、延長自体が 401 になるので、やり直しの段まで進まない。<br>・計画書 §2 は「延長の通信そのものが 401 のとき延長をもう一度試さない」だけを条件にしている。V2 が言う「`_retry` を外すと落ちるか」のうち、延長の通信側の `_retry`（`REFRESH_TOKEN_REQUEST`）は落ちる。元の要求側の `_retry` は落ちない。<br>・外すと、延長が 200 でやり直しが常に 401 になる場合に、延長とやり直しが際限なく続く。これは実害のある退行になりうる。 | `api.ts:127-128`・`api.refresh.test.ts` 全体 | 静的読解のみ。TC を 1 つずつ追って、やり直しが 401 になるケースが無いことを確かめた。 |
| Low | 実装との食い違い | TC-04 の FG 記録は「延長の通信の `_retry` を外すと落ちる」だが、実際の失敗の形は「延長が 2 件」ではない。<br>・延長の 401 が応答インターセプタに入る。<br>・そこで `refreshAccessTokenOnce` が、走っている自分自身の `refreshPromise` を待つ。<br>・その結果、自己待ちのデッドロックになり、Jest のタイムアウトで落ちる。<br>・テストとしては落ちるので false-green ではない。ただし `expect(refreshCalls).toHaveLength(1)` の表明は、この壊し方では効いていない。 | `api.ts:130,147-153` | 静的読解のみ。 |

V2 の本体の確認結果は次のとおり。
- TC-03 は、まとめ（`refreshAccessTokenOnce`）を外すと落ちる。GET は 3 本あり、延長のモックは常設の `reply` で、延長の件数を 1 件と確かめているため。
- TC-04 は、延長の通信側の `_retry` を外すと落ちる。落ち方は上の Low のとおり、タイムアウトである。

補足として、必要なら次の追加テストを勧める。
- 延長は 200、元の GET は常に 401 とする。
- 延長が 1 件で、`client.get` が 401 で失敗することを確かめる。

探索した仮説:
- まとめを外す。
- 延長の通信側の `_retry` を外す。
- 元の要求側の `_retry` を外す。
- TC-05 の別タブの経路。
- ログイン画面にいるときのリダイレクトの扱い。

> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I502] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 機密情報の記録 | `AuthContext.logout` の `console.error('Logout error:', error)` が、axios のエラーを丸ごと出す形のまま残っている。`authService.logout()` は失敗を投げないので、通常は通らない。`handleLogout` が将来投げるようになると、エラーの中の refresh トークンが出る。計画 V3 の「本イシューで触る範囲に丸ごと出す箇所が残っていないか」に当たるが、現状は届かない経路なので Low。 | `frontend/src/contexts/AuthContext.tsx:233` | 静的読解 |
| Low | 機密情報の記録 | 要求インターセプタのエラー側の `console.error('Request interceptor error:', error)` が生の error を出す。設定の段階で失敗した場合だけで、要求の本文はここで載りうる。 | `frontend/src/services/api.ts:97` | 静的読解 |

V3 の本体は確認できた。延長・ログアウト・利用者の確かめ・ログインの失敗の記録は、`describeError` で status か短い文だけを出している。`ErrorToast` の `console.log` は 3 行とも消えている。`REACT_APP_ENABLE_API_LOGGING` の記録も、URL に `/auth/` を含む通信は `loggableData` で中身を隠している。`describeError` が返すのは数値か `'network'` などの短い文字列だけで、本文・ヘッダーは返さない。ログイン失敗の経路は `Login.tsx:93` が `describeError` を使っている。

探索した仮説:
- 失敗の記録からトークン・パスワードが漏れる。上の 2 件は Low で、`NEW_HIGH` には数えない。
- 開発の通信の記録で `/auth/` 以外のパスが認証の通信を運ぶ。passkey などの認証の窓口は `/api/auth/` 配下であることだけを確認し、passkey 専用のファイルまでは読んでいない。
- `X-User-Actions` ヘッダー経由の漏れ。トークンを含む証拠は見つからなかった。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 60be00b1bf6772a1492d88efdf0bf31f80a342b6
ROUNDS: 1
VERDICT: OK
