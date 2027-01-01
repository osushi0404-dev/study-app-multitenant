# I854 計画書: API の型を作る道具の js-yaml に脆弱性（high）が出て、すべての PR の CI が落ちるのを直す

## 基本情報
- **計画書ID**: plan_I854
- **関連イシュー**: #854
- **Draft PR**: #855
- **作成根拠資料**: docs/issues/open/I854.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I854_review.md
- **作成日**: 2027-01-01

## 1. 背景/目的
- API の型を作る道具（`tools/api-types`）が間接に使う `js-yaml` に脆弱性が公開され、中身に関係なく、CI を流す PR がすべて落ちる。直した版に上げて、CI を緑に戻す

### 調査結果
**原因の概要**: リポジトリは変わっていない。外で新しい警告が公開され、CI の依存の監査がそれを見つけて落とすようになった。直した版はもう出ている。

**詳細**:
1. 落ちるのは `.github/workflows/ci.yml:199-201`（ジョブ `API Types Up To Date` の `npm audit --audit-level=high`）だけ。PR #841 の CI（2027-01-01）では、ほかのジョブは全部緑
2. 警告は GHSA-2xrw-5p2q-h55j（CVE-2026-162278・2026-12-30 21:02 UTC 公開）。細工した YAML を読むとメモリを使い切って落ちる。`js-yaml` 4.0.0〜4.3.2 が当たり、4.3.3 で直っている
3. 依存のつながりは `openapi-typescript` 7.13.0 → `@redocly/openapi-core` 1.34.24 → `js-yaml` 4.3.2。最後は 1 つの版の指定なので、`js-yaml` だけは上げられない。`@redocly/openapi-core` 1.34.25 は `js-yaml` 4.3.3 を使い、`openapi-typescript` の求める `^1.34.6` に入る
4. この道具が読むのはリポジトリの `backend/openapi.yaml` だけで、利用者の入力は読まない。`frontend/package-lock.json`・`e2e/package-lock.json` に `js-yaml` は無い
5. 直し方の実証（使い捨てのコンテナ・node 26.15.1・npm 11.21.3・2027-01-01）: `npm audit fix --ignore-scripts` で変わったのはロックファイルの 7 行だけ（上の 2 つの版・取得先・ハッシュと、`js-yaml` の指定）。監査は high 2 件・exit 1 から 0 件・exit 0 に、`npm run check` は exit 0 のまま。`package.json` は変わらない

## 2. 受け入れ条件
- [x] AC1: `tools/api-types` の `npm audit --audit-level=high` が exit 0 になる
- [x] AC2: `tools/api-types` の `npm run check` が exit 0 のまま（`frontend/src/types/api/schema.d.ts` に差分が出ない）
- [x] AC3: `tools/api-types/package-lock.json` の差分が、`@redocly/openapi-core`・`js-yaml` と、`@redocly/openapi-core` 1.34.25 が求める依存の行だけである（Dependabot の PR を通すときは、CI が緑ならほかの minor・patch が入っていてもよい）
- [x] AC4: PR の CI がすべて緑になる

## 3. 影響範囲
- Backend: なし
- Frontend: なし（作る型の中身は変わらない）
- DB: なし
- Config/Infra: `tools/api-types/package-lock.json` だけ。`tools/` は Dockerfile・`docker-compose.yml` のどのイメージにも入らないので、イメージの作り直しは要らない

## 4. 変更点一覧（具体）

### 修正アプローチ
- 監査の例外にはせず、間接の依存を直した版に上げる。直接の依存と作る型は変えない

- `tools/api-types/package-lock.json`: `node_modules/@redocly/openapi-core` を 1.34.25、`node_modules/js-yaml` を 4.3.3 にする（`version`・`resolved`・`integrity` と、`@redocly/openapi-core` の `dependencies` の `js-yaml`）。値は調査結果 5 で npm が書いたものをそのまま使う

## 5. 実装手順（ステップ）
1. ロックファイルの 7 行を直す
2. 直したロックファイルを使い捨てのコンテナに写し、`npm ci` で入ることと、監査・型のずれ・差分を確かめる（ステップ 1 の後）→ TC-01・TC-02・TC-03
3. 確かめ用の一時フォルダ `e2e/tmp-i854/` を消す（ステップ 2 の後。フォルダごとの削除はユーザーの承認を取って流す。それまでは `git add` をファイル名で行い、コミットに混ぜない）→ TC-04

## 6. テスト計画
### 自動
- TC-01〜TC-04（`docs/tests/open/I854_auto_test.md`）。常設の決定論テストは足さない。同じ監査と型のずれの確かめ（失敗の注入つき）を、CI のジョブ `API Types Up To Date` が PR ごとに流しているため
### 手動
- `docs/tests/open/I854_manual_test.md`（PR の CI の結果を見る・Claude）

## 7. ロールバック
- PR を revert する（監査がまた落ちる状態に戻るだけ）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 新しい版で、作る型が変わる | `npm run check` で今の型と同じことを確かめる（TC-02 と CI） | 回避 |
| R2: ロックファイルのハッシュが配布物と違い、CI の `npm ci` で落ちる | npm が書いた値を使い、直したファイルで `npm ci` を流す（TC-01）。CI も同じものを流す | 回避 |
| R3: 公開から日が浅い版を入れる（Dependabot の普段の待ちは 7 日） | 手順書「届き方」のとおり、セキュリティの修正は待たない。CI は `--ignore-scripts` で入れるので、入れるだけでは部品のスクリプトは動かない | 受け入れ（開発の道具だけで、本番と利用者のデータには触れない） |

## 9. 確定事項と自律判断
イシューに明記されている:
- 上げる 2 つの部品と版・例外にしないこと・`openapi-typescript` と `typescript` は上げないこと・毎日の監査の対象は変えないこと
Claude が決めた（技術的な選択と理由）:
- Dependabot の修正の PR を待たない — 2027-01-01 の時点で届いておらず、待つ間はほかの PR が全部止まる。先に届いたら、イシューのとおりそちらを使う
- `package.json` に `overrides` を足さない — 求める範囲の中で直した版が選べる。足すと外し忘れる
- 使い捨ての確かめは e2e のコンテナで流す — `tools/` はどのコンテナにも載っていない。`e2e/` の下の一時フォルダに写して読ませる
- 台帳: 一覧 I224 F9・I223 B1〜B4（`FILE=-`）: 残す — 別のイシューの後始末で関係しない。`tools/api-types/package-lock.json` に当たる行は無い
Danger Ops（有無）:
- 無

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 毎日の依存監査（`dependency-audit.yml`）が `tools/api-types` を見ていない | #797 | CI の設定の変更で、急ぎの直しと分ける（イシューの「含まない」） |

## 計画変更記録
- 2027-01-01 plan-review: 計画レビュー（0126・OK）の Warning 3 件・Info 1 件を反映（一時フォルダの後片付け・TC-03 を差分の中身で判定・確かめのコマンドを明記・AC3 をイシューの文言にそろえた） — 理由: 指摘への対応。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は変わらない）

## レビュー結果
- [20270101_0126 判定: ✅ 完了](../../reviews/closed/I854_plan_review_20270101_0126.md)
