# I808 自動テスト: CI 全体（E2E を含む）の見直しと個別イシューの振り分け

決定論のテストは作らない。成果物は調べた結果の記録（`docs/reviews/open/I808_ci_inventory.md`）で、壊れると被害の大きい決まりではないため（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）。アプリのコードを変えないので、pytest・Vitest・E2E は CI の結果だけを見る。

結果:
- backend: CI の結果を見る（変更なし）
- frontend: CI の結果を見る（変更なし）
