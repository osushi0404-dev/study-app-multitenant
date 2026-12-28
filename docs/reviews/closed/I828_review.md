# I828 レビュー: 本番用の設定を直し、手元で本番の構成を動かす

## 変更概要
- 本番用の構成（`docker-compose.prod.yml`・nginx・https）を作り、弱い `SECRET_KEY` では起動しないようにした。手元で本番と同じ構成を起動し、登録からクイズまで通ることを確かめた

## 変更点
- 計画書の変更点のとおり。確かめ方は `docs/runbooks/frontend-verify.md` §13

## 影響範囲
- Backend/Frontend/DB/Config: 計画書の 3 のとおり

## テスト結果
- 自動: 合格（TC-01〜06・CI 全部 pass）
- 手動: 合格（No.1〜13）

## 計画との差分
- なし

## ロールバック
- PR を revert する。DB の変更は無い

## 自律判断の記録
- [plan] 受け入れ条件を 3 つ足した（手元の `.env` をイメージに入れない・5MB までの画像を断らない・見せかけでないヘルスチェック）— どれも元の 7 つを直しても残り、本番で壊れるため
- [plan] 本番用の compose の起動と停止はユーザーに `!` で流してもらう — 見張りが `docker compose -f` を許さず、広げるのは安全装置の変更になるため
- [plan] `/admin/` は新しい nginx の設定に入れない — 画面の `/admin/users` とぶつかるため。正式に閉じるのは #830
- [plan] 控えを取った（`backup_I828_before_20261224_130953.sql`・close で消す）
- [plan-review] 1 回目の指摘（Blocker 1・Warning 6・Info 6）をすべて計画に反映した — どれも妥当で、直しても範囲は変わらないため
- [plan-review] 2 回目（OK・高リスク Yes）の Warning 3・Info 6 も反映した。方式・範囲は変わらないので再レビューはしない
- [design-security-review] 大きい本文（55MB）を受けるのは `/api/problems/` だけにし、手元の秘密のファイルは本人だけが読める形で作る — 外から大きい本文を送れる範囲と、秘密の漏れを狭めるため。Blocker は 0 件
- [implement] 起動のスクリプトは引数なしにした・確かめ用の科目と問題は画面の中から API を呼んで作る（画面の操作では作らない）— 起動しかしないため。大きい画像を同じ経路で送れるため
- [implement] コンソールの確かめで、ログイン前の画面の `/api/settings/` の 401 とその記録だけを名指しで外した — このイシューで変えていない `NotificationContext.tsx` のもとからの動きで、流れは壊れないため。retro で行き先を決める
- [implement] `/simplify` は、確かめ用のテストの重複と注記だけを直した。次は見送り、retro で行き先を決める — 計画の外か、今の動きに害が無く、確かめ済みの構成を変えると起動をユーザーに頼み直すことになるため: イメージの `ENV DEBUG=False`（compose を通さない起動の備え・#831 の候補）／`http2 on;`（gzip と一緒に）／nginx の Cache-Control の `map` 化／compose の `networks:` の省略／`check` と `migrate` の点検の重なり／celery のヘルスチェックの間隔／`/health/` を https の転送から外す／frontend/Dockerfile の COPY を絞る／backend のイメージの共用／`SecurityHeadersMiddleware` と Django の設定の二重管理／未ログインの `/api/settings/`／仮想認証器と settings の別プロセス読みのテスト部品の共通化
- [review-gate の前] develop（#836 の監査の例外）を取り込んだ。見送っていた `ENV DEBUG=False` はこのイシューで直すことに変えた — 公開の前に要る備えで、1 行で済むため。起動の確かめはユーザーにもう一度頼む
- [plan-review] 3 回目（OK・高リスク Yes）の Warning 3・Info 2 を反映。80 番の転送先の `$host` は変えない — 影響は送った本人だけのため
- [design-security-review] 足した範囲（`ENV DEBUG=False`）だけを見て計画書に 1 行足した。Blocker 0
- [implement] `/simplify` は今回の差分には流さない — イメージの設定 1 行とテスト 2 つだけのため
- [implement] イメージを作り直した後の確かめは No.1〜4・6〜9 だけやり直した — 残り（5・7b・10・11・12）は、変えていない nginx・compose・開発環境の動きを見るもののため
- [retro] 台帳の残り: F1（Redis の消し方）・F2（別のワークツリーでの起動）は #838。#831 に「先に #838 の 1」とコメントした — 公開の前に直すべきため
- [retro] 敵対的レビューの Low: `DB_PASSWORD` の既定値は #838。長いが弱い `SECRET_KEY` は受け入れ（計画に記載済み）。テストの細部 3 件は見送り — 本体の確かめで捕まり、守りに影響しないため
- [retro] 計画の後に回した項目: CI の確かめ・圧縮・CORS は #838。ほかは計画の表のとおり #830・#831・#833
- [retro] 見送っていた整理の行き先: HTTP/2 は #838・ログイン前の 401 は #694 に同梱・`ENV DEBUG=False` はこのイシューで直した。残り（Cache-Control の `map` 化・`networks:` の省略・点検の重なり・celery の間隔・`/health/` の転送・COPY を絞る・イメージの共用・ヘッダーの二重管理・テスト部品の共通化）は見送り — 好みか速さの細部で、実害が無い
- [retro] 改善案「見張りに本番の構成の起動を許させる」は見送り — 人の見ていない設定をサンドボックスの外で動かさないための守りで、頼む回数は 1 イシューに 1〜2 回
- [retro] 改善案「直すと決めた設定漏れの備えを、起動を頼む前に入れる」は見送り — 今回は 2 回起動を頼んだが、手戻りは数分で、手順を足すほどではない

## 振り返り

### かんたんなまとめ
良かった点
- 本番と同じ構成を手元で一度通したので、公開してから気づくはずだった不具合（転送の繰り返し・見せかけのヘルスチェック・画像が断られるなど）を先に直せた
- 登録からクイズまでの確かめを自動の道具にしたので、次の #829・#830 でも使い回せる

今回の問題への直接の対処
- 開発用の設定が、そのまま本番に持ち込まれていた。本番の構成を分け、弱い鍵では起動せず、設定を忘れても開発モードで動かないようにした

同じ問題を次回から防ぐ改善
- 開発用から写した設定に、本番に合わないものがまだあった（Redis の消し方）。公開の前に直すイシュー（#838）にした

### 詳細
| # | 種類 | 根本原因 | 対処 |
|---|---|---|---|
| C1 | 是正 | 本番用の構成を一度も通して動かしていなかった | 手元で動かす入口・確かめの道具・手順書（この PR） |
| C2 | 是正 | 開発用の設定を写すとき、値ごとに「本番でも正しいか」を見ていなかった | #838 |

- 残余リスク: 受け入れは計画の 8 の R4・R6 と、長いが弱い `SECRET_KEY`。`/admin/`・パスワードの入口・回数制限は #830（公開の前）
- [close] develop への追従は不要（最新のまま）。DB の控えは close で消す

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
