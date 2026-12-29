# I835 自動テスト: 開いている Dependabot の PR 12 本の中身を確かめ、マージするか引き継いで閉じる

実行コマンド: なし

結果:
- backend: この PR では流さない（`docs/` の記録だけを変える）
- frontend: 同上

決定論テストを作らない理由: 変わるのは記録と GitHub の上の状態だけで、常設で守る決まりが増えない（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）。版上げの中身は、各 Dependabot の PR の CI（pytest・Vitest・E2E・`pip-audit`・`npm audit`・Harness Tests）が確かめ、その結果を `docs/reviews/open/I835_review.md`「## 仕分けの表」に書く。
