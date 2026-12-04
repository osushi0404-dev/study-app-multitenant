# I499 レビュー: celery・celery-beat が起動直後に落ちる問題を直し、backend の依存を全部固定する

## 変更概要
- （実装後に書く）

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: （実装後に書く）

## テスト結果
- 自動:
- 手動:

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

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
