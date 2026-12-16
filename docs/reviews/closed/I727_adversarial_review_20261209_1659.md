# 敵対的レビュー [I727]（別プロセス・2026-12-09 16:59）

- 見た範囲: 8c75aee6a8bfca2663bdb439e1b8f87e6796e142...f015ef8bebe694cac82b1398be63c3c19bff4999
- 所要時間: 67 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I727.md の「## 必ず確かめる項目」（5 項目）
- 引き継ぎ: 引き継ぐ項目なし（I727_adversarial_review_20261209_1651.md で実験により確認済みの項目が無い）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 1 | 実験必須 | 実験で確認 | P1-E1=ran P1-E2=ran  | 確認済み（実験） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 65 秒 | 2 | 0 | $0.3721 | ― | ― | ― |
| 2 | 報告あり | 20 秒 | 0 | 0 | $0.1139 | ― | ― | ― |
| 3 | 報告あり | 16 秒 | 0 | 0 | $0.1008 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 実行した
~~~
gh run view 48254215915 --json jobs
~~~
出力の先頭:
~~~
is_error=false
{"jobs":[{"completedAt":"2026-12-09T07:42:29Z","conclusion":"success","databaseId":148131808412,"name":"Frontend Lint & Security","startedAt":"2026-12-09T07:42:07Z","status":"completed","steps":[{"completedAt":"2026-12-09T07:42:08Z","conclusion":"success","name":"Set up job","number":1,"startedAt":"2026-12-09T07:42:07Z","status":"completed"},{"completedAt":"2026-12-09T07:42:10Z","conclusion":"success","name":"Run actions/checkout@11d5960a326750d5838078e36cf38b85af677262","number":2,"startedAt":"2026-12-09T07:42:08Z","status":"completed"},{"completedAt":"2026-12-09T07:42:15Z","conclusion":"success","name":"Run actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020","number":3,"startedAt":"2026-12-09T07:42:10Z","status":"completed"},{"completedAt":"2026-12-09T07:42:24Z","conclusion":"success","name":"Install dependencies","number":4,"startedAt":"2026-12-09T07:42:15Z","status":"completed"},{"completedAt":"2026-12-09T07:42:27Z","conclusion":"success","name":"ESLint","number":5,"startedAt":"2026-12-09T07:42:24Z","status":"completed"},{"completedAt":"2026-12-09T07:42:28Z","conclusion":"success","name":"npm audit","number":6,"startedAt":"2026-12-09T07:42:27Z","status":"completed"},{"completedAt":"2026-12-09T07:42:28Z","conclusion":"success","name":"Post Run actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020","number":11,"startedAt":"2026-12-09T07:42:28Z","status":"completed"},{"completedAt":"2026-12-09T07:42:28Z","conclusion":"success","name":"Post Run actions/checkout@11d5960a326750d5838078e36cf38b85af677262","number":12,"startedAt":"2026-12-09T07:42:28Z","status":"completed"},{"completedAt":"2026-12-09T07:42:28Z","conclusion":"success","name":"Complete job","number":13,"startedAt":"2026-12-09T07:42:28Z","status":"completed"}],"url":"https://github.com/osushi0404-dev/study-app-multitenant/actions/runs/48254215915/job/148131808412"},{"completedAt":"2026-12-09T07:45:24Z","conclusion":"success","databaseId":148131808576,"name":"Harness Tests 4/4","startedAt":"2
~~~

#### P1-E2: 実行した
~~~
gh run view 48254215915 --json jobs --jq '.jobs[] | [.name, .conclusion, .startedAt, .completedAt] | @tsv'
~~~
出力の先頭:
~~~
is_error=false
Frontend Lint & Security	success	2026-12-09T07:42:07Z	2026-12-09T07:42:29Z
Harness Tests 4/4	success	2026-12-09T07:42:07Z	2026-12-09T07:45:24Z
Harness Tests 3/4	success	2026-12-09T07:42:07Z	2026-12-09T07:45:08Z
Harness Tests 2/4	success	2026-12-09T07:42:07Z	2026-12-09T07:46:58Z
Backend Lint & Security	success	2026-12-09T07:42:06Z	2026-12-09T07:43:42Z
Frontend Type Check	success	2026-12-09T07:42:07Z	2026-12-09T07:42:23Z
Frontend Production Build	success	2026-12-09T07:42:07Z	2026-12-09T07:42:41Z
Harness Tests 1/4	success	2026-12-09T07:42:07Z	2026-12-09T07:45:37Z
Frontend Tests	success	2026-12-09T07:42:07Z	2026-12-09T07:43:34Z
Backend Tests	success	2026-12-09T07:42:07Z	2026-12-09T07:49:44Z
API Types Up To Date	success	2026-12-09T07:42:07Z	2026-12-09T07:42:18Z
Harness Tests	success	2026-12-09T07:47:00Z	2026-12-09T07:47:04Z
~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I727] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | V2 は静的読解。V5 は P1-E2 |

**V2（読んで確かめた）**
- `assign` は、重複を除いた各ファイルを必ず 1 つの組に割り当てる。全部の組を合わせると、全ファイルがちょうど 1 回ずつになる。
- 重みの一覧が無い場合は、全部が既定の重みになる。一覧に載っていないテストも既定の重みで扱う。重みは並び順にしか効かないので、分割の正しさは変わらない。
- N がテスト数より多いと空の組ができる。ほかの組が全部を流すので、取りこぼしは起きない。

**V5（実験で確かめた・P1-E2。P1-E1 は出力が途中で切れた）**
- 5 つのジョブはすべて conclusion が `success` だった。
- 4 つの分けたジョブの startedAt はどれも 07:42:07 で、同時に動いている。
- 各ジョブの時間は次のとおり。最長は 2/4 の 291 秒（4 分 51 秒）で、6 分以内に収まっている。

| ジョブ | 時間 |
|---|---|
| 1/4 | 07:42:07〜07:45:37 = 210 秒 |
| 2/4 | 07:42:07〜07:46:58 = 291 秒 |
| 3/4 | 07:42:07〜07:45:08 = 181 秒 |
| 4/4 | 07:42:07〜07:45:24 = 197 秒 |

- まとめの `Harness Tests` は 07:47:00 に始まり、4 秒後の 07:47:04 に success で終わった。これは 2/4 の完了の直後で、全部の組を待っている。
- 手動テスト 1・2 の記録とすべて一致する。
- CI 全体は `Backend Tests` の 07:42:07〜07:49:44 = 457 秒で、記録の値と一致する。
- `CI_WAIT: OK` は GitHub 側のジョブからは直接観測できない。手動テスト 3 の記録（`CI_WAIT: OK`・420 秒でジョブがそろった）に頼る。ジョブ名 `Harness Tests` は上の一覧に実在し、完了しているので、記録と矛盾しない。

> ITEM: V2 RESULT=read
> ITEM: V5 RESULT=experiment EXP=P1-E1,P1-E2
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I727] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 2 | TC-06 は step の `run` に `RESULTS` を直接渡して流す。`env: RESULTS: ${{ join(needs.*.result, ' ') }}` の式そのものは確かめない。後から式が一部のジョブの結果だけに変わっても通る。ただし needs の全件は TC-05 が見ている。 | test_i727_harness_shard.sh:207-224 | 静的読解。ci.yml:268 の式は今は正しい |
| Low | 2 | TC-05 と TC-06 は、まとめのジョブに `continue-on-error: true` や step の `if: false` が足された写しを検出しない。意図的な弱体化にあたる。既知 F3 に近い。 | test_i727_harness_shard.sh:203-224 | 静的読解 |

V1 は成立している。
- ci.yml の `harness-tests` ジョブは `if: always()`（262 行）を持つ。TC-05 は `if` が `always()` であることを確かめている（156-157 行）。
- TC-05 は `needs` が組のジョブ全部と一致することも確かめる。needs を減らした写しと `if` を消した写しで落ちる。
- TC-06 は ci.yml の本物の step（`RESULTS` を env に持つもの）の `run` を取り出し、結果の組み合わせごとに bash で流す。
  - 空の入力と success 以外が混ざった入力は、exit が 0 以外になる（ci.yml:270-276）。
  - success だけのときは exit 0 になる。
  - `run` を `true` に差し替えた写しは FG-06 で不合格になる。
- 判定そのものを流して確かめており、実装の再確認にはなっていない。

Critical/High に当たる新規の欠陥は見つからなかった。

探索した仮説:
- TC-06 が実装の再確認にとどまっていないか
- `if: always()` の検査が空振りしないか
- `RESULTS` の式の改悪を止められるか
- まとめのジョブに `continue-on-error` を足されたとき検出できるか

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I727] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- 範囲の差分は docs（計画書・レビュー記録・手動テスト記録）だけで、ワークフロー・スクリプトは変わっていない。このため V4 で心配する secrets・`pull_request_target`・権限の拡大・`detect-secrets` の SKIP の追加は、この範囲の差分には無い。
- V3 は、前の周の観点 3 の報告（ジョブの消去・番号の重複・needs の欠け・`if` の欠けの写しを TC-05 が不合格にする）と同じ読みで、範囲内の変更はそれを覆さない。
- 手動テストの記録は、実結果の欄が埋まった。これは V5 の裏取りの材料になる。

> 前の周の記録を読み直してはいない。ci.yml・テストの本体も今回は開いていない。V3・V4 の判定は、差分の範囲と前の周の報告に基づく。

> ITEM: V3 RESULT=read
> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: f015ef8bebe694cac82b1398be63c3c19bff4999
ROUNDS: 1
VERDICT: OK
