# I712 レビュー: 外で動く gh の呼び出しを許す形の一覧で守る（あわせて命令の位置の読み違い F12〜F17 を直す）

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
- [plan] F12〜F17 と字句の読み方の範囲は「命令の位置の読み方だけ 1 つにまとめ、`_segments_ops` は変えない」にした — ユーザーは BP 任せ。`_segments_ops` は I174・I615 でも使い、作り直すと範囲の外の判定が動く（計画書 9）
- [plan] gh の `--web`・`--delete-branch`・`config`（読み取りも）・`alias set`・`extension` は一覧に入れず、読み込むファイルの値と api の URL・`--hostname` を確かめることにした — スパイクで別名・拡張・ブラウザの設定が外でコマンドを動かすと確かめた。読み取り禁止の迂回は I710 の D1 と同じ脅威（計画書 調査結果 2〜4・9）
- [plan] `.claude/settings.json` は変えない — 見張りの一覧で足り、settings の編集のユーザーの承認も要らない（計画書 9）
- [plan] I710 のマージの後の実測は計画の前に流し、手順 1・2・4 は OK、手順 3 は review-gate で確かめる — イシューのコメントの約束（manual_test No.1〜4）
- [plan-review] 計画レビューは HIGHRISK（Blocker なし）。Warning 5 件・Info 2 件は計画書とテスト文書に反映し、再レビューはしない — 方式・範囲・受け入れ条件の中身を変えないため（計画変更記録）
- [design-security-review] gh の `--jq` の `env`・`$ENV`（鍵の表示）と、作業フォルダのリポジトリの確かめ（gh が外で動かす git）を必須防御条件 G2・G3 に足し、計画レビューは通り直さない — 実測で jq が環境変数を読めた。AC4 の対象の追加で方式・範囲は変えない（計画変更記録）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
