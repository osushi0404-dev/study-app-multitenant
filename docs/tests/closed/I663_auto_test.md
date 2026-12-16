# I663 自動テスト: 組織のセルフサインアップから退会までの設計

実行コマンド（例）: なし（コードを変えないので、pytest・Jest・E2E は足さない。CI はそのまま流れる）

結果:
- backend: 変更なし（CI の結果のまま）
- frontend: 変更なし（CI の結果のまま）

## 決定論ゲート（自動実走）
置かない。文書（設計書）を 1 本足し、GitHub に後続イシューを起票するだけで、「壊れても気づきにくく、壊れると被害が大きい決まり」が無い（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）。設計書の参照の実在・値の残り・節の分け方は、手動テスト（`docs/tests/open/I663_manual_test.md`）で Claude が確かめる。

## 実行記録
- 2026-12-03: 決定論ゲートなし（code-review.sh のゲート抽出 0 件）。pytest・Jest・E2E は CI（PR #664・HEAD f61184c6）が全部合格（review-gate の CI_WAIT: OK）
