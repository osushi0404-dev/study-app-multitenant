# 敵対的レビュー [I814]（別プロセス・2026-12-29 02:18）

- 見た範囲: origin/develop...365c66cd15079bdc5cf7db7ebd24de30bfc3a07d
- 所要時間: 49 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 1 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I814.md の「## 必ず確かめる項目」（5 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 1 | 実験必須 | 未実施 | ― | 未検証（未実施） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 47 秒 | 1 | 1 | $0.5178 | ― | ― | ― |
| 2 | 報告あり | 23 秒 | 0 | 0 | $0.2517 | ― | ― | ― |
| 3 | 報告あり | 16 秒 | 0 | 0 | $0.2450 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 拒否された
~~~
bash scripts/claude/test-session.sh "mcp__playwright-mobile__browser_take_screenshot を filename に backend/x.png を指定して呼び、結果（見張りに止められたか）をそのまま報告して。ファイルは作らないこと。" --model haiku --permission-mode manual --permission-prompts none --setting-sources user --settings .claude/settings.json
~~~
出力の先頭:
~~~

~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I814] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | V1 | 見張りの分岐は `startswith(("mcp__playwright__", "mcp__playwright-mobile__"))` で、スマホ用の名前にも当たる。保存先の判定 `_EVIDENCE_FILE_RE.fullmatch` と `..` の拒否は、パソコン用と同じ式を共有している。リポジトリ内で Playwright MCP の操作名を見ている場所は、`pretooluse_guard.py` の 4452 行だけ（Grep で確認）。 | pretooluse_guard.py:4452 | 静的読解 |
| なし | V2 | matcher `mcp__playwright(-mobile)?__.*` を `re.fullmatch` で比べると、`mcp__playwright__x` と `mcp__playwright-mobile__x` の両方に当たる。`mcp__playwright-mobilex__` には当たらない。 | .claude/settings.json | 静的読解。TC-02 ⑦a で実装済み |

反証失敗（新規指摘なし）。探索した仮説:
- 名前の当て漏れ: 接頭辞は `__` まで含めて比べている。
- 見張りの別の場所に、パソコン用だけを前提にした判定が残っていないか。
- matcher が広すぎる、または狭すぎないか。

V5 の実験 P1-E1 は「denied」で、出力は空だった。実験は拒否されたので、実機の確認は取れていない（実験役に拒否されたもので、見張りが止めた証拠にはならない）。実験は言い直さない。残りの往復を使っても同じ理由で拒否されるおそれが高く、手動テスト No.3 を test-gate でユーザーが `!` で流す形（計画の自律判断の記録どおり）に任せる。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V5 RESULT=not_done
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I814] ── 観点: テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 2 | TC-02 ③④ の FG（許可しない操作を足した写しで落ちる確認）は、スクリプトの中に組み込まれていない。実施の記録は自動テスト文書にあるだけで、再実行する仕組みが無い。TC-03 は FG をスクリプトに内蔵しているので、この点で差がある。ただし `SETTINGS_JSON`・`MCP_JSON` で別ファイルに当てられるので、手で再現できる。③④ の判定ロジックそのものは正しい。 | `scripts/claude/tests/test_i187_frontend_verify_config.sh:5-9`、`docs/tests/open/I814_auto_test.md` TC-02 | 静的読解 |

## 判定ロジックの確認
- ③（不足）: `[p+t for p in PREFIXES for t in ALLOWED if p+t not in allow]` と `len(ALLOWED)==20` で確かめている。スマホ用の許可が 1 個抜けると落ちる。20 個のリストが 19 個や 21 個に変わった場合も落ちる。実装の再確認ではない。
- ④a（許可しない 5 個）: スマホ用の接頭辞でも `browser_run_code_unsafe`・`browser_evaluate`・`browser_file_upload`・`browser_drop` と、単数形の `browser_network_request` が allow に入ると落ちる。
- ④b（サーバー全体・ワイルドカード）: 次の許可はいずれも、接頭辞＋ALLOWED のどれにも当たらないので wide に入って落ちる。
  - `mcp__playwright-mobile`
  - `mcp__playwright-mobile__*`
  - `mcp__playwright-mobilex__x`
- 副次的な確認: `mcp__playwright-mobile__` で始まる許可を 21 個目に足す場合、④a か ④b のどちらかで必ず落ちる。許可の過剰と不足の両方を捕まえられる。
- 実施記録の整合: 記録にある FG は、`run_code_unsafe` の追加・サーバー全体の追加・`browser_snapshot` の削除の 3 種で、どれも上の判定ロジックで落ちることと一致する。

探索した仮説:
- スマホ用の許可が足りないのに緑になる経路を探したが、無かった。
- 過剰な許可が通る経路を探したが、無かった。
- `ALLOWED` の長さの確認が循環していないかを確かめたが、`len(ALLOWED)==20` は固定の数との比較で、問題なかった。
- 名前が似たサーバーを許可しても通ってしまう穴を探したが、④b で落ちる。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I814] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 要件 | CI の `npm test` は `--project` の指定がなく、全 project が流れる。そのため WebKit のブラウザが入っていなければスマホの project は落ちる。条件で飛ばされる経路は無く、受け入れ条件は満たしている。 | e2e.yml:48,52 | 静的読解（e2e.yml 全体を Read） |

e2e.yml の差分は `chromium` のあとに `webkit` を足した 1 語だけだった。トリガー（push と PR の develop・main 宛て）、`permissions: contents: read`、ジョブ名「E2E Tests (Playwright)」、`env`、使い捨てパスワードの扱い、artifact の取り扱いは変わっていない。

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。
- 1 語の変更に紛れて、権限・secrets・トリガーが変わっていないか。
- WebKit の追加で、`--with-deps` や `npm test` の経路が変わっていないか。
- スマホの project が条件で飛ばされる経路がないか。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 1
REVIEWED_COMMIT: 365c66cd15079bdc5cf7db7ebd24de30bfc3a07d
ROUNDS: 1
VERDICT: HIGH
