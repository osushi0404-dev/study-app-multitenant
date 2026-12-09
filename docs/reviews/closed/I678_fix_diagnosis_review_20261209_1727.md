# 診断レビュー [I678]

## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| Info | 根本原因 | 原因は成立しています。`OrganizationSettingsSerializer` の docstring は今 2 段落です（`serializers.py:483-486`）。作り直した `openapi.yaml:1088-1090` も 2 段落の description です。CI のログの差（1 行と 2 段落）と合っています。 | 根本原因 |
| Info | 影響調査 | `OrganizationSettingsView` の docstring（`views.py:503`）と `OrganizationSettingsUpdateSerializer` の docstring（`serializers.py:502`）も、スキーマの description に出る種類のものです。どちらも 1 行のままで、今回の差には入りません。メモにこの 2 つの記載はありません。ただ、作り直した後の `git diff` が `OrganizationSettings` の description だけなら十分に確認できます。 | 影響調査 |
| Info | 対応方針 | 案 B（`# noqa`）を採らない理由は妥当です。案 A は決まりの手順どおりです。再発防止は「commit の直前に契約のテストを流す」という運用だけです。lint の直しの後は契約のテストを流す、という手順を決まりへ入れると、さらに確実になります。必須ではありません。 | 再発 |

## 影響調査の網羅性評価
同じ commit で折り返した他の docstring（`IsOrgSettingsManager`）は、スキーマに出ないことを確認済みです。`serializers.py` のコメントの折り返しも同様です。同型の見落としが起きる箇所は、今回のスキーマ差分の確認でほぼ尽くされています。`schema.d.ts` も `openapi.yaml` と一緒に作り直す手順になっています。範囲が小さい修正に対して、調査は十分です。

VERDICT: OK
