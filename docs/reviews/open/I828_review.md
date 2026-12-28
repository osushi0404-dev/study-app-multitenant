# I828 レビュー: 本番用の設定を直し、手元で本番の構成を動かす

## 変更概要
- 本番用の構成（`docker-compose.prod.yml`・nginx・https）を作り、弱い `SECRET_KEY` では起動しないようにした。手元で本番と同じ構成を起動し、登録からクイズまで通ることを確かめた

## 変更点
- 計画書の変更点のとおり。確かめ方は `docs/runbooks/frontend-verify.md` §13

## 影響範囲
- Backend/Frontend/DB/Config: 計画書の 3 のとおり

## テスト結果
- 自動: `I828_auto_test.md`
- 手動: `I828_manual_test.md`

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

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
