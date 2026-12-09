# I733 レビュー: Backend Tests を速くする（pytest の並列化とハーネスの組の重さの直し）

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
- [plan-review] 計画レビュー（20261209_1900・HIGHRISK）の Warning 5・Info 2 を計画書・テスト文書に反映し、再レビューはしない — 方式・範囲・受け入れ条件の中身を変えない追記・数の固定だけのため（計画変更記録）
- [plan-review] ユーザーの承認: `.github/workflows/ci.yml` の変更と pytest-xdist 3.8.0 の追加（2026-12-09・止めて聞く条件 2）
- [design-security-review] Blocker 0・High 0・Medium 1（テスト用の MD5 が本番に入らないこと）・Low 3。どれも計画の既存の守り（R7・V1・V3・ハッシュつきの固定）で塞がっているので計画は変えない — 必須の条件を計画書の「セキュリティレビュー結果」に書いた

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
