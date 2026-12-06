# I698 レビュー: I499 のレビューの残り（celery のテストの待ちの上限・開発用の依存の監査・入力と固定のずれの確かめ）

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: TC-01〜TC-06 OK（TC-01・03・04・05 は implement で 1 回・TC-02・06 は PR #702 の CI）
- 手動: No.1〜No.3 OK（Claude・2026-12-07 test-gate）

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] F1 をテストでなく本番の設定（`CELERY_BROKER_TRANSPORT_OPTIONS` の `socket_timeout`・`socket_connect_timeout` 5 秒）で直す — 実測で原因が再試行でなくソケットの上限の無さと分かり、本番の送り手・ワーカーにも同じ穴がある（規約 §14）
- [plan] 作り直しのコマンドを `backend/scripts/compile-requirements.sh` の 1 か所にし、pip-tools 7.7.0 を開発用の依存に固定する — 手順書と CI の食い違いを無くし、CI で固定していない道具を入れない
- [plan] 監査は `pip-audit -r requirements.txt -r requirements-dev.txt` の 1 つのコマンドにする — 開発用を本番用の版と一緒に解決して監査でき、ペアの確かめも 1 つの文字列で済む
- [plan] F3（healthcheck）は変えない — 実測 0.6〜0.8 秒で上限 20 秒に十分の余裕がある
- [plan-review] 計画レビューの Warning 2 件を直して再レビューはしない — 範囲の広がりを計画変更記録に明記・手動 No.2（5 分以上の無音の後のログ）を足しただけで、方式・範囲・受け入れ条件は変えない。Info の TC-01 のコマンドは実装のときに結果欄に書く
- [design-security-review] Blocker・High なし（Low 7 件）で実装へ進む — API・権限・データの変更が無く、ワークフローは `contents: read`・secrets なしのまま。守る条件は V4 と TC-01・03・04・05 で確かめる
- [implement] `/simplify` の指摘のうち、スクリプトの 2 行の繰り返し化と手順書の `--upgrade` の案内だけを直した — 結果のファイルは同じ。見送り: `pip-audit --disable-pip`・CI のキャッシュの鍵・ずれの確かめをパスで絞る・`pip install` の 1 本化（効率の観点）は、監査のコマンドと CI の動きを計画から変えるため（ずれの確かめは Python の版のずれも拾うので毎回流す）。結果の保存先とキャッシュの Redis の上限（直す深さの観点）は計画の「後に回す項目」へ
- [implement] `.secrets.baseline` の行番号の更新を一緒にコミットした — `ci.yml` に段を足して既存の行（CI のテスト用 DB のパスワード）が 50 行目から 58 行目に動き、detect-secrets のフックが控えを書き直したため（新しい秘密は足していない）
- [review-gate] 基本レビュー OK（CI 緑・止める指摘なし。台帳の F1 Medium〔固定済みの版に後から wheel が増えるとハッシュ行が増え、ずれの確かめが関係の無い PR を落としうる〕・F2・F3 Low は再現なしで止めない → retro）。敵対的レビュー 1 周目 OK（V1〜V4 確認済み・Low 2 件は retro）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
