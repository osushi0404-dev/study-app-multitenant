# I662 レビュー: 画面の依存の致命的な脆弱性を 0 件にする（npm audit）

## 変更概要
- 画面（`frontend/`）の依存の監査で致命的（critical）を 0 件にし、PR ゲートと定期の依存監査を通る状態に戻す

## 変更点
- （実装後に記入）

## 影響範囲
- Backend/Frontend/DB/Config: Frontend の依存のファイル（`frontend/package.json`・`frontend/package-lock.json`）だけ

## テスト結果
- 自動:
- 手動:

## 計画との差分
- なし

## ロールバック
- この PR の revert（DB・データに触れない）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] React Router の版上げと CRA → Vite は新しく起票せず、すでにある #562・#551 で扱う — 規約 §16 の表に両イシューが載っていた（grill-me の回答の「別イシューとして起票」をイシュー本文で訂正した）
- [plan] 本番の組み立ては CI にジョブが無いので test-gate で Claude が確かめる（手動テスト 1） — terser の更新が CI を通らないため。CI にジョブを足すのはイシューの範囲の外
- [plan-review] 計画レビュー 1 回目の Blocker（CI に本番の組み立てを足す項目が後に回す表に無い）に、行き先 #551 の行を足して対応。Warning には R5 を足した。Info（イシュー本文の「本番ビルドが CI で通る」との食い違い）は計画書 9 に理由があるので直さない — 写しは同期しない決まりで、計画書が正
- [plan-review] 2 回目は OK。Warning（0.x のマイナー上げの扱い）は計画書の言い直しと R3 の追記で直し、再レビューはしない — 方式・範囲・受け入れ条件を変えないため
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
