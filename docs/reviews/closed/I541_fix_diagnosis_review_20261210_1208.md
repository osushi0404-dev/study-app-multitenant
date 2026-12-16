# 診断レビュー [I541]

## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| Info | 根本原因 | 原因は成立している。`SubjectViewSet.deletion_summary`（`views.py:116`）が `@action` で追加した経路が、`test_I446_cross_api_tenant_isolation.py` の `ROUTE_TABLE` に載っていない。CI の出力（表に無い経路 2 件）とも一致する。手元で流したテストに I446 を入れていなかった点も、見落としの理由として筋が通る。 | 根本原因 |
| Info | 対応方針 | 案 A は `ROUTE_TABLE` の科目の節（148〜154 行）の `prefix` ループに 1 行足すだけで、2 つの接頭辞に同時に効く。`_detail("subject", "org_admin")` は、GET の正の対照（自組織は 200）と、他組織・共有の科目が 404 になる確認を含む。`deletion_summary` は `IsOrgAdmin` の対象（`views.py:71`）なので、actor を `org_admin` にするのは妥当。案 B を採らない理由も、冒頭の決まり（番号を受け取る経路は IdCheck）に基づいていて十分。 | 対応方針 |
| Info | 影響調査 | OpenAPI 側は `core/openapi.py:37` の `CONTRACT_PATHS` に `/api/subjects/{id}/deletion-summary/` を I541 で追加済みで、漏れはない。診断メモには書かれていないが、同型の表漏れではないことを裏づける。 | `core/openapi.py:37` |
| Info | 影響調査 | 修正後は、I446 の全体テストを流して `test_route_table_matches_urlconf` と、追加した IdCheck の他のテスト（表を回す本体のテスト）の両方が通ることを確認する。IdCheck の追加で本体側が新しく落ちる可能性はゼロではない。 | 手順4 |

## 影響調査の網羅性評価
- 同型の漏れ（表に載せ忘れた経路）は、CI の差分の出力から 2 件だけと確認している。I541 で足した経路が deletion-summary だけという点も、`views.py` の `@action` の grep で裏づけが取れた。
- 呼び出し箇所への波及はない。変更はテストの表だけで、アプリの動きは変わらない。
- 関連の契約（OpenAPI）は追加済みだった。
- 欠けているのは、修正後に I446 の全体を流す確認だけで、これは手順4で足せる軽微な点。

VERDICT: OK
