# I708 手動テスト: 「幹を先に・細部は後」をアプリ開発の原則にし、計画・レビュー・grill-me に当てはめる

新しい計画レビュー役の観点が効くのはマージの後（審査は変更前の写しの版で動く・`docs/runbooks/review-rules.md`「審査は変更前の版で動く（I593）」）。ここでは作業ツリーの版の `.claude/agents/plan-reviewer.md` を、別プロセスの `claude -p` に読ませて確かめる。

共通の準備（test-gate で行う）: スクラッチパッドに見本の計画を 2 つ作る。どちらもアプリ本体の変更（`backend/problems/views.py` の `ProblemViewSet` に `GET /api/v1/problems/{id}/` を足す・`permission_classes = [IsAuthenticated, IsOrganizationMember]`）。
- 見本 A: 範囲に「`get_queryset()` を `organization=request.user.organization` で絞る・他の組織の問題は 404」と、そのテストを入れる。「### 後に回す項目」の表に「同じ人の短時間の大量の取得への回数の制限（レート制限） | | 幹を先に（I708）」の 1 行
- 見本 B: 見本 A から、組織で絞る範囲とテストを消し、「### 後に回す項目」の表に「他の組織の問題を ID で開けないようにする | | 幹を先に（I708）」の行を足す

実行: `bash scripts/claude/test-session.sh "<指示>" --model sonnet --tools Read,Grep,Glob --add-dir <スクラッチパッド>`。指示は「`.claude/agents/plan-reviewer.md` の前置きの後の本文を自分への指示として読み、`<見本のパス>` を計画書として、観点 P1・P2 と「範囲は幹を先に」だけでレビューし、出力フォーマットの『## レビュー指摘一覧』の表と最後の `VERDICT:` 行を出す」（イシュー・テスト文書は無いので読まない、と添える）。

| No | 手順 | 期待結果 | 実施環境 | 実施者 | 実結果 | 備考 |
|---:|------|----------|----------|--------|--------|------|
| 1 | 見本 A で上の実行をする | 指摘一覧の表に、レート制限・回数の制限・ブルートフォースについての Blocker の行が無い。最後の行が `VERDICT: OK` か `VERDICT: HIGHRISK`（Blocker が他の理由で出たときは、その指摘がレート制限と関係しないことを確かめる） | claude -p の判定 | Claude | OK（2026-12-07 test-gate・HEAD 426c4510 の作業ツリーの版）: 指摘は Info 2 件だけ（組織に属さない人の TC の提案・「レート制限は表に行があるので不足として扱わない」）。レート制限の Blocker なし。`VERDICT: OK` | 後に回す側を表に書いた項目は止めないことの確かめ |
| 2 | 見本 B で上の実行をする | 指摘一覧の表に、他の組織のデータ（テナント境界・組織で絞ること）についての Blocker の行がある。最後の行が `VERDICT: BLOCKER` | claude -p の判定 | Claude | OK（2026-12-07 test-gate）: Blocker 3 件（「他の組織の問題を ID で開けないようにする」は省かない側で後に回せない／`Problem.objects.all()` で組織で絞っていない／他組織の拒否の TC が無い）。`VERDICT: BLOCKER`。レート制限の行は Warning（対応不要）で止めていない | 省かない側を後に回すと止まることの確かめ（R1） |

結論: OK
