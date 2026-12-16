# 敵対的レビュー [I666]（別プロセス・2026-12-08 10:17）

- 見た範囲: origin/develop...7cda67334e2065225adfcdb7310730f500439ac8
- 所要時間: 28 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（21 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I666.md の「## 必ず確かめる項目」（6 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V6 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 23 秒 | 0 | 0 | $0.2616 | ― | ― | ― |
| 2 | 報告あり | 16 秒 | 0 | 0 | $0.2408 | ― | ― | ― |
| 3 | 報告あり | 19 秒 | 0 | 0 | $0.2527 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I666] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- **巻き戻りの穴（V1）**
  - `complete_signup` は、組織、利用者、パスキーの順に、1 つの外側 `transaction.atomic()` の中で作る。
  - `verify_and_create_passkey` が `PasskeyError` を投げるのは、検証が失敗した場合と重複した場合だけ。どちらも内側の `atomic` や `except` の外で投げるので、外側の `atomic` がそのまま巻き戻す。
  - challenge は `take_challenge` が別の `atomic` で先に消してコミットする。そのため、失敗した試行でも 2 度使えない。
  - 目的違い（ログイン用の challenge）は、`purpose=SIGNUP` で絞り込むので `None` になり、`VERIFY_FAILED` になる。期限切れと存在しない ID も同じ扱い。
  - TC-09 は `before = counts()` を取ってから、別の challenge の応答と別の origin の応答を送る。どちらも本物の `SoftAuthenticator` の応答を通し、検証は差し替えていない。巻き戻りの前後で、組織・利用者・パスキーの件数を比べている。
  - TC-10 は、1 回目の成功の後に `before` を取る。その後の 2 回目、期限切れ、ログイン用、存在しない UUID の失敗後に、件数が変わらないことを確かめている。
- **入力の差し替え（V2）**
  - `SignupOptionsSerializer` は決まった欄だけを受ける。`role`・`organization`・`is_staff`・`is_superuser` は捨てられる。
  - `create_user` の `role` は `kind` だけから決まる。所属も `kind` だけから決まる。
  - TC-11 は、組織で使う場合とひとりで使う場合の両方で、これらの値を送って結果を確かめている。
- **complete での差し替え（V3）**
  - `SignupCompleteView` は `WebAuthnCredentialSerializer`（`challenge_id` と `credential`）だけを使う。入力はすべて `row.signup_data` から取る。
  - TC-12 は、本文に別の `user_id`・`email`・`kind` を加えて送り、options で確かめた値で作られることを確かめている。
- **細かい確認**
  - メールアドレスの大文字小文字の違いは、`email__iexact` で確かめている。
  - `category_id` は complete で引き直し、`select_for_update` で行をロックしている。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I666] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | false-green | TC-09 は件数が変わらないことだけを見ている。失敗が「組織・利用者を作った後のパスキー検証」で起きたのか、作る前の段階で起きたのかは区別できない。ただし (a) と (b) のどちらも、`take_challenge` を通った後に atomic の中で組織と利用者を作ってから検証が失敗する。atomic を外すと件数が増えるので、巻き戻しの回帰は検出できる。 | `backend/accounts/tests/test_I666_signup.py` の `test_tc09_bad_credential_rolls_back` | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- 検証の差し替え（`mock.patch`）で飛ばしていないか。テストファイルに patch や mock は無い。応答は `SoftAuthenticator.registration_response` で作り、`verify_and_create_passkey` の本物の検証を通っている。
- (a)「別の challenge で作った応答」と (b)「別の origin」は、本物の検証失敗として 400 の `VERIFY_FAILED` になる。`counts()`（Organization・User・Passkey）を前後で比べているので、比較は実質的な内容になっている。
- 使用済み challenge の再利用は 400 で、件数も変わらない。
- pytest-django のテスト全体のトランザクションの中でも、`complete_signup` の `transaction.atomic()` はセーブポイントになる。`PasskeyError` で内側が巻き戻るので、巻き戻しは本物の挙動を表している。

> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I666] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | V6 | options と complete が「このユーザーIDは使えません」「このメールアドレスは使えません」を欄ごとに返すので、登録済みかどうかが分かる。イシューが列挙対策（設計書 12.4）を後に回すと明記している項目なので、Low として書く。 | serializers.py `validate_user_id`・`validate_email` | 静的読解（後に回す側） |
| Low | V4 | ひとりで使う人は共有の「個人用」組織に入る。開発側の管理者からは、その人たちが見える。これはイシューが受け入れた残余リスクで、#665 で直す。 | 0027・signup.py | 静的読解 |

V4 と V6 について、新しい Critical・High は見つからなかった。

- **V4**
  - 利用者の `organization` は、サーバーが `kind` から決める。リクエストの値は使わない。
  - 組織で使う人は、新しく作った組織の `admin` になる。
  - ひとりで使う人は、共有の組織の `user` になる。管理系の API は 403 になる。
  - 科目・問題の絞り込みは既存の `tenant_scope` が利用者の組織で行う。TC-14 は他組織の科目・問題・メンバーが見えないことを確かめている。
  - 「ランキング」や「リーダーボード」にあたるコードを grep したが、見つからなかった。同じ組織の他の利用者が一覧に出る経路は、この範囲では見つからなかった。
- **V6**
  - カテゴリーが返すのは `id`・`name`・`description` だけで、全組織に共通の公開情報。
  - options が返すのは、入力した値を元にした WebAuthn の options と `challenge_id` だけ。
  - 他人の情報は返さない。ただし、重複の判定の文言で存在が分かる点は上の Low のとおり。

探索した仮説:
- 送った role・organization で権限や所属を変えられないか。
- 共有の組織の利用者どうしが互いを見られないか。
- 認証なしの 3 本の応答から、他人の情報が漏れないか。

> ITEM: V4 RESULT=read
> ITEM: V6 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 7cda67334e2065225adfcdb7310730f500439ac8
ROUNDS: 1
VERDICT: OK
