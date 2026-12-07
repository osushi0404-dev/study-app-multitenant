# I703 レビュー: I698 のレビューの残り（依存の固定のずれの確かめ・Redis のほかの接続の待ちの上限）

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動:
- 手動:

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
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
