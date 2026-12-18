# I808 自動テスト: CI 全体（E2E を含む）の見直しと個別イシューの振り分け

決定論のテストは作らない。成果物は調べた結果の記録（`docs/proposals/I808_ci_inventory.md`）で、壊れると被害の大きい決まりではないため（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）。アプリのコードを変えないので、pytest・Vitest・E2E は CI の結果だけを見る。

結果:
- backend: CI の結果を見る（変更なし）
- frontend: CI の結果を見る（変更なし）

## 再発防止記録（fix-loop・2026-12-18）
- なぜ失敗したか: E2E が守る操作をテスト名で判断し、本文を読まなかった。「科目を作る」（subject-management.spec.ts）と「組織の情報を直す」（signup.spec.ts の TC-24）を「守っていない」と誤った
- 何を変えたか: 「守っていない」の全行を E2E の本文の grep と読み込みで確かめ直し、2 行を「守る」に直した。件数を高 2・中 4・低 5 に直した
- セキュリティ上の考慮点: なし（記録だけ）
- 次回どう防ぐか: 守っているかは本文の操作で判断する（記録の 1 節の件数の行にも書いた）。決まりは足さない（I773）
- 確かめた結果: 操作の言葉 16 個を `e2e/tests/*.ts` で grep し、当たった spec を読んだ（診断メモ `docs/reviews/I808_fix_diagnosis_20261218_1626.md`）。決定論のテストは無い（記録だけの変更）

## 再発防止記録（fix-loop 2 回目・2026-12-18）
- なぜ失敗したか: 成果物を記録の場所（docs/reviews/open/）に置いたため、F2 を直した差分を review-gate の差分のレビューが見ず、台帳の F2 が閉じなかった
- 何を変えたか: 成果物を `docs/proposals/I808_ci_inventory.md` に移した。台帳の F3・F4 の誤りも直した
- セキュリティ上の考慮点: なし
- 次回どう防ぐか: レビューを通す成果物（文書でも）は記録の場所の外に置く。retro で、仕組み側の見直しの要否を判断する
- 確かめた結果: 決定論のテストは無い。直しは次の review-gate の差分のレビューが見る

## 実行記録
- 2026-12-18 test-gate: 決定論ゲートの宣言なし・委譲された heavy なテストなし。CI（ci.yml・e2e.yml）は review-gate で成功を確認済み（REVIEWED_COMMIT 26ac7284）。`bash scripts/claude/gate-check.sh I808` exit 0
