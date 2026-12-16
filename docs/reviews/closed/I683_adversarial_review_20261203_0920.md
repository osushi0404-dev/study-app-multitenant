# 敵対的レビュー [I683]（別プロセス・2026-12-03 09:20）

- 見た範囲: origin/develop...1f58e422a22f834ba1e642850b384fc00d3f241c
- 所要時間: 16 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I683.md の「## 必ず確かめる項目」（4 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 14 秒 | 0 | 0 | $0.2394 | ― | ― | ― |
| 2 | 報告あり | 15 秒 | 0 | 0 | $0.2332 | ― | ― | ― |
| 3 | 報告あり | 14 秒 | 0 | 0 | $0.2352 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I683] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | V3 | 反証失敗 | `frontend/package-lock.json` | 静的読解。lock の react-router・react-router-dom はどちらも 7.18.7 で、`@remix-run/router` と 6 系のエントリは残っていない |

反証失敗（新規指摘なし）。探索した仮説は次の 2 つ。
- lock に 6 系が別の場所に残っていないか。grep の結果、`react-router` を含む行は 7.18.7 だけだった。`@remix-run/router` のエントリも抜けている。
- `react-router` の下に古い版が入れ子になっていないか。入れ子になっているのは `cookie` 1.1.1 だけで、react-router の古い版は無かった。

手動テスト No.1 の監査の記録は、この周では実験を流していないので確認できていない。lock の版が 7.18.7（7.18.3 以上）であることだけを読んで確かめた。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I683] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | false-green | `setupTests.ts` の TextEncoder 補いは `typeof === 'undefined'` のときだけ。jsdom が将来持つと補いが効かなくなるが、その場合は不要なので問題なし。tautology ではない。 | frontend/src/setupTests.ts:16 | 静的読解 |
| Low | tautology | TC-02（つなぎを外すと落ちる）は実装中に 1 回だけ流した記録で、常設のテストにしていない。ただし壊れ方は CI の Jest 全落ちで検知でき、計画で受け入れ済み（R2）。 | docs/tests/open/I683_auto_test.md TC-02 | 静的読解 |
| Low | false-green | 手動 No.1 の判定式は `Object.keys(d.vulnerabilities).filter(k=>k.includes("react-router"))` で、`vulnerabilities` が空のとき（監査が失敗して JSON にエラーだけ入る場合）は `d.vulnerabilities` が undefined になり例外で exit 1 となる。失敗側に倒れるので false-green にならない。 | docs/tests/open/I683_manual_test.md No.1 | 静的読解 |
| Low | false-green | TC-03 の `! grep -rn -e ... .github/workflows frontend/Dockerfile frontend/Dockerfile.dev` は、パスが存在しなくても grep が終了コード 2 を返し `!` で 0 になる。パスは存在するので現状は問題なく、計画で失敗側（exit 1）も確認済み。 | docs/tests/open/I683_auto_test.md TC-03 | 静的読解 |

Critical/High の新規指摘なし。
探索した仮説: (1) setupTests の補いが tautology か（Jest 全体が落ちる実在の失敗条件があり、実体の再確認ではない）、(2) TC-01〜03 の合否判定が `set -e`・`!` で正しい向きか、(3) 手動 No.1 の判定式が空の監査で緑になるか。

ITEM は担当の項目が無いため、参考の項目はすべて他観点です。

> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I683] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 脅威モデル | `setupTests.ts` の `TextEncoder` の補いは Node の `util` 由来で、jsdom の realm とずれる。`instanceof Uint8Array` を使うテストが将来できた場合にだけ影響する。今のテストは 234 件が通っており、#551 で Vitest に移すときに消える。 | frontend/src/setupTests.ts:15-18 | 静的読解 |
| Low | 要件の網羅 | `@types/node` が `^16` のままで、Node 26 の型とずれている。受け入れ条件には含まれない。 | frontend/package.json | 静的読解 |

新規の Critical/High はない。

探索した仮説は 3 つある。
- **ワークフロー**: 差分は `node-version` の 5 行だけだった。`permissions`・secrets・トリガー・action の SHA・実行コマンドは変わっていない。`pull_request_target` の追加もない。
- **Dockerfile**: 2 ファイルとも `FROM` の 1 行だけが変わり、タグと指紋の形で固定されている。指紋は計画書・Dockerfile 2 つ・手動テストの記述で一致している。
- **移動先に外から来た値を使う箇所**: `frontend/src` の変更は `setupTests.ts` だけで、`navigate`・`Navigate`・`Link` の移動先は増えていない。オープンリダイレクトの入口は増えていない。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 1f58e422a22f834ba1e642850b384fc00d3f241c
ROUNDS: 1
VERDICT: OK
