# I499 レビュー: celery・celery-beat が起動直後に落ちる問題を直し、backend の依存を全部固定する

## 変更概要
- （実装後に書く）

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: （実装後に書く）

## テスト結果
- 自動: CI 緑（PR #697・`5b258837`）。TC-01（ワーカーの往復）は implement で Red→Green・失敗の注入で `1 failed` を確認。TC-03 の監査・TC-04 の作り直しの一致も OK（`docs/tests/open/I499_auto_test.md`）
- 手動: No.1〜No.5 すべて OK（Claude・2026-12-05）。起動して healthy・Redis を止めると unhealthy・戻すと healthy・本番イメージは kombu 5.7.0／redis 8.1.0・固定の漏れ 0 とハッシュの無い行で pip が止まる・`/health/` 200（`docs/tests/open/I499_manual_test.md`）

## 計画との差分
- なし / あり（理由）

## ロールバック
- この PR を revert し、`docker compose up -d --build` でイメージを作り直す（計画書 7）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] redis は 8.1.0（「公開から 2 週間以上」の中の最新の安定版。8.2.0 は 11-23 公開で当たらない）— kombu 5.7 の条件 `>=6.4,<9` を満たし、スパイクでキャッシュとワーカーの動きを確かめた
- [plan] 固定は pip-tools の pip-compile・ハッシュ付き・`celery[redis]` と書く — Dependabot が公式に扱う形で、ファイル名・Dockerfile・CI を変えずに済む。ハッシュで固定していない依存を pip が止め、`celery[redis]` で合わない組み合わせを解決が入れない
- [plan] ワーカーの確かめは pytest のテストにし、`.github/workflows/` は変えない — CI に Redis がもうあり、安全装置（GitHub Actions）の変更を避けられる
- [plan-review] 計画レビューの Warning 3 件（TC-04・手動 No.4・R2）を文書に反映し、再レビューはしない — 方式・範囲・受け入れ条件を変えない追記のため（計画変更記録に記載）
- [implement] `/simplify` の指摘のうち、テストの二重の import と長い説明・入力のファイルの説明の重複・手順書のイメージの指紋の写しを直した — 重複を減らし、Dockerfile と手順書の食い違いをなくすため（計画変更記録に記載）
- [implement] `/simplify` の指摘のうち次は直さない: `requirements.in` から `redis` を外す（外すと公開から 2 週間たっていない 8.2.0 が選ばれ、計画の版の決まりに反する）／入力と固定のずれの CI の確かめ（計画の R3 で受け入れ。`.github`・pre-commit の安全装置の変更が要る）／Redis のサービスの healthcheck と beat の見方の変更・healthcheck の間隔を延ばす・compose のアンカー（範囲の外か、計画で決めた値と既存の書き方にそろえたもの。beat の確かめは kombu の部品を通るので、今回の VersionMismatch も見つける）／テストに印を付けて普段の実行から外す（計画どおり CI で毎回流す）／Redis が無いときの再試行の短縮（R7 で受け入れ）
- [review-gate] コードレビュー OK（CI 緑・敵対的レビューは不要）。台帳の F1（Medium・R7 で受け入れ済み・止めない）・F2〜F4（Low）は直さず retro に回す — スクリプトが止める指摘なしと判定したため（`docs/reviews/I499_code_review_20261205_0256.md`）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
