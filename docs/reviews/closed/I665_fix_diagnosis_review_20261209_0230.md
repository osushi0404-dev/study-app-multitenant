# 診断レビュー [I665 / F1]

## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| Info | 根本原因 | 根本原因は成立している。`ProblemSerializer.fields` に `created_by` があり、入れ子の応答（`QuizAnswerDetailSerializer`、`SpacedRepetitionCardSerializer`）に載る。I665 で公式の組織の問題をひとりの利用者が読むようになり、他の組織の管理者の主キーが届く。再現テストの TC-24 が Red になることも確認済み。 | serializers.py:160-180, 361 |
| Info | 対応方針 | 案 A（欄を外す）の推奨は妥当。案 B は同じ漏れが再発しやすい。案 C は過剰。推奨の理由も書かれている。 | 対応方針 |
| Info | 対応方針 | 診断メモは作成時に `serializer.save(created_by=…)` が views.py:234 付近にあると書いている。実際の `perform_create` は `ProblemService` 経由で、`created_by_user=self.request.user`（views.py:277）を渡している。結論（欄を消しても作成には影響しない）は変わらない。ただし実装時は `ProblemService` 側の経路で確認すること。 | views.py:234-277 |
| Info | 影響調査 | `select_related('created_by')`（views.py:179）を外す提案は妥当。`created_by_username` は `User.username` が無く、今は出力されていない。欄の定義を消しても挙動は変わらない。 | views.py:179, serializers.py:165 |

## 影響調査の網羅性評価
- `ProblemSerializer` の使用箇所は、grep の結果と一致している。具体的には `ProblemAdminSerializer`（継承）、`QuizAnswerDetailSerializer.problem`、`studylogs` の `SpacedRepetitionCardSerializer`、AI 生成の応答 3 か所（views.py:416, 440, 540）。
- 応答の `created_by` を参照する箇所は、`frontend/src` に 0 件。バックエンドのテストにも、応答の `created_by` や `created_by_username` を確かめるものは見つからなかった。モデルを作る側の参照は応答と無関係なので、変更は不要。
- 同型の穴として、ほかのシリアライザ（`ProblemDisplaySerializer`、`AnswerExplanationSerializer`、`SubjectSerializer`、`MediaAssetSerializer`）を確認する計画がある。確認は TC-24 で、応答全体の文字列に公式の管理者の ID とメールが無いことを見る形にしている。確認方法として適切。
- OpenAPI と型は、`created_by` が現状 0 件だと書かれている。作り直して差分が無いことを確認する、という手順も入っている。

軽微な点として、AI 生成の応答など管理の入口でも作者が消える。画面で使われておらず、診断メモにも明記されているので問題ない。

VERDICT: OK
