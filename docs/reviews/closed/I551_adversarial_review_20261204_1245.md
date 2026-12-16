# 敵対的レビュー [I551]（別プロセス・2026-12-04 12:45）

- 見た範囲: origin/develop...77b8f285eed3339eaa46dbfd8f44bab6fa0b1e65
- 所要時間: 28 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I551.md の「## 必ず確かめる項目」（6 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V6 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 19 秒 | 0 | 0 | $0.2670 | ― | ― | ― |
| 2 | 報告あり | 26 秒 | 0 | 0 | $0.2837 | ― | ― | ― |
| 3 | 報告あり | 24 秒 | 0 | 0 | $0.2899 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I551] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- **V1: CI に増えた権限や外部への操作がないか**
  - 差分を読むと、`ci.yml` は 3 つだけの変更だった。
    - テストの手順名と、`npm test` への変更
    - 監査の水準を `--audit-level=high` にしたこと
    - 新しいジョブ `frontend-build`
  - `dependency-audit.yml` の変更は、監査の水準の 1 行だけ。
  - 新しいジョブは `actions/checkout` と `docker build` だけを使う。secrets、`permissions` の追加、push、登録先へのログインは無い。
  - `frontend-build` の checkout は `11d5960a…` で、他の 7 ジョブと同じ SHA だった。
- **V4: 設定の中だけの値が画面に入る経路がないか**
  - `vite.config.ts` は `loadEnv(mode, cwd, '')` で読んだ `BACKEND_URL` と `CHOKIDAR_USEPOLLING` を、`server` の設定にだけ使う。`define` で画面に渡していない。
  - `src/` で `import.meta.env` を読むのは `VITE_API_BASE_URL`、`VITE_API_TIMEOUT`、`VITE_ENABLE_API_LOGGING` の 3 つと、組み込みの `DEV` だけだった。`process.env` の残りは無い。
- **V6: 本番イメージに手元の設定が入らないか**
  - 最後の段が写すのは `COPY --from=build /app/build` だけ。`node_modules` や `.env` は入らない。
  - `.dockerignore` は `.env.local`、`.env.*.local`、`node_modules`、`build`、`coverage` を除外する。
  - `.env.production` は値が公開してよいものなので、ビルドに入ってよい。

> ITEM: V1 RESULT=read
> ITEM: V4 RESULT=read
> ITEM: V6 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I551] ── 観点: テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | false-green | 手動 No.2 は「違反を入れると終了コード 1」だけを見ていて、違反の無い見本が終了コード 0 になることの確認（陰性対照）が無い。ただし規則名の一致も期待結果に入っているので、他の原因の exit 1 では通らない。実害は小さい | docs/tests/open/I551_manual_test.md:8 | 静的読解 |
| Low | tautology | No.2 は手動で、ESLint の設定が `src/` に当たることを CI で常設して守る仕組みは無い。後で `files` が壊れても CI では気づけない。計画の R1 が回避としている範囲で、新規の欠陥というより設計上の限界 | frontend/eslint.config.mjs:241,265 | 静的読解 |

`eslint.config.mjs` を読んだ範囲では、No.2 の 4 つの見本は、設定どおりなら違反で落ちる形になっている。

- **(a)** `react-hooks/exhaustive-deps` は error（153 行）。
- **(b)** `react-hooks/rules-of-hooks` は error（183 行）。どちらも `src/**/*.{ts,tsx}` のブロックに `react-hooks` プラグインを登録している。
- **(c)** `security.configs.recommended` は `files` を持たないので全ファイルに効く。`no-eval` の warn も重なる。`--max-warnings 0` なので終了コードは 1 になる。
- **(d)** `testing-library/prefer-screen-queries` は error（234 行）。対象は `__tests__` の `.tsx` に絞ってあり、見本の名乗り `src/components/__tests__/LintProbe.test.tsx` は `files` に合う。
  - 見本は `render` を import していない。testing-library の規則は import が無いとき名前で広く検出する（aggressive reporting。私の記憶では v7 の既定。実験していない）ので、検出される見込みが高い。確実にはしていない。

探索した仮説: 次の 3 本を試し、いずれも新規の High 以上は見つからなかった。
1. 設定の `files` が見本の名乗りに当たらず、規則が空振りして落ちない。
2. exit 1 が別の原因（警告の上限など）で出て、規則が効いていないのに通る。
3. 規則のプラグインが登録されておらず、設定の読み込みで落ちる、または規則が無効になる。

実験案は出さない。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I551] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 脅威モデル | `allowedHosts: ['frontend']` は Vite の既定で通る `localhost`・IP に加えて `frontend` を許すだけで、DNS リバインディング対策は保たれる。ただし `host: true` なので、開発サーバーは全部の宛先で待つ。これは今の CRA と同じで新しい広がりではない。 | `frontend/vite.config.ts:15,20` | 静的読解 |
| Low | 受け入れ条件 | V2 の確かめは `frontend-audit`・`frontend-lint` の 2 ジョブ名に固定されている。ジョブ名が変わると `job_block` が空になり NG になる。止まる向きの失敗なので、安全側。 | `scripts/claude/tests/test_i109_dependency_audit.sh:61-73` | 静的読解 |

V2 の確認結果（読んで確かめた）:
- `ci.yml:129`（`frontend-lint` ジョブ）と `dependency-audit.yml:76`（`frontend-audit` ジョブ）は、どちらも `npm audit --audit-level=high` で、`--omit=dev` はない。
- `docs/runbooks/dependency-audit.md:11` も high に直っている。
- TC-05 は、片方を `--audit-level=critical --omit=dev` に戻すと次のとおり NG になる。
  - `high` の存在確認が落ちる。
  - 古い条件の不在確認も落ちる。
- `--audit-level=high --omit=dev` のように `high` を残したまま `--omit=dev` だけ足した場合も、不在確認が落ちる。
- `api-types` ジョブ（`ci.yml:189`）の `npm audit --audit-level=high` は `job_block` で `frontend-lint` だけを見るため、混ざらない。
- `I109_TEST_CI_WF` による差し替えができる。

V5 の確認結果（読んで確かめた）:
- `allowedHosts` は `['frontend']` で、`true` ではない。
- 代理は `/api` の 1 本だけ。
- `BACKEND_URL` は `loadEnv` で読み、`define` には渡していない。

探索した仮説:
- 監査条件のペアの確かめが、片方だけ戻したときに通ってしまう経路
- `api-types` ジョブの audit 行による偽の合格
- `allowedHosts` と `host: true` による DNS リバインディングの穴
- 代理が `/api` 以外にも効く経路

> ITEM: V2 RESULT=read
> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 77b8f285eed3339eaa46dbfd8f44bab6fa0b1e65
ROUNDS: 1
VERDICT: OK
