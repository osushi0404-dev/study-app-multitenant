# I703 レビュー: I698 のレビューの残り（依存の固定のずれの確かめ・Redis のほかの接続の待ちの上限）

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: 手元で I703・I698 の関係するテスト 19 passed（30.56s）。CI（PR #704）は 9 件とも pass。決定論ゲート test_i109 は exit 0
- 手動: Claude の 2 件とも OK（コンテナの 6 分のログにタイムアウトの行なし・CI の新しい段は成功）。Human の項目なし

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] キャッシュの上限は部品（redis-py 8）の既定と同じ 5 秒でも設定に書く — スパイクで既定が 5 秒と分かったが、部品の版上げで黙って無くならないようにするため
- [plan] 無視したキャッシュの失敗をログに残す（`DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS = True`）— 規約 §14 の例外の握りつぶしを避けるため。grill-me の「キャッシュ無しで続ける」は変えない
- [plan] F2・敵対的レビューの Low・F4・F5 はすべてこのイシューで直す — どれも小さく、新しいテストで同じ部品を使うため
- [plan] PyPI の配布ファイルの後からの追加の確かめは省いた — サンドボックスが pypi.org への通信を止めていて、比べ方がハッシュを見ないので結果に関係しないため（grill-me で記録）
- [plan-review] Warning 2 件（4-1 の 0 行の扱い・TC-06 の注入の置き方）を直し、Info の `print` は #563 が直すので後に回す項目にしない — 方式・範囲・受け入れ条件を変えないので再レビューしない
- [implement] R5 を実測の約 40 秒に直し、「障害の間の要求ごとの待ちを短くする」を後に回す項目にした — 監視の記録（`core/monitoring.py`）も要求ごとに default を読み書きしていた。短くするには grill-me で決めた 5 秒か仕組みを変える判断が要り、受け入れ条件（止まり続けない）は満たすため
- [implement] TC-03 を `transactional_db` にし、スレッドの DB 接続を閉じる — 要求を別のスレッドで流すと、コミットしていないデータが見えず空の一覧になったため
- [implement] /simplify の指摘のうち採った: 使われない `elapsed` の削除・`url` を `port` から作る・`pytest.raises` に・空の引数の確かめを `-d` だけに・空の引数のテストを添字の parametrize に・`make_problem` の使い回し・conftest.py と重なる `API_THROTTLE_ENABLED=False` の削除・TC-02 を `settings.CACHES` の全部で回す
- [implement] /simplify の指摘のうち見送った: 待ちのテストを 1 本にまとめて並行に流す（失敗の場所が分かりにくくなるため。全体で約 100 秒）・pytest-xdist（新しい依存）・`server.shutdown` で accept を起こす（今の 0.2 秒の見回りで十分）・作り直しと比べるのを 1 本のスクリプトにまとめる（計画で CI の段に書くと決めた形で、比べる処理はネットワーク無しでテストできている。ファイル名の一覧は CI と 2 つのスクリプトの 3 か所にあるが、固定ファイルを足すのはまれで、CI の `cp` に足し忘れると写しで作り直すときに入力が無くて段が落ちるので気づける）・キャッシュの設定を関数で作る（TC-02 が `settings.CACHES` の全部を回すようにして、上限の書き忘れを止める側で受けた）
- [fix-loop] F2 は診断メモの案 A（ハッシュの行・注釈・空の行を除いた全部を比べる）で直した — 除くものを決めて残りを比べるので、新しい種類の行も比べる側に倒れる。直す前の比べ方では `--extra-index-url` の行を見逃す（exit 0）ことを写しで確かめた
- [fix-loop] F1 は案 A（キャッシュ 4 つの上限だけ 0.5 秒・ブローカーと結果の保存先は 5 秒のまま）に決めた — grill-me の値を変えるのでユーザーに確かめた（「BP の観点でベストなやり方で進めて」）。受け入れ条件を変えたので計画レビューを通し直した（HIGHRISK・Blocker なし）
- [plan-review] 2 回目の Warning のうち、`print` の言い回しを直し、イシューの写しの受け入れ条件とセキュリティレビューの表に追記した。テストの結果欄の 2 件は、実装の後に新しい実測で書き直す
- [test-gate] PR コメントの投稿は、サンドボックスの中で GitHub の鍵を読めず失敗した（投稿しなくても先へ進む決まり）。記録はリポジトリにある
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
